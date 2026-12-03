"""Phone remote: a small web server inside the desktop app (standard library only).

A phone on the same network opens the page, adds links, watches progress, controls downloads and saves finished
files. Everything except the static page needs the secret token. The downloads themselves always run on the
computer; the phone is only a remote control and a place to save the result.

Threads: the server runs on its own threads, but the download manager belongs to the GUI thread, so every call
into it goes through :class:`GuiBridge`.
"""

from __future__ import annotations

import json
import logging
import mimetypes
import os
import re
import secrets
import socket
import threading
import time
import hmac
from concurrent.futures import Future
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, quote, unquote, urlsplit

from PySide6.QtCore import QObject, Signal

from app.choices import parse_default_height
from app.config import APP_NAME, APP_VERSION, RESOURCE_DIR, Settings, resolve_ffmpeg
from app.errors import friendly_message
from app.manager import DownloadManager, JobState
from app.media_info import analyse_url

log = logging.getLogger("quanttum.remote")

WEB_DIR: Path = RESOURCE_DIR / "web"
DEFAULT_PORT = 8765
MAX_BODY = 8 * 1024
ACTIONS = ("pause", "resume", "cancel", "retry", "recover", "remove")
_STATIC_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                 ".css": "text/css; charset=utf-8", ".webmanifest": "application/manifest+json",
                 ".png": "image/png", ".svg": "image/svg+xml", ".ico": "image/x-icon"}


def new_token() -> str:
    return secrets.token_urlsafe(18)


def lan_addresses() -> list[str]:
    """This computer's address(es) on the local network (best first)."""
    found: list[str] = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))      # no packet is sent; it only picks the outgoing interface
            found.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip not in found and not ip.startswith("127."):
                found.append(ip)
    except OSError:
        pass
    return found or ["127.0.0.1"]


class GuiBridge(QObject):
    """Run a function on the GUI thread from another thread and wait for its result. Create it on the GUI thread."""

    _call = Signal(object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._call.connect(self._run)

    def run(self, fn: Callable[[], Any], timeout: float = 30.0) -> Any:
        fut: Future = Future()
        self._call.emit((fn, fut))
        return fut.result(timeout)

    def _run(self, item: tuple[Callable[[], Any], Future]) -> None:
        fn, fut = item
        try:
            fut.set_result(fn())
        except BaseException as exc:  # noqa: BLE001 - handed back to the waiting thread
            fut.set_exception(exc)


def _job_json(job: Any, manager: DownloadManager) -> dict[str, Any]:
    files = []
    if not job.files_deleted:
        for i, path in enumerate(job.files):
            try:
                files.append({"i": i, "name": os.path.basename(path), "size": os.path.getsize(path)})
            except OSError:
                continue
    req = job.request
    return {
        "id": job.id, "title": job.title, "site": req.site, "kind": req.kind, "state": job.state.value,
        "phase": job.phase, "percent": round(job.percent, 1), "speed": job.speed, "eta": job.eta,
        "error": job.error, "size": job.size_bytes, "notes": list(job.notes), "files": files,
        "can_recover": manager.can_recover(job.id), "recovered": bool(job.recovered),
        "item": job.item, "items": job.items, "quality": req.quality_label, "format": req.format_label,
    }


class RemoteServer:
    """Starts and stops the HTTP server; holds the token."""

    def __init__(self, manager: DownloadManager, settings: Settings, bridge: GuiBridge,
                 web_dir: Path | None = None) -> None:
        self.manager, self.settings, self.bridge = manager, settings, bridge
        self.web_dir = (web_dir or WEB_DIR).resolve()
        self.token = ""
        self.port = 0
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.failures = 0

    @property
    def running(self) -> bool:
        return self._httpd is not None

    def start(self, port: int, token: str, host: str = "0.0.0.0") -> int:
        """Start listening. Raises OSError when the port is taken. Returns the port in use."""
        self.stop()
        self.token = token
        server = self

        class Handler(_Handler):
            app = server

        class _Server(ThreadingHTTPServer):
            daemon_threads = True
            allow_reuse_address = os.name != "nt"     # on Windows that flag would let a second program share the port

        httpd = _Server((host, port), Handler)
        self.port = httpd.server_address[1]
        self._httpd = httpd
        self._thread = threading.Thread(target=httpd.serve_forever, name="phone-remote", daemon=True)
        self._thread.start()
        log.info("Phone remote listening on %s:%d", host, self.port)
        return self.port

    def stop(self) -> None:
        httpd, self._httpd = self._httpd, None
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()
            log.info("Phone remote stopped")
        self.token = ""

    # -- calls that run on the GUI thread (through the bridge) ------------------------------------------
    def _defaults(self) -> dict[str, Any]:
        s = self.settings
        browser, cookie_file = s.cookie_source
        return {"browser": browser, "cookie_file": cookie_file, "height": parse_default_height(s.get("video_quality")),
                "audio_format": s.get("audio_format"), "out": s.download_dir,
                "ffmpeg": str(resolve_ffmpeg(s.ffmpeg_path) or ""), "meta": s.embed_metadata,
                "template": s.get("name_template"), "layout": s.get("folder_layout")}

    def state(self) -> dict[str, Any]:
        m = self.manager
        return {"app": APP_NAME, "version": APP_VERSION, "computer": socket.gethostname(),
                "queue_running": m.queue_running, "active": m.active_count(), "waiting": m.waiting_count(),
                "jobs": [_job_json(j, m) for j in reversed(m.jobs())]}

    def add_link(self, url: str, mode: str) -> dict[str, Any]:
        """Analyse a link (this thread) and add it (GUI thread). Raises ValueError with a message for the phone."""
        from app.downloader import DownloadRequest
        d = self.bridge.run(self._defaults)
        try:
            info = analyse_url(url, d["browser"], d["cookie_file"])
        except Exception as exc:  # noqa: BLE001
            raise ValueError(friendly_message(exc)) from exc
        if info.is_playlist:
            raise ValueError("That link is a playlist. Add playlists on the computer, where you can choose "
                             "which videos to download.")
        audio = mode == "audio"
        req = DownloadRequest(
            url=url, title=info.title, kind="audio" if audio else "video", height=None if audio else d["height"],
            audio_format=d["audio_format"], audio_bitrate="192", output_dir=d["out"], embed_metadata=d["meta"],
            embed_thumbnail=True, ffmpeg_path=d["ffmpeg"], cookies_browser=d["browser"], cookies_file=d["cookie_file"],
            site=info.site, name_template=d["template"], folder_layout=d["layout"])
        job = self.bridge.run(lambda: self.manager.add(req, None, start_now=True))
        return {"id": job.id, "title": info.title}

    def act(self, job_id: int, action: str) -> bool:
        def go() -> bool:
            if self.manager.job(job_id) is None:
                return False
            getattr(self.manager, action)(job_id)
            return True
        return bool(self.bridge.run(go))

    def file_path(self, job_id: int, index: int) -> str | None:
        def find() -> str | None:
            job = self.manager.job(job_id)
            if job is None or job.files_deleted or not 0 <= index < len(job.files):
                return None
            path = job.files[index]
            return path if os.path.isfile(path) else None
        return self.bridge.run(find)


class _Handler(BaseHTTPRequestHandler):
    app: RemoteServer
    protocol_version = "HTTP/1.1"
    server_version = "QuanttumRemote"
    sys_version = ""

    def log_message(self, fmt: str, *args: object) -> None:       # keep the console quiet; failures are logged below
        pass

    # -- helpers ---------------------------------------------------------------------------------
    def _send(self, code: int, body: bytes = b"", ctype: str = "application/json; charset=utf-8",
              headers: dict[str, str] | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if body and self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code: int, data: Any) -> None:
        self._send(code, json.dumps(data).encode("utf-8"), headers={"Cache-Control": "no-store"})

    def _authorised(self, query: dict[str, list[str]]) -> bool:
        given = self.headers.get("X-Token") or (query.get("t") or [""])[0]
        token = self.app.token
        if token and given and hmac.compare_digest(given.encode(), token.encode()):
            return True
        self.app.failures += 1
        time.sleep(0.4)                       # slows down guessing
        return False

    def _body(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY:
            self._json(413, {"error": "Request too large."})
            self.close_connection = True
            return None
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
            if not isinstance(data, dict):
                raise ValueError
            return data
        except (ValueError, UnicodeDecodeError):
            self._json(400, {"error": "Bad request."})
            return None

    # -- routing ---------------------------------------------------------------------------------
    def do_HEAD(self) -> None:  # noqa: N802
        self.do_GET()

    def do_GET(self) -> None:  # noqa: N802
        parts = urlsplit(self.path)
        path, query = unquote(parts.path), parse_qs(parts.query)
        try:
            if path.startswith("/api/"):
                if not self._authorised(query):
                    return self._json(401, {"error": "Not allowed. Scan the pairing code again."})
                if path == "/api/state":
                    return self._json(200, self.app.bridge.run(self.app.state))
                m = re.fullmatch(r"/api/file/(\d+)/(\d+)", path)
                if m:
                    return self._file(int(m[1]), int(m[2]), "dl" in query)
                return self._json(404, {"error": "Not found."})
            self._static(path)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception:  # noqa: BLE001
            log.exception("Remote request failed: %s", self.path)
            try:
                self._json(500, {"error": "Something went wrong on the computer."})
            except OSError:
                pass

    def do_POST(self) -> None:  # noqa: N802
        parts = urlsplit(self.path)
        path, query = unquote(parts.path), parse_qs(parts.query)
        try:
            if not path.startswith("/api/"):
                return self._json(404, {"error": "Not found."})
            if not self._authorised(query):
                return self._json(401, {"error": "Not allowed. Scan the pairing code again."})
            if path == "/api/add":
                data = self._body()
                if data is None:
                    return
                url = str(data.get("url", "")).strip()
                mode = "audio" if data.get("mode") == "audio" else "video"
                if not re.match(r"https?://\S+$", url) or len(url) > 2000:
                    return self._json(400, {"error": "Please paste a full web link starting with http:// or https://"})
                try:
                    return self._json(200, self.app.add_link(url, mode))
                except ValueError as exc:
                    return self._json(422, {"error": str(exc)})
            m = re.fullmatch(r"/api/job/(\d+)/(\w+)", path)
            if m and m[2] in ACTIONS:
                self._body()
                ok = self.app.act(int(m[1]), m[2])
                return self._json(200 if ok else 404, {"ok": ok})
            m = re.fullmatch(r"/api/queue/(start|stop)", path)
            if m:
                self._body()
                self.app.bridge.run(self.app.manager.start_queue if m[1] == "start" else self.app.manager.stop_queue)
                return self._json(200, {"ok": True})
            self._json(404, {"error": "Not found."})
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception:  # noqa: BLE001
            log.exception("Remote request failed: %s", self.path)
            try:
                self._json(500, {"error": "Something went wrong on the computer."})
            except OSError:
                pass

    # -- static page ------------------------------------------------------------------------------
    def _static(self, path: str) -> None:
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        target = (self.app.web_dir / rel).resolve()
        if self.app.web_dir not in target.parents or not target.is_file() or target.suffix not in _STATIC_TYPES:
            return self._send(404, b"Not found", "text/plain; charset=utf-8")
        data = target.read_bytes()
        headers = {"Cache-Control": "no-cache"}
        if target.name == "sw.js":
            headers["Service-Worker-Allowed"] = "/"
        self._send(200, data, _STATIC_TYPES[target.suffix], headers)

    # -- finished files (with Range, so video can be played and big files resumed) ---------------------
    def _file(self, job_id: int, index: int, download: bool) -> None:
        path = self.app.file_path(job_id, index)
        if not path:
            return self._json(404, {"error": "That file isn't available any more."})
        size = os.path.getsize(path)
        start, end = 0, size - 1
        rng = self.headers.get("Range", "")
        code = 200
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng.strip()) if rng else None
        if m and (m[1] or m[2]):
            if m[1]:
                start = int(m[1])
                end = min(int(m[2]), size - 1) if m[2] else size - 1
            else:                                   # "last N bytes"
                start = max(0, size - int(m[2]))
            if start >= size or start > end:
                return self._send(416, b"", "text/plain", {"Content-Range": f"bytes */{size}"})
            code = 206
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        name = os.path.basename(path)
        disp = ("attachment" if download else "inline") + f"; filename*=UTF-8''{quote(name)}"
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Disposition", disp)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(path, "rb") as fh:
            fh.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = fh.read(min(256 * 1024, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)
