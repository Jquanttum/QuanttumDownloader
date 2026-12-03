# Phone remote (Android and iPhone)

Quanttum Downloader can be controlled from your phone. The downloads still run on your computer: the phone is a
remote control, and a place to **save or play** a finished file.

## Set it up (2 minutes)
1. On the computer open **Settings → Phone remote** and switch it on. Windows may ask to allow network access:
   choose **Private networks**.
2. Make sure the phone is on the **same Wi-Fi** as the computer.
3. Scan the code with your phone's camera and open the link. The page opens already connected.
4. Optional: put it on your home screen.
   - **iPhone:** Safari → Share → **Add to Home Screen**.
   - **Android:** Chrome menu → **Add to Home screen** (or **Install app** if Chrome offers it).

## What you can do
- Paste a link and choose **Video** or **Audio**. It is added and downloaded on the computer, using the quality and
  folder from the computer's Settings.
- Watch progress, **pause, resume, cancel, retry** (this fetches a fresh link), **recover** what an unfinished
  download already saved, and remove entries.
- **Save** a finished file to the phone, or **Play** it in the phone's player (it streams from the computer).

Playlists are added on the computer, where you can choose which videos you want.

## Good to know
- The computer has to be **on, with Quanttum Downloader running** (turn on *Keep running in the tray* in Settings so
  closing the window doesn't stop it).
- **Keep it private.** Anyone who has the code can control your downloads. **New code** in Settings disconnects every
  phone. Use it on a network you trust, and never forward the port on your router to the internet.
- The link uses plain `http://` on your local network. That is fine at home. Chrome only offers the full
  *Install app* button on `https://` addresses; on plain `http://` you still get the home-screen shortcut and
  everything works. For `https://` away from home, a private network tool such as Tailscale (with its HTTPS option)
  in front of the port is the safe way.
- On iPhone, *Save* puts the file in **Files**. To get a video into Photos, tap **Play**, then Share → **Save Video**.
- The default port is 8765; change it in Settings if another program uses it.

## For developers
`app/remote_server.py` is a standard-library HTTP server (no extra packages). `web/` is the page (plain HTML, CSS and
JavaScript, a manifest and a service worker). `tests/test_phase11.py` tests the API, security and file serving and drives
the page in a headless phone-sized Chromium (`tests/phone_ui_check.py`).
