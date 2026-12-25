"""Dual-domain smart-fan reader and safe TTL-bounded manual override bridge."""

from __future__ import annotations

import asyncio
import json
import math
import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

DEFAULT_CURVE: list[list[float]] = [
    [32.0, 22.0],
    [42.0, 30.0],
    [50.0, 42.0],
    [58.0, 56.0],
    [66.0, 74.0],
    [73.0, 90.0],
    [78.0, 100.0],
]


def parse_finite_number(raw: Any, field_name: str) -> float:
    """Parse a finite numeric JSON/query parameter, rejecting booleans, NaN, and Infinity."""
    if raw is None or isinstance(raw, bool):
        raise ValueError(f"{field_name} must be a finite number")
    try:
        val = float(raw)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{field_name} must be a finite number") from exc
    if not math.isfinite(val) or abs(val) > 1e9:
        raise ValueError(f"{field_name} is out of finite numeric bounds")
    return val


def classify_fan_dynamic(duty_pct: float) -> tuple[str, str]:
    """Map PWM duty percentage to Hibike! musical dynamic marking."""
    if duty_pct <= 0.5:
        return ("tacet", "Tacet · 休止静音")
    if duty_pct <= 25.0:
        return ("pp", "pp · Pianissimo (極弱息)")
    if duty_pct <= 40.0:
        return ("p", "p · Piano (軽柔息)")
    if duty_pct <= 55.0:
        return ("mp", "mp · Mezzo-piano (中弱息)")
    if duty_pct <= 70.0:
        return ("mf", "mf · Mezzo-forte (中強息)")
    if duty_pct <= 85.0:
        return ("f", "f · Forte (強奏風圧)")
    return ("ff", "ff · Fortissimo (全力強奏)")


class FanController:
    """Zero-subprocess reader for /run/smart-fan-status.json and /tmp/pwm-fan-override.json controller."""

    def __init__(
        self,
        status_path: Path = Path("/run/smart-fan-status.json"),
        config_path: Path = Path("/etc/smart-fan.json"),
        override_path: Path = Path("/tmp/pwm-fan-override.json"),
    ) -> None:
        self.status_path = status_path
        self.config_path = config_path
        self.override_path = override_path
        self._config_cache: dict[str, Any] = {}
        self._config_cached_mono: float = -999.0
        self._status_mtime_ns: int = -1
        self._status_cache: dict[str, Any] | None = None

    def get_config(self) -> dict[str, Any]:
        now_mono = time.monotonic()
        if self._config_cache and (now_mono - self._config_cached_mono) < 60.0:
            return self._config_cache

        cfg: dict[str, Any] = {
            "nvme_temp_offset_c": 6.0,
            "stop_below_c": 29.0,
            "wake_above_c": 32.0,
            "curve": DEFAULT_CURVE,
        }
        try:
            if self.config_path.exists():
                raw = json.loads(self.config_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    cfg["nvme_temp_offset_c"] = float(raw.get("nvme_temp_offset_c", 6.0))
                    cfg["stop_below_c"] = float(raw.get("stop_below_c", 29.0))
                    cfg["wake_above_c"] = float(raw.get("wake_above_c", 32.0))
                    raw_curve = raw.get("curve")
                    if isinstance(raw_curve, list) and raw_curve:
                        parsed_curve: list[list[float]] = []
                        for pair in raw_curve:
                            if isinstance(pair, (list, tuple)) and len(pair) >= 2:
                                parsed_curve.append([round(float(pair[0]), 1), round(float(pair[1]), 1)])
                        if parsed_curve:
                            cfg["curve"] = parsed_curve
        except Exception:
            pass

        self._config_cache = cfg
        self._config_cached_mono = now_mono
        return cfg

    def read_daemon_status(self, now_ts: float | None = None) -> dict[str, Any] | None:
        """Read /run/smart-fan-status.json if present and fresher than 10 seconds (mtime-cached)."""
        now = now_ts if now_ts is not None else time.time()
        try:
            st = os.stat(self.status_path)
            if st.st_mtime_ns == self._status_mtime_ns and self._status_cache is not None:
                data = self._status_cache
            else:
                fd = os.open(str(self.status_path), os.O_RDONLY)
                try:
                    raw_b = os.read(fd, 8192)
                finally:
                    os.close(fd)
                parsed = json.loads(raw_b.decode("utf-8"))
                if not isinstance(parsed, dict):
                    return None
                self._status_mtime_ns = st.st_mtime_ns
                self._status_cache = parsed
                data = parsed
            ts = float(data.get("timestamp", 0.0))
            if abs(now - ts) > 10.0:
                return None
            return data
        except Exception:
            return None

    def _read_active_override(self, now_ts: float) -> dict[str, Any] | None:
        try:
            if not self.override_path.exists():
                return None
            data = json.loads(self.override_path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("mode") != "manual":
                return None
            until_epoch = int(data.get("until_epoch", 0))
            remain = until_epoch - int(now_ts)
            if remain <= 0:
                return None
            duty = max(0, min(100, int(data.get("duty_percent", 0))))
            return {"duty_pct": float(duty), "remain_sec": remain}
        except Exception:
            return None

    def build_thermals_and_fan(
        self,
        soc_zones: list[dict[str, Any]],
        nvme_sensor_specs: list[tuple[int, str, float | None, float | None]],
        nvme_hwmon_fallback: Callable[[], list[dict[str, Any]]],
        pwmfan_fallback: Callable[[], int | None],
        board_phy_c: float | None,
        now_ts: float | None = None,
        daemon: dict[str, Any] | None = None,
        daemon_checked: bool = False,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Combine live SoC zones with /run/smart-fan-status.json without hitting NVMe admin queue."""
        now = now_ts if now_ts is not None else time.time()
        cfg = self.get_config()
        offset_c = round(float(cfg["nvme_temp_offset_c"]), 1)

        if not daemon_checked:
            daemon = self.read_daemon_status(now)
        active_override = self._read_active_override(now)

        nvme_sensors: list[dict[str, Any]] = []
        if daemon is not None and isinstance(daemon.get("nvme_sensors"), dict) and daemon["nvme_sensors"]:
            raw_nvme_map: dict[str, Any] = daemon["nvme_sensors"]
            if nvme_sensor_specs:
                for _idx, label, max_c, crit_c in nvme_sensor_specs:
                    val = raw_nvme_map.get(f"nvme:{label}", raw_nvme_map.get(label))
                    if val is not None:
                        nvme_sensors.append(
                            {
                                "label": label,
                                "temp_c": round(float(val), 1),
                                "max_c": max_c,
                                "crit_c": crit_c,
                            }
                        )
            if not nvme_sensors:
                for raw_key, raw_val in raw_nvme_map.items():
                    clean_label = str(raw_key).split(":", 1)[-1]
                    nvme_sensors.append(
                        {
                            "label": clean_label,
                            "temp_c": round(float(raw_val), 1),
                            "max_c": None,
                            "crit_c": None,
                        }
                    )
        else:
            # Fallback to direct hwmon read ONLY when smart-fan daemon status is missing or stale (>10s)
            nvme_sensors = nvme_hwmon_fallback()

        soc_default = float(daemon.get("soc_max_c", 0.0)) if daemon is not None else 0.0
        nvme_default = float(daemon.get("nvme_max_c", 0.0)) if daemon is not None else 0.0

        soc_max_c = round(max((float(z["temp_c"]) for z in soc_zones), default=soc_default), 1)
        nvme_max_c = round(max((float(s["temp_c"]) for s in nvme_sensors), default=nvme_default), 1)
        has_nvme = bool(nvme_sensors) or (nvme_max_c > 0.0)
        nvme_equiv_c = round(nvme_max_c + offset_c, 1) if has_nvme else 0.0

        if daemon is not None:
            dt_c_per_s = round(float(daemon.get("dt_c_per_s", 0.0)), 2)
            lead_boost_c = round(float(daemon.get("lead_boost_c", 0.0)), 1)
            # Keep effective_c mathematically consistent with reported soc_max_c, nvme_equiv_c, and lead_boost_c
            effective_c = round(max(soc_max_c, nvme_equiv_c) + lead_boost_c, 1)

            mode = str(daemon.get("mode", "auto"))
            duty_pct = round(float(daemon.get("duty_pct", 0.0)), 1)
            target_duty_pct = round(float(daemon.get("target_duty_pct", duty_pct)), 1)
            pwm = int(daemon.get("pwm", round(duty_pct * 255.0 / 100.0)))
            override_remain_sec = max(0, int(daemon.get("override_remain_sec", 0)))
            service_active = True
            available = True

            if active_override is not None and mode != "manual":
                mode = "manual"
                target_duty_pct = round(active_override["duty_pct"], 1)
                override_remain_sec = int(active_override["remain_sec"])
            elif active_override is None and mode == "manual" and not self.override_path.exists():
                mode = "auto"
                override_remain_sec = 0
        else:
            dt_c_per_s = 0.0
            lead_boost_c = 0.0
            effective_c = round(max(soc_max_c, nvme_equiv_c), 1)

            pwmfan_raw = pwmfan_fallback()
            pwm = int(pwmfan_raw) if pwmfan_raw is not None else 0
            duty_pct = round(max(0.0, min(100.0, pwm * 100.0 / 255.0)), 1)
            target_duty_pct = round(active_override["duty_pct"], 1) if active_override else duty_pct
            mode = "manual" if active_override else "auto"
            override_remain_sec = int(active_override["remain_sec"]) if active_override else 0
            service_active = False
            available = pwmfan_raw is not None

        dynamic_mark, dynamic_label = classify_fan_dynamic(duty_pct)

        thermals = {
            "soc_max_c": soc_max_c,
            "nvme_max_c": nvme_max_c,
            "nvme_equiv_c": nvme_equiv_c,
            "nvme_offset_c": offset_c,
            "effective_c": effective_c,
            "dt_c_per_s": dt_c_per_s,
            "lead_boost_c": lead_boost_c,
            "board_phy_c": board_phy_c,
            "soc_zones": soc_zones,
            "nvme_sensors": nvme_sensors,
        }

        fan = {
            "available": available,
            "service_active": service_active,
            "mode": mode,
            "duty_pct": duty_pct,
            "target_duty_pct": target_duty_pct,
            "pwm": max(0, min(255, pwm)),
            "override_remain_sec": override_remain_sec,
            "dynamic_mark": dynamic_mark,
            "dynamic_label": dynamic_label,
            "curve": cfg["curve"],
            "stop_below_c": round(float(cfg["stop_below_c"]), 1),
            "wake_above_c": round(float(cfg["wake_above_c"]), 1),
        }
        return thermals, fan

    async def apply_override(
        self,
        payload: dict[str, Any],
        current_effective_c: float,
    ) -> dict[str, Any]:
        """Engage manual fan override or restore automatic curve safely."""
        raw_mode = payload.get("mode", "")
        if not isinstance(raw_mode, str):
            raise ValueError("mode must be 'manual' or 'auto'")
        mode = raw_mode.strip().lower()
        if mode not in ("manual", "auto"):
            raise ValueError("mode must be 'manual' or 'auto'")

        if mode == "auto":
            self.override_path.unlink(missing_ok=True)
            await self._wait_for_daemon_mode("auto")
            return {"mode": "auto"}

        raw_duty = payload.get("duty_pct", payload.get("duty_percent"))
        if raw_duty is None:
            raise ValueError("duty_pct is required when mode is 'manual'")
        duty_float = parse_finite_number(raw_duty, "duty_pct")
        duty = max(0, min(100, int(round(duty_float))))

        clamped_for_thermal = False
        if current_effective_c >= 68.0 and duty < 40:
            duty = 40
            clamped_for_thermal = True

        raw_ttl = payload.get("ttl_sec", 120)
        ttl_float = parse_finite_number(raw_ttl, "ttl_sec")
        ttl_sec = max(30, min(600, int(round(ttl_float))))

        until_epoch = int(time.time()) + ttl_sec
        override_doc = {
            "mode": "manual",
            "duty_percent": duty,
            "until_epoch": until_epoch,
        }
        tmp_path = self.override_path.with_name(f".{self.override_path.name}.tmp.{os.getpid()}")
        tmp_path.write_text(json.dumps(override_doc), encoding="utf-8")
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, self.override_path)

        await self._wait_for_daemon_mode("manual")
        return {
            "mode": "manual",
            "duty_pct": duty,
            "ttl_sec": ttl_sec,
            "clamped_for_thermal": clamped_for_thermal,
        }

    async def _wait_for_daemon_mode(self, expected_mode: str, timeout_sec: float = 1.15) -> None:
        """Wait briefly for smart-fan.service (1s loop) to pick up override change."""
        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            status = self.read_daemon_status()
            if status is None:
                return
            if str(status.get("mode", "")) == expected_mode:
                return
            await asyncio.sleep(0.1)
