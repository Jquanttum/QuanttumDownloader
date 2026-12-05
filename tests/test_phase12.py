"""Phase 12: YouTube needs a JavaScript engine (yt-dlp 2025.11+). Finds or downloads one and passes it to yt-dlp."""
from __future__ import annotations

import os
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(tempfile.mkdtemp(prefix="qd12_"))
os.environ.setdefault("QUANTTUM_HOME", str(ROOT / "home"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import errors, js_runtime  # noqa: E402


def test_options_and_lookup() -> None:
    js_runtime.DENO_DIR = ROOT / "deno-empty"
    saved_path = os.environ.get("PATH", "")
    os.environ["PATH"] = str(ROOT / "nothing-here")           # no deno/node/bun on PATH
    try:
        assert js_runtime.find_runtime() is None
        opts = js_runtime.ydl_options()
        assert opts["remote_components"] == ["ejs:github"] and "js_runtimes" not in opts
        # our own copy wins
        js_runtime.DENO_DIR.mkdir(parents=True)
        exe = js_runtime.DENO_DIR / js_runtime._EXE
        exe.write_bytes(b"x")
        name, path = js_runtime.find_runtime()
        assert name == "deno" and path == str(exe)
        assert js_runtime.ydl_options()["js_runtimes"] == {"deno": {"path": str(exe)}}
        exe.unlink()
        # a runtime on PATH is used when we have none of our own
        fake = ROOT / "bin"
        fake.mkdir()
        node = fake / ("node.exe" if os.name == "nt" else "node")
        node.write_bytes(b"x")
        node.chmod(0o755)
        os.environ["PATH"] = str(fake)
        assert js_runtime.find_runtime()[0] == "node"
    finally:
        os.environ["PATH"] = saved_path
    print("lookup order and options OK")


def test_yt_dlp_accepts_options() -> None:
    import yt_dlp
    opts = {"quiet": True, "js_runtimes": {"deno": {"path": str(ROOT / "deno.exe")}}, "remote_components": ["ejs:github"]}
    with yt_dlp.YoutubeDL(opts) as ydl:
        assert ydl.params["js_runtimes"]["deno"]["path"].endswith("deno.exe")
    print("yt-dlp accepts js_runtimes / remote_components OK")


def test_install_from_zip() -> None:
    archive = ROOT / "deno.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("deno.exe" if os.name == "nt" else "deno", b"fake deno binary")
    dest = ROOT / "installed"
    seen: list[tuple[int, int]] = []
    exe = js_runtime.install_deno(lambda d, t: seen.append((d, t)), None, url=archive.as_uri(), dest=dest)
    assert exe.is_file() and exe.read_bytes() == b"fake deno binary" and seen
    # cancelling leaves nothing behind
    try:
        js_runtime.install_deno(None, lambda: True, url=archive.as_uri(), dest=ROOT / "cancelled")
        raise AssertionError("expected Cancelled")
    except js_runtime.Cancelled:
        pass
    assert not (ROOT / "cancelled").exists()
    # a bad download gives a friendly error, not a traceback
    bad = ROOT / "bad.zip"
    bad.write_bytes(b"not a zip")
    try:
        js_runtime.install_deno(None, None, url=bad.as_uri(), dest=ROOT / "bad")
        raise AssertionError("expected AppError")
    except errors.AppError as exc:
        assert "incomplete" in exc.message
    empty = ROOT / "empty.zip"
    with zipfile.ZipFile(empty, "w") as zf:
        zf.writestr("readme.txt", "hi")
    try:
        js_runtime.install_deno(None, None, url=empty.as_uri(), dest=ROOT / "empty")
        raise AssertionError("expected AppError")
    except errors.AppError as exc:
        assert "doesn't contain" in exc.message
    print("install, cancel and bad downloads OK")


def test_friendly_errors() -> None:
    msg = errors.friendly_message(Exception("WARNING: [youtube] No supported JavaScript runtime could be found. "
                                            "ERROR: [youtube] Sign in to confirm you're not a bot"))
    assert "Deno" in msg and "sign-in cookies" not in msg.lower(), msg
    assert "sign in" in errors.friendly_message(Exception("Sign in to confirm you're not a bot")).lower()
    print("friendly error OK")


def test_options_reach_yt_dlp_calls() -> None:
    from app import media_info
    from app.downloader import DownloadRequest, build_options, _Tracker, CancelToken
    import inspect
    assert "js_runtime.ydl_options()" in inspect.getsource(media_info.analyse_url)
    req = DownloadRequest(url="https://example.com/v", title="t", output_dir=str(ROOT / "out"))
    opts, _ = build_options(req, "", _Tracker(lambda p: None, CancelToken()))
    assert opts["remote_components"] == ["ejs:github"]
    print("options reach analyse and download OK")


def _fake_extract(failures, record):
    """Replacement for YoutubeDL.extract_info: fail with each message in ``failures``, then return a tiny result."""
    import yt_dlp
    state = {"n": 0}

    def fake(self, url, download=True, *a, **k):
        clients = (self.params.get("extractor_args") or {}).get("youtube", {}).get("player_client")
        record.append(clients)
        state["n"] += 1
        if state["n"] <= len(failures):
            raise yt_dlp.utils.DownloadError(failures[state["n"] - 1])
        return {"id": "abc", "title": "T", "extractor": "youtube", "extractor_key": "Youtube", "webpage_url": url,
                "duration": 5, "formats": [], "_type": "video"}
    return fake


def test_client_fallback() -> None:
    import yt_dlp
    from app import media_info, youtube_fallback as yf
    assert yf.is_youtube("https://www.youtube.com/watch?v=1") and yf.is_youtube("https://youtu.be/x")
    assert not yf.is_youtube("https://www.tiktok.com/@a/video/1") and not yf.is_youtube("https://notyoutube.com/a")
    assert yf.should_retry(Exception("ERROR: Sign in to confirm you're not a bot"))
    assert not yf.should_retry(Exception("ERROR: Private video. Sign in if you've been granted access"))
    assert not yf.should_retry(errors.AppError("x"))
    opts = yf.with_client({"quiet": True, "extractor_args": {"youtube": {"lang": ["en"]}, "other": {"a": ["b"]}}}, ("tv",))
    assert opts["extractor_args"]["youtube"] == {"lang": ["en"], "player_client": ["tv"]} and opts["extractor_args"]["other"] == {"a": ["b"]}
    assert yf.with_client({"quiet": True}, None) == {"quiet": True}

    original = yt_dlp.YoutubeDL.extract_info
    try:
        # analyse: two refusals, third client works
        seen: list = []
        yt_dlp.YoutubeDL.extract_info = _fake_extract(["Sign in to confirm you're not a bot"] * 2, seen)
        info = media_info.analyse_url("https://www.youtube.com/watch?v=abc")
        assert info.title == "T" and seen == [None, ["tv"], ["web_embedded"]], seen
        # a failure no other client can fix stops at once
        seen = []
        yt_dlp.YoutubeDL.extract_info = _fake_extract(["Private video"] * 5, seen)
        try:
            media_info.analyse_url("https://www.youtube.com/watch?v=abc")
            raise AssertionError("expected an error")
        except yt_dlp.utils.DownloadError:
            pass
        assert seen == [None], seen
        # other sites are never retried with YouTube clients
        seen = []
        yt_dlp.YoutubeDL.extract_info = _fake_extract(["Sign in to confirm you're not a bot"] * 5, seen)
        try:
            media_info.analyse_url("https://www.tiktok.com/@a/video/1")
            raise AssertionError("expected an error")
        except yt_dlp.utils.DownloadError:
            pass
        assert seen == [None], seen
        # all clients refuse: every one is tried once, then the error surfaces
        seen = []
        yt_dlp.YoutubeDL.extract_info = _fake_extract(["Sign in to confirm you're not a bot"] * 9, seen)
        try:
            media_info.analyse_url("https://youtu.be/abc")
            raise AssertionError("expected an error")
        except yt_dlp.utils.DownloadError:
            pass
        assert seen == [None, ["tv"], ["web_embedded"], ["android_vr"]], seen

        # download path: same walk, and the note is added when a later client succeeds
        from app.downloader import DownloadRequest, CancelToken, run_download
        out = ROOT / "dl"
        out.mkdir(exist_ok=True)
        seen = []
        fake = _fake_extract(["HTTP Error 403: Forbidden"], seen)

        def fake_and_file(self, url, download=True, *a, **k):
            res = fake(self, url, download, *a, **k)
            (out / "T.mp4").write_bytes(b"x" * 10)
            res["requested_downloads"] = [{"filepath": str(out / "T.mp4")}]
            return res
        yt_dlp.YoutubeDL.extract_info = fake_and_file
        req = DownloadRequest(url="https://www.youtube.com/watch?v=abc", title="T", output_dir=str(out))
        result = run_download(req, lambda p: None, CancelToken())
        assert seen == [None, ["tv"]], seen
        assert any("another one was used" in n for n in result.notes), result.notes
    finally:
        yt_dlp.YoutubeDL.extract_info = original
    print("YouTube client fallback OK (analyse + download, stops on final errors, never on other sites)")


if __name__ == "__main__":
    test_options_and_lookup()
    test_yt_dlp_accepts_options()
    test_install_from_zip()
    test_friendly_errors()
    test_options_reach_yt_dlp_calls()
    test_client_fallback()
    print("ALL OK")
    sys.stdout.flush()
    os._exit(0)
