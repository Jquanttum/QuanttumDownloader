"""One-click FFmpeg for Windows: downloads the official build into the app's data folder."""

from __future__ import annotations

import logging
import os
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

from app.config import DATA_DIR
from app.errors import AppError

log = logging.getLogger("quanttum.ffmpeg")

# Official-style Windows builds published on GitHub by BtbN (the build most tools link to from ffmpeg.org).
FFMPEG_URL = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
FFMPEG_DIR: Path = DATA_DIR / "ffmpeg"
SUPPORTED = os.name == "nt"          # the link above is a Windows build; tests switch this on
_WANTED = {"ffmpeg", "ffmpeg.exe", "ffprobe", "ffprobe.exe"}


class Cancelled(Exception):
    pass


def download_supported() -> bool:
    return SUPPORTED


def install_ffmpeg(progress: Callable[[int, int], None] | None = None,
                   cancelled: Callable[[], bool] | None = None,
                   url: str | None = None, dest: Path | None = None) -> Path:
    """Download and unpack FFmpeg. Returns the path of ``ffmpeg``. Raises :class:`AppError` or :class:`Cancelled`."""
    url, dest = url or FFMPEG_URL, dest or FFMPEG_DIR
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="qd_ffmpeg_", dir=str(dest.parent)))
    try:
        archive = tmp_dir / "ffmpeg.zip"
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
            log.warning("FFmpeg download failed: %s", exc, exc_info=True)
            raise AppError("Couldn't download FFmpeg. Check your internet connection and try again, "
                           "or choose an FFmpeg you already have.") from exc
        try:
            found: dict[str, str] = {}
            with zipfile.ZipFile(archive) as zf:
                for info in zf.infolist():
                    name = info.filename.replace("\\", "/")
                    base = name.rsplit("/", 1)[-1]
                    if base.lower() in _WANTED and "/bin/" in "/" + name and not info.is_dir():
                        found[base] = name
                if not any(k.lower().startswith("ffmpeg") for k in found):
                    raise AppError("The downloaded file doesn't contain FFmpeg. Please try again later.")
                staging = tmp_dir / "out"
                staging.mkdir()
                for base, name in found.items():
                    with zf.open(name) as src, open(staging / base, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                        dst.flush()
        except zipfile.BadZipFile as exc:
            raise AppError("The FFmpeg download was incomplete. Please try again.") from exc
        shutil.rmtree(dest, ignore_errors=True)
        shutil.move(str(staging), str(dest))
        for f in dest.iterdir():
            try:
                f.chmod(0o755)
            except OSError:
                pass
        exe = "ffmpeg.exe" if (dest / "ffmpeg.exe").exists() else "ffmpeg"
        return dest / exe
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
