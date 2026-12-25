"""SQLite WAL 3-day time-series store, <10ms multi-tier rollup queries, and rehearsal logbook."""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

# range_key -> (window_sec, sample_step_sec, gap_threshold_sec)
RANGE_SPECS: dict[str, tuple[int, int, int]] = {
    "5m": (300, 3, 12),
    "15m": (900, 3, 12),
    "1h": (3600, 6, 20),
    "6h": (21600, 36, 110),
    "24h": (86400, 144, 440),
    "72h": (259200, 432, 1300),
}

RANGE_ALIASES: dict[str, str] = {
    "5m": "5m",
    "15m": "15m",
    "1h": "1h",
    "6h": "6h",
    "24h": "24h",
    "1d": "24h",
    "72h": "72h",
    "3d": "72h",
}

ROLLUP_STEPS: tuple[int, ...] = (36, 144, 432)

SAMPLES_ROLLUP_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS samples_rollup (
  step_sec        INTEGER NOT NULL,
  bucket_ts       INTEGER NOT NULL,
  max_ts          INTEGER NOT NULL,
  sample_count    INTEGER NOT NULL,
  a76_count       INTEGER NOT NULL,
  cpu_pct         REAL NOT NULL,
  cpu_a55_pct     REAL NOT NULL,
  cpu_a76_pct     REAL,
  load1           REAL NOT NULL,
  gpu_pct         REAL NOT NULL,
  gpu_mhz         REAL NOT NULL,
  npu_pct         REAL NOT NULL,
  mem_pct         REAL NOT NULL,
  soc_temp_c      REAL NOT NULL,
  gpu_temp_c      REAL NOT NULL,
  npu_temp_c      REAL NOT NULL,
  nvme_temp_c     REAL NOT NULL,
  eff_temp_c      REAL NOT NULL,
  fan_pct         REAL NOT NULL,
  net_rx_bps      REAL NOT NULL,
  net_tx_bps      REAL NOT NULL,
  tun_rx_bps      REAL NOT NULL,
  tun_tx_bps      REAL NOT NULL,
  disk_read_bps   REAL NOT NULL,
  disk_write_bps  REAL NOT NULL,
  vin_count       INTEGER NOT NULL DEFAULT 0,
  vin_v           REAL,
  PRIMARY KEY (step_sec, bucket_ts)
) WITHOUT ROWID;
"""

SCHEMA_SQL = (
    """
CREATE TABLE IF NOT EXISTS samples (
  ts              INTEGER PRIMARY KEY,
  cpu_pct         REAL NOT NULL,
  cpu_a55_pct     REAL NOT NULL,
  cpu_a76_pct     REAL,
  online_cores    INTEGER NOT NULL,
  load1           REAL NOT NULL,
  gpu_pct         REAL NOT NULL,
  gpu_mhz         INTEGER NOT NULL,
  npu_pct         REAL NOT NULL,
  mem_pct         REAL NOT NULL,
  mem_used_mb     INTEGER NOT NULL,
  swap_used_mb    INTEGER NOT NULL,
  soc_temp_c      REAL NOT NULL,
  gpu_temp_c      REAL NOT NULL,
  npu_temp_c      REAL NOT NULL,
  nvme_temp_c     REAL NOT NULL,
  eff_temp_c      REAL NOT NULL,
  fan_pct         REAL NOT NULL,
  net_rx_bps      REAL NOT NULL,
  net_tx_bps      REAL NOT NULL,
  tun_rx_bps      REAL NOT NULL,
  tun_tx_bps      REAL NOT NULL,
  disk_read_bps   REAL NOT NULL,
  disk_write_bps  REAL NOT NULL,
  vin_v           REAL
);
"""
    + SAMPLES_ROLLUP_SCHEMA_SQL
    + """
CREATE TABLE IF NOT EXISTS events (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  ts              INTEGER NOT NULL,
  level           TEXT NOT NULL,
  category        TEXT NOT NULL,
  title           TEXT NOT NULL,
  detail          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts DESC);

CREATE TABLE IF NOT EXISTS meta (
  key             TEXT PRIMARY KEY,
  value           TEXT NOT NULL
);
"""
)


class TelemetryStorage:
    """Dual-connection SQLite WAL storage: writer never blocks readers, PK rollups make 72h queries <10ms."""

    def __init__(self, db_path: Path, retention_hours: int = 72) -> None:
        self.db_path = Path(db_path)
        self.retention_hours = retention_hours
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._write_lock = threading.Lock()
        self._read_lock = threading.Lock()
        self._cache_lock = threading.Lock()
        self._dedup_last_mono: dict[str, float] = {}
        self._history_cache: dict[str, tuple[float, int, dict[str, Any]]] = {}

        self._write_conn = sqlite3.connect(
            str(self.db_path),
            timeout=10.0,
            check_same_thread=False,
        )
        self._write_conn.row_factory = sqlite3.Row
        self._init_db()

        self._read_conn = sqlite3.connect(
            str(self.db_path),
            timeout=5.0,
            check_same_thread=False,
        )
        # Plain tuple row_factory avoids 12,600 sqlite3.Row string lookups on 600-point queries
        self._read_conn.row_factory = None
        self._init_reader()

    def _init_db(self) -> None:
        with self._write_lock:
            self._write_conn.execute("PRAGMA journal_mode = WAL;")
            self._write_conn.execute("PRAGMA synchronous = NORMAL;")
            self._write_conn.execute("PRAGMA temp_store = MEMORY;")
            self._write_conn.execute("PRAGMA cache_size = -16000;")
            self._write_conn.execute("PRAGMA busy_timeout = 5000;")
            self._write_conn.executescript(SCHEMA_SQL)
            self._write_conn.execute("DROP TABLE IF EXISTS samples_36s;")
            self._migrate_schema_locked()
            self._rebuild_rollup_locked()
            self._write_conn.commit()

    def _migrate_schema_locked(self) -> None:
        """Idempotently add nullable vin_v column so existing 72h SQLite history is 100% preserved."""
        sample_cols = {
            str(row[1])
            for row in self._write_conn.execute("PRAGMA table_info(samples);").fetchall()
        }
        if "vin_v" not in sample_cols:
            self._write_conn.execute("ALTER TABLE samples ADD COLUMN vin_v REAL;")

        rollup_cols = {
            str(row[1])
            for row in self._write_conn.execute("PRAGMA table_info(samples_rollup);").fetchall()
        }
        if "vin_v" not in rollup_cols or "vin_count" not in rollup_cols:
            self._write_conn.execute("DROP TABLE IF EXISTS samples_rollup;")
            self._write_conn.executescript(SAMPLES_ROLLUP_SCHEMA_SQL)

    def _init_reader(self) -> None:
        with self._read_lock:
            self._read_conn.execute("PRAGMA query_only = ON;")
            self._read_conn.execute("PRAGMA temp_store = MEMORY;")
            self._read_conn.execute("PRAGMA cache_size = -16000;")
            self._read_conn.execute("PRAGMA mmap_size = 67108864;")
            self._read_conn.execute("PRAGMA busy_timeout = 5000;")

    def _rebuild_rollup_locked(self) -> None:
        """Build 36s rollup from samples, then 144s and 432s rollups hierarchically from 36s."""
        self._write_conn.execute("DELETE FROM samples_rollup;")
        # Tier 1: 36s from raw samples
        self._write_conn.execute(
            """
            INSERT OR REPLACE INTO samples_rollup
            SELECT
              36 AS step_sec,
              CAST(ts / 36 AS INTEGER) * 36 AS bucket_ts,
              MAX(ts) AS max_ts,
              COUNT(*) AS sample_count,
              COUNT(cpu_a76_pct) AS a76_count,
              ROUND(AVG(cpu_pct), 1), ROUND(AVG(cpu_a55_pct), 1), ROUND(AVG(cpu_a76_pct), 1), ROUND(AVG(load1), 2),
              ROUND(AVG(gpu_pct), 1), ROUND(AVG(gpu_mhz), 0), ROUND(AVG(npu_pct), 1), ROUND(AVG(mem_pct), 1),
              ROUND(AVG(soc_temp_c), 1), ROUND(AVG(gpu_temp_c), 1), ROUND(AVG(npu_temp_c), 1),
              ROUND(AVG(nvme_temp_c), 1), ROUND(AVG(eff_temp_c), 1), ROUND(AVG(fan_pct), 1),
              ROUND(AVG(net_rx_bps), 1), ROUND(AVG(net_tx_bps), 1),
              ROUND(AVG(tun_rx_bps), 1), ROUND(AVG(tun_tx_bps), 1),
              ROUND(AVG(disk_read_bps), 1), ROUND(AVG(disk_write_bps), 1),
              COUNT(vin_v) AS vin_count,
              ROUND(AVG(vin_v), 2)
            FROM samples
            GROUP BY CAST(ts / 36 AS INTEGER);
            """
        )
        # Tier 2 (144s) & Tier 3 (432s) built from Tier 1 (<= 7,200 rows instead of 86,400!)
        for target_step, src_step in ((144, 36), (432, 144)):
            self._upsert_higher_rollup_locked(target_step, src_step, None, None)

    def _upsert_higher_rollup_locked(
        self,
        target_step: int,
        src_step: int,
        b_start: int | None,
        b_end: int | None,
    ) -> None:
        where_clause = "WHERE step_sec = ?"
        params: list[int] = [target_step, target_step, target_step, src_step]
        if b_start is not None and b_end is not None:
            where_clause += " AND bucket_ts >= ? AND bucket_ts < ?"
            params.extend([b_start, b_end])

        self._write_conn.execute(
            f"""
            INSERT OR REPLACE INTO samples_rollup
            SELECT
              ? AS step_sec,
              CAST(bucket_ts / ? AS INTEGER) * ? AS bucket_ts,
              MAX(max_ts) AS max_ts,
              SUM(sample_count) AS sample_count,
              SUM(a76_count) AS a76_count,
              ROUND(SUM(cpu_pct * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(cpu_a55_pct * sample_count) / SUM(sample_count), 1),
              CASE WHEN SUM(a76_count) > 0
                   THEN ROUND(SUM(COALESCE(cpu_a76_pct, 0.0) * a76_count) / SUM(a76_count), 1)
                   ELSE NULL END,
              ROUND(SUM(load1 * sample_count) / SUM(sample_count), 2),
              ROUND(SUM(gpu_pct * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(gpu_mhz * sample_count) / SUM(sample_count), 0),
              ROUND(SUM(npu_pct * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(mem_pct * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(soc_temp_c * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(gpu_temp_c * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(npu_temp_c * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(nvme_temp_c * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(eff_temp_c * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(fan_pct * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(net_rx_bps * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(net_tx_bps * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(tun_rx_bps * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(tun_tx_bps * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(disk_read_bps * sample_count) / SUM(sample_count), 1),
              ROUND(SUM(disk_write_bps * sample_count) / SUM(sample_count), 1),
              SUM(vin_count) AS vin_count,
              CASE WHEN SUM(vin_count) > 0
                   THEN ROUND(SUM(COALESCE(vin_v, 0.0) * vin_count) / SUM(vin_count), 2)
                   ELSE NULL END
            FROM samples_rollup
            {where_clause}
            GROUP BY CAST(bucket_ts / {target_step} AS INTEGER);
            """,
            params,
        )

    def _ensure_rollup_synced(self) -> None:
        """True O(log N) single-aggregate B-tree extremum checks (SQLite only optimizes single MIN/MAX per query!)."""
        with self._read_lock:
            r1 = self._read_conn.execute("SELECT MIN(ts) FROM samples;").fetchone()
            if r1 is None or r1[0] is None:
                return
            s_min_ts = int(r1[0])
            s_max_ts = int(self._read_conn.execute("SELECT MAX(ts) FROM samples;").fetchone()[0])

            rb_min = self._read_conn.execute(
                "SELECT MIN(bucket_ts) FROM samples_rollup WHERE step_sec = 36;"
            ).fetchone()
            rb_max = self._read_conn.execute(
                "SELECT MAX(bucket_ts) FROM samples_rollup WHERE step_sec = 36;"
            ).fetchone()
            r_min_b = rb_min[0] if rb_min is not None else None
            r_max_b = rb_max[0] if rb_max is not None else None
            r_max_ts: int | None = None
            if r_max_b is not None:
                last_row = self._read_conn.execute(
                    "SELECT max_ts FROM samples_rollup WHERE step_sec = 36 AND bucket_ts = ?;",
                    (int(r_max_b),),
                ).fetchone()
                if last_row is not None:
                    r_max_ts = int(last_row[0])

        s_min_bucket = (s_min_ts // 36) * 36
        s_max_bucket = (s_max_ts // 36) * 36

        if (
            r_min_b is None
            or r_max_b is None
            or int(r_min_b) != s_min_bucket
            or int(r_max_b) != s_max_bucket
            or r_max_ts != s_max_ts
        ):
            with self._write_lock:
                self._rebuild_rollup_locked()
                self._write_conn.commit()
            with self._cache_lock:
                self._history_cache.clear()

    def close(self) -> None:
        with self._read_lock:
            try:
                self._read_conn.close()
            except Exception:
                pass
        with self._write_lock:
            try:
                self._write_conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
                self._write_conn.commit()
            except Exception:
                pass
            try:
                self._write_conn.close()
            except Exception:
                pass

    def ping(self) -> bool:
        try:
            with self._read_lock:
                row = self._read_conn.execute("SELECT 1;").fetchone()
                return row is not None and int(row[0]) == 1
        except Exception:
            return False

    def get_meta(self, key: str) -> str | None:
        with self._read_lock:
            row = self._read_conn.execute("SELECT value FROM meta WHERE key = ?;", (key,)).fetchone()
            return str(row[0]) if row is not None else None

    def set_meta(self, key: str, value: str) -> None:
        with self._write_lock:
            self._write_conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value;",
                (key, str(value)),
            )
            self._write_conn.commit()

    def resolve_media_errors_baseline(self, current_media_errors: int) -> int:
        """Persist initial NVMe 0E media_errors baseline so historical count does not trigger false alarms."""
        raw = self.get_meta("nvme_media_errors_baseline")
        if raw is None:
            self.set_meta("nvme_media_errors_baseline", str(current_media_errors))
            return current_media_errors
        try:
            baseline = int(raw)
        except ValueError:
            self.set_meta("nvme_media_errors_baseline", str(current_media_errors))
            return current_media_errors
        if current_media_errors < baseline:
            self.set_meta("nvme_media_errors_baseline", str(current_media_errors))
            return current_media_errors
        return baseline

    def insert_sample(self, snapshot: dict[str, Any]) -> None:
        """Insert a 3-second sample and incrementally update active 36s, 144s, and 432s rollup buckets (<0.3ms)."""
        ts = int(round(float(snapshot.get("ts", time.time()))))
        cpu = snapshot.get("cpu", {})
        gpu = snapshot.get("gpu", {})
        npu = snapshot.get("npu", {})
        mem = snapshot.get("memory", {})
        thermals = snapshot.get("thermals", {})
        fan = snapshot.get("fan", {})
        net = snapshot.get("network", {})
        storage_io = snapshot.get("storage", {}).get("io", {})
        sys_info = snapshot.get("system", {})

        loadavg = sys_info.get("loadavg") or [0.0, 0.0, 0.0]
        load1 = float(loadavg[0]) if loadavg else 0.0
        a76_raw = cpu.get("a76_usage_pct")
        cpu_a76_pct = round(float(a76_raw), 1) if a76_raw is not None else None

        mem_used_mb = int(round(float(mem.get("used_bytes", 0)) / (1024 * 1024)))
        swap_used_mb = int(round(float(mem.get("swap_used_bytes", 0)) / (1024 * 1024)))

        soc_temp_c = float(thermals.get("soc_max_c") or 0.0)
        gpu_temp_c = float(gpu.get("temp_c") if gpu.get("temp_c") is not None else soc_temp_c)
        npu_temp_c = float(npu.get("temp_c") if npu.get("temp_c") is not None else soc_temp_c)
        nvme_temp_c = float(thermals.get("nvme_max_c") or 0.0)
        eff_temp_c = float(thermals.get("effective_c") or max(soc_temp_c, nvme_temp_c))
        vin_raw = snapshot.get("power", {}).get("vin_v")
        vin_v = round(float(vin_raw), 2) if vin_raw is not None else None

        params = (
            ts,
            round(float(cpu.get("usage_pct") or 0.0), 1),
            round(float(cpu.get("a55_usage_pct") or 0.0), 1),
            cpu_a76_pct,
            int(cpu.get("online_cores") or 1),
            round(load1, 2),
            round(float(gpu.get("util_pct") or 0.0), 1),
            int(gpu.get("cur_mhz") or 0),
            round(float(npu.get("util_pct") or 0.0), 1),
            round(float(mem.get("usage_pct") or 0.0), 1),
            mem_used_mb,
            swap_used_mb,
            round(soc_temp_c, 1),
            round(gpu_temp_c, 1),
            round(npu_temp_c, 1),
            round(nvme_temp_c, 1),
            round(eff_temp_c, 1),
            round(float(fan.get("duty_pct") or 0.0), 1),
            round(float(net.get("transport_rx_bps") or 0.0), 1),
            round(float(net.get("transport_tx_bps") or 0.0), 1),
            round(float(net.get("tunnel_rx_bps") or 0.0), 1),
            round(float(net.get("tunnel_tx_bps") or 0.0), 1),
            round(float(storage_io.get("read_bps") or 0.0), 1),
            round(float(storage_io.get("write_bps") or 0.0), 1),
            vin_v,
        )

        b36 = (ts // 36) * 36
        b144 = (ts // 144) * 144
        b432 = (ts // 432) * 432

        with self._write_lock:
            self._write_conn.execute(
                """
                INSERT OR REPLACE INTO samples (
                  ts, cpu_pct, cpu_a55_pct, cpu_a76_pct, online_cores, load1,
                  gpu_pct, gpu_mhz, npu_pct, mem_pct, mem_used_mb, swap_used_mb,
                  soc_temp_c, gpu_temp_c, npu_temp_c, nvme_temp_c, eff_temp_c, fan_pct,
                  net_rx_bps, net_tx_bps, tun_rx_bps, tun_tx_bps, disk_read_bps, disk_write_bps,
                  vin_v
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                params,
            )
            self._write_conn.execute(
                """
                INSERT OR REPLACE INTO samples_rollup
                SELECT
                  36,
                  CAST(ts / 36 AS INTEGER) * 36,
                  MAX(ts),
                  COUNT(*),
                  COUNT(cpu_a76_pct),
                  ROUND(AVG(cpu_pct), 1), ROUND(AVG(cpu_a55_pct), 1), ROUND(AVG(cpu_a76_pct), 1), ROUND(AVG(load1), 2),
                  ROUND(AVG(gpu_pct), 1), ROUND(AVG(gpu_mhz), 0), ROUND(AVG(npu_pct), 1), ROUND(AVG(mem_pct), 1),
                  ROUND(AVG(soc_temp_c), 1), ROUND(AVG(gpu_temp_c), 1), ROUND(AVG(npu_temp_c), 1),
                  ROUND(AVG(nvme_temp_c), 1), ROUND(AVG(eff_temp_c), 1), ROUND(AVG(fan_pct), 1),
                  ROUND(AVG(net_rx_bps), 1), ROUND(AVG(net_tx_bps), 1),
                  ROUND(AVG(tun_rx_bps), 1), ROUND(AVG(tun_tx_bps), 1),
                  ROUND(AVG(disk_read_bps), 1), ROUND(AVG(disk_write_bps), 1),
                  COUNT(vin_v),
                  ROUND(AVG(vin_v), 2)
                FROM samples
                WHERE ts >= ? AND ts < ?
                GROUP BY CAST(ts / 36 AS INTEGER);
                """,
                (b36, b36 + 36),
            )
            self._upsert_higher_rollup_locked(144, 36, b144, b144 + 144)
            self._upsert_higher_rollup_locked(432, 144, b432, b432 + 432)
            self._write_conn.commit()

        with self._cache_lock:
            for short_key in ("5m", "15m", "1h"):
                self._history_cache.pop(short_key, None)

    def record_event(
        self,
        level: str,
        category: str,
        title: str,
        detail: str,
        dedup_key: str | None = None,
        cooldown_sec: float = 300.0,
        ts: int | None = None,
    ) -> bool:
        """Append a rehearsal logbook event with optional cooldown deduplication."""
        now_mono = time.monotonic()
        if dedup_key is not None and cooldown_sec > 0:
            last = self._dedup_last_mono.get(dedup_key)
            if last is not None and (now_mono - last) < cooldown_sec:
                return False
            self._dedup_last_mono[dedup_key] = now_mono

        event_ts = int(ts if ts is not None else time.time())
        with self._write_lock:
            self._write_conn.execute(
                "INSERT INTO events (ts, level, category, title, detail) VALUES (?, ?, ?, ?, ?);",
                (event_ts, level, category, title, detail),
            )
            self._write_conn.commit()
        return True

    def flush_event_batch(self, batch: list[tuple[str, ...]]) -> None:
        """Flush queued transition events and dedup resets off the asyncio event loop."""
        for action in batch:
            kind = action[0]
            if kind == "clear":
                self.clear_dedup_key(action[1])
            elif kind == "record":
                _, level, category, title, detail, dedup_key, cooldown_str, ts_str = action
                self.record_event(
                    level=level,
                    category=category,
                    title=title,
                    detail=detail,
                    dedup_key=dedup_key or None,
                    cooldown_sec=float(cooldown_str),
                    ts=int(ts_str),
                )

    def clear_dedup_key(self, dedup_key: str) -> None:
        self._dedup_last_mono.pop(dedup_key, None)

    def prune_expired(self, now_ts: int | None = None) -> tuple[int, int]:
        """Delete samples, rollup buckets, and events older than 72 hours."""
        now = int(now_ts if now_ts is not None else time.time())
        cutoff = now - self.retention_hours * 3600
        with self._write_lock:
            cur_s = self._write_conn.execute("DELETE FROM samples WHERE ts < ?;", (cutoff,))
            for step in ROLLUP_STEPS:
                self._write_conn.execute(
                    "DELETE FROM samples_rollup WHERE step_sec = ? AND max_ts < ?;",
                    (step, cutoff),
                )
            cur_e = self._write_conn.execute("DELETE FROM events WHERE ts < ?;", (cutoff,))
            self._write_conn.commit()
            try:
                self._write_conn.execute("PRAGMA wal_checkpoint(PASSIVE);")
            except Exception:
                pass
            deleted = (cur_s.rowcount or 0, cur_e.rowcount or 0)
        with self._cache_lock:
            self._history_cache.clear()
        return deleted

    def query_history(self, range_param: str = "15m", now_ts: int | None = None) -> dict[str, Any]:
        """Query raw or PK-rollup-accelerated history via non-blocking read connection (<10ms cold for 72h)."""
        key = RANGE_ALIASES.get((range_param or "15m").strip().lower())
        if key is None:
            raise ValueError(
                f"Unsupported range '{range_param}'. Supported: 5m, 15m, 1h, 6h, 24h (1d), 72h (3d)"
            )

        window_sec, step_sec, gap_threshold_sec = RANGE_SPECS[key]
        end_ts = int(now_ts if now_ts is not None else time.time())
        start_ts = end_ts - window_sec

        ttl_sec = 2.5 if step_sec <= 6 else 8.0
        now_mono = time.monotonic()
        if now_ts is None:
            with self._cache_lock:
                cached = self._history_cache.get(key)
                if cached is not None and (now_mono - cached[0]) < ttl_sec and abs(end_ts - cached[1]) <= 8:
                    return cached[2]

        if step_sec in ROLLUP_STEPS:
            self._ensure_rollup_synced()

        with self._read_lock:
            if step_sec <= 3:
                rows = self._read_conn.execute(
                    """
                    SELECT
                      ts, cpu_pct, cpu_a55_pct, cpu_a76_pct, load1,
                      gpu_pct, gpu_mhz, npu_pct, mem_pct,
                      soc_temp_c, gpu_temp_c, npu_temp_c, nvme_temp_c, eff_temp_c, fan_pct,
                      net_rx_bps, net_tx_bps, tun_rx_bps, tun_tx_bps, disk_read_bps, disk_write_bps,
                      vin_v
                    FROM samples
                    WHERE ts >= ? AND ts <= ?
                    ORDER BY ts ASC;
                    """,
                    (start_ts, end_ts),
                ).fetchall()
            elif step_sec not in ROLLUP_STEPS:
                # 1h (step=6s, <= 1,200 raw rows)
                rows = self._read_conn.execute(
                    """
                    SELECT
                      MAX(ts),
                      ROUND(AVG(cpu_pct), 1),
                      ROUND(AVG(cpu_a55_pct), 1),
                      ROUND(AVG(cpu_a76_pct), 1),
                      ROUND(AVG(load1), 2),
                      ROUND(AVG(gpu_pct), 1),
                      CAST(ROUND(AVG(gpu_mhz), 0) AS INTEGER),
                      ROUND(AVG(npu_pct), 1),
                      ROUND(AVG(mem_pct), 1),
                      ROUND(AVG(soc_temp_c), 1),
                      ROUND(AVG(gpu_temp_c), 1),
                      ROUND(AVG(npu_temp_c), 1),
                      ROUND(AVG(nvme_temp_c), 1),
                      ROUND(AVG(eff_temp_c), 1),
                      ROUND(AVG(fan_pct), 1),
                      ROUND(AVG(net_rx_bps), 1),
                      ROUND(AVG(net_tx_bps), 1),
                      ROUND(AVG(tun_rx_bps), 1),
                      ROUND(AVG(tun_tx_bps), 1),
                      ROUND(AVG(disk_read_bps), 1),
                      ROUND(AVG(disk_write_bps), 1),
                      ROUND(AVG(vin_v), 2)
                    FROM samples
                    WHERE ts >= ? AND ts <= ?
                    GROUP BY CAST(ts / ? AS INTEGER)
                    ORDER BY 1 ASC;
                    """,
                    (start_ts, end_ts, step_sec),
                ).fetchall()
            else:
                # 6h (36s), 24h (144s), 72h (432s): contiguous WITHOUT ROWID PK scan of <= 601 pre-rounded rows!
                min_bucket = ((start_ts // step_sec) - 1) * step_sec
                rows = self._read_conn.execute(
                    """
                    SELECT
                      max_ts,
                      cpu_pct, cpu_a55_pct, cpu_a76_pct, load1,
                      gpu_pct, CAST(gpu_mhz AS INTEGER), npu_pct, mem_pct,
                      soc_temp_c, gpu_temp_c, npu_temp_c, nvme_temp_c, eff_temp_c, fan_pct,
                      net_rx_bps, net_tx_bps, tun_rx_bps, tun_tx_bps, disk_read_bps, disk_write_bps,
                      vin_v
                    FROM samples_rollup
                    WHERE step_sec = ? AND bucket_ts >= ? AND bucket_ts <= ?
                    ORDER BY bucket_ts ASC;
                    """,
                    (step_sec, min_bucket, end_ts),
                ).fetchall()

        points = [
            {
                "ts": r[0],
                "cpu_pct": r[1],
                "cpu_a55_pct": r[2],
                "cpu_a76_pct": r[3],
                "load1": r[4],
                "gpu_pct": r[5],
                "gpu_mhz": r[6],
                "npu_pct": r[7],
                "mem_pct": r[8],
                "soc_temp_c": r[9],
                "gpu_temp_c": r[10],
                "npu_temp_c": r[11],
                "nvme_temp_c": r[12],
                "eff_temp_c": r[13],
                "fan_pct": r[14],
                "net_rx_bps": r[15],
                "net_tx_bps": r[16],
                "tun_rx_bps": r[17],
                "tun_tx_bps": r[18],
                "disk_read_bps": r[19],
                "disk_write_bps": r[20],
                "vin_v": r[21],
            }
            for r in rows
            if start_ts <= r[0] <= end_ts
        ]

        result = {
            "range": key,
            "start_ts": start_ts,
            "end_ts": end_ts,
            "sample_step_sec": step_sec,
            "gap_threshold_sec": gap_threshold_sec,
            "count": len(points),
            "points": points,
        }
        if now_ts is None:
            with self._cache_lock:
                self._history_cache[key] = (time.monotonic(), end_ts, result)
        return result

    def query_events(self, hours: int = 72, limit: int = 100, now_ts: int | None = None) -> dict[str, Any]:
        """Query rehearsal logbook events ordered newest-first using non-blocking read connection."""
        clamped_hours = max(1, min(168, int(hours)))
        clamped_limit = max(1, min(500, int(limit)))
        now = int(now_ts if now_ts is not None else time.time())
        cutoff = now - clamped_hours * 3600

        with self._read_lock:
            rows = self._read_conn.execute(
                """
                SELECT id, ts, level, category, title, detail
                FROM events
                WHERE ts >= ?
                ORDER BY ts DESC, id DESC
                LIMIT ?;
                """,
                (cutoff, clamped_limit),
            ).fetchall()

        events = [
            {
                "id": int(r[0]),
                "ts": int(r[1]),
                "level": str(r[2]),
                "category": str(r[3]),
                "title": str(r[4]),
                "detail": str(r[5]),
            }
            for r in rows
        ]
        return {
            "hours": clamped_hours,
            "count": len(events),
            "events": events,
        }
