"""Drives the phone page in a real (headless) Chromium with a phone viewport.

Run by test_phase11.py in a separate process, because the desktop app's Qt loop has to keep running meanwhile.
    python tests/phone_ui_check.py <base url> <token> <video page url> <screenshot dir or ''>
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

base, token, video_url, shots = sys.argv[1:5]
shots_dir = Path(shots) if shots else None


def shot(page, name):
    if shots_dir:
        page.screenshot(path=str(shots_dir / name))


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                              has_touch=True, color_scheme="dark")
    errors = []
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))

    # 1. not paired yet: explains how to connect, no add form
    page.goto(base + "/")
    expect(page.locator("#pair")).to_be_visible()
    expect(page.locator("#add")).to_be_hidden()
    shot(page, "phone-unpaired.png")

    # 2. the pairing link stores the token and cleans the address bar
    page.goto(f"{base}/?t={token}")
    expect(page.locator("#add")).to_be_visible()
    expect(page.locator("#dot")).to_have_class("dot on")
    assert "t=" not in page.url, page.url
    assert page.evaluate("localStorage.getItem('qd_token')") == token
    expect(page.locator("#empty")).to_be_visible()
    shot(page, "phone-empty.png")

    # 3. add a link; it shows up, progresses, finishes, and offers Save / Play
    page.fill("#url", video_url)
    page.click("#addBtn")
    job = page.locator(".job").first
    expect(job).to_contain_text("Test Clip", timeout=30000)
    expect(job.locator(".status")).to_contain_text("Finished", timeout=40000)
    save = job.locator("a", has_text="Save")
    href = save.get_attribute("href")
    assert "/api/file/" in href and "dl=1" in href, href
    shot(page, "phone-finished.png")

    # 4. a bad link shows the message and keeps the text
    page.fill("#url", "http://127.0.0.1:9/nothing-here.mp4")
    page.click("#addBtn")
    expect(page.locator("#addMsg")).to_have_class("msg bad", timeout=30000)
    shot(page, "phone-error.png")

    # 5. installable web app: manifest, service worker, and the page still opens with the computer unreachable
    page.evaluate("navigator.serviceWorker.ready.then(() => true)")
    cached = page.evaluate("caches.keys().then(k => k.length)")
    assert cached >= 1, "service worker should have cached the page"
    manifest = json.loads(page.evaluate("fetch('/manifest.webmanifest').then(r => r.text())"))
    assert manifest["display"] == "standalone" and any(i["purpose"] == "maskable" for i in manifest["icons"])
    ctx.set_offline(True)
    page.reload()
    expect(page.locator("#banner")).to_contain_text("Can't reach your computer", timeout=10000)
    expect(page.locator("#dot")).to_have_class("dot off")
    shot(page, "phone-offline.png")
    ctx.set_offline(False)

    # 6. remove the finished job
    expect(page.locator(".job").first).to_be_visible(timeout=10000)
    page.locator(".job").first.locator("button", has_text="Remove").click()
    expect(page.locator(".job")).to_have_count(0, timeout=10000)

    # 7. a phone whose code was reset is told so, and falls back to the connect screen
    page.evaluate("localStorage.setItem('qd_token', 'old-token')")
    page.reload()
    expect(page.locator("#banner")).to_contain_text("no longer connected", timeout=10000)
    expect(page.locator("#pair")).to_be_visible()

    # light theme sanity
    ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="light")
    p2 = ctx2.new_page()
    p2.goto(f"{base}/?t={token}")
    expect(p2.locator("#add")).to_be_visible()
    shot(p2, "phone-light.png")
    assert not errors, errors
    browser.close()
print("PHONE UI OK")
