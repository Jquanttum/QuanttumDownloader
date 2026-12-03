"""Phase 10 checks: recover unfinished downloads, fresh links when an address expires mid-download.

    python tests/test_phase10.py        (reuses helpers from test_phase3.py)
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_phase3 as t3  # noqa: E402

import yt_dlp  # noqa: E402
from yt_dlp.extractor.common import InfoExtractor  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.config import Settings  # noqa: E402
from app.downloader import CancelToken, DownloadRequest, run_download  # noqa: E402
from app.errors import is_expired_link  # noqa: E402
from app.history import HistoryDB  # noqa: E402
from app.manager import JobState  # noqa: E402
from app.recover import NothingToRecover, has_recoverable, partial_files, recover_partial, scan_unfinished  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402
from ui.recover_dialog import RecoverDialog  # noqa: E402

FF = str(t3.FFMPEG)
WORK = t3.WORK / "p10"
WORK.mkdir(exist_ok=True)
BASE = ""
GEN = {"n": 0}
SEEN: list[tuple[str, str]] = []     # (query, Range header) of every request to /dl
DATA: dict[str, bytes] = {}


def sh(*args: str) -> None:
    subprocess.run(args, check=True, capture_output=True)


def duration(path: str) -> float:
    return float(t3.probe(path)["format"]["duration"])


def make_clip(path: Path, video: bool = True, audio: bool = True, seconds: int = 8) -> None:
    cmd = [FF, "-y"]
    if video:
        cmd += ["-f", "lavfi", "-i", f"testsrc=size=640x360:rate=24:duration={seconds}"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}"]
    cmd += ["-c:v", "mpeg4", "-q:v", "3"] if video else []
    cmd += ["-c:a", "aac"] if audio else []
    cmd += ["-movflags", "+faststart", str(path)]       # like web video: playable from the front
    sh(*cmd)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a: object) -> None:
        pass

    def do_HEAD(self) -> None:  # noqa: N802
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        path, _, query = self.path.partition("?")
        rng = self.headers.get("Range", "")
        if path != "/dl":
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        SEEN.append((query, rng))
        kind, _, gen = query.partition("=")[2].partition("-")   # "?k=expiring-1" / "?k=dead-0"
        data = DATA[kind]
        gen = int(gen or 0)
        start0 = int(rng[6:].partition("-")[0]) if rng.startswith("bytes=") else 0
        first_try = start0 == 0
        if (kind == "expiring" and gen == 1 and not first_try) or (kind == "dead" and not first_try):
            self.send_response(403 if kind == "expiring" else 404)   # the old address no longer works
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        start = int(rng[6:].partition("-")[0]) if rng.startswith("bytes=") else 0
        self.send_response(206 if rng else 200)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(len(data) - start))
        if rng:
            self.send_header("Content-Range", f"bytes {start}-{len(data) - 1}/{len(data)}")
        self.end_headers()
        cut = len(data) * 45 // 100 if first_try and (kind == "dead" or (kind == "expiring" and gen == 1)) else len(data)
        try:
            self.wfile.write(data[start:cut])
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        if cut < len(data):
            self.close_connection = True      # the stream dies part-way


class _ExpIE(InfoExtractor):
    IE_NAME = "qdexp"
    _VALID_URL = r"https?://127\.0\.0\.1:\d+/(?P<id>exp|dead)-page"

    def _real_extract(self, url):
        kind = "expiring" if "/exp-page" in url else "dead"
        GEN["n"] += 1
        return {"id": kind, "title": f"Lecture {kind}", "ext": "mp4",
                "url": f"{BASE}/dl?k={kind}-{GEN['n']}"}


_orig = yt_dlp.YoutubeDL.extract_info


def _patched(self, url, *a, **kw):
    if url.endswith(("/exp-page", "/dead-page")):
        self.add_info_extractor(_ExpIE(self))
        kw["ie_key"] = _ExpIE.ie_key()
    return _orig(self, url, *a, **kw)


def go(url: str, out: Path, notes: bool = False):
    req = DownloadRequest(url=url, title="t", output_dir=str(out), ffmpeg_path=FF)
    return run_download(req, lambda p: None, CancelToken())


# ----------------------------------------------------------------------------------------------
def test_recover_engine() -> None:
    folder = WORK / "eng"
    folder.mkdir(exist_ok=True)
    full = folder / "full.mp4"
    make_clip(full)
    total = duration(str(full))
    data = full.read_bytes()

    # one progressive file, cut off half way
    part = folder / "Lesson one.mp4.part"
    part.write_bytes(data[: len(data) // 2])
    (folder / "Lesson one.mp4.ytdl").write_text("{}")
    assert has_recoverable([str(part), str(folder / "Lesson one.mp4.ytdl")])
    assert partial_files([str(folder / "Lesson one.mp4.ytdl")]) == [], ".ytdl is not media"
    res = recover_partial([str(part)], FF)
    assert len(res.files) == 1 and res.files[0].endswith("Lesson one (partial).mp4"), res.files
    got = duration(res.files[0])
    assert 0.3 < got < total, (got, total)
    assert res.seconds and abs(res.seconds - got) < 0.6
    assert part.exists(), "the .part must be kept so the download can still be resumed"
    res2 = recover_partial([str(part)], FF)          # again: never overwrites the first copy
    assert res2.files[0].endswith("(partial) 2.mp4") and os.path.exists(res.files[0])
    print(f"recovered a half-downloaded mp4: {got:.1f}s of {total:.1f}s playable")

    # separate video and audio streams (the usual YouTube case): merged into one watchable file
    v, a = folder / "v.mp4", folder / "a.m4a"
    make_clip(v, audio=False)
    make_clip(a, video=False)
    (folder / "Talk.f137.mp4.part").write_bytes(v.read_bytes()[: int(v.stat().st_size * 0.6)])
    (folder / "Talk.f140.m4a.part").write_bytes(a.read_bytes()[: int(a.stat().st_size * 0.6)])
    res = recover_partial([str(folder / "Talk.f137.mp4.part"), str(folder / "Talk.f140.m4a.part")], FF)
    assert len(res.files) == 1 and "Talk (partial)" in res.files[0], res.files
    kinds = {s["codec_type"] for s in t3.probe(res.files[0])["streams"]}
    assert kinds == {"video", "audio"}, kinds
    print("video + audio parts merged into one playable file OK")

    # no FFmpeg: still hands back the bytes under a playable name
    solo = folder / "Plain.mp4.part"
    solo.write_bytes(data[: len(data) // 3])
    res = recover_partial([str(solo)], "/nonexistent/ffmpeg")
    assert res.files[0].endswith("Plain (partial).mp4") and Path(res.files[0]).read_bytes() == solo.read_bytes()
    assert res.notes
    print("fallback without FFmpeg OK")

    # nothing to recover
    try:
        recover_partial([str(folder / "none.mp4.part")], FF)
        raise AssertionError("must raise")
    except NothingToRecover as exc:
        assert "nothing" in exc.message.lower()
    (folder / "Empty.mp4.part").write_bytes(b"")
    assert not has_recoverable([str(folder / "Empty.mp4.part")])

    found = {name: (parts, size) for name, parts, size in scan_unfinished(str(folder))}
    assert {"Lesson one", "Talk", "Plain", "Empty"} - set(found) == {"Empty"}, list(found)
    assert len(found["Talk"][0]) == 2
    print("scan for unfinished downloads OK")


def test_link_refresh() -> None:
    global BASE
    assert is_expired_link(Exception("HTTP Error 403: Forbidden")) and is_expired_link(Exception("HTTP Error 410: Gone"))
    assert not is_expired_link(Exception("HTTP Error 404: Not Found")) and not is_expired_link(Exception("timed out"))

    out = WORK / "exp"
    out.mkdir(exist_ok=True)
    GEN["n"] = 0
    SEEN.clear()
    res = go(f"{BASE}/exp-page", out)
    got = Path(res.files[0])
    whole = WORK / "whole.mp4"
    whole.write_bytes(DATA["expiring"])
    assert abs(duration(str(got)) - duration(str(whole))) < 0.2, "the finished file must be complete, not cut short"
    sh(FF, "-v", "error", "-i", str(got), "-f", "null", "-")     # decodes end to end without errors
    gens = {q for q, _ in SEEN}
    assert len(gens) >= 2 and GEN["n"] >= 2, (gens, GEN)
    assert any(r.startswith("bytes=") and not r.startswith("bytes=0-") for _, r in SEEN), "must resume, not restart"
    assert any("fresh one" in n for n in res.notes), res.notes
    print(f"expired link: fresh address fetched ({GEN['n']} lookups) and the download resumed from the saved bytes")

    # a refusal at the very start (no download began) is NOT retried in a loop
    t3.PROTECTED.add("/locked.mp4")
    t3.FILES["/locked.mp4"] = (b"x" * 1000, "video/mp4", 0)
    before = len(t3.RANGES)
    try:
        go(f"{t3.ROOT}/locked.mp4", out)
        raise AssertionError("must fail")
    except Exception as exc:  # noqa: BLE001
        assert getattr(exc, "partials", None) == [] and is_expired_link(exc)
    print("start-up refusals fail fast OK")


def pump(app, cond, timeout=40.0):
    t3.pump(app, cond, timeout)


def test_manager_and_ui(app: QApplication) -> None:
    s = Settings()
    s.set("download_dir", str(WORK / "dl"))
    win = MainWindow(s, HistoryDB(WORK / "h.db"))
    win.resize(1000, 700)
    win.show()
    page = win.stack.widget(1)
    out = WORK / "mgr"
    out.mkdir(exist_ok=True)
    job = win.manager.add(DownloadRequest(url=f"{BASE}/dead-page", title="Dying lecture", output_dir=str(out),
                                          ffmpeg_path=FF), start_now=True)
    pump(app, lambda: job.state is JobState.FAILED)
    row = page._rows[job.id]
    assert job.partials and win.manager.can_recover(job.id), job.partials
    assert row.btn_recover.isVisibleTo(row) and "saved" in row.status._full.lower(), row.status._full
    assert "Refresh the link" in row.btn_retry.toolTip()
    row.btn_recover.click()
    pump(app, lambda: bool(job.recovered))
    assert Path(job.recovered[0]).exists() and "(partial)" in job.recovered[0]
    assert duration(job.recovered[0]) > 0.2
    assert job.state is JobState.FAILED, "the job stays resumable"
    assert row.btn_open.isVisibleTo(row) and "Partial copy saved" in row.status._full, row.status._full
    entries = win.history_db.query()
    assert any(e.title == "Dying lecture (partial)" and e.files for e in entries), [e.title for e in entries]
    print("failed job: Recover button, playable copy, history entry OK")

    # removing a failed job whose playable copy exists cleans up the leftover bytes
    parts = list(job.partials)
    win.manager.remove(job.id)
    assert not any(os.path.exists(p) for p in parts if p.endswith(".part"))
    assert Path(job.recovered[0]).exists()
    print("remove cleans leftovers once recovered OK")

    # dialog: finds orphaned .part files after a restart and recovers them
    dl = WORK / "dl"
    (dl / "Orphan").mkdir(parents=True, exist_ok=True)
    clip = dl / "src.mp4"
    make_clip(clip)
    (dl / "Orphan" / "Left behind.mp4.part").write_bytes(clip.read_bytes()[:60000])
    clip.unlink()
    dlg = RecoverDialog(win.manager, win)
    assert dlg.list.count() == 1 and "Left behind" in dlg.list.item(0).text()
    dlg.go_btn.click()
    pump(app, lambda: dlg._pending == 0 and "Done" in dlg.result.text())
    assert (dl / "Orphan" / "Left behind (partial).mp4").exists(), dlg.result.text()
    print("Recover dialog OK")
    # regression: switching theme after rows were removed used to hit already-deleted widgets
    errors: list[object] = []
    old_hook = sys.excepthook
    sys.excepthook = lambda *a: errors.append(a)
    from ui.styles import apply_theme
    apply_theme(app, "light")
    apply_theme(app, "dark")
    app.processEvents()
    sys.excepthook = old_hook
    assert not errors, errors
    print("theme switch after removing rows OK")
    import ui.main_window as mw
    mw.confirm = lambda *a, **k: True
    win._quitting = True
    win.close()


def test_wizard_and_ffmpeg(app: QApplication) -> None:
    import io
    import zipfile

    from app import ffmpeg_setup
    from app.config import resolve_ffmpeg
    from app.errors import AppError
    from ui.brand import mark_pixmap
    from ui.setup_wizard import SetupWizard

    # a fake "official" zip served locally: bin/ffmpeg + bin/ffprobe among other files
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("ffmpeg-master/LICENSE.txt", "x")
        zf.writestr("ffmpeg-master/bin/ffmpeg", "#!/bin/sh\necho fake\n")
        zf.writestr("ffmpeg-master/bin/ffprobe", "#!/bin/sh\necho fake\n")
        zf.writestr("ffmpeg-master/doc/readme.txt", "x")
    t3.FILES["/ff.zip"] = (buf.getvalue(), "application/zip", 0)
    t3.FILES["/bad.zip"] = (b"not a zip file at all", "application/zip", 0)
    seen: list[tuple[int, int]] = []
    dest = WORK / "ffdest"
    path = ffmpeg_setup.install_ffmpeg(lambda d, t: seen.append((d, t)), None, f"{t3.ROOT}/ff.zip", dest)
    assert path == dest / "ffmpeg" and path.is_file() and (dest / "ffprobe").is_file()
    assert not (dest / "LICENSE.txt").exists() and seen and seen[-1][0] == seen[-1][1] > 0
    for bad, why in ((f"{t3.ROOT}/bad.zip", "incomplete"), (f"{t3.ROOT}/missing.zip", "download")):
        try:
            ffmpeg_setup.install_ffmpeg(None, None, bad, WORK / "ffbad")
            raise AssertionError("must fail")
        except AppError as exc:
            assert why in exc.message.lower() or "couldn't" in exc.message.lower(), exc.message
    try:
        ffmpeg_setup.install_ffmpeg(None, lambda: True, f"{t3.ROOT}/ff.zip", WORK / "ffcancel")
        raise AssertionError("must cancel")
    except ffmpeg_setup.Cancelled:
        pass
    assert not list(WORK.glob("qd_ffmpeg_*")), "temporary files are cleaned up"
    print("FFmpeg installer OK (unpack, progress, bad file, offline, cancel)")

    # wizard
    ffmpeg_setup.SUPPORTED = True
    ffmpeg_setup.FFMPEG_URL = f"{t3.ROOT}/ff.zip"
    ffmpeg_setup.FFMPEG_DIR = WORK / "wiz_ff"
    s = Settings()
    for k, v in (("setup_done", False), ("ffmpeg_path", "/nope/ffmpeg"), ("theme", "dark")):
        s.set(k, v)
    wiz = SetupWizard(s)
    wiz.show()
    assert wiz.stack.count() == 5 and wiz.stack.currentIndex() == 0 and not wiz.back_btn.isVisibleTo(wiz)
    wiz.next_btn.click()
    wiz.folder_edit.setText("x")
    wiz._folder = str(WORK / "wiz_dl")
    wiz.next_btn.click()
    wiz.theme_combo.setCurrentText("Light")
    wiz.quality_combo.setCurrentText("720p")
    wiz.audio_combo.setCurrentText("M4A")
    wiz.next_btn.click()
    assert wiz.stack.currentIndex() == 3 and "wasn't found" in wiz.ff_status.text() and wiz.ff_download.isVisibleTo(wiz)
    s.set("ffmpeg_path", "")          # (the test box has no configured path)
    wiz._refresh_ffmpeg()
    if resolve_ffmpeg(""):             # this machine has FFmpeg on PATH: pretend it hasn't
        import app.config as cfg
        cfg_resolve = cfg.resolve_ffmpeg
        import ui.setup_wizard as sw
        sw.resolve_ffmpeg = lambda configured="": None if not (ffmpeg_setup.FFMPEG_DIR / "ffmpeg").exists() else ffmpeg_setup.FFMPEG_DIR / "ffmpeg"
        wiz._refresh_ffmpeg()
    wiz.ff_download.click()
    assert not wiz.next_btn.isEnabled(), "can't move on while downloading"
    pump(app, lambda: not wiz._installing)
    assert (ffmpeg_setup.FFMPEG_DIR / "ffmpeg").is_file() and "ready" in wiz.ff_status.text(), wiz.ff_status.text()
    assert wiz.next_btn.isEnabled()
    wiz.next_btn.click()
    wiz.toggles["close_to_tray"].setChecked(True)
    wiz.toggles["clipboard_detection"].setChecked(False)
    assert wiz.next_btn.text() == "Finish"
    wiz.next_btn.click()
    assert wiz.result() == 1
    assert s.get("setup_done") and s.get("download_dir") == str(WORK / "wiz_dl") and (WORK / "wiz_dl").is_dir()
    assert (s.theme, s.get("video_quality"), s.get("audio_format")) == ("light", "720p", "M4A")
    assert s.get("close_to_tray") is True and s.get("clipboard_detection") is False
    print("setup wizard OK (folder, look, FFmpeg download, switches, saved)")

    # skipping and the X both mark setup as done and keep the old theme
    from ui.styles import current_theme
    for how in ("skip", "close"):
        s.set("setup_done", False)
        s.set("theme", "dark")
        w2 = SetupWizard(s)
        w2.show()
        w2.go(2)
        w2.theme_combo.setCurrentText("Light")
        (w2.skip_btn.click if how == "skip" else w2.close)()
        assert s.get("setup_done") and s.theme == "dark" and current_theme() == "dark", how
    print("skip / close leave settings alone OK")

    pm = mark_pixmap(64, ratio=1.0).toImage()
    assert pm.pixelColor(32, 2).alpha() == 0 or pm.pixelColor(32, 8).alpha() > 200
    assert pm.pixelColor(2, 2).alpha() < 255, "rounded corner is transparent"
    for f in ("assets/icon.png", "assets/icon.ico", "installer/wizard.bmp", "installer/wizard_small.bmp", "docs/logo.png"):
        assert (Path(__file__).resolve().parent.parent / f).stat().st_size > 1000, f
    print("brand files present OK")


def main() -> None:
    global BASE
    t3.make_media()
    big = WORK / "big.mp4"
    make_clip(big, seconds=90)
    DATA["expiring"] = big.read_bytes()
    assert len(DATA["expiring"]) > 400_000, len(DATA["expiring"])
    clip = WORK / "dead.mp4"
    make_clip(clip, seconds=10)
    DATA["dead"] = clip.read_bytes()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    BASE = f"http://127.0.0.1:{server.server_address[1]}"
    t3.ROOT = BASE
    t3.start_server  # (own server above; the helper one is only needed for /locked.mp4)
    t3.ROOT = t3.start_server()
    yt_dlp.YoutubeDL.extract_info = _patched
    app = QApplication.instance() or QApplication([])
    test_recover_engine()
    test_link_refresh()
    test_manager_and_ui(app)
    test_wizard_and_ffmpeg(app)
    print("ALL OK")
    sys.stdout.flush()
    os._exit(0)   # skip interpreter teardown: the suite drops windows and threads on purpose


if __name__ == "__main__":
    main()
