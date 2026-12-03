"""Phase 11: phone remote (server, security, file serving, settings card, QR code, the web page itself)."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_phase3 as t3  # noqa: E402

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.config import APP_VERSION, Settings  # noqa: E402
from app.history import HistoryDB  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402

ROOT_DIR = Path(__file__).resolve().parent.parent
WORK = t3.WORK / "p11"
WORK.mkdir(exist_ok=True)
POOL = ThreadPoolExecutor(8)
APP: QApplication
BASE = ""
TOKEN = ""


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def http(method: str, path: str, body: object = None, token: str | None = None, headers: dict | None = None,
         raw: bytes | None = None, base: str | None = None, timeout: float = 60.0):
    """Do a request on a helper thread while the Qt loop keeps running (the server calls into it)."""
    def work():
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        r = urllib.request.Request((base or BASE) + path, data=data, method=method, headers=headers or {})
        if token is not None:
            r.add_header("X-Token", token)
        if data is not None:
            r.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(r, timeout=timeout) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, dict(exc.headers), exc.read()
    fut = POOL.submit(work)
    t3.pump(APP, fut.done, timeout + 5)
    return fut.result()


def jget(path: str, token: str | None = None):
    st, _h, b = http("GET", path, token=TOKEN if token is None else token)
    return st, (json.loads(b) if b else {})


def state():
    return jget("/api/state")[1]


def job_of(job_id: int):
    return next((j for j in state()["jobs"] if j["id"] == job_id), None)


def wait_job(job_id: int, pred, timeout: float = 40.0):
    t3.pump(APP, lambda: (lambda j: bool(j) and pred(j))(job_of(job_id)), timeout)
    return job_of(job_id)


def test_static_and_auth() -> None:
    st, h, b = http("GET", "/")
    assert st == 200 and b"Quanttum" in b and h["Content-Type"].startswith("text/html")
    st, h, b = http("GET", "/manifest.webmanifest")
    man = json.loads(b)
    assert st == 200 and man["display"] == "standalone" and "manifest" in h["Content-Type"]
    for icon in man["icons"]:
        s2, h2, b2 = http("GET", icon["src"])
        assert s2 == 200 and h2["Content-Type"] == "image/png" and b2[:4] == b"\x89PNG", icon
    st, h, b = http("GET", "/sw.js")
    assert st == 200 and "javascript" in h["Content-Type"] and h["Service-Worker-Allowed"] == "/"
    for bad in ("/../app/config.py", "/%2e%2e/app/config.py", "/..%2fapp%2fconfig.py", "/icons/../../app/config.py",
                "/nothing.html", "/app.py"):
        s, _h, body = http("GET", bad)
        assert s == 404 and b"APP_VERSION" not in body, (bad, s)
    print("static page, manifest, icons, no path traversal OK")

    assert http("GET", "/api/state")[0] == 401
    assert http("GET", "/api/state", token="wrong")[0] == 401
    assert http("GET", "/api/state", token="")[0] == 401
    assert http("POST", "/api/add", {"url": "http://x.example/a"}, token="wrong")[0] == 401
    assert http("POST", "/api/job/1/pause", {})[0] == 401
    assert http("GET", "/api/file/1/0")[0] == 401
    assert http("GET", f"/api/state?t={TOKEN}")[0] == 200 and http("GET", "/api/state", token=TOKEN)[0] == 200
    st, h, b = http("GET", "/api/state", token=TOKEN)
    assert h["Cache-Control"] == "no-store" and h["X-Content-Type-Options"] == "nosniff"
    data = json.loads(b)
    assert data["jobs"] == [] and data["app"] and data["version"] == APP_VERSION and "queue_running" in data
    print("token required everywhere, wrong/empty token refused OK")


def test_add_and_files(win: MainWindow) -> int:
    for body, want in (({"url": ""}, 400), ({"url": "ftp://x.example/a"}, 400), ({"url": "not a link"}, 400),
                       ({"url": "http://x/" + "a" * 2100}, 400)):
        assert http("POST", "/api/add", body, token=TOKEN)[0] == want, body
    assert http("POST", "/api/add", raw=b"{not json", token=TOKEN)[0] == 400
    assert http("POST", "/api/add", raw=b"[1,2]", token=TOKEN)[0] == 400
    assert http("POST", "/api/add", raw=b"{" + b" " * 20000 + b"}", token=TOKEN)[0] == 413
    st, _h, b = http("POST", "/api/add", {"url": "http://127.0.0.1:9/missing.mp4"}, token=TOKEN)
    assert st == 422 and json.loads(b)["error"], (st, b)
    print("input validation and friendly errors OK")

    st, _h, b = http("POST", "/api/add", {"url": f"{t3.ROOT}/page.html", "mode": "video"}, token=TOKEN)
    assert st == 200, b
    added = json.loads(b)
    assert added["title"].startswith("Test Clip")
    job = wait_job(added["id"], lambda j: j["state"] == "completed")
    assert job["files"] and job["files"][0]["name"].endswith(".mp4") and job["files"][0]["size"] > 1000, job
    f = job["files"][0]
    disk = Path(win.manager.job(added["id"]).files[0])
    assert disk.parent == Path(win.settings.download_dir), "downloads go to the folder chosen on the computer"
    whole = disk.read_bytes()

    st, h, b = http("GET", f"/api/file/{added['id']}/0?t={TOKEN}")
    assert st == 200 and b == whole and h["Content-Type"] == "video/mp4" and h["Accept-Ranges"] == "bytes"
    assert h["Content-Disposition"].startswith("inline"), h
    st, h, b = http("GET", f"/api/file/{added['id']}/0?t={TOKEN}&dl=1")
    assert h["Content-Disposition"].startswith("attachment") and "filename*=UTF-8''" in h["Content-Disposition"]
    st, h, b = http("GET", f"/api/file/{added['id']}/0", headers={"Range": "bytes=10-109"}, token=TOKEN)
    assert st == 206 and b == whole[10:110] and h["Content-Range"] == f"bytes 10-109/{len(whole)}"
    st, h, b = http("GET", f"/api/file/{added['id']}/0", headers={"Range": "bytes=-50"}, token=TOKEN)
    assert st == 206 and b == whole[-50:]
    st, h, b = http("GET", f"/api/file/{added['id']}/0", headers={"Range": f"bytes={len(whole) - 20}-"}, token=TOKEN)
    assert st == 206 and b == whole[-20:]
    st, h, _b = http("GET", f"/api/file/{added['id']}/0", headers={"Range": "bytes=99999999-"}, token=TOKEN)
    assert st == 416
    assert http("GET", f"/api/file/{added['id']}/7", token=TOKEN)[0] == 404
    assert http("GET", "/api/file/999/0", token=TOKEN)[0] == 404
    assert http("GET", f"/api/file/{added['id']}/-1", token=TOKEN)[0] == 404
    assert f["size"] == len(whole)
    print("add link -> downloads on the computer -> save/play with Range, 416, 404 OK")

    # audio mode makes an audio file
    st, _h, b = http("POST", "/api/add", {"url": f"{t3.ROOT}/page.html", "mode": "audio"}, token=TOKEN)
    assert st == 200, b
    a = wait_job(json.loads(b)["id"], lambda j: j["state"] in ("completed", "failed"))
    assert a["state"] == "completed" and a["files"][0]["name"].endswith(".mp3") and a["kind"] == "audio", a
    st, h, _b = http("GET", f"/api/file/{a['id']}/0?t={TOKEN}")
    assert h["Content-Type"] in ("audio/mpeg", "audio/mp3"), h["Content-Type"]
    print("audio mode OK")
    return added["id"]


def test_actions(win: MainWindow, done_id: int) -> None:
    st, _h, b = http("POST", "/api/add", {"url": f"{t3.ROOT}/slow1.mp4"}, token=TOKEN)
    assert st == 200, b
    jid = json.loads(b)["id"]
    wait_job(jid, lambda j: j["state"] == "active" and j["percent"] > 0)
    assert http("POST", f"/api/job/{jid}/pause", {}, token=TOKEN)[0] == 200
    j = wait_job(jid, lambda j: j["state"] == "paused")
    assert "Paused" or j
    assert http("POST", f"/api/job/{jid}/resume", {}, token=TOKEN)[0] == 200
    wait_job(jid, lambda j: j["state"] in ("active", "queued"))
    assert http("POST", f"/api/job/{jid}/cancel", {}, token=TOKEN)[0] == 200
    wait_job(jid, lambda j: j["state"] == "cancelled")
    assert http("POST", f"/api/job/{jid}/remove", {}, token=TOKEN)[0] == 200
    assert job_of(jid) is None
    assert http("POST", "/api/job/9999/pause", {}, token=TOKEN)[0] == 404
    assert http("POST", f"/api/job/{done_id}/format_disk", {}, token=TOKEN)[0] == 404, "only whitelisted actions"
    assert http("POST", f"/api/job/{done_id}/shutdown", {}, token=TOKEN)[0] == 404
    assert http("POST", "/api/queue/stop", {}, token=TOKEN)[0] == 200 and state()["queue_running"] is False
    assert http("POST", "/api/queue/start", {}, token=TOKEN)[0] == 200 and state()["queue_running"] is True
    assert http("POST", f"/api/job/{done_id}/remove", {}, token=TOKEN)[0] == 200
    print("pause / resume / cancel / remove / queue controls, unknown actions refused OK")


def test_card_qr_and_lifecycle(win: MainWindow) -> None:
    global TOKEN
    from ui.remote_card import qr_pixmap
    card = win.stack.widget(4).remote_card
    link = win.remote.links()[0]
    assert TOKEN in link and card.pair.isVisibleTo(card) and card.link.text().startswith(link)
    assert not card.qr.pixmap().isNull()
    QApplication.clipboard().setText("")
    card.copy_btn.click()
    assert QApplication.clipboard().text() == link
    try:
        import cv2
        import numpy as np
        img = qr_pixmap(link, 300).toImage().convertToFormat(__import__("PySide6.QtGui", fromlist=["QImage"]).QImage.Format.Format_Grayscale8)
        arr = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())[:, :img.width()]
        assert cv2.QRCodeDetector().detectAndDecode(arr.copy())[0] == link, "the on-screen QR code must decode"
        print("on-screen QR code decodes to the pairing link OK")
    except ImportError:
        print("(OpenCV not installed: QR decode check skipped)")

    # new code disconnects the old one
    old = TOKEN
    card.reset_btn.click()
    TOKEN = win.remote.server.token
    assert TOKEN != old and http("GET", "/api/state", token=old)[0] == 401 and http("GET", "/api/state", token=TOKEN)[0] == 200
    assert win.settings.get("remote_token") == TOKEN
    print("new code disconnects old phones OK")

    # switch off: nothing listens any more
    card.toggle.setChecked(False)
    APP.processEvents()
    assert not win.remote.running and not card.pair.isVisibleTo(card) and "Off" in card.status.text()
    try:
        socket.create_connection(("127.0.0.1", win.remote.port), timeout=2).close()
        raise AssertionError("port should be closed")
    except OSError:
        pass
    # port already used: friendly message, app keeps working
    with socket.socket() as blocker:
        blocker.bind(("0.0.0.0", 0))
        blocker.listen()
        port = blocker.getsockname()[1]
        win.settings.set("remote_port", port)
        card.toggle.setChecked(True)
        APP.processEvents()
        assert not win.remote.running and "already in use" in card.status.text(), card.status.text()
    print("switch off closes the port; busy port gives a clear message OK")


def main() -> None:
    global APP, BASE, TOKEN
    t3.make_media()
    t3.ROOT = t3.start_server()
    APP = QApplication.instance() or QApplication([])
    s = Settings()
    s.set("download_dir", str(WORK / "dl"))
    s.set("remote_enabled", False)
    port = free_port()
    s.set("remote_port", port)
    win = MainWindow(s, HistoryDB(WORK / "h.db"))
    win.resize(1100, 900)
    win.show()
    assert not win.remote.running, "off by default"
    win.remote.set_enabled(True)
    assert win.remote.running and win.remote.server.port == port
    BASE, TOKEN = f"http://127.0.0.1:{port}", win.remote.server.token
    assert len(TOKEN) >= 20

    test_static_and_auth()

    # the page itself in a phone-sized browser (own process so the Qt loop keeps serving it)
    shots = os.environ.get("PHONE_SHOTS", "")
    if shots:
        Path(shots).mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([sys.executable, str(Path(__file__).parent / "phone_ui_check.py"), BASE, TOKEN,
                             f"{t3.ROOT}/page.html", shots], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    t3.pump(APP, lambda: proc.poll() is not None, 180)
    out = proc.stdout.read()
    assert proc.returncode == 0 and "PHONE UI OK" in out, out[-3000:]
    print("phone page in headless Chromium OK (pair link, add, progress, finish, save link, errors, offline, 401)")
    done = test_add_and_files(win)
    # the browser run removed its job; make sure the earlier one is still handled
    test_actions(win, done)
    test_card_qr_and_lifecycle(win)
    print("ALL OK")
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
