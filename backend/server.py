"""Zero-pip asyncio HTTP/1.1 REST, SSE real-time push, and SPA static server."""

from __future__ import annotations

import asyncio
import json
import time
from http import HTTPStatus
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from . import __version__
from .collectors import TelemetryCollector
from .fan import FanController, parse_finite_number
from .storage import TelemetryStorage

MIME_TYPES: dict[str, str] = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
    ".map": "application/json; charset=utf-8",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".ico": "image/x-icon",
    ".txt": "text/plain; charset=utf-8",
    ".webmanifest": "application/manifest+json",
}

ASSET_EXTENSIONS = {
    ".js",
    ".mjs",
    ".css",
    ".svg",
    ".json",
    ".map",
    ".woff2",
    ".woff",
    ".ttf",
    ".otf",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".ico",
    ".webmanifest",
}

CORS_HEADERS: tuple[tuple[str, str], ...] = (
    ("Access-Control-Allow-Origin", "*"),
    ("Access-Control-Allow-Methods", "GET, HEAD, POST, OPTIONS"),
    ("Access-Control-Allow-Headers", "Content-Type, Accept, Cache-Control"),
    ("Access-Control-Max-Age", "86400"),
)

FALLBACK_INDEX_HTML = """<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>北宇治高校吹奏楽部 · ROCK 5B Telemetry API</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Noto Serif JP", sans-serif;
           background: #FAF6EE; color: #1B2A4A; margin: 0; padding: 32px; }
    .card { max-width: 640px; margin: 40px auto; background: #FFFDF9;
            border: 1px solid #E3D7C1; border-left: 4px solid #C8963E;
            border-radius: 12px; padding: 24px 28px; box-shadow: 0 10px 28px rgba(27,42,74,0.06); }
    h1 { font-size: 20px; margin: 0 0 8px; }
    p { color: #51607A; line-height: 1.6; font-size: 14px; }
    a { color: #8A5F14; font-weight: 600; text-decoration: none; margin-right: 14px; }
    a:hover { text-decoration: underline; }
  </style>
</head>
<body>
  <div class="card">
    <h1>北宇治高校吹奏楽部 · ROCK 5B Telemetry API Online</h1>
    <p>Backend service is active on <code>:12496</code>. Waiting for compiled frontend bundle in <code>frontend/dist</code>.</p>
    <p>
      <a href="/healthz">/healthz</a>
      <a href="/api/live">/api/live</a>
      <a href="/api/history?range=15m">/api/history</a>
      <a href="/api/events">/api/events</a>
    </p>
  </div>
</body>
</html>
""".encode("utf-8")


async def _cleanup_task(task: asyncio.Task[Any] | None) -> None:
    """Cancel an asyncio task if running and always retrieve its result/exception so GC never logs tracebacks."""
    if task is None:
        return
    if not task.done():
        task.cancel()
    try:
        await task
    except (asyncio.CancelledError, OSError, RuntimeError, TimeoutError):
        pass


class MonitorHTTPServer:
    """Lightweight, zero-leak asyncio HTTP/1.1 + SSE server."""

    MAX_SSE_CLIENTS = 64

    def __init__(
        self,
        host: str,
        port: int,
        collector: TelemetryCollector,
        storage: TelemetryStorage,
        fan: FanController,
        static_dir: Path,
    ) -> None:
        self.host = host
        self.port = port
        self.collector = collector
        self.storage = storage
        self.fan = fan
        self.static_dir = Path(static_dir)
        self.started_mono = time.monotonic()
        self.last_tick_ts: float = time.time()

        self._server: asyncio.Server | None = None
        self._sse_queues: set[asyncio.Queue[bytes | None]] = set()
        self._latest_live_bytes: bytes = b"{}"
        self._latest_sse_frame: bytes = b""
        self._cached_procs_ref: Any = None
        self._cached_procs_bytes: bytes = b'{"cached_at_ts":0,"top_cpu":[],"top_mem":[]}'
        self._cached_svcs_ref: Any = None
        self._cached_svcs_bytes: bytes = b"[]"
        self._stopping = False

    @property
    def sse_client_count(self) -> int:
        return len(self._sse_queues)

    def update_live_payload(self, snapshot: dict[str, Any]) -> None:
        """Pre-serialize latest snapshot once per tick (caching slow 20s sub-payloads) and fan out to SSE clients."""
        self.last_tick_ts = float(snapshot.get("ts", time.time()))
        procs_obj = snapshot.get("processes")
        svcs_obj = snapshot.get("services")
        if procs_obj is not None and svcs_obj is not None:
            if procs_obj is not self._cached_procs_ref:
                self._cached_procs_ref = procs_obj
                self._cached_procs_bytes = json.dumps(
                    procs_obj, ensure_ascii=False, separators=(",", ":")
                ).encode("utf-8")
            if svcs_obj is not self._cached_svcs_ref:
                self._cached_svcs_ref = svcs_obj
                self._cached_svcs_bytes = json.dumps(
                    svcs_obj, ensure_ascii=False, separators=(",", ":")
                ).encode("utf-8")
            fast_view = {k: v for k, v in snapshot.items() if k not in ("processes", "services")}
            fast_bytes = json.dumps(fast_view, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            raw_json = (
                fast_bytes[:-1]
                + b',"processes":'
                + self._cached_procs_bytes
                + b',"services":'
                + self._cached_svcs_bytes
                + b"}"
            )
        else:
            raw_json = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        sse_frame = b"event: snapshot\ndata: " + raw_json + b"\n\n"
        self._latest_live_bytes = raw_json
        self._latest_sse_frame = sse_frame

        for q in list(self._sse_queues):
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                q.put_nowait(sse_frame)
            except asyncio.QueueFull:
                pass

    async def start(self) -> None:
        if self.collector.latest_snapshot is not None:
            self.update_live_payload(self.collector.latest_snapshot)
        self._server = await asyncio.start_server(
            self._handle_client,
            host=self.host,
            port=self.port,
            backlog=128,
            reuse_address=True,
        )

    async def stop(self) -> None:
        self._stopping = True
        for q in list(self._sse_queues):
            while not q.empty():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    break
            try:
                q.put_nowait(None)
            except asyncio.QueueFull:
                pass

        if self._server is not None:
            self._server.close()
            try:
                await asyncio.wait_for(self._server.wait_closed(), timeout=2.0)
            except TimeoutError:
                pass

    async def _handle_client(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        try:
            header_bytes = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=10.0)
            if len(header_bytes) > 65536:
                await self._send_json(writer, HTTPStatus.REQUEST_HEADER_FIELDS_TOO_LARGE, {"error": "headers too large"})
                return
        except (TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, OSError):
            await self._safe_close(writer)
            return

        try:
            header_text = header_bytes.decode("iso-8859-1")
            lines = header_text.split("\r\n")
            req_line = lines[0].split()
            if len(req_line) < 2:
                await self._send_json(writer, HTTPStatus.BAD_REQUEST, {"error": "malformed request line"})
                return

            method = req_line[0].upper()
            raw_target = req_line[1]
            headers: dict[str, str] = {}
            for line in lines[1:]:
                if ":" in line:
                    k, v = line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()

            parsed = urlparse(raw_target)
            path = parsed.path or "/"
            query = parse_qs(parsed.query)

            if method == "OPTIONS":
                await self._send_response(
                    writer,
                    status=HTTPStatus.NO_CONTENT,
                    content_type="text/plain; charset=utf-8",
                    body=b"",
                    extra_headers=CORS_HEADERS,
                    head_only=True,
                )
                return

            if method not in ("GET", "HEAD", "POST"):
                await self._send_json(writer, HTTPStatus.METHOD_NOT_ALLOWED, {"error": "method not allowed"})
                return

            head_only = method == "HEAD"

            if path == "/api/stream" and method in ("GET", "HEAD"):
                await self._handle_sse(reader, writer, head_only=head_only)
                return

            if path == "/healthz" and method in ("GET", "HEAD"):
                db_ok = await asyncio.to_thread(self.storage.ping)
                payload = {
                    "ok": db_ok,
                    "service": "hibike-rock5b-monitor",
                    "version": __version__,
                    "uptime_sec": round(time.monotonic() - self.started_mono, 1),
                    "db_ok": db_ok,
                    "sse_clients": len(self._sse_queues),
                    "last_tick_ts": round(self.last_tick_ts, 2),
                }
                status = HTTPStatus.OK if db_ok else HTTPStatus.SERVICE_UNAVAILABLE
                await self._send_json(writer, status, payload, head_only=head_only)
                return

            if path in ("/api/live", "/api/metrics") and method in ("GET", "HEAD"):
                await self._send_response(
                    writer,
                    status=HTTPStatus.OK,
                    content_type="application/json; charset=utf-8",
                    body=self._latest_live_bytes,
                    extra_headers=(*CORS_HEADERS, ("Cache-Control", "no-store")),
                    head_only=head_only,
                )
                return

            if path == "/api/history" and method in ("GET", "HEAD"):
                range_param = (query.get("range") or ["15m"])[0]
                try:
                    data = await asyncio.to_thread(self.storage.query_history, range_param)
                except ValueError as exc:
                    await self._send_json(writer, HTTPStatus.BAD_REQUEST, {"error": str(exc)}, head_only=head_only)
                    return
                await self._send_json(writer, HTTPStatus.OK, data, head_only=head_only)
                return

            if path == "/api/events" and method in ("GET", "HEAD"):
                try:
                    hours_f = parse_finite_number((query.get("hours") or ["72"])[0], "hours")
                    limit_f = parse_finite_number((query.get("limit") or ["100"])[0], "limit")
                    hours = int(round(hours_f))
                    limit = int(round(limit_f))
                except ValueError as exc:
                    await self._send_json(
                        writer,
                        HTTPStatus.BAD_REQUEST,
                        {"error": str(exc)},
                        head_only=head_only,
                    )
                    return
                data = await asyncio.to_thread(self.storage.query_events, hours, limit)
                await self._send_json(writer, HTTPStatus.OK, data, head_only=head_only)
                return

            if path == "/api/fan":
                if method in ("GET", "HEAD"):
                    snap = self.collector.latest_snapshot or self.collector.collect_live_snapshot(
                        record_transitions=False
                    )
                    await self._send_json(writer, HTTPStatus.OK, snap["fan"], head_only=head_only)
                    return
                if method == "POST":
                    await self._handle_fan_post(reader, writer, headers)
                    return

            if path.startswith("/api/"):
                await self._send_json(writer, HTTPStatus.NOT_FOUND, {"error": f"unknown endpoint {path}"})
                return

            if method in ("GET", "HEAD"):
                await self._serve_static(writer, path, head_only=head_only)
                return

            await self._send_json(writer, HTTPStatus.METHOD_NOT_ALLOWED, {"error": "method not allowed"})
        except OSError:
            pass
        except Exception as exc:
            try:
                await self._send_json(writer, HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
            except Exception:
                pass
        finally:
            await self._safe_close(writer)

    async def _handle_fan_post(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        headers: dict[str, str],
    ) -> None:
        try:
            content_len = int(headers.get("content-length", "0") or "0")
        except ValueError:
            await self._send_json(writer, HTTPStatus.BAD_REQUEST, {"error": "invalid Content-Length"})
            return

        if content_len < 0 or content_len > 65536:
            await self._send_json(writer, HTTPStatus.BAD_REQUEST, {"error": "request body out of bounds"})
            return

        body_bytes = b""
        if content_len > 0:
            try:
                body_bytes = await asyncio.wait_for(reader.readexactly(content_len), timeout=5.0)
            except (TimeoutError, asyncio.IncompleteReadError):
                await self._send_json(writer, HTTPStatus.BAD_REQUEST, {"error": "incomplete request body"})
                return

        try:
            payload = json.loads(body_bytes.decode("utf-8")) if body_bytes else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            await self._send_json(writer, HTTPStatus.BAD_REQUEST, {"error": "invalid JSON body"})
            return

        if not isinstance(payload, dict):
            await self._send_json(writer, HTTPStatus.BAD_REQUEST, {"error": "JSON body must be an object"})
            return

        cur_snap = self.collector.latest_snapshot or self.collector.collect_live_snapshot(record_transitions=False)
        eff_c = float(cur_snap.get("thermals", {}).get("effective_c") or 0.0)

        try:
            result = await self.fan.apply_override(payload, current_effective_c=eff_c)
        except (ValueError, TypeError, OverflowError) as exc:
            await self._send_json(writer, HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        updated_snap = self.collector.collect_live_snapshot(record_transitions=False)
        self.update_live_payload(updated_snap)

        if result["mode"] == "manual":
            note = " (高温保護 ≥40% 適用)" if result.get("clamped_for_thermal") else ""
            await asyncio.to_thread(
                self.storage.record_event,
                "info",
                "fan",
                "手動ブレス指揮設定",
                f"手動風量 {result['duty_pct']}% ({updated_snap['fan']['dynamic_mark']}) · TTL {result['ttl_sec']}s{note}",
                None,
                0.0,
                int(updated_snap["ts"]),
            )
        else:
            await asyncio.to_thread(
                self.storage.record_event,
                "info",
                "fan",
                "自動温控曲線に復帰",
                f"smart-fan 自動制御復帰 (現在 {updated_snap['fan']['duty_pct']}% · T_eff {updated_snap['thermals']['effective_c']}°C)",
                None,
                0.0,
                int(updated_snap["ts"]),
            )

        await self._send_json(writer, HTTPStatus.OK, {"ok": True, "fan": updated_snap["fan"]})

    async def _handle_sse(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        head_only: bool = False,
    ) -> None:
        if len(self._sse_queues) >= self.MAX_SSE_CLIENTS:
            await self._send_json(
                writer,
                HTTPStatus.SERVICE_UNAVAILABLE,
                {"error": "too many concurrent SSE clients"},
                head_only=head_only,
            )
            return

        header_lines = [
            "HTTP/1.1 200 OK",
            "Content-Type: text/event-stream; charset=utf-8",
            "Cache-Control: no-cache, no-transform",
            "Connection: keep-alive",
            "X-Accel-Buffering: no",
            "X-Content-Type-Options: nosniff",
            *(f"{k}: {v}" for k, v in CORS_HEADERS),
            "\r\n",
        ]
        writer.write("\r\n".join(header_lines).encode("iso-8859-1"))
        if head_only:
            await asyncio.wait_for(writer.drain(), timeout=3.0)
            return

        queue: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=4)
        self._sse_queues.add(queue)
        eof_task: asyncio.Task[bytes] | None = asyncio.create_task(reader.read(1))
        queue_task: asyncio.Task[bytes | None] | None = None

        try:
            initial = b": connected\n\n" + self._latest_sse_frame
            writer.write(initial)
            await asyncio.wait_for(writer.drain(), timeout=3.0)

            while not self._stopping:
                queue_task = asyncio.create_task(queue.get())
                done, _ = await asyncio.wait(
                    {queue_task, eof_task},
                    timeout=15.0,
                    return_when=asyncio.FIRST_COMPLETED,
                )

                if eof_task in done:
                    await _cleanup_task(queue_task)
                    queue_task = None
                    await _cleanup_task(eof_task)
                    eof_task = None
                    break

                if queue_task in done:
                    frame = await queue_task
                    queue_task = None
                    if frame is None:
                        break
                    writer.write(frame)
                    await asyncio.wait_for(writer.drain(), timeout=3.0)
                else:
                    await _cleanup_task(queue_task)
                    queue_task = None
                    writer.write(b": keepalive\n\n")
                    await asyncio.wait_for(writer.drain(), timeout=3.0)
        except (TimeoutError, OSError, asyncio.CancelledError):
            pass
        finally:
            self._sse_queues.discard(queue)
            await _cleanup_task(queue_task)
            await _cleanup_task(eof_task)

    async def _serve_static(
        self,
        writer: asyncio.StreamWriter,
        raw_path: str,
        head_only: bool = False,
    ) -> None:
        decoded_once = unquote(raw_path)
        decoded_twice = unquote(decoded_once)
        if "\x00" in decoded_once or "\x00" in decoded_twice or "\\" in decoded_once or "\\" in decoded_twice:
            await self._send_json(writer, HTTPStatus.BAD_REQUEST, {"error": "invalid path"}, head_only=head_only)
            return

        # Explicitly reject directory traversal segments with 400 Bad Request instead of SPA 200 fallback
        for check_path in (raw_path, decoded_once, decoded_twice):
            if ".." in check_path.split("/"):
                await self._send_json(
                    writer,
                    HTTPStatus.BAD_REQUEST,
                    {"error": "path traversal forbidden"},
                    head_only=head_only,
                )
                return

        static_root = self.static_dir.resolve()
        rel = decoded_once.lstrip("/")

        if static_root.is_dir():
            if rel:
                try:
                    candidate = (static_root / rel).resolve()
                except OSError:
                    await self._send_json(writer, HTTPStatus.BAD_REQUEST, {"error": "invalid path"}, head_only=head_only)
                    return

                if not candidate.is_relative_to(static_root):
                    await self._send_json(
                        writer,
                        HTTPStatus.FORBIDDEN,
                        {"error": "forbidden"},
                        head_only=head_only,
                    )
                    return

                if candidate.is_file():
                    ext = candidate.suffix.lower()
                    ctype = MIME_TYPES.get(ext, "application/octet-stream")
                    cache = (
                        "public, max-age=31536000, immutable"
                        if decoded_once.startswith("/assets/")
                        else ("no-cache" if ext == ".html" else "public, max-age=3600")
                    )
                    body = await asyncio.to_thread(candidate.read_bytes)
                    await self._send_response(
                        writer,
                        status=HTTPStatus.OK,
                        content_type=ctype,
                        body=body,
                        extra_headers=(("Cache-Control", cache),),
                        head_only=head_only,
                    )
                    return

                req_suffix = Path(rel).suffix.lower()
                if decoded_once.startswith("/assets/") or req_suffix in ASSET_EXTENSIONS:
                    await self._send_response(
                        writer,
                        status=HTTPStatus.NOT_FOUND,
                        content_type="text/plain; charset=utf-8",
                        body=b"Not Found",
                        extra_headers=(("Cache-Control", "no-store"),),
                        head_only=head_only,
                    )
                    return

            index_file = static_root / "index.html"
            if index_file.is_file():
                body = await asyncio.to_thread(index_file.read_bytes)
                await self._send_response(
                    writer,
                    status=HTTPStatus.OK,
                    content_type="text/html; charset=utf-8",
                    body=body,
                    extra_headers=(("Cache-Control", "no-cache"),),
                    head_only=head_only,
                )
                return

        if rel and Path(rel).suffix.lower() in ASSET_EXTENSIONS:
            await self._send_response(
                writer,
                status=HTTPStatus.NOT_FOUND,
                content_type="text/plain; charset=utf-8",
                body=b"Not Found",
                extra_headers=(("Cache-Control", "no-store"),),
                head_only=head_only,
            )
            return

        await self._send_response(
            writer,
            status=HTTPStatus.OK,
            content_type="text/html; charset=utf-8",
            body=FALLBACK_INDEX_HTML,
            extra_headers=(("Cache-Control", "no-store"),),
            head_only=head_only,
        )

    async def _send_json(
        self,
        writer: asyncio.StreamWriter,
        status: HTTPStatus,
        payload: Any,
        head_only: bool = False,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        await self._send_response(
            writer,
            status=status,
            content_type="application/json; charset=utf-8",
            body=body,
            extra_headers=(*CORS_HEADERS, ("Cache-Control", "no-store")),
            head_only=head_only,
        )

    @staticmethod
    async def _send_response(
        writer: asyncio.StreamWriter,
        status: HTTPStatus,
        content_type: str,
        body: bytes,
        extra_headers: tuple[tuple[str, str], ...] = (),
        head_only: bool = False,
    ) -> None:
        lines = [
            f"HTTP/1.1 {status.value} {status.phrase}",
            f"Content-Type: {content_type}",
            f"Content-Length: {len(body)}",
            "X-Content-Type-Options: nosniff",
            "Connection: close",
            *(f"{k}: {v}" for k, v in extra_headers),
            "\r\n",
        ]
        writer.write("\r\n".join(lines).encode("iso-8859-1"))
        if not head_only and body:
            writer.write(body)
        await asyncio.wait_for(writer.drain(), timeout=5.0)

    @staticmethod
    async def _safe_close(writer: asyncio.StreamWriter) -> None:
        if not writer.is_closing():
            writer.close()
        try:
            await asyncio.wait_for(writer.wait_closed(), timeout=1.0)
        except Exception:
            pass
