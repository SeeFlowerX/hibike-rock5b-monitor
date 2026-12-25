"""Ultra-low-overhead (<1.5ms/tick) Linux 6.18.65 hardware telemetry collectors for Radxa ROCK 5B."""

from __future__ import annotations

import asyncio
import glob
import ipaddress
import json
import os
import pwd
import re
import socket
import struct
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    import psutil  # type: ignore[import-not-found]
except ImportError:
    psutil = None  # type: ignore[assignment]

from .fan import FanController
from .storage import TelemetryStorage

SOC_ZONE_LABELS: dict[str, str] = {
    "package-thermal": "SoC Package",
    "bigcore0-thermal": "A76 BigCore 0",
    "bigcore2-thermal": "A76 BigCore 2",
    "littlecore-thermal": "A55 Little",
    "center-thermal": "SoC Center",
    "gpu-thermal": "Mali-G610 GPU",
    "npu-thermal": "RK3588 NPU",
}

NPU_CORES: tuple[tuple[int, str], ...] = (
    (0, "fdab0000"),
    (1, "fdac0000"),
    (2, "fdad0000"),
)

DEFAULT_SERVICE_CANDIDATES: tuple[tuple[str, str, str], ...] = (
    ("smart-fan.service", "smart-fan", "温控ブレス"),
    ("rock5b-usb-gadget.service", "usb-gadget", "USB-C C2C"),
    ("ssh.service", "ssh", "OpenSSH"),
    ("NetworkManager.service", "network", "NetworkMgr"),
    ("tailscaled.service", "tailscaled", "Tailscale"),
    ("qbittorrent-nox.service", "qbittorrent", "qBittorrent"),
    ("docker.service", "docker", "Docker"),
    ("chrony.service", "chrony", "NTP Sync"),
    ("systemd-timesyncd.service", "timesyncd", "NTP Sync"),
    ("systemd-resolved.service", "resolved", "DNS"),
)

MAX_DEFAULT_SERVICES = 6
MIN_SMART_POLL_INTERVAL_SEC = 60.0
# ROCK 5B schematic SARADC_VIN6_dcin divider: R_top=100kΩ, R_bot=8.2kΩ -> (100 + 8.2) / 8.2 = 13.19512195×
ROCK5B_VIN_DIVIDER = 108.2 / 8.2
DEFAULT_SARADC_SCALE_MV = 0.439453125

DEFAULT_A55_OPPS: tuple[tuple[int, float], ...] = (
    (408, 0.675),
    (600, 0.675),
    (816, 0.675),
    (1008, 0.675),
    (1200, 0.7125),
    (1416, 0.7625),
    (1608, 0.850),
    (1800, 0.950),
)
DEFAULT_A76_OPPS: tuple[tuple[int, float], ...] = (
    (408, 0.675),
    (600, 0.675),
    (816, 0.675),
    (1008, 0.675),
    (1200, 0.675),
    (1416, 0.700),
    (1608, 0.750),
    (1800, 0.850),
    (2016, 0.900),
    (2208, 0.950),
    (2400, 1.000),
)
DEFAULT_GPU_OPPS: tuple[tuple[int, float], ...] = (
    (300, 0.675),
    (400, 0.675),
    (500, 0.675),
    (600, 0.675),
    (700, 0.700),
    (800, 0.750),
    (900, 0.800),
    (1000, 0.850),
)


def parse_configured_services(raw_spec: str | None) -> tuple[tuple[str, str, str], ...]:
    """Parse HIBIKE_SERVICES env/CLI spec ('unit1,unit2:Label,...') into (unit, short_name, section_label)."""
    if not raw_spec or not raw_spec.strip():
        return ()
    known_map = {u: (u, s, lbl) for u, s, lbl in DEFAULT_SERVICE_CANDIDATES}
    parsed: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for token in raw_spec.split(","):
        item = token.strip()
        if not item:
            continue
        if ":" in item:
            unit_part, custom_label = item.split(":", 1)
            unit_part = unit_part.strip()
            custom_label = custom_label.strip()
        else:
            unit_part = item
            custom_label = ""
        if not unit_part:
            continue
        unit = unit_part if unit_part.endswith(".service") else f"{unit_part}.service"
        if unit in seen:
            continue
        seen.add(unit)
        short_base = unit[:-8] if unit.endswith(".service") else unit
        if unit in known_map and not custom_label:
            parsed.append(known_map[unit])
        else:
            short_name = custom_label or short_base
            parsed.append((unit, short_name[:20], custom_label or short_name))
    return tuple(parsed)


def _mask_serial(raw: str | None) -> str:
    """Mask hardware serial numbers so raw drive identifiers are never exposed unmasked in API payloads."""
    if not raw:
        return ""
    cleaned = raw.strip()
    if not cleaned:
        return ""
    return "*" * min(12, max(8, len(cleaned)))


def _read_bytes_fast(path: str, max_bytes: int = 4096) -> bytes | None:
    fd = -1
    try:
        fd = os.open(path, os.O_RDONLY)
        return os.read(fd, max_bytes)
    except OSError:
        return None
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass


def _read_text(path: str | Path) -> str | None:
    raw = _read_bytes_fast(str(path), 4096)
    if raw is None:
        return None
    return raw.strip(b"\x00\r\n\t ").decode("utf-8", errors="replace")


def _read_int(path: str | Path) -> int | None:
    raw = _read_bytes_fast(str(path), 64)
    if not raw:
        return None
    stripped = raw.strip()
    if not stripped:
        return None
    try:
        return int(stripped)
    except ValueError:
        return None


def _extract_bracket_token(raw: str | None) -> str | None:
    if not raw:
        return None
    m = re.search(r"\[([^\]]+)\]", raw)
    return m.group(1).strip() if m else raw.split()[0]


def _read_pid_anon_rss_bytes(pid: int, page_size: int) -> int | None:
    """Read true private anonymous RSS ((resident - shared) * page_size == RssAnon) from /proc/<pid>/statm."""
    try:
        with open(f"/proc/{pid}/statm", "rb") as f:
            parts = f.read(128).split()
        if len(parts) >= 3:
            resident = int(parts[1])
            shared = int(parts[2])
            return max(0, resident - shared) * page_size
    except (OSError, ValueError):
        pass
    return None


class TelemetryCollector:
    """Zero-admin-queue-spam Linux 6.18.65 sysfs/procfs telemetry collector (<1% single-core CPU)."""

    def __init__(
        self,
        storage: TelemetryStorage,
        fan: FanController,
        services_spec: str | None = None,
        nvme_device: str | None = None,
    ) -> None:
        self.storage = storage
        self.fan = fan

        raw_nvme = (nvme_device or os.environ.get("HIBIKE_NVME_DEVICE") or "nvme0n1").strip()
        self._nvme_device = os.path.basename(raw_nvme) or "nvme0n1"
        raw_services = services_spec if services_spec is not None else os.environ.get("HIBIKE_SERVICES", "")
        self._configured_services = parse_configured_services(raw_services)
        self._resolved_services: tuple[tuple[str, str, str], ...] | None = (
            self._configured_services if self._configured_services else None
        )

        # Static identity discovered once at startup
        self._static_system = self._discover_static_system()
        self._is_rock5b = (
            "rock 5b" in self._static_system.get("model", "").lower()
            or os.environ.get("HIBIKE_SARADC_VIN") == "1"
        )
        self._saradc_vin_raw_path, self._saradc_scale_mv = self._discover_saradc_vin(self._is_rock5b)
        self._saradc_fd: int = -1
        self._persistent_fds: dict[str, int] = {}
        self._udc_state_path: str | None = self._discover_udc_state_path()
        self._udc_state_cache: str | None = (
            _read_text(self._udc_state_path) if self._udc_state_path is not None else None
        )
        (
            self._a55_dyn_coeff,
            self._a76_dyn_coeff,
            self._gpu_dyn_coeff,
            self._a55_opps,
            self._a76_b0_opps,
            self._a76_b1_opps,
            self._gpu_opps,
        ) = self._discover_dtb_energy_model()
        self._vin_min_v: float | None = None
        self._vin_max_v: float | None = None
        self._cmdline_maxcpus = self._discover_cmdline_maxcpus()
        self._nvme_identity = self._discover_nvme_identity(self._nvme_device)
        self._gpu_devfreq_dir = self._discover_gpu_devfreq_dir()
        self._gpu_cur_freq_path: str | None = (
            str(self._gpu_devfreq_dir / "cur_freq") if self._gpu_devfreq_dir is not None else None
        )
        self._gpu_load_path: str | None = (
            str(self._gpu_devfreq_dir / "load")
            if (self._gpu_devfreq_dir is not None and (self._gpu_devfreq_dir / "load").exists())
            else None
        )
        gpu_pm_dir = self._discover_gpu_pm_dir(self._gpu_devfreq_dir)
        self._gpu_pm_paths: tuple[str, str, str] | None = (
            (
                f"{gpu_pm_dir}/runtime_status",
                f"{gpu_pm_dir}/runtime_active_time",
                f"{gpu_pm_dir}/runtime_suspended_time",
            )
            if gpu_pm_dir is not None
            else None
        )
        self._npu_core_pm_paths: list[tuple[int, str, tuple[str, str, str] | None]] = [
            (
                cid,
                addr,
                (
                    f"/sys/devices/platform/{addr}.npu/power/runtime_status",
                    f"/sys/devices/platform/{addr}.npu/power/runtime_active_time",
                    f"/sys/devices/platform/{addr}.npu/power/runtime_suspended_time",
                )
                if os.path.isdir(f"/sys/devices/platform/{addr}.npu/power")
                else None,
            )
            for cid, addr in NPU_CORES
        ]
        self._cpu_cur_freq_paths: tuple[str, ...] = tuple(
            f"/sys/devices/system/cpu/cpu{cid}/cpufreq/scaling_cur_freq" for cid in range(8)
        )
        self._npu_accel_exists = os.path.exists("/dev/accel/accel0") or os.path.exists("/sys/class/accel/accel0")

        # Cached static/semi-static sysfs descriptors (eliminates 60+ glob/open calls per second!)
        # (zone_name, ztype, label, temp_path)
        self._soc_zone_specs: list[tuple[str, str, str, str]] = self._discover_soc_zones()
        self._hwmon_map: dict[str, Path] = {}
        self._hwmon_cached_mono: float = -999.0
        # (sensor_idx, label, max_c, crit_c)
        self._nvme_sensor_specs: list[tuple[int, str, float | None, float | None]] = []
        self._discover_nvme_hwmon_specs()

        # 5s/15s cached slow hardware attributes
        self._slow_hw_mono: float = -999.0
        self._services_mono: float = -999.0
        self._board_phy_c_cache: float | None = None
        self._cpu_hw_max_mhz: dict[int, int] = {}
        self._cpu_smax_mhz_cache: dict[int, int | None] = {}
        self._cpu_gov_cache: dict[int, str] = {}
        self._last_online_mask: int = -1
        self._c2c_flag_cache: bool = os.path.exists("/run/rock5b-5v-c2c-mode")
        self._aspm_policy_cache: str = "default"
        self._gpu_avail_mhz: list[int] = []
        self._gpu_min_mhz_cache: int = 300
        self._gpu_max_mhz_cache: int = 1000
        self._gpu_gov_cache: str = "simple_ondemand"
        self._npu_clock_mhz_cache: int | None = None
        self._ddr_clock_mhz_cache: int | None = None
        # (zname, mm_stat_path, disksize_bytes, algo)
        self._zram_specs_cache: list[tuple[str, str, int, str]] = []

        # Delta baselines
        self._prev_total_cpu: tuple[int, int] | None = None
        self._prev_core_cpu: dict[int, tuple[int, int]] = {}
        self._rpm_prev: dict[str, tuple[int, int, float]] = {}
        self._disk_prev: tuple[float, int, int, int, int, int] | None = None
        self._net_prev: tuple[float, dict[str, tuple[int, int]]] | None = None

        # Process CPU & RssAnon tracker
        self._clk_tck: float = float(os.sysconf("SC_CLK_TCK"))
        self._page_size: int = int(os.sysconf("SC_PAGE_SIZE"))
        self._total_mem_bytes: int = self._discover_total_mem_bytes()
        self._uid_cache: dict[int, str] = {}
        self._proc_prev_times: dict[tuple[int, int], float] = {}
        self._proc_prev_mono: float = 0.0

        # Medium/slow cadence caches
        self._net_meta_cache: dict[str, dict[str, Any]] = {}
        self._net_meta_mono: float = -999.0
        self._fs_mono: float = -999.0
        self._zram_roles_cache: dict[str, str] = {}
        self._mounts_cache: dict[str, tuple[str, str]] = {}
        self._filesystems_cache: list[dict[str, Any]] = []
        self._processes_cache: dict[str, Any] = {"cached_at_ts": 0.0, "top_cpu": [], "top_mem": []}
        self._services_cache: list[dict[str, Any]] = []
        self._smart_cache: dict[str, Any] = self._default_smart_payload()
        self._last_smart_poll_mono: float = -999.0
        self._smart_lock = asyncio.Lock()

        # State transition trackers & async event queue (never writes SQLite on event loop thread!)
        self._last_power_sig: tuple[str, int, str] | None = None
        self._last_service_health: dict[str, bool] = {}
        self._soc_warn_active = False
        self._nvme_warn_active = False
        self._vin_warn_active = False
        self._pending_events: list[tuple[str, ...]] = []

        self._latest_snapshot: dict[str, Any] | None = None

    @property
    def latest_snapshot(self) -> dict[str, Any] | None:
        return self._latest_snapshot

    def _pread_cached(self, path: str, max_bytes: int = 4096) -> bytes | None:
        """Zero-open/close fast-tick sysfs/procfs reader via persistent file descriptor + os.pread(..., 0)."""
        fd = self._persistent_fds.get(path, -1)
        try:
            if fd < 0:
                fd = os.open(path, os.O_RDONLY)
                self._persistent_fds[path] = fd
            return os.pread(fd, max_bytes, 0)
        except OSError:
            if fd >= 0:
                self._persistent_fds.pop(path, None)
                try:
                    os.close(fd)
                except OSError:
                    pass
            return None

    def _pread_int_cached(self, path: str) -> int | None:
        raw = self._pread_cached(path, 64)
        if not raw:
            return None
        stripped = raw.strip()
        if not stripped:
            return None
        try:
            return int(stripped)
        except ValueError:
            return None

    def _pread_text_cached(self, path: str, max_bytes: int = 256) -> str | None:
        raw = self._pread_cached(path, max_bytes)
        if raw is None:
            return None
        return raw.strip(b"\x00\r\n\t ").decode("utf-8", errors="replace")

    def drain_pending_events(self) -> list[tuple[str, ...]]:
        if not self._pending_events:
            return []
        batch = list(self._pending_events)
        self._pending_events.clear()
        return batch

    @staticmethod
    def _default_smart_payload() -> dict[str, Any]:
        return {
            "cached_at_ts": 0.0,
            "age_sec": 0,
            "poll_interval_sec": int(MIN_SMART_POLL_INTERVAL_SEC),
            "healthy": True,
            "critical_warning": 0,
            "temperature_c": None,
            "avail_spare_pct": 100,
            "spare_thresh_pct": 10,
            "percent_used": 0,
            "media_errors": 0,
            "media_errors_delta": 0,
            "num_err_log_entries": 0,
            "data_written_bytes": 0,
            "data_read_bytes": 0,
            "power_on_hours": 0,
            "power_cycles": 0,
            "unsafe_shutdowns": 0,
        }

    def _discover_static_system(self) -> dict[str, str]:
        un = os.uname()
        model = _read_text("/proc/device-tree/model") or "Radxa ROCK 5B"

        armbian_ver = ""
        armbian_txt = _read_text("/etc/armbian-release")
        if armbian_txt:
            for line in armbian_txt.splitlines():
                if line.startswith("VERSION="):
                    armbian_ver = line.split("=", 1)[1].strip().strip('"')
                    break

        os_pretty = ""
        os_txt = _read_text("/etc/os-release")
        if os_txt:
            kv: dict[str, str] = {}
            for line in os_txt.splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    kv[k.strip()] = v.strip().strip('"')
            pretty = kv.get("PRETTY_NAME", "")
            if armbian_ver and "ubuntu" in pretty.lower():
                os_pretty = f"Armbian {armbian_ver} ({pretty})"
            elif armbian_ver and kv.get("VERSION_ID"):
                name = kv.get("NAME", "Ubuntu")
                os_pretty = f"Armbian {armbian_ver} ({name} {kv['VERSION_ID']})"
            else:
                os_pretty = pretty

        if not os_pretty:
            os_pretty = f"Armbian {armbian_ver}".strip() or f"{un.sysname} {un.release}"

        return {
            "hostname": un.nodename,
            "model": model,
            "kernel": un.release,
            "arch": un.machine,
            "os_pretty": os_pretty,
            "armbian_version": armbian_ver,
        }

    @staticmethod
    def _discover_cmdline_maxcpus() -> int | None:
        cmdline = _read_text("/proc/cmdline") or ""
        m = re.search(r"(?:^|\s)maxcpus=(\d+)(?:\s|$)", cmdline)
        return int(m.group(1)) if m else None

    @staticmethod
    def _discover_saradc_vin(enable_board_vin: bool) -> tuple[str | None, float]:
        """Discover RK3588 SARADC_IN6 (Type-C VIN via 100kΩ/8.2kΩ divider on ROCK 5B) once at startup."""
        if not enable_board_vin:
            return None, DEFAULT_SARADC_SCALE_MV

        candidates: list[Path] = []
        for p_str in sorted(glob.glob("/sys/bus/iio/devices/iio:device*")):
            p = Path(p_str)
            if not (p / "in_voltage6_raw").exists():
                continue
            name = (_read_text(p / "name") or "").lower()
            if "fec10000.adc" in name or "saradc" in name:
                candidates.insert(0, p)
            else:
                candidates.append(p)

        if not candidates:
            return None, DEFAULT_SARADC_SCALE_MV

        chosen = candidates[0]
        scale_mv = DEFAULT_SARADC_SCALE_MV
        scale_txt = _read_text(chosen / "in_voltage_scale")
        if scale_txt:
            try:
                parsed = float(scale_txt)
                if 0.05 < parsed < 5.0:
                    scale_mv = parsed
            except ValueError:
                pass
        return str(chosen / "in_voltage6_raw"), scale_mv

    @staticmethod
    def _discover_udc_state_path() -> str | None:
        preferred = Path("/sys/class/udc/fc000000.usb/state")
        if preferred.exists():
            return str(preferred)
        for p_str in sorted(glob.glob("/sys/class/udc/*/state")):
            return p_str
        return None

    @staticmethod
    def _read_dtb_u32(path: str | Path) -> int | None:
        try:
            with open(path, "rb") as f:
                raw = f.read(4)
            if len(raw) == 4:
                return int(struct.unpack(">I", raw)[0])
        except OSError:
            pass
        return None

    @staticmethod
    def _parse_dtb_opp_table(
        table_dir: str,
        fallback: tuple[tuple[int, float], ...],
    ) -> tuple[tuple[int, float], ...]:
        """Read (mhz, volts) pairs once from /proc/device-tree/opp-table-* (zero runtime I2C/SPI bus traffic)."""
        if not os.path.isdir(table_dir):
            return fallback
        pairs: list[tuple[int, float]] = []
        for opp_dir in sorted(glob.glob(f"{table_dir}/opp-*")):
            try:
                with open(f"{opp_dir}/opp-hz", "rb") as f_hz:
                    hz_b = f_hz.read(8)
                with open(f"{opp_dir}/opp-microvolt", "rb") as f_uv:
                    uv_b = f_uv.read(4)
                if len(hz_b) == 8 and len(uv_b) == 4:
                    hz = int(struct.unpack(">Q", hz_b)[0])
                    uv = int(struct.unpack(">I", uv_b)[0])
                    if hz > 0 and uv > 0:
                        pairs.append((int(round(hz / 1_000_000.0)), round(uv / 1_000_000.0, 4)))
            except OSError:
                continue
        if not pairs:
            return fallback
        pairs.sort(key=lambda item: item[0])
        return tuple(pairs)

    @classmethod
    def _discover_dtb_energy_model(
        cls,
    ) -> tuple[
        int,
        int,
        int,
        tuple[tuple[int, float], ...],
        tuple[tuple[int, float], ...],
        tuple[tuple[int, float], ...],
        tuple[tuple[int, float], ...],
    ]:
        a55_c = cls._read_dtb_u32("/proc/device-tree/cpus/cpu@0/dynamic-power-coefficient") or 228
        a76_c = cls._read_dtb_u32("/proc/device-tree/cpus/cpu@400/dynamic-power-coefficient") or 416
        gpu_c = cls._read_dtb_u32("/proc/device-tree/gpu@fb000000/dynamic-power-coefficient") or 2982
        a55_opps = cls._parse_dtb_opp_table("/proc/device-tree/opp-table-cluster0", DEFAULT_A55_OPPS)
        a76_b0_opps = cls._parse_dtb_opp_table("/proc/device-tree/opp-table-cluster1", DEFAULT_A76_OPPS)
        a76_b1_opps = cls._parse_dtb_opp_table("/proc/device-tree/opp-table-cluster2", DEFAULT_A76_OPPS)
        gpu_opps = cls._parse_dtb_opp_table("/proc/device-tree/opp-table-gpu", DEFAULT_GPU_OPPS)
        return a55_c, a76_c, gpu_c, a55_opps, a76_b0_opps, a76_b1_opps, gpu_opps

    @staticmethod
    def _lookup_opp_volts(freq_mhz: int | None, opps: tuple[tuple[int, float], ...]) -> float:
        if not opps:
            return 0.75
        if freq_mhz is None or freq_mhz <= 0:
            return opps[0][1]
        for opp_mhz, volts in opps:
            if freq_mhz <= opp_mhz + 12:
                return volts
        return opps[-1][1]

    def _read_saradc_vin_v(self) -> float | None:
        """Oversample SARADC_IN6 4× via persistent fd pread (<0.4ms) with central median-mean across buck ripple."""
        raw_path = self._saradc_vin_raw_path
        if raw_path is None:
            return None
        samples: list[int] = []
        try:
            if self._saradc_fd < 0:
                self._saradc_fd = os.open(raw_path, os.O_RDONLY)
            fd = self._saradc_fd
            for _ in range(4):
                chunk = os.pread(fd, 16, 0).strip()
                if chunk:
                    val = int(chunk)
                    if 0 < val < 4095:
                        samples.append(val)
        except (OSError, ValueError):
            if self._saradc_fd >= 0:
                try:
                    os.close(self._saradc_fd)
                except OSError:
                    pass
                self._saradc_fd = -1
        if not samples:
            return None
        if len(samples) >= 4:
            samples.sort()
            trimmed = samples[1:-1]
            mean_raw = sum(trimmed) / len(trimmed)
        else:
            mean_raw = sum(samples) / len(samples)
        vin_v = round(mean_raw * self._saradc_scale_mv * ROCK5B_VIN_DIVIDER / 1000.0, 2)
        if vin_v < 1.5 or vin_v > 25.0:
            return None
        if self._vin_min_v is None or vin_v < self._vin_min_v:
            self._vin_min_v = vin_v
        if self._vin_max_v is None or vin_v > self._vin_max_v:
            self._vin_max_v = vin_v
        return vin_v

    @staticmethod
    def _classify_power_rail(
        vin_v: float | None,
        udc_state: str | None,
        c2c_flag: bool,
    ) -> tuple[int | None, str, str]:
        """Classify nominal PD/DC voltage rail, power source kind, and brownout droop health."""
        udc_configured = (udc_state or "").strip().lower() == "configured"
        if vin_v is None:
            if c2c_flag and udc_configured:
                return 5, "usb_host_5v", "unknown"
            return None, "unknown", "unknown"

        if vin_v < 8.5:
            rail_nominal_v = 5
            source_kind = "usb_host_5v" if udc_configured else "adapter_5v"
            voltage_health = "ok" if vin_v >= 4.80 else "droop_warn"
            return rail_nominal_v, source_kind, voltage_health

        if vin_v < 10.6:
            rail_nominal_v = 9
        elif vin_v < 13.6:
            rail_nominal_v = 12
        elif vin_v < 17.5:
            rail_nominal_v = 15
        else:
            rail_nominal_v = 20

        voltage_health = "ok" if vin_v >= rail_nominal_v * 0.90 else "droop_warn"
        return rail_nominal_v, "adapter_hv", voltage_health

    def _estimate_board_power_w(
        self,
        cpu: dict[str, Any],
        gpu: dict[str, Any],
        disk_io: dict[str, Any],
        fan_obj: dict[str, Any],
    ) -> float | None:
        """Zero-overhead silicon-calibrated DTB dynamic energy model estimate (clearly marked as estimated)."""
        if not self._is_rock5b:
            return None

        soc_dyn_w = 0.0
        a76_leak_w = 0.0
        for core in cpu.get("cores", ()):
            if not core.get("online"):
                continue
            cid = int(core.get("id", 0))
            u_frac = max(0.0, min(1.0, float(core.get("usage_pct") or 0.0) / 100.0))
            cur_mhz = core.get("cur_mhz") or core.get("scaling_max_mhz") or 408
            if cid <= 3:
                volts = self._lookup_opp_volts(int(cur_mhz), self._a55_opps)
                soc_dyn_w += self._a55_dyn_coeff * float(cur_mhz) * (volts * volts) * 1e-6 * u_frac
            elif cid <= 5:
                a76_leak_w += 0.045
                volts = self._lookup_opp_volts(int(cur_mhz), self._a76_b0_opps)
                soc_dyn_w += self._a76_dyn_coeff * float(cur_mhz) * (volts * volts) * 1e-6 * u_frac
            else:
                a76_leak_w += 0.045
                volts = self._lookup_opp_volts(int(cur_mhz), self._a76_b1_opps)
                soc_dyn_w += self._a76_dyn_coeff * float(cur_mhz) * (volts * volts) * 1e-6 * u_frac

        if gpu.get("available") and gpu.get("runtime_status") == "active":
            g_mhz = int(gpu.get("cur_mhz") or 300)
            g_u = max(0.0, min(1.0, float(gpu.get("util_pct") or 0.0) / 100.0))
            g_volts = self._lookup_opp_volts(g_mhz, self._gpu_opps)
            soc_dyn_w += self._gpu_dyn_coeff * float(g_mhz) * (g_volts * g_volts) * 1e-6 * g_u

        nvme_present = int(self._nvme_identity.get("size_bytes") or 0) > 0
        io_util = max(0.0, min(1.0, float(disk_io.get("util_pct") or 0.0) / 100.0))
        p_nvme_w = (0.55 + 1.80 * io_util) if nvme_present else 0.0
        fan_duty = max(0.0, min(1.0, float(fan_obj.get("duty_pct") or 0.0) / 100.0))
        p_fan_w = 0.55 * fan_duty

        est_w = 2.22 + a76_leak_w + (soc_dyn_w / 0.87) + p_nvme_w + p_fan_w
        return round(est_w, 2)

    @staticmethod
    def _discover_total_mem_bytes() -> int:
        try:
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        return int(line.split()[1]) * 1024
        except (OSError, ValueError, IndexError):
            pass
        return 16 * 1024 * 1024 * 1024

    @staticmethod
    def _discover_nvme_identity(nvme_dev: str = "nvme0n1") -> dict[str, Any]:
        m = re.match(r"^(nvme\d+)", nvme_dev)
        ctrl = m.group(1) if m else "nvme0"
        model = _read_text(f"/sys/class/nvme/{ctrl}/model") or "NVMe SSD"
        firmware = _read_text(f"/sys/class/nvme/{ctrl}/firmware_rev") or ""
        raw_serial = _read_text(f"/sys/class/nvme/{ctrl}/serial")
        sectors = _read_int(f"/sys/class/block/{nvme_dev}/size")
        size_bytes = int(sectors) * 512 if sectors is not None else 0
        return {
            "device": nvme_dev,
            "model": model,
            "firmware": firmware,
            "serial": _mask_serial(raw_serial),
            "size_bytes": size_bytes,
        }

    @staticmethod
    def _discover_gpu_devfreq_dir() -> Path | None:
        preferred = Path("/sys/class/devfreq/fb000000.gpu")
        if preferred.exists():
            return preferred
        for p in sorted(glob.glob("/sys/class/devfreq/*")):
            if "gpu" in os.path.basename(p).lower():
                return Path(p)
        return None

    @staticmethod
    def _discover_gpu_pm_dir(df_dir: Path | None) -> Path | None:
        pm = Path("/sys/devices/platform/fb000000.gpu/power")
        if pm.exists():
            return pm
        if df_dir is not None and (df_dir / "device" / "power").exists():
            return df_dir / "device" / "power"
        return None

    @staticmethod
    def _discover_soc_zones() -> list[tuple[str, str, str, str]]:
        zone_paths = glob.glob("/sys/class/thermal/thermal_zone*")

        def _zone_sort_key(p: str) -> int:
            base = os.path.basename(p)
            num = base.replace("thermal_zone", "")
            return int(num) if num.isdigit() else 999

        specs: list[tuple[str, str, str, str]] = []
        for p_str in sorted(zone_paths, key=_zone_sort_key):
            zone_name = os.path.basename(p_str)
            ztype = _read_text(f"{p_str}/type") or zone_name
            label = SOC_ZONE_LABELS.get(ztype, ztype)
            specs.append((zone_name, ztype, label, f"{p_str}/temp"))
        return specs

    def _get_hwmon_map(self, force: bool = False) -> dict[str, Path]:
        now_mono = time.monotonic()
        if not force and self._hwmon_map and (now_mono - self._hwmon_cached_mono) < 60.0:
            return self._hwmon_map

        mapping: dict[str, Path] = {}
        for p_str in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
            p = Path(p_str)
            name = _read_text(p / "name")
            if not name:
                continue
            if name == "nvme":
                mapping["nvme"] = p
            elif name.startswith("r8169"):
                mapping["r8169"] = p
            elif name in ("pwmfan", "pwm-fan"):
                mapping["pwmfan"] = p

        self._hwmon_map = mapping
        self._hwmon_cached_mono = now_mono
        return mapping

    def _discover_nvme_hwmon_specs(self) -> None:
        """Read static NVMe hwmon label/max/crit attributes ONCE (never touches temp*_input on fast ticks)."""
        hwmons = self._get_hwmon_map(force=True)
        nvme_hw = hwmons.get("nvme")
        if nvme_hw is None:
            return
        specs: list[tuple[int, str, float | None, float | None]] = []
        for idx in range(1, 8):
            if not (nvme_hw / f"temp{idx}_input").exists():
                if idx > 3:
                    break
                continue
            lbl = _read_text(nvme_hw / f"temp{idx}_label") or f"Sensor {idx}"
            t_max = _read_int(nvme_hw / f"temp{idx}_max")
            t_crit = _read_int(nvme_hw / f"temp{idx}_crit")
            max_c = round(t_max / 1000.0, 1) if (t_max is not None and 0 < t_max < 200000) else None
            crit_c = round(t_crit / 1000.0, 1) if (t_crit is not None and 0 < t_crit < 200000) else None
            specs.append((idx, lbl, max_c, crit_c))
        self._nvme_sensor_specs = specs

    def _refresh_slow_hw_attrs_sync(self, force: bool = False) -> None:
        """Refresh slowly changing sysfs attributes every 15s instead of 1s."""
        now_mono = time.monotonic()
        if not force and (now_mono - self._slow_hw_mono) < 15.0:
            return
        self._slow_hw_mono = now_mono
        hwmons = self._get_hwmon_map()
        phy_hw = hwmons.get("r8169")
        if phy_hw is not None:
            phy_raw = _read_int(phy_hw / "temp1_input")
            if phy_raw is not None:
                self._board_phy_c_cache = round(phy_raw / 1000.0, 1)

        if not self._nvme_sensor_specs:
            self._discover_nvme_hwmon_specs()

        self._c2c_flag_cache = os.path.exists("/run/rock5b-5v-c2c-mode")
        if self._udc_state_path is not None:
            self._udc_state_cache = _read_text(self._udc_state_path)
        aspm_raw = _read_text("/sys/module/pcie_aspm/parameters/policy")
        self._aspm_policy_cache = _extract_bracket_token(aspm_raw) or "default"

        self._refresh_cpu_cpufreq_meta()

        df_dir = self._gpu_devfreq_dir
        if df_dir is not None and df_dir.exists():
            min_hz = _read_int(df_dir / "min_freq")
            max_hz = _read_int(df_dir / "max_freq")
            gov = _read_text(df_dir / "governor")
            if min_hz is not None:
                self._gpu_min_mhz_cache = int(round(min_hz / 1_000_000.0))
            if max_hz is not None:
                self._gpu_max_mhz_cache = int(round(max_hz / 1_000_000.0))
            if gov:
                self._gpu_gov_cache = gov
            if not self._gpu_avail_mhz:
                avail_txt = _read_text(df_dir / "available_frequencies") or ""
                self._gpu_avail_mhz = sorted(
                    {int(round(int(tok) / 1_000_000.0)) for tok in avail_txt.split() if tok.isdigit()}
                )

        npu_hz = _read_int("/sys/kernel/debug/clk/scmi_clk_npu/clk_rate")
        self._npu_clock_mhz_cache = int(round(npu_hz / 1_000_000.0)) if npu_hz is not None else None
        self._npu_accel_exists = os.path.exists("/dev/accel/accel0") or os.path.exists("/sys/class/accel/accel0")

        ddr_hz = _read_int("/sys/kernel/debug/clk/scmi_clk_ddr/clk_rate")
        self._ddr_clock_mhz_cache = int(round(ddr_hz / 1_000_000.0)) if ddr_hz is not None else None

        zspecs: list[tuple[str, str, int, str]] = []
        for zpath_str in sorted(glob.glob("/sys/block/zram*")):
            zpath = Path(zpath_str)
            disksize = _read_int(zpath / "disksize") or 0
            if disksize <= 0:
                continue
            algo = _extract_bracket_token(_read_text(zpath / "comp_algorithm")) or "unknown"
            zspecs.append((zpath.name, str(zpath / "mm_stat"), disksize, algo))
        self._zram_specs_cache = zspecs

    def _refresh_cpu_cpufreq_meta(self) -> None:
        for cid in range(8):
            online_txt = _read_text(f"/sys/devices/system/cpu/cpu{cid}/online")
            is_online = (cid == 0) if online_txt is None else (online_txt == "1")
            if not is_online:
                continue
            base = f"/sys/devices/system/cpu/cpu{cid}/cpufreq"
            if cid not in self._cpu_hw_max_mhz:
                hw_khz = _read_int(f"{base}/cpuinfo_max_freq")
                if hw_khz is not None:
                    self._cpu_hw_max_mhz[cid] = int(round(hw_khz / 1000.0))
            smax_khz = _read_int(f"{base}/scaling_max_freq")
            self._cpu_smax_mhz_cache[cid] = int(round(smax_khz / 1000.0)) if smax_khz is not None else None
            self._cpu_gov_cache[cid] = _read_text(f"{base}/scaling_governor") or "schedutil"

    async def prime(self) -> dict[str, Any]:
        """Establish initial counter baselines, run 60s/5s caches once, and log startup event."""
        self._refresh_network_metadata(force=True)
        self._refresh_slow_hw_attrs_sync(force=True)
        self._prime_proc_cpu_times()
        self._collect_fast_metrics()

        await asyncio.gather(
            self.refresh_nvme_smart(force_initial=True),
            self._refresh_services_async(force=True),
            asyncio.to_thread(self._refresh_filesystems_sync),
        )
        await asyncio.sleep(0.15)
        await asyncio.to_thread(self._refresh_processes_sync, self._count_online_cores())

        snapshot = self.collect_live_snapshot(record_transitions=False)

        power = snapshot["power"]
        self._last_power_sig = (
            str(power["profile"]),
            int(power["online_cores"]),
            str(power.get("source_kind") or "unknown"),
        )
        for svc in snapshot["services"]:
            self._last_service_health[str(svc["unit"])] = bool(svc["healthy"])

        smart = snapshot["storage"]["smart"]
        vin_part = f" · VIN {power['vin_v']:.2f}V" if power.get("vin_v") is not None else ""
        startup_detail = (
            f"Linux {snapshot['system']['kernel']} · {power['label']} "
            f"({power['online_cores']}/{power['total_cores']} cores){vin_part} · "
            f"NVMe 0E={smart['media_errors']} (Δ{smart['media_errors_delta']})"
        )
        await asyncio.to_thread(
            self.storage.record_event,
            "info",
            "system",
            "演奏会モニター起動",
            startup_detail,
            "system_startup",
            0.0,
            int(snapshot["ts"]),
        )
        await asyncio.to_thread(self.storage.insert_sample, snapshot)
        return snapshot

    @staticmethod
    def _count_online_cores() -> int:
        count = 0
        for cid in range(8):
            online_txt = _read_text(f"/sys/devices/system/cpu/cpu{cid}/online")
            if online_txt is None:
                if cid == 0:
                    count += 1
            elif online_txt == "1":
                count += 1
        return max(1, count)

    def _read_proc_stat(self) -> tuple[tuple[int, int] | None, dict[int, tuple[int, int]]]:
        total_pair: tuple[int, int] | None = None
        per_core: dict[int, tuple[int, int]] = {}
        data = self._pread_cached("/proc/stat", 2048)
        if not data:
            return total_pair, per_core
        for line in data.splitlines():
            if not line.startswith(b"cpu"):
                if total_pair is not None:
                    break
                continue
            parts = line.split()
            tag = parts[0]
            if len(parts) < 5:
                continue
            vals = [int(x) for x in parts[1:9]]
            while len(vals) < 8:
                vals.append(0)
            user, nice, system, idle, iowait, irq, softirq, steal = vals
            busy = user + nice + system + irq + softirq + steal
            total = busy + idle + iowait
            if tag == b"cpu":
                total_pair = (busy, total)
            elif tag[3:].isdigit():
                per_core[int(tag[3:])] = (busy, total)
        return total_pair, per_core

    def _read_nvme_hwmon_fallback(self) -> list[dict[str, Any]]:
        """Direct hwmon NVMe read used ONLY when /run/smart-fan-status.json is missing/stale (>10s)."""
        hwmons = self._get_hwmon_map()
        nvme_hw = hwmons.get("nvme")
        if nvme_hw is None:
            return []
        if not self._nvme_sensor_specs:
            self._discover_nvme_hwmon_specs()
        sensors: list[dict[str, Any]] = []
        for idx, lbl, max_c, crit_c in self._nvme_sensor_specs:
            t_in = _read_int(nvme_hw / f"temp{idx}_input")
            if t_in is not None:
                sensors.append(
                    {
                        "label": lbl,
                        "temp_c": round(t_in / 1000.0, 1),
                        "max_c": max_c,
                        "crit_c": crit_c,
                    }
                )
        return sensors

    def _read_pwmfan_fallback(self) -> int | None:
        fan_hw = self._get_hwmon_map().get("pwmfan")
        return _read_int(fan_hw / "pwm1") if fan_hw is not None else None

    def _read_thermals_and_fan(self, now_ts: float) -> tuple[dict[str, Any], dict[str, Any], dict[str, float]]:
        if not self._soc_zone_specs:
            self._soc_zone_specs = self._discover_soc_zones()

        daemon = self.fan.read_daemon_status(now_ts)
        daemon_soc = daemon.get("soc_sensors") if (daemon is not None and isinstance(daemon.get("soc_sensors"), dict)) else None
        daemon_very_fresh = daemon is not None and abs(now_ts - float(daemon.get("timestamp", 0.0))) <= 3.0

        soc_zones: list[dict[str, Any]] = []
        zone_temp_by_type: dict[str, float] = {}

        if daemon_very_fresh and daemon_soc:
            for zone_name, ztype, label, temp_path in self._soc_zone_specs:
                val = daemon_soc.get(ztype)
                if val is not None:
                    temp_c = round(float(val), 1)
                else:
                    raw_mdeg = self._pread_int_cached(temp_path)
                    if raw_mdeg is None:
                        continue
                    temp_c = round(raw_mdeg / 1000.0, 1) if abs(raw_mdeg) > 200 else round(float(raw_mdeg), 1)
                soc_zones.append({"zone": zone_name, "type": ztype, "label": label, "temp_c": temp_c})
                zone_temp_by_type[ztype] = temp_c
        else:
            for zone_name, ztype, label, temp_path in self._soc_zone_specs:
                raw_mdeg = self._pread_int_cached(temp_path)
                if raw_mdeg is None:
                    continue
                temp_c = round(raw_mdeg / 1000.0, 1) if abs(raw_mdeg) > 200 else round(float(raw_mdeg), 1)
                soc_zones.append({"zone": zone_name, "type": ztype, "label": label, "temp_c": temp_c})
                zone_temp_by_type[ztype] = temp_c

        thermals, fan_obj = self.fan.build_thermals_and_fan(
            soc_zones=soc_zones,
            nvme_sensor_specs=self._nvme_sensor_specs,
            nvme_hwmon_fallback=self._read_nvme_hwmon_fallback,
            pwmfan_fallback=self._read_pwmfan_fallback,
            board_phy_c=self._board_phy_c_cache,
            now_ts=now_ts,
            daemon=daemon,
            daemon_checked=True,
        )
        return thermals, fan_obj, zone_temp_by_type

    def _read_cpu_and_power(self, zone_temps: dict[str, float]) -> tuple[dict[str, Any], dict[str, Any]]:
        total_pair, stat_by_core = self._read_proc_stat()

        agg_usage_pct = 0.0
        if total_pair is not None:
            busy, total = total_pair
            if self._prev_total_cpu is not None:
                p_busy, p_total = self._prev_total_cpu
                d_total = total - p_total
                d_busy = busy - p_busy
                if d_total > 0:
                    agg_usage_pct = round(max(0.0, min(100.0, 100.0 * d_busy / d_total)), 1)
            self._prev_total_cpu = (busy, total)

        # Linux /proc/stat only emits online CPUs (for_each_online_cpu); re-probe cpufreq only on mask change
        online_mask = 0
        for cid in stat_by_core:
            if 0 <= cid < 8:
                online_mask |= 1 << cid
        if online_mask != self._last_online_mask:
            self._last_online_mask = online_mask
            self._refresh_cpu_cpufreq_meta()
            self._c2c_flag_cache = os.path.exists("/run/rock5b-5v-c2c-mode")
            if self._udc_state_path is not None:
                self._udc_state_cache = _read_text(self._udc_state_path)

        little_temp = zone_temps.get("littlecore-thermal", zone_temps.get("package-thermal"))
        big0_temp = zone_temps.get("bigcore0-thermal", zone_temps.get("package-thermal"))
        big2_temp = zone_temps.get("bigcore2-thermal", zone_temps.get("package-thermal"))

        cores: list[dict[str, Any]] = []
        a55_usages: list[float] = []
        a76_usages: list[float] = []
        online_cores = 0
        online_max_caps: list[int] = []

        for core_id in range(8):
            if core_id <= 3:
                part, arch, cluster, nominal_hw_max, core_temp = (
                    "2nd_a55",
                    "Cortex-A55",
                    "little",
                    1800,
                    little_temp,
                )
            elif core_id <= 5:
                part, arch, cluster, nominal_hw_max, core_temp = (
                    "1st_a76",
                    "Cortex-A76",
                    "big0",
                    2400,
                    big0_temp,
                )
            else:
                part, arch, cluster, nominal_hw_max, core_temp = (
                    "1st_a76",
                    "Cortex-A76",
                    "big2",
                    2400,
                    big2_temp,
                )

            is_online = bool(online_mask & (1 << core_id)) and (core_id in stat_by_core)
            hw_max_mhz = self._cpu_hw_max_mhz.get(core_id, nominal_hw_max)

            if not is_online:
                self._prev_core_cpu.pop(core_id, None)
                cores.append(
                    {
                        "id": core_id,
                        "part": part,
                        "arch": arch,
                        "cluster": cluster,
                        "chair_no": core_id + 1,
                        "online": False,
                        "usage_pct": None,
                        "cur_mhz": None,
                        "scaling_max_mhz": None,
                        "hw_max_mhz": hw_max_mhz,
                        "governor": "offline",
                        "temp_c": core_temp,
                    }
                )
                continue

            online_cores += 1
            busy, total = stat_by_core[core_id]
            prev_pair = self._prev_core_cpu.get(core_id)
            if prev_pair is None:
                core_usage = 0.0
            else:
                d_total = total - prev_pair[1]
                d_busy = busy - prev_pair[0]
                core_usage = round(max(0.0, min(100.0, 100.0 * d_busy / d_total)), 1) if d_total > 0 else 0.0
            self._prev_core_cpu[core_id] = (busy, total)

            cur_khz = self._pread_int_cached(self._cpu_cur_freq_paths[core_id])
            cur_mhz = int(round(cur_khz / 1000.0)) if cur_khz is not None else None
            smax_mhz = self._cpu_smax_mhz_cache.get(core_id)
            gov = self._cpu_gov_cache.get(core_id, "schedutil")
            if smax_mhz is not None:
                online_max_caps.append(smax_mhz)

            if core_id <= 3:
                a55_usages.append(core_usage)
            else:
                a76_usages.append(core_usage)

            cores.append(
                {
                    "id": core_id,
                    "part": part,
                    "arch": arch,
                    "cluster": cluster,
                    "chair_no": core_id + 1,
                    "online": True,
                    "usage_pct": core_usage,
                    "cur_mhz": cur_mhz,
                    "scaling_max_mhz": smax_mhz,
                    "hw_max_mhz": hw_max_mhz,
                    "governor": gov,
                    "temp_c": core_temp,
                }
            )

        a55_pct = round(sum(a55_usages) / len(a55_usages), 1) if a55_usages else 0.0
        a76_pct = round(sum(a76_usages) / len(a76_usages), 1) if a76_usages else None

        c2c_flag = self._c2c_flag_cache
        max_cap_mhz = max(online_max_caps) if online_max_caps else 1200
        cap_ghz = f"{max_cap_mhz / 1000.0:.1f}".rstrip("0").rstrip(".")
        if "." not in cap_ghz:
            cap_ghz = f"{max_cap_mhz / 1000.0:.1f}"

        vin_v = self._read_saradc_vin_v()
        udc_state = self._udc_state_cache
        rail_nominal_v, source_kind, voltage_health = self._classify_power_rail(
            vin_v=vin_v,
            udc_state=udc_state,
            c2c_flag=c2c_flag,
        )

        if online_cores <= 4:
            profile = "c2c_quartet"
            label = f"5V C2C Safe · 室内四重奏 ({online_cores}×A55 ≤{cap_ghz}GHz)"
        elif c2c_flag or max_cap_mhz <= 1416:
            profile = "c2c_octet_capped"
            label = f"5V C2C Safe · 限頻八重奏 (≤{cap_ghz}GHz)"
        else:
            profile = "full_octet"
            label = f"Full PD · 満編八重奏 ({online_cores}-Core {cap_ghz}GHz)"

        power = {
            "profile": profile,
            "label": label,
            "c2c_flag": c2c_flag,
            "online_cores": online_cores,
            "total_cores": 8,
            "max_freq_cap_mhz": max_cap_mhz,
            "pcie_aspm_policy": self._aspm_policy_cache,
            "cmdline_maxcpus": self._cmdline_maxcpus,
            "vin_v": vin_v,
            "vin_min_v": self._vin_min_v,
            "vin_max_v": self._vin_max_v,
            "vin_sensor": "SARADC_IN6" if vin_v is not None else None,
            "rail_nominal_v": rail_nominal_v,
            "udc_state": udc_state,
            "source_kind": source_kind,
            "voltage_health": voltage_health,
            "est_power_w": None,
            "power_is_estimated": False,
        }
        cpu = {
            "usage_pct": agg_usage_pct,
            "a55_usage_pct": a55_pct,
            "a76_usage_pct": a76_pct,
            "online_cores": online_cores,
            "cores": cores,
        }
        return power, cpu

    def _compute_runtime_pm_util(
        self,
        key: str,
        pm_paths: tuple[str, str, str] | None,
        now_mono: float,
    ) -> tuple[str, float]:
        if pm_paths is None:
            return "unavailable", 0.0
        status_path, act_path, susp_path = pm_paths
        act_ms = self._pread_int_cached(act_path)
        prev = self._rpm_prev.get(key)
        if act_ms is not None and prev is not None and act_ms == prev[0] and (now_mono - prev[2]) >= 0.2:
            est_susp = prev[1] + int((now_mono - prev[2]) * 1000.0)
            self._rpm_prev[key] = (act_ms, est_susp, now_mono)
            return "suspended", 0.0

        status = self._pread_text_cached(status_path, 64) or "unknown"
        susp_ms = self._pread_int_cached(susp_path)
        if act_ms is None or susp_ms is None:
            return status, (100.0 if status == "active" else 0.0)

        self._rpm_prev[key] = (act_ms, susp_ms, now_mono)
        if prev is None:
            return status, (100.0 if status == "active" else 0.0)

        d_act = max(0, act_ms - prev[0])
        d_susp = max(0, susp_ms - prev[1])
        d_tot = d_act + d_susp
        util = (100.0 * d_act / d_tot) if d_tot > 0 else (100.0 if status == "active" else 0.0)
        return status, round(max(0.0, min(100.0, util)), 1)

    def _read_gpu(self, zone_temps: dict[str, float], now_mono: float) -> dict[str, Any]:
        temp_c = zone_temps.get("gpu-thermal")
        if self._gpu_cur_freq_path is None:
            return {
                "available": False,
                "driver": "panthor",
                "model": "Mali-G610 MP4",
                "util_pct": 0.0,
                "util_source": "unavailable",
                "runtime_status": "unknown",
                "cur_mhz": 0,
                "min_mhz": 0,
                "max_mhz": 0,
                "available_mhz": [],
                "governor": "unknown",
                "temp_c": temp_c,
            }

        cur_hz = self._pread_int_cached(self._gpu_cur_freq_path) or 0
        runtime_status, rpm_util = self._compute_runtime_pm_util("gpu", self._gpu_pm_paths, now_mono)

        if self._gpu_load_path is not None:
            load_txt = _read_text(self._gpu_load_path) or ""
            m = re.match(r"\s*(\d+(?:\.\d+)?)", load_txt)
            util_pct = round(max(0.0, min(100.0, float(m.group(1)))), 1) if m else rpm_util
            util_source = "devfreq_load"
        else:
            util_pct = rpm_util
            util_source = "runtime_pm"

        return {
            "available": True,
            "driver": "panthor",
            "model": "Mali-G610 MP4",
            "util_pct": util_pct,
            "util_source": util_source,
            "runtime_status": runtime_status,
            "cur_mhz": int(round(cur_hz / 1_000_000.0)),
            "min_mhz": self._gpu_min_mhz_cache,
            "max_mhz": self._gpu_max_mhz_cache,
            "available_mhz": self._gpu_avail_mhz,
            "governor": self._gpu_gov_cache,
            "temp_c": temp_c,
        }

    def _read_npu(self, zone_temps: dict[str, float], now_mono: float) -> dict[str, Any]:
        temp_c = zone_temps.get("npu-thermal")
        cores: list[dict[str, Any]] = []
        any_platform = False
        for cid, addr, pm_paths in self._npu_core_pm_paths:
            if pm_paths is not None:
                any_platform = True
                st, u_pct = self._compute_runtime_pm_util(f"npu{cid}", pm_paths, now_mono)
            else:
                st, u_pct = ("unavailable", 0.0)
            cores.append({"id": cid, "addr": addr, "runtime_status": st, "util_pct": u_pct})

        mean_util = round(sum(c["util_pct"] for c in cores) / len(cores), 1) if cores else 0.0
        avail = self._npu_accel_exists or any_platform
        return {
            "available": avail,
            "driver": "rocket" if avail else "unavailable",
            "device_node": "/dev/accel/accel0" if self._npu_accel_exists else None,
            "model": "RK3588 NPU (6 TOPS)",
            "util_pct": mean_util,
            "clock_mhz": self._npu_clock_mhz_cache,
            "temp_c": temp_c,
            "cores": cores,
        }

    def _read_memory(self) -> dict[str, Any]:
        mem_kb: dict[str, int] = {}
        wanted = {
            b"MemTotal",
            b"MemAvailable",
            b"Buffers",
            b"Cached",
            b"SwapTotal",
            b"SwapFree",
            b"Shmem",
            b"SReclaimable",
        }
        raw_mem = self._pread_cached("/proc/meminfo", 1536)
        if raw_mem:
            for line in raw_mem.splitlines():
                colon = line.find(b":")
                if colon <= 0:
                    continue
                key_b = line[:colon]
                if key_b not in wanted:
                    continue
                tok = line[colon + 1 :].split()
                if tok and tok[0].isdigit():
                    mem_kb[key_b.decode("ascii")] = int(tok[0])
                    if len(mem_kb) == 8:
                        break

        total_bytes = mem_kb.get("MemTotal", 0) * 1024
        avail_bytes = mem_kb.get("MemAvailable", 0) * 1024
        used_bytes = max(0, total_bytes - avail_bytes)
        cached_bytes = (mem_kb.get("Cached", 0) + mem_kb.get("SReclaimable", 0)) * 1024
        buffers_bytes = mem_kb.get("Buffers", 0) * 1024
        shmem_bytes = mem_kb.get("Shmem", 0) * 1024
        swap_total_bytes = mem_kb.get("SwapTotal", 0) * 1024
        swap_free_bytes = mem_kb.get("SwapFree", 0) * 1024
        swap_used_bytes = max(0, swap_total_bytes - swap_free_bytes)

        usage_pct = round(used_bytes * 100.0 / total_bytes, 1) if total_bytes > 0 else 0.0
        cached_pct = round(min(100.0, cached_bytes * 100.0 / total_bytes), 1) if total_bytes > 0 else 0.0
        swap_pct = round(swap_used_bytes * 100.0 / swap_total_bytes, 1) if swap_total_bytes > 0 else 0.0

        zram_list: list[dict[str, Any]] = []
        for zname, mm_stat_path, disksize, algo in self._zram_specs_cache:
            mm_txt = self._pread_text_cached(mm_stat_path, 256) or ""
            mm_parts = mm_txt.split()
            orig_b = int(mm_parts[0]) if len(mm_parts) > 0 and mm_parts[0].isdigit() else 0
            compr_b = int(mm_parts[1]) if len(mm_parts) > 1 and mm_parts[1].isdigit() else 0
            mem_used_b = int(mm_parts[2]) if len(mm_parts) > 2 and mm_parts[2].isdigit() else 0
            ratio = round(orig_b / compr_b, 2) if compr_b > 0 else 1.0
            zram_list.append(
                {
                    "name": zname,
                    "mount_or_role": self._zram_roles_cache.get(zname, "zram"),
                    "algo": algo,
                    "disksize_bytes": disksize,
                    "orig_data_bytes": orig_b,
                    "compr_data_bytes": compr_b,
                    "mem_used_bytes": mem_used_b,
                    "ratio": ratio,
                }
            )

        return {
            "total_bytes": total_bytes,
            "used_bytes": used_bytes,
            "available_bytes": avail_bytes,
            "cached_bytes": cached_bytes,
            "buffers_bytes": buffers_bytes,
            "shmem_bytes": shmem_bytes,
            "usage_pct": usage_pct,
            "cached_pct": cached_pct,
            "ddr_clock_mhz": self._ddr_clock_mhz_cache,
            "swap_total_bytes": swap_total_bytes,
            "swap_used_bytes": swap_used_bytes,
            "swap_pct": swap_pct,
            "zram": zram_list,
        }

    def _read_disk_io(self, now_mono: float) -> dict[str, Any]:
        reads_completed = 0
        read_bytes = 0
        writes_completed = 0
        write_bytes = 0
        io_ms = 0
        found = False

        raw_disk = self._pread_cached("/proc/diskstats", 4096)
        target_b = self._nvme_device.encode("utf-8")
        if raw_disk:
            for line in raw_disk.splitlines():
                if target_b not in line:
                    continue
                fields = line.split()
                if len(fields) >= 13 and fields[2] == target_b:
                    reads_completed = int(fields[3])
                    read_bytes = int(fields[5]) * 512
                    writes_completed = int(fields[7])
                    write_bytes = int(fields[9]) * 512
                    io_ms = int(fields[12])
                    found = True
                    break

        if not found:
            return {
                "read_bps": 0.0,
                "write_bps": 0.0,
                "read_iops": 0.0,
                "write_iops": 0.0,
                "util_pct": 0.0,
                "boot_read_bytes": 0,
                "boot_write_bytes": 0,
            }

        prev = self._disk_prev
        self._disk_prev = (now_mono, reads_completed, read_bytes, writes_completed, write_bytes, io_ms)
        if prev is None:
            return {
                "read_bps": 0.0,
                "write_bps": 0.0,
                "read_iops": 0.0,
                "write_iops": 0.0,
                "util_pct": 0.0,
                "boot_read_bytes": read_bytes,
                "boot_write_bytes": write_bytes,
            }

        dt = max(1e-3, now_mono - prev[0])
        return {
            "read_bps": round(max(0.0, (read_bytes - prev[2]) / dt), 1),
            "write_bps": round(max(0.0, (write_bytes - prev[4]) / dt), 1),
            "read_iops": round(max(0.0, (reads_completed - prev[1]) / dt), 1),
            "write_iops": round(max(0.0, (writes_completed - prev[3]) / dt), 1),
            "util_pct": round(max(0.0, min(100.0, (io_ms - prev[5]) / (dt * 1000.0) * 100.0)), 1),
            "boot_read_bytes": read_bytes,
            "boot_write_bytes": write_bytes,
        }

    @staticmethod
    def _classify_iface(name: str) -> tuple[str, str] | None:
        if name == "lo":
            return None
        if name.startswith(("sit", "ip6tnl", "gre", "erspan", "dummy", "veth", "br-", "docker")):
            return None
        if name == "usb0":
            return ("transport", "USB-C C2C 一線通")
        if name == "enP4p65s0" or name.startswith(("en", "eth")):
            return ("transport", "2.5GbE 有線 LAN")
        if name.startswith(("wl", "wlan")):
            return ("transport", "Wi-Fi 無線 LAN")
        if name.startswith("tailscale"):
            return ("tunnel", "Tailscale 組網")
        if name.startswith(("tun", "tap", "wg", "utun", "zt")):
            return ("tunnel", f"{name} TUN/VPN")
        net_sys = f"/sys/class/net/{name}"
        if os.path.exists(f"{net_sys}/tun_flags") or _read_int(f"{net_sys}/type") == 65534:
            return ("tunnel", "TUN 仮想リンク")
        return ("transport", name)

    def _refresh_network_metadata(self, force: bool = False) -> None:
        now_mono = time.monotonic()
        if not force and (now_mono - self._net_meta_mono) < 30.0:
            return

        meta: dict[str, dict[str, Any]] = {}
        iface_addrs: dict[str, tuple[list[str], list[str]]] = {}

        if psutil is not None:
            for iface, addrs in psutil.net_if_addrs().items():
                v4: list[str] = []
                v6: list[str] = []
                for a in addrs:
                    if a.family == socket.AF_INET and a.address:
                        prefix = 32
                        if a.netmask:
                            try:
                                prefix = ipaddress.IPv4Network(f"0.0.0.0/{a.netmask}").prefixlen
                            except ValueError:
                                prefix = 24
                        v4.append(f"{a.address}/{prefix}")
                    elif a.family == socket.AF_INET6 and a.address:
                        raw_addr = a.address.split("%", 1)[0]
                        prefix = 64
                        if a.netmask:
                            try:
                                prefix = bin(int(ipaddress.IPv6Address(a.netmask))).count("1")
                            except ValueError:
                                prefix = 64
                        v6.append(f"{raw_addr}/{prefix}")
                iface_addrs[iface] = (v4, v6)
        else:
            try:
                out = subprocess.check_output(
                    ["ip", "-j", "addr"],
                    stderr=subprocess.DEVNULL,
                    timeout=2.0,
                )
                for entry in json.loads(out.decode("utf-8", errors="replace")):
                    iface = str(entry.get("ifname", ""))
                    if not iface:
                        continue
                    v4 = []
                    v6 = []
                    for ai in entry.get("addr_info") or []:
                        local_ip = ai.get("local")
                        plen = ai.get("prefixlen")
                        fam = ai.get("family")
                        if not local_ip or plen is None:
                            continue
                        if fam == "inet":
                            v4.append(f"{local_ip}/{plen}")
                        elif fam == "inet6":
                            v6.append(f"{str(local_ip).split('%', 1)[0]}/{plen}")
                    iface_addrs[iface] = (v4, v6)
            except Exception:
                pass

        for iface, (v4, v6) in iface_addrs.items():
            cls = self._classify_iface(iface)
            if cls is None:
                continue

            net_sys = Path(f"/sys/class/net/{iface}")
            operstate = _read_text(net_sys / "operstate") or "unknown"
            flags_txt = _read_text(net_sys / "flags")
            if operstate == "unknown" and flags_txt:
                try:
                    if int(flags_txt, 16) & 0x1:
                        operstate = "up"
                except ValueError:
                    pass

            mtu = _read_int(net_sys / "mtu") or 1500
            speed_raw = _read_int(net_sys / "speed")
            speed_mbps = speed_raw if (speed_raw is not None and 0 < speed_raw < 1_000_000) else None

            meta[iface] = {
                "kind": cls[0],
                "role_label": cls[1],
                "operstate": operstate,
                "ipv4": v4,
                "ipv6": v6,
                "mtu": mtu,
                "speed_mbps": speed_mbps,
            }

        self._net_meta_cache = meta
        self._net_meta_mono = now_mono

        zram_roles: dict[str, str] = {}
        try:
            with open("/proc/swaps", "r", encoding="utf-8") as f:
                for line in f.readlines()[1:]:
                    parts = line.split()
                    if parts and parts[0].startswith("/dev/zram"):
                        zram_roles[os.path.basename(parts[0])] = "swap"
        except OSError:
            pass

        mounts: dict[str, tuple[str, str]] = {}
        try:
            with open("/proc/mounts", "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.split()
                    if len(parts) < 3:
                        continue
                    dev, mnt, fstype = parts[0], parts[1], parts[2]
                    if mnt in ("/", "/var/log"):
                        mounts[mnt] = (dev, fstype)
                    if dev.startswith("/dev/zram"):
                        zram_roles[os.path.basename(dev)] = mnt
        except OSError:
            pass

        self._zram_roles_cache = zram_roles
        self._mounts_cache = mounts

    def _read_network(self, now_mono: float) -> dict[str, Any]:
        counters: dict[str, tuple[int, int]] = {}
        raw_net = self._pread_cached("/proc/net/dev", 4096)
        if raw_net:
            for line in raw_net.splitlines()[2:]:
                colon = line.find(b":")
                if colon < 0:
                    continue
                iface = line[:colon].strip().decode("utf-8", errors="replace")
                if self._classify_iface(iface) is None:
                    continue
                fields = line[colon + 1 :].split()
                if len(fields) >= 10:
                    counters[iface] = (int(fields[0]), int(fields[8]))

        prev = self._net_prev
        self._net_prev = (now_mono, counters)
        dt = max(1e-3, now_mono - prev[0]) if prev is not None else 1.0
        prev_counters = prev[1] if prev is not None else {}

        def _iface_sort_key(n: str) -> tuple[int, str]:
            if n == "usb0":
                return (0, n)
            if n == "enP4p65s0" or n.startswith(("en", "eth")):
                return (1, n)
            if n.startswith(("wl", "wlan")):
                return (2, n)
            cls_info = self._classify_iface(n)
            if cls_info is not None and cls_info[0] == "tunnel":
                return (10 if not n.startswith("tailscale") else 11, n)
            return (5, n)

        iface_names = sorted(
            set(counters.keys()) | set(self._net_meta_cache.keys()),
            key=_iface_sort_key,
        )

        transport_rx_bps = 0.0
        transport_tx_bps = 0.0
        tunnel_rx_bps = 0.0
        tunnel_tx_bps = 0.0
        interfaces: list[dict[str, Any]] = []

        for iface in iface_names:
            cls = self._classify_iface(iface)
            if cls is None:
                continue
            rx_now, tx_now = counters.get(iface, (0, 0))
            if prev is not None and iface in prev_counters:
                rx_prev, tx_prev = prev_counters[iface]
                rx_bps = round(max(0.0, (rx_now - rx_prev) / dt), 1)
                tx_bps = round(max(0.0, (tx_now - tx_prev) / dt), 1)
            else:
                rx_bps = 0.0
                tx_bps = 0.0

            m = self._net_meta_cache.get(iface) or {
                "kind": cls[0],
                "role_label": cls[1],
                "operstate": "unknown",
                "ipv4": [],
                "ipv6": [],
                "mtu": 1500,
                "speed_mbps": None,
            }

            if m["kind"] == "transport":
                transport_rx_bps += rx_bps
                transport_tx_bps += tx_bps
            else:
                tunnel_rx_bps += rx_bps
                tunnel_tx_bps += tx_bps

            interfaces.append(
                {
                    "name": iface,
                    "kind": m["kind"],
                    "role_label": m["role_label"],
                    "operstate": m["operstate"],
                    "ipv4": m["ipv4"],
                    "ipv6": m["ipv6"],
                    "mtu": m["mtu"],
                    "speed_mbps": m["speed_mbps"],
                    "rx_bps": rx_bps,
                    "tx_bps": tx_bps,
                    "rx_total_bytes": rx_now,
                    "tx_total_bytes": tx_now,
                }
            )

        primary_ip = "127.0.0.1"
        for item in interfaces:
            if item["kind"] == "transport" and item["ipv4"]:
                for cidr in item["ipv4"]:
                    ip_only = cidr.split("/", 1)[0]
                    if ip_only.startswith("10.55."):
                        primary_ip = ip_only
                        break
                if primary_ip != "127.0.0.1":
                    break
                primary_ip = item["ipv4"][0].split("/", 1)[0]
                break

        return {
            "transport_rx_bps": round(transport_rx_bps, 1),
            "transport_tx_bps": round(transport_tx_bps, 1),
            "tunnel_rx_bps": round(tunnel_rx_bps, 1),
            "tunnel_tx_bps": round(tunnel_tx_bps, 1),
            "primary_ip": primary_ip,
            "interfaces": interfaces,
        }

    def _read_uptime_and_load(self) -> tuple[float, list[float], int, int]:
        uptime_sec = 0.0
        up_txt = self._pread_text_cached("/proc/uptime", 128)
        if up_txt:
            try:
                uptime_sec = round(float(up_txt.split()[0]), 1)
            except (ValueError, IndexError):
                uptime_sec = 0.0

        loadavg = [0.0, 0.0, 0.0]
        procs_running = 1
        procs_total = 1
        la_txt = self._pread_text_cached("/proc/loadavg", 128)
        if la_txt:
            parts = la_txt.split()
            if len(parts) >= 4:
                try:
                    loadavg = [round(float(parts[0]), 2), round(float(parts[1]), 2), round(float(parts[2]), 2)]
                except ValueError:
                    pass
                if "/" in parts[3]:
                    r_str, t_str = parts[3].split("/", 1)
                    if r_str.isdigit():
                        procs_running = int(r_str)
                    if t_str.isdigit():
                        procs_total = int(t_str)
        return uptime_sec, loadavg, procs_running, procs_total

    def _scan_proc_stat_light(self) -> list[tuple[int, int, str, str, float, int]]:
        """Fast single-file scan of /proc/<pid>/stat; RssAnon statm is queried lazily only for top candidates."""
        results: list[tuple[int, int, str, str, float, int]] = []
        clk = self._clk_tck
        pg = self._page_size
        try:
            with os.scandir("/proc") as proc_it:
                for entry in proc_it:
                    if not entry.name.isdigit():
                        continue
                    pid = int(entry.name)
                    try:
                        data = _read_bytes_fast(f"/proc/{pid}/stat", 512)
                        if not data:
                            continue
                        lparen = data.find(b"(")
                        rparen = data.rfind(b")")
                        if lparen < 0 or rparen <= lparen:
                            continue
                        comm = data[lparen + 1 : rparen].decode("utf-8", errors="replace")
                        fields = data[rparen + 2 :].split()
                        if len(fields) < 22:
                            continue
                        state = fields[0].decode("ascii", errors="replace")[:1] or "S"
                        cpu_sec = (int(fields[11]) + int(fields[12])) / clk
                        starttime = int(fields[19])
                        vm_rss_bytes = max(0, int(fields[21])) * pg
                        results.append((pid, starttime, comm, state, cpu_sec, vm_rss_bytes))
                    except (OSError, ValueError, IndexError):
                        continue
        except OSError:
            return results
        return results

    def _resolve_uid_name(self, uid: int) -> str:
        cached = self._uid_cache.get(uid)
        if cached is not None:
            return cached
        try:
            name = pwd.getpwuid(uid).pw_name
        except KeyError:
            name = str(uid)
        self._uid_cache[uid] = name
        return name

    def _enrich_top_proc(
        self,
        pid: int,
        comm: str,
        state: str,
        cpu_pct: float,
        cpu_norm_pct: float,
        rss_bytes: int,
    ) -> dict[str, Any]:
        user = "root"
        try:
            uid = os.stat(f"/proc/{pid}").st_uid
            user = self._resolve_uid_name(uid)
        except OSError:
            pass

        cmd = f"[{comm}]"
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                raw_cmd = f.read(512)
            if raw_cmd:
                parts = [p.decode("utf-8", errors="replace") for p in raw_cmd.rstrip(b"\x00").split(b"\x00") if p]
                if parts:
                    cmd = " ".join(parts).strip()[:160] or f"[{comm}]"
        except OSError:
            pass

        rss_mb = round(rss_bytes / (1024.0 * 1024.0), 1)
        mem_pct = round(rss_bytes * 100.0 / self._total_mem_bytes, 1) if self._total_mem_bytes > 0 else 0.0
        return {
            "pid": pid,
            "name": comm,
            "user": user,
            "cpu_pct": cpu_pct,
            "cpu_norm_pct": cpu_norm_pct,
            "mem_pct": mem_pct,
            "rss_mb": rss_mb,
            "state": state,
            "cmd": cmd,
        }

    def _prime_proc_cpu_times(self) -> None:
        now_mono = time.monotonic()
        snap: dict[tuple[int, int], float] = {}
        for pid, starttime, _comm, _state, cpu_sec, _rss in self._scan_proc_stat_light():
            snap[(pid, starttime)] = cpu_sec
        self._proc_prev_times = snap
        self._proc_prev_mono = now_mono

    def _refresh_processes_sync(self, online_cores: int) -> None:
        now_mono = time.monotonic()
        now_ts = round(time.time(), 2)
        dt = max(0.05, now_mono - self._proc_prev_mono) if self._proc_prev_mono > 0 else 1.0
        new_times: dict[tuple[int, int], float] = {}
        denom_cores = max(1, online_cores)

        candidates: list[tuple[int, str, str, float, float, int]] = []
        for pid, starttime, comm, state, cpu_sec, rss_bytes in self._scan_proc_stat_light():
            key = (pid, starttime)
            new_times[key] = cpu_sec
            prev_sec = self._proc_prev_times.get(key)
            cpu_pct = round(max(0.0, (cpu_sec - prev_sec) / dt * 100.0), 1) if prev_sec is not None else 0.0
            cpu_norm_pct = round(min(100.0, cpu_pct / denom_cores), 1)
            candidates.append((pid, comm, state, cpu_pct, cpu_norm_pct, rss_bytes))

        self._proc_prev_times = new_times
        self._proc_prev_mono = now_mono

        # Lazily resolve true private RssAnon via /proc/<pid>/statm ONLY for the top 24 VmRSS + top 8 CPU procs
        pg = self._page_size
        anon_by_pid: dict[int, int] = {}
        vm_top24 = sorted(candidates, key=lambda r: r[5], reverse=True)[:24]
        cpu_top8_pre = sorted(candidates, key=lambda r: (r[3], r[5]), reverse=True)[:8]
        for item in (*vm_top24, *cpu_top8_pre):
            pid = item[0]
            if pid not in anon_by_pid:
                if item[5] > 0:
                    anon_b = _read_pid_anon_rss_bytes(pid, pg)
                    anon_by_pid[pid] = anon_b if anon_b is not None else item[5]
                else:
                    anon_by_pid[pid] = 0

        resolved = [
            (pid, comm, state, cpu_pct, cpu_norm_pct, anon_by_pid.get(pid, min(vm_b, 4 * 1024 * 1024)))
            for pid, comm, state, cpu_pct, cpu_norm_pct, vm_b in candidates
        ]

        top_cpu_raw = sorted(resolved, key=lambda r: (r[3], r[5]), reverse=True)[:8]
        top_mem_raw = sorted(resolved, key=lambda r: (r[5], r[3]), reverse=True)[:8]

        enriched_by_pid: dict[int, dict[str, Any]] = {}
        for item in (*top_cpu_raw, *top_mem_raw):
            if item[0] not in enriched_by_pid:
                enriched_by_pid[item[0]] = self._enrich_top_proc(*item)

        self._processes_cache = {
            "cached_at_ts": now_ts,
            "top_cpu": [enriched_by_pid[item[0]] for item in top_cpu_raw],
            "top_mem": [enriched_by_pid[item[0]] for item in top_mem_raw],
        }

    def _refresh_filesystems_sync(self) -> None:
        fs_rows: list[dict[str, Any]] = []
        for mount in ("/", "/var/log"):
            if not os.path.exists(mount):
                continue
            try:
                st = os.statvfs(mount)
            except OSError:
                continue
            total_b = int(st.f_blocks * st.f_frsize)
            free_b = int(st.f_bfree * st.f_frsize)
            avail_b = int(st.f_bavail * st.f_frsize)
            used_b = max(0, total_b - free_b)
            denom = used_b + avail_b
            use_pct = round(used_b * 100.0 / denom, 1) if denom > 0 else 0.0
            dev, fstype = self._mounts_cache.get(mount, ("unknown", "ext4"))
            fs_rows.append(
                {
                    "mount": mount,
                    "device": dev,
                    "fstype": fstype,
                    "total_bytes": total_b,
                    "used_bytes": used_b,
                    "avail_bytes": avail_b,
                    "use_pct": use_pct,
                }
            )
        self._filesystems_cache = fs_rows

    async def _refresh_services_async(self, force: bool = False) -> None:
        now_mono = time.monotonic()
        if not force and self._services_cache and (now_mono - self._services_mono) < 20.0:
            return
        self._services_mono = now_mono
        query_specs = self._resolved_services or DEFAULT_SERVICE_CANDIDATES
        units = [u[0] for u in query_specs]
        try:
            proc = await asyncio.create_subprocess_exec(
                "/bin/systemctl",
                "show",
                *units,
                "--property=Id,LoadState,ActiveState,SubState,MainPID,MemoryCurrent",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            stdout_b, _ = await asyncio.wait_for(proc.communicate(), timeout=4.0)
            out = stdout_b.decode("utf-8", errors="replace")
        except Exception:
            return

        by_unit: dict[str, dict[str, str]] = {}
        for block in out.strip().split("\n\n"):
            kv: dict[str, str] = {}
            for line in block.splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    kv[k.strip()] = v.strip()
            if "Id" in kv:
                by_unit[kv["Id"]] = kv

        if self._resolved_services is None:
            loaded_specs = [
                spec
                for spec in DEFAULT_SERVICE_CANDIDATES
                if by_unit.get(spec[0], {}).get("LoadState") == "loaded"
            ]
            selected = tuple((loaded_specs or list(DEFAULT_SERVICE_CANDIDATES))[:MAX_DEFAULT_SERVICES])
            self._resolved_services = selected

        active_specs = self._resolved_services
        usb0_ips = self._net_meta_cache.get("usb0", {}).get("ipv4") or []
        usb0_primary = usb0_ips[0].split("/", 1)[0] if usb0_ips else None
        ts_ips = self._net_meta_cache.get("tailscale0", {}).get("ipv4") or []
        ts_ip = ts_ips[0].split("/", 1)[0] if ts_ips else None

        services: list[dict[str, Any]] = []
        for unit, short_name, section_label in active_specs:
            kv = by_unit.get(unit, {})
            active_state = kv.get("ActiveState", "unknown")
            sub_state = kv.get("SubState", "unknown")
            healthy = active_state == "active"

            pid_raw = kv.get("MainPID", "0")
            pid = int(pid_raw) if (pid_raw.isdigit() and int(pid_raw) > 0) else None

            # True private RssAnon via /proc/<pid>/statm (resident - shared): fast & free of mmap page-cache bloat
            memory_mb: float | None = None
            if pid is not None:
                anon_bytes = _read_pid_anon_rss_bytes(pid, self._page_size)
                if anon_bytes is not None:
                    memory_mb = round(anon_bytes / (1024.0 * 1024.0), 1)
            if memory_mb is None:
                mc_raw = kv.get("MemoryCurrent", "")
                if mc_raw.isdigit():
                    mc_val = int(mc_raw)
                    if 0 < mc_val < (1 << 60):
                        memory_mb = round(mc_val / (1024.0 * 1024.0), 1)

            note: str | None = None
            if unit == "rock5b-usb-gadget.service" and healthy:
                note = usb0_primary or "usb0"
            elif unit == "tailscaled.service" and healthy:
                note = ts_ip if ts_ip else "No IPv4"

            services.append(
                {
                    "unit": unit,
                    "short_name": short_name,
                    "section_label": section_label,
                    "active_state": active_state,
                    "sub_state": sub_state,
                    "healthy": healthy,
                    "pid": pid,
                    "memory_mb": memory_mb,
                    "note": note,
                }
            )
        self._services_cache = services

    def _refresh_medium_sync(self, online_cores: int) -> None:
        now_mono = time.monotonic()
        self._refresh_network_metadata(force=False)
        self._refresh_slow_hw_attrs_sync(force=False)
        if not self._processes_cache["top_cpu"] or (now_mono - self._proc_prev_mono) >= 19.5:
            self._refresh_processes_sync(online_cores)
        if not self._filesystems_cache or (now_mono - self._fs_mono) >= 30.0:
            self._fs_mono = now_mono
            self._refresh_filesystems_sync()

    async def refresh_medium_cadence(self) -> None:
        """Refresh 5-second caches (slow sysfs attrs, network metadata, processes, filesystems, systemd)."""
        online_cores = self._count_online_cores()
        await asyncio.gather(
            asyncio.to_thread(self._refresh_medium_sync, online_cores),
            self._refresh_services_async(),
        )

    async def refresh_nvme_smart(self, force_initial: bool = False) -> dict[str, Any]:
        """Poll `nvme smart-log /dev/nvme0n1 -o json` at most once per >= 60 seconds."""
        async with self._smart_lock:
            now_mono = time.monotonic()
            if not force_initial and (now_mono - self._last_smart_poll_mono) < MIN_SMART_POLL_INTERVAL_SEC:
                return self._smart_cache

            nvme_bin = "/usr/sbin/nvme" if os.path.exists("/usr/sbin/nvme") else "nvme"
            try:
                proc = await asyncio.create_subprocess_exec(
                    nvme_bin,
                    "smart-log",
                    f"/dev/{self._nvme_device}",
                    "-o",
                    "json",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                stdout_b, _ = await asyncio.wait_for(proc.communicate(), timeout=5.0)
                if proc.returncode != 0:
                    return self._smart_cache
                raw = json.loads(stdout_b.decode("utf-8", errors="replace"))
            except Exception:
                return self._smart_cache

            self._last_smart_poll_mono = time.monotonic()
            cached_ts = round(time.time(), 1)

            temp_raw = float(raw.get("temperature", 0))
            temp_c = round(temp_raw - 273.15, 1) if temp_raw > 200.0 else round(temp_raw, 1)
            crit_warn = int(raw.get("critical_warning", 0))
            avail_spare = int(raw.get("avail_spare", 100))
            spare_thresh = int(raw.get("spare_thresh", 10))
            percent_used = int(raw.get("percent_used", 0))
            media_errors = int(raw.get("media_errors", 0))

            baseline = await asyncio.to_thread(
                self.storage.resolve_media_errors_baseline,
                media_errors,
            )
            media_errors_delta = max(0, media_errors - baseline)
            healthy = (crit_warn == 0) and (media_errors_delta == 0) and (avail_spare >= spare_thresh)

            self._smart_cache = {
                "cached_at_ts": cached_ts,
                "age_sec": 0,
                "poll_interval_sec": int(MIN_SMART_POLL_INTERVAL_SEC),
                "healthy": healthy,
                "critical_warning": crit_warn,
                "temperature_c": temp_c,
                "avail_spare_pct": avail_spare,
                "spare_thresh_pct": spare_thresh,
                "percent_used": percent_used,
                "media_errors": media_errors,
                "media_errors_delta": media_errors_delta,
                "num_err_log_entries": int(raw.get("num_err_log_entries", 0)),
                "data_written_bytes": int(raw.get("data_units_written", 0)) * 512_000,
                "data_read_bytes": int(raw.get("data_units_read", 0)) * 512_000,
                "power_on_hours": int(raw.get("power_on_hours", 0)),
                "power_cycles": int(raw.get("power_cycles", 0)),
                "unsafe_shutdowns": int(raw.get("unsafe_shutdowns", 0)),
            }
            return self._smart_cache

    @staticmethod
    def _build_motto(
        thermals: dict[str, Any],
        fan: dict[str, Any],
        cpu: dict[str, Any],
        smart: dict[str, Any],
        services: list[dict[str, Any]],
        power: dict[str, Any] | None = None,
    ) -> dict[str, str]:
        soc_c = float(thermals.get("soc_max_c") or 0.0)
        nvme_c = float(thermals.get("nvme_max_c") or 0.0)
        any_svc_down = any(not bool(s.get("healthy", True)) for s in services)
        vin_v = power.get("vin_v") if power is not None else None
        vin_droop = (power or {}).get("voltage_health") == "droop_warn"

        if vin_v is not None and float(vin_v) < 4.75:
            return {
                "level": "alert",
                "jp": "「電圧警戒！」Type-C 入力電圧低下 · 給電系統を確認してください",
                "zh": "「供电告警！」Type-C 输入电压偏低 · 请检查线材与电源",
                "en": "Voltage Alert! Type-C VIN droop detected · Check cable & power",
            }

        if soc_c >= 72.0 or nvme_c >= 63.0 or not bool(smart.get("healthy", True)) or any_svc_down:
            return {
                "level": "alert",
                "jp": "「ピッチ警戒！」高温域または常駐編成の異常を検知しました",
                "zh": "「音准警戒！」检测到高温温域或常驻服务异常 · 请检查状态",
                "en": "Pitch Alert! Elevated thermal domain or service anomaly detected",
            }

        if vin_droop:
            return {
                "level": "warm",
                "jp": "「電圧注意！」Type-C 5V 電圧がやや低下中 · 負荷に注意",
                "zh": "「压降注意！」Type-C 5V 轨接近下限 · 建议留意峰值负载",
                "en": "Rail Watch! Type-C 5V rail near lower bound under load",
            }

        if (
            soc_c >= 62.0
            or nvme_c >= 57.0
            or float(fan.get("duty_pct") or 0.0) >= 72.0
            or float(cpu.get("usage_pct") or 0.0) >= 80.0
        ):
            return {
                "level": "warm",
                "jp": "「フォルテ合奏中！」ブレス風量を自動増強して音程維持中",
                "zh": "「强奏段落！」风扇已自动提速维持双温域音准平衡",
                "en": "Forte Passage! Smart-fan airflow boosted for thermal balance",
            }

        if fan.get("mode") == "manual":
            duty = int(round(float(fan.get("duty_pct") or 0.0)))
            mark = str(fan.get("dynamic_mark") or "mp")
            return {
                "level": "harmony",
                "jp": f"「手動ブレス指揮中」風量 {duty}% ({mark}) · 全パート音程安定",
                "zh": f"「手动风量指挥中」风量 {duty}% ({mark}) · 全声部音准稳定",
                "en": f"Manual Breath Conducting ({duty}% {mark}) · All sections in tune at 442Hz",
            }

        return {
            "level": "harmony",
            "jp": "「北宇治ファイト！」全パート音程安定 · 442Hz 合奏良好",
            "zh": "「北宇治ファイト！」全声部音准稳定 · 442Hz 静音合奏中",
            "en": "Kitauji, Fight! All sections in tune · 442Hz quiet harmony",
        }

    def _collect_fast_metrics(self) -> dict[str, Any]:
        now_ts = time.time()
        now_mono = time.monotonic()
        iso_time = datetime.fromtimestamp(now_ts).astimezone().isoformat(timespec="seconds")

        uptime_sec, loadavg, procs_running, procs_total = self._read_uptime_and_load()
        thermals, fan_obj, zone_temps = self._read_thermals_and_fan(now_ts)
        power, cpu = self._read_cpu_and_power(zone_temps)
        gpu = self._read_gpu(zone_temps, now_mono)
        npu = self._read_npu(zone_temps, now_mono)
        memory = self._read_memory()
        disk_io = self._read_disk_io(now_mono)
        network = self._read_network(now_mono)

        est_power_w = self._estimate_board_power_w(cpu=cpu, gpu=gpu, disk_io=disk_io, fan_obj=fan_obj)
        power["est_power_w"] = est_power_w
        power["power_is_estimated"] = est_power_w is not None

        smart_snapshot = dict(self._smart_cache)
        if smart_snapshot.get("cached_at_ts"):
            smart_snapshot["age_sec"] = max(0, int(now_ts - float(smart_snapshot["cached_at_ts"])))

        services = self._services_cache
        motto = self._build_motto(thermals, fan_obj, cpu, smart_snapshot, services, power)

        return {
            "ts": round(now_ts, 2),
            "iso_time": iso_time,
            "system": {
                **self._static_system,
                "uptime_sec": uptime_sec,
                "loadavg": loadavg,
                "procs_running": procs_running,
                "procs_total": procs_total,
            },
            "power": power,
            "cpu": cpu,
            "gpu": gpu,
            "npu": npu,
            "memory": memory,
            "thermals": thermals,
            "fan": fan_obj,
            "storage": {
                **self._nvme_identity,
                "io": disk_io,
                "filesystems": self._filesystems_cache,
                "smart": smart_snapshot,
            },
            "network": network,
            "processes": self._processes_cache,
            "services": services,
            "motto": motto,
        }

    def collect_live_snapshot(self, record_transitions: bool = True) -> dict[str, Any]:
        snapshot = self._collect_fast_metrics()
        self._latest_snapshot = snapshot
        if record_transitions:
            self._queue_transition_events(snapshot)
        return snapshot

    def _enqueue_record(
        self,
        level: str,
        category: str,
        title: str,
        detail: str,
        dedup_key: str,
        cooldown_sec: float,
        ts: int,
    ) -> None:
        self._pending_events.append(
            ("record", level, category, title, detail, dedup_key, str(cooldown_sec), str(ts))
        )

    def _enqueue_clear(self, dedup_key: str) -> None:
        self._pending_events.append(("clear", dedup_key))

    def _queue_transition_events(self, snapshot: dict[str, Any]) -> None:
        """Pure in-memory transition evaluation — flushed asynchronously via storage.flush_event_batch."""
        ts = int(snapshot["ts"])
        power = snapshot["power"]
        power_sig = (
            str(power["profile"]),
            int(power["online_cores"]),
            str(power.get("source_kind") or "unknown"),
        )
        if self._last_power_sig is not None and power_sig != self._last_power_sig:
            vin_note = f" · VIN {power['vin_v']:.2f}V" if power.get("vin_v") is not None else ""
            self._enqueue_record(
                "info",
                "power",
                "演奏編成モード切替",
                f"{power['label']} ({power['online_cores']}/{power['total_cores']} cores online{vin_note})",
                "",
                0.0,
                ts,
            )
        self._last_power_sig = power_sig

        vin_v = power.get("vin_v")
        if vin_v is not None and float(vin_v) < 4.75:
            self._vin_warn_active = True
            vin_f = float(vin_v)
            min_f = float(power.get("vin_min_v") or vin_f)
            self._enqueue_record(
                "warn",
                "power",
                "Type-C 入力電圧低下注意",
                f"Type-C VIN {vin_f:.2f}V (最低 {min_f:.2f}V · 警戒閾値 4.75V)",
                "vin_droop_warn",
                300.0,
                ts,
            )
        elif self._vin_warn_active and vin_v is not None and float(vin_v) >= 4.88:
            self._vin_warn_active = False
            self._enqueue_clear("vin_droop_warn")

        thermals = snapshot["thermals"]
        soc_c = float(thermals.get("soc_max_c") or 0.0)
        nvme_c = float(thermals.get("nvme_max_c") or 0.0)

        if soc_c >= 82.0:
            self._soc_warn_active = True
            self._enqueue_record(
                "crit",
                "thermal",
                "SoC 高温警戒 (♯ Overheat)",
                f"SoC 最高温度 {soc_c:.1f}°C (閾値 82.0°C)",
                "soc_crit",
                300.0,
                ts,
            )
        elif soc_c >= 72.0:
            self._soc_warn_active = True
            self._enqueue_record(
                "warn",
                "thermal",
                "SoC 温度上昇注意",
                f"SoC 最高温度 {soc_c:.1f}°C (注意閾値 72.0°C)",
                "soc_warn",
                300.0,
                ts,
            )
        elif self._soc_warn_active and soc_c <= 67.0:
            self._soc_warn_active = False
            self._enqueue_clear("soc_warn")
            self._enqueue_clear("soc_crit")

        if nvme_c >= 72.0:
            self._nvme_warn_active = True
            self._enqueue_record(
                "crit",
                "thermal",
                "NVMe 高温警戒 (♯ Overheat)",
                f"NVMe 最高温度 {nvme_c:.1f}°C (閾値 72.0°C)",
                "nvme_crit",
                300.0,
                ts,
            )
        elif nvme_c >= 63.0:
            self._nvme_warn_active = True
            self._enqueue_record(
                "warn",
                "thermal",
                "NVMe 温度上昇注意",
                f"NVMe 最高温度 {nvme_c:.1f}°C (注意閾値 63.0°C)",
                "nvme_warn",
                300.0,
                ts,
            )
        elif self._nvme_warn_active and nvme_c <= 58.0:
            self._nvme_warn_active = False
            self._enqueue_clear("nvme_warn")
            self._enqueue_clear("nvme_crit")

        smart = snapshot["storage"]["smart"]
        delta_0e = int(smart.get("media_errors_delta") or 0)
        crit_warn = int(smart.get("critical_warning") or 0)
        if delta_0e > 0 or crit_warn != 0:
            self._enqueue_record(
                "crit",
                "nvme",
                "NVMe SMART 0E 異常検知",
                f"media_errors={smart.get('media_errors')} (Δ+{delta_0e}), critical_warning={crit_warn}",
                "nvme_smart_crit",
                300.0,
                ts,
            )

        for svc in snapshot["services"]:
            unit = str(svc["unit"])
            now_ok = bool(svc["healthy"])
            prev_ok = self._last_service_health.get(unit)
            if prev_ok is not None and now_ok != prev_ok:
                if not now_ok:
                    self._enqueue_record(
                        "warn",
                        "service",
                        f"常駐声部停止: {svc['short_name']}",
                        f"{unit} -> {svc['active_state']} ({svc['sub_state']})",
                        f"svc_down_{unit}",
                        60.0,
                        ts,
                    )
                else:
                    self._enqueue_clear(f"svc_down_{unit}")
                    self._enqueue_record(
                        "info",
                        "service",
                        f"常駐声部復帰: {svc['short_name']}",
                        f"{unit} -> active ({svc['sub_state']})",
                        "",
                        0.0,
                        ts,
                    )
            self._last_service_health[unit] = now_ok
