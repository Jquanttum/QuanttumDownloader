"""YouTube needs a JavaScript engine.

Since yt-dlp 2025.11 the YouTube extractor solves YouTube's "challenge" scripts with a real JavaScript runtime.
Without one, YouTube links fail with "No supported JavaScript runtime could be found" or "Sign in to confirm
you're not a bot", while sites such as TikTok keep working. yt-dlp enables only Deno (2.3 or newer) by default.

This module finds a runtime the person already has, or downloads Deno once into the app's data folder, and
hands yt-dlp the matching options.
"""

from __future__ import annotations

import logging
import os
import shutil
import tempfile
import threading
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Callable

from app.config import DATA_DIR
from app.errors import AppError

log = logging.getLogger("quanttum.jsruntime")

DENO_URL = "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip"
DENO_DIR: Path = DATA_DIR / "deno"
SUPPORTED = os.name == "nt"           # the download above is a Windows build; tests switch this on
_EXE = "deno.exe" if os.name == "nt" else "deno"
_lock = threading.Lock()


class Cancelled(Exception):
    pass


def download_supported() -> bool:
    return SUPPORTED


def find_runtime() -> tuple[str, str] | None:
    """Return ``(runtime name, path)`` of a usable JavaScript runtime, or None."""
    ours = DENO_DIR / _EXE
    if ours.is_file():
        return "deno", str(ours)
    for name in ("deno", "node", "bun", "qjs"):
        path = shutil.which(name)
        if path:
            return ("quickjs" if name == "qjs" else name), path
    return None


def ydl_options() -> dict[str, Any]:
    """Extra yt-dlp options that let it solve YouTube's scripts. Safe to merge into any option dict."""
    opts: dict[str, Any] = {
        # Lets yt-dlp fetch its solver scripts from GitHub if the installed package does not include them.
        "remote_components": ["ejs:github"],
    }
    found = find_runtime()
    if found:
        name, path = found
        opts["js_runtimes"] = {name: {"path": path}}
    return opts


def install_deno(progress: Callable[[int, int], None] | None = None,
                 cancelled: Callable[[], bool] | None = None,
                 url: str | None = None, dest: Path | None = None) -> Path:
    """Download Deno (about 40 MB, once). Returns the path of the executable."""
    url, dest = url or DENO_URL, dest or DENO_DIR
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="qd_deno_", dir=str(dest.parent)))
    try:
        archive = tmp_dir / "deno.zip"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "QuanttumDownloader"})
            with urllib.request.urlopen(req, timeout=30) as resp, open(archive, "wb") as out:   # noqa: S310
                total = int(resp.headers.get("Content-Length") or 0)
                done = 0
                while True:
                    if cancelled and cancelled():
                        raise Cancelled()
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)
        except Cancelled:
            raise
        except OSError as exc:
            log.warning("Deno download failed: %s", exc, exc_info=True)
            raise AppError("Couldn't download the YouTube helper. Check your internet connection and try again.") from exc
        try:
            staging = tmp_dir / "out"
            staging.mkdir()
            with zipfile.ZipFile(archive) as zf:
                names = [i for i in zf.infolist() if not i.is_dir() and i.filename.replace("\\", "/").rsplit("/", 1)[-1].lower() in ("deno.exe", "deno")]
                if not names:
                    raise AppError("The downloaded file doesn't contain the YouTube helper. Please try again later.")
                with zf.open(names[0]) as src, open(staging / _EXE, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        except zipfile.BadZipFile as exc:
            raise AppError("The YouTube helper download was incomplete. Please try again.") from exc
        shutil.rmtree(dest, ignore_errors=True)
        shutil.move(str(staging), str(dest))
        try:
            (dest / _EXE).chmod(0o755)
        except OSError:
            pass
        return dest / _EXE
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def ensure_in_background() -> None:
    """If no JavaScript runtime exists (and we can download one), fetch Deno quietly on a background thread."""
    if find_runtime() is not None or not SUPPORTED:
        return

    def work() -> None:
        if not _lock.acquire(blocking=False):
            return
        try:
            if find_runtime() is None:
                path = install_deno()
                log.info("Installed the YouTube helper at %s", path)
        except Exception:
            log.warning("Could not set up the YouTube helper", exc_info=True)
        finally:
            _lock.release()

    threading.Thread(target=work, name="deno-setup", daemon=True).start()
