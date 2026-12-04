<p align="center"><img src="docs/logo.png" width="96" alt="Quanttum logo"></p>

# Quanttum Downloader

A fast, no-nonsense video and audio downloader for **Windows**, **Android** and (via your PC) **iPhone**.
Built on [yt-dlp](https://github.com/yt-dlp/yt-dlp) and FFmpeg, so it works with YouTube and 1000+ other sites.

### Download
| | |
|---|---|
| **Windows** | [Latest installer and portable zip](https://github.com/Jquanttum/QuanttumDownloader/releases) — `QuanttumDownloader-Setup-<version>.exe` |
| **Android** (10+) | [Latest APK](https://github.com/Jquanttum/QuanttumDownloader/releases) — pick `...-arm64-v8a.apk` for almost every phone |
| **iPhone** | Use the *phone remote* built into the Windows app (Settings → Phone remote → scan the QR code) |

Not sure how? Read the [user guide](https://github.com/Jquanttum/QuanttumDownloader/blob/main/USER_GUIDE.md).

## What it does
- **Everything yt-dlp supports**: single videos, playlists, channels. Video up to the best quality, or audio (MP3/M4A/WAV).
- **A real queue**: pause, resume, retry, reorder, schedule, speed limit, saved between sessions.
- **Links that refresh**: if a stream address expires part-way, a fresh one is fetched and the download carries on.
- **Recover partial downloads**: a failed or paused download can be turned into a playable "(partial)" file.
- **Polished extras** (Windows): subtitles, trim to a time range, history, tray icon, themes, sign-in cookies for members-only media.
- **Android app that works on its own**: share a link into it, background downloads, Wi-Fi-only mode, playlists, weekly yt-dlp updates.
- **Private**: no accounts, no telemetry, no server. Everything runs on your own devices.

![Home](docs/home.png) ![Queue](docs/queue.png) ![Settings](docs/settings.png)

<img src="docs/phone-finished.png" width="240"> <img src="docs/phone-connect.png" width="240">

## Install from source (Windows)
Needs Python 3.13+. Double-click `setup_and_run.bat`, or:
```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```
FFmpeg is needed for merging and audio conversion; the first-run setup can download it for you (or `winget install Gyan.FFmpeg`).
To build the exe and installer yourself: run `build_exe.bat` (Inno Setup 6 or 7 optional).

## Project layout
```
main.py          entry point            app/   logic (downloads, queue, history, recovery, phone remote)
ui/              PySide6 pages          web/   the phone-remote web app (PWA)
android/         native Android app     tests/ automated tests (python tests/run_all.py)
installer/       Inno Setup script      docs/  screenshots and the project website
```

## Releases
- **Windows**: *Actions → Windows build → Run workflow* and type a tag such as `v0.4.0` (or push a `v*` tag).
- **Android**: *Actions → Android release → Run workflow* and type a tag such as `android-v0.2.3`.
Both publish the files on the Releases page. Android releases are signed with a key kept in GitHub secrets (see [ANDROID.md](https://github.com/Jquanttum/QuanttumDownloader/blob/main/ANDROID.md)).

## More
[User guide](https://github.com/Jquanttum/QuanttumDownloader/blob/main/USER_GUIDE.md) · [Android app](https://github.com/Jquanttum/QuanttumDownloader/blob/main/ANDROID.md) · [Phone remote](https://github.com/Jquanttum/QuanttumDownloader/blob/main/PHONE.md) · [Windows install notes](https://github.com/Jquanttum/QuanttumDownloader/blob/main/INSTALL_WINDOWS.md) ·
[Changelog](https://github.com/Jquanttum/QuanttumDownloader/blob/main/CHANGELOG.md) · [Third-party notices](https://github.com/Jquanttum/QuanttumDownloader/blob/main/THIRD_PARTY_NOTICES.md)

## Responsible use
Only download content you own, that is in the public domain, or that you have permission to download.
DRM-protected services (Netflix, Spotify, Disney+ …) are not supported. You are responsible for following each site's terms and copyright law.

Licence: MIT.
