"""CLI entrypoint and multi-cadence scheduler for Hibike! ROCK 5B Monitor."""

from __future__ import annotations

import argparse
import asyncio
import os
import signal
import sys
import time
from pathlib import Path
from typing import Any

from . import __version__
from .collectors import MIN_SMART_POLL_INTERVAL_SEC, TelemetryCollector
from .fan import FanController
from .server import MonitorHTTPServer
from .storage import TelemetryStorage


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    repo_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description="Hibike! Kitauji ROCK 5B Hardware Telemetry & Concert Score Server"
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("HIBIKE_HOST", "0.0.0.0"),
        help="Bind address (default: HIBIKE_HOST or 0.0.0.0)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("HIBIKE_PORT", "12496")),
        help="Bind port (default: HIBIKE_PORT or 12496)",
    )
    parser.add_argument(
        "--db",
        default=os.environ.get("HIBIKE_DB", "/var/lib/hibike-monitor/telemetry.db"),
        help="SQLite WAL database path (default: HIBIKE_DB or /var/lib/hibike-monitor/telemetry.db)",
    )
    parser.add_argument(
        "--static-dir",
        default=os.environ.get("HIBIKE_STATIC_DIR", str(repo_root / "frontend" / "dist")),
        help="Compiled SPA directory (default: HIBIKE_STATIC_DIR or <root>/frontend/dist)",
    )
    parser.add_argument(
        "--services",
        default=os.environ.get("HIBIKE_SERVICES", ""),
        help="Comma-separated systemd units to watch (default: HIBIKE_SERVICES or auto-detect installed units)",
    )
    parser.add_argument(
        "--nvme-device",
        default=os.environ.get("HIBIKE_NVME_DEVICE", "nvme0n1"),
        help="NVMe block device name (default: HIBIKE_NVME_DEVICE or nvme0n1)",
    )
    return parser.parse_args(argv)


async def run_service(args: argparse.Namespace) -> None:
    storage = TelemetryStorage(Path(args.db), retention_hours=72)
    fan = FanController()
    collector = TelemetryCollector(
        storage=storage,
        fan=fan,
        services_spec=args.services,
        nvme_device=args.nvme_device,
    )

    await asyncio.to_thread(storage.prune_expired)
    initial_snap = await collector.prime()

    http_server = MonitorHTTPServer(
        host=args.host,
        port=args.port,
        collector=collector,
        storage=storage,
        fan=fan,
        static_dir=Path(args.static_dir),
    )
    http_server.update_live_payload(initial_snap)
    await http_server.start()

    print(
        f"[hibike-monitor v{__version__}] listening on http://{args.host}:{args.port} "
        f"(db={args.db}, static={args.static_dir})",
        flush=True,
    )

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    def _persist_tick_sync(snap: dict[str, Any] | None, events_batch: list[tuple[str, ...]]) -> None:
        if events_batch:
            storage.flush_event_batch(events_batch)
        if snap is not None:
            storage.insert_sample(snap)

    async def fast_tick_loop() -> None:
        """1.0s live SSE snapshot loop + 3.0s non-blocking SQLite WAL persistence."""
        tick_idx = 0
        next_mono = time.monotonic() + 1.0
        while not stop_event.is_set():
            delay = max(0.05, next_mono - time.monotonic())
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=delay)
                break
            except TimeoutError:
                pass

            next_mono = max(next_mono + 1.0, time.monotonic() + 0.2)
            tick_idx += 1
            try:
                snap = collector.collect_live_snapshot(record_transitions=True)
                http_server.update_live_payload(snap)
                events_batch = collector.drain_pending_events()
                store_snap = snap if (tick_idx % 3 == 0) else None
                if store_snap is not None or events_batch:
                    await asyncio.to_thread(_persist_tick_sync, store_snap, events_batch)
            except Exception as exc:
                print(f"[hibike-monitor] fast_tick error: {exc}", file=sys.stderr, flush=True)

    async def medium_loop() -> None:
        """5.0s process, filesystem, slow sysfs attr, and systemd status refresh loop."""
        while not stop_event.is_set():
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=5.0)
                break
            except TimeoutError:
                pass
            try:
                await collector.refresh_medium_cadence()
            except Exception as exc:
                print(f"[hibike-monitor] medium_loop error: {exc}", file=sys.stderr, flush=True)

    async def smart_loop() -> None:
        """60.0s cached NVMe SMART health refresh loop (never hammers nvme0n1)."""
        while not stop_event.is_set():
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=MIN_SMART_POLL_INTERVAL_SEC + 1.0)
                break
            except TimeoutError:
                pass
            try:
                await collector.refresh_nvme_smart(force_initial=False)
            except Exception as exc:
                print(f"[hibike-monitor] smart_loop error: {exc}", file=sys.stderr, flush=True)

    async def prune_loop() -> None:
        """300.0s automatic >72h SQLite retention pruning loop."""
        while not stop_event.is_set():
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=300.0)
                break
            except TimeoutError:
                pass
            try:
                await asyncio.to_thread(storage.prune_expired)
            except Exception as exc:
                print(f"[hibike-monitor] prune_loop error: {exc}", file=sys.stderr, flush=True)

    tasks = [
        asyncio.create_task(fast_tick_loop(), name="fast-tick"),
        asyncio.create_task(medium_loop(), name="medium-refresh"),
        asyncio.create_task(smart_loop(), name="nvme-smart"),
        asyncio.create_task(prune_loop(), name="retention-prune"),
    ]

    try:
        await stop_event.wait()
    finally:
        stop_event.set()
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await http_server.stop()
        storage.close()
        print("[hibike-monitor] stopped cleanly.", flush=True)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    try:
        asyncio.run(run_service(args))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
