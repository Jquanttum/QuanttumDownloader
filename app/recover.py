"""Turn the leftover ``.part`` files of an unfinished download into something that can be watched."""

from __future__ import annotations

import glob
import logging
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field

from app.errors import AppError

log = logging.getLogger("quanttum.recover")

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
_STREAM = re.compile(r"^(?P<base>.*)\.f[\w-]+(?P<ext>\.\w+)$")   # "Title.f137.mp4" -> base "Title", ext ".mp4"
_DURATION = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
AUDIO_EXTS = {".m4a", ".mp3", ".opus", ".ogg", ".aac", ".wav", ".flac", ".weba"}


class NothingToRecover(AppError):
    """No usable partial data was left on disk."""


@dataclass(slots=True)
class RecoverResult:
    files: list[str] = field(default_factory=list)
    seconds: float | None = None   # length of what was recovered (None if unknown)
    size_bytes: int = 0
    notes: list[str] = field(default_factory=list)


def partial_files(partials: list[str] | set[str]) -> list[str]:
    """The non-empty ``.part`` files among the paths yt-dlp reported (fragment sidecars are ignored)."""
    found: list[str] = []
    for path in partials:
        for match in glob.glob(glob.escape(path)):
            if match.endswith(".part") and os.path.isfile(match) and os.path.getsize(match) > 0 \
                    and match not in found:
                found.append(match)
    return sorted(found)


def has_recoverable(partials: list[str] | set[str]) -> bool:
    return bool(partial_files(partials))


def _group(parts: list[str]) -> dict[str, list[tuple[str, str]]]:
    """Group parts by output name: separate video/audio streams of one video end up together."""
    groups: dict[str, list[tuple[str, str]]] = {}
    for part in parts:
        name = part[:-len(".part")]
        m = _STREAM.match(name)
        base, ext = (m.group("base"), m.group("ext")) if m else os.path.splitext(name)
        groups.setdefault(base, []).append((part, ext.lower()))
    return groups


def _duration(ffmpeg: str, path: str) -> float | None:
    try:
        proc = subprocess.run([ffmpeg, "-hide_banner", "-i", path], capture_output=True, text=True,
                              timeout=60, creationflags=_NO_WINDOW, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    m = _DURATION.search(proc.stderr or "")
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def _unique(path: str) -> str:
    if not os.path.exists(path):
        return path
    stem, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(f"{stem} {n}{ext}"):
        n += 1
    return f"{stem} {n}{ext}"


def _remux(ffmpeg: str, sources: list[str], out: str) -> bool:
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-err_detect", "ignore_err",
           "-fflags", "+genpts+discardcorrupt"]
    for src in sources:
        cmd += ["-i", src]
    for i in range(len(sources)):
        cmd += ["-map", str(i)]
    cmd += ["-c", "copy"]
    if len(sources) > 1:
        cmd += ["-shortest"]
    cmd.append(out)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=1800,
                              creationflags=_NO_WINDOW, check=False)
    except (OSError, subprocess.SubprocessError):
        log.exception("ffmpeg could not be started for recovery")
        return False
    ok = os.path.isfile(out) and os.path.getsize(out) > 1024
    if not ok:
        log.warning("Recovery remux failed (%s): %s", proc.returncode, (proc.stderr or "")[-400:])
        try:
            os.remove(out)
        except OSError:
            pass
    return ok


def recover_partial(partials: list[str] | set[str], ffmpeg: str = "") -> RecoverResult:
    """Make watchable copies of unfinished downloads. The ``.part`` files are left untouched, so the
    download can still be resumed afterwards. Raises :class:`NothingToRecover` when nothing usable exists."""
    parts = partial_files(partials)
    if not parts:
        raise NothingToRecover("Nothing was saved for this download yet, so there is nothing to recover.")
    ffmpeg = ffmpeg or shutil.which("ffmpeg") or ""
    result = RecoverResult()
    for base, streams in sorted(_group(parts).items()):
        sources = [p for p, _ in sorted(streams, key=lambda s: s[1] in AUDIO_EXTS)]   # video first
        exts = [e for _, e in streams]
        video_ext = next((e for e in exts if e not in AUDIO_EXTS), exts[0])
        done = ""
        if ffmpeg:
            wanted = [video_ext] if len(sources) == 1 else [video_ext if video_ext == ".mp4" else ".mkv", ".mkv"]
            for ext in dict.fromkeys(wanted):
                out = _unique(f"{base} (partial){ext}")
                if _remux(ffmpeg, sources, out):
                    done = out
                    break
        if done:
            result.files.append(done)
            seconds = _duration(ffmpeg, done)
            if seconds:
                result.seconds = max(result.seconds or 0.0, seconds)
        else:
            # Last resort: a straight copy. Many players (VLC, for example) can still play what is there.
            out = _unique(f"{base} (partial){sources and os.path.splitext(sources[0][:-5])[1] or '.mp4'}")
            shutil.copyfile(sources[0], out)
            result.files.append(out)
            result.notes.append("Saved as-is: some players may not open it. VLC usually can.")
    result.size_bytes = sum(os.path.getsize(f) for f in result.files if os.path.isfile(f))
    return result


def scan_unfinished(folder: str, limit: int = 300) -> list[tuple[str, list[str], int]]:
    """Find unfinished downloads under ``folder``: (display name, part files, total bytes), biggest first."""
    found: dict[str, list[str]] = {}
    count = 0
    for root, _dirs, files in os.walk(folder):
        for name in files:
            if name.endswith(".part"):
                path = os.path.join(root, name)
                try:
                    if os.path.getsize(path) > 0:
                        found.setdefault(path, []).append(path)
                        count += 1
                except OSError:
                    continue
        if count >= limit:
            break
    groups: dict[str, list[str]] = {}
    for path in found:
        for base, streams in _group([path]).items():
            groups.setdefault(base, []).extend(p for p, _ in streams)
    rows = [(os.path.basename(base), sorted(parts), sum(os.path.getsize(p) for p in parts))
            for base, parts in groups.items()]
    return sorted(rows, key=lambda r: -r[2])
