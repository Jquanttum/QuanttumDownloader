# Quanttum Downloader — user guide

Quanttum downloads videos and audio you have the right to download. It comes in three forms:

| Where | What | How to get it |
|---|---|---|
| **Windows PC** | Full desktop app (queue, schedule, trim, subtitles, history, recover partial downloads) | Releases page → `QuanttumDownloader-Setup-<version>.exe` |
| **Android phone** | Native app, works alone (Android 10+) | Releases page → `Quanttum-Android-<version>-arm64-v8a.apk` |
| **iPhone** | Phone remote: controls the PC app from the phone | PC app → Settings → Phone remote → scan the QR code |

## Windows
1. Run the Setup file and follow the wizard. The first-run walkthrough offers to download FFmpeg for you.
2. Paste a link, press **Analyse**, choose Video/Audio and quality, then **Download**.
3. Use the queue to pause, resume, retry or reorder. Failed downloads offer **Recover** (keeps the part already downloaded as a playable file).
4. Links that expire part-way are refreshed automatically.

## Android
1. Install the APK (allow "install unknown apps"). Finish the 3-screen walkthrough.
2. Paste a link, or use **Share → Quanttum** from your browser or any app.
3. Tick videos if it is a playlist, pick a quality, press **Download**.
4. Files appear in **Downloads/Quanttum**. Tap **Open** or **Share** on a finished item.
5. **Menu → Settings** sets default quality, Wi-Fi only, subtitles and parallel downloads.
6. If a site stops working, **Menu → Update yt-dlp now**.

## iPhone (or any phone, via your PC)
1. On the PC: Settings → Phone remote → switch on, then scan the QR code with the phone camera (same Wi-Fi).
2. In Safari choose Share → Add to Home Screen. Paste links there; the PC downloads and you can stream or save the file.
3. Away from home? Use Tailscale on both devices (see PHONE.md).

## Troubleshooting
- "Sign in to confirm you're not a bot": update yt-dlp, then retry; some sites need a login that this app does not do.
- Android "App not installed": uninstall the older copy first if it was signed with a different key.
- Nothing downloads on mobile data: check Settings → Wi-Fi only.
- Windows SmartScreen warning: the installer is unsigned; choose More info → Run anyway.
