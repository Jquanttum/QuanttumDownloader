# Quanttum for Android

A real, native Android app. It runs **yt-dlp and FFmpeg on the phone itself**, so it works
without your PC, your Wi-Fi, or any server.

## What it does
- Paste a link, or use **Share → Quanttum** from the browser or any app.
- Shows the title, thumbnail and length, then downloads **video (Best/1080p/720p/480p/360p)** or **audio (MP3/M4A)**.
- Runs in the background with a progress notification; up to 2 downloads at once.
- **Pause / Resume / Cancel / Retry** (partial data is kept, so resuming continues where it stopped).
- Expired links are refreshed automatically (up to 3 times) when a download dies part-way.
- Finished files land in **Downloads/Quanttum** (visible in the Files and Gallery apps). No storage permission needed.
- **Menu → Update yt-dlp** keeps sites working when they change.

Needs Android 10 or newer.

## Getting the app
The APK is built by GitHub, not by hand:
1. Push this repo. Open **Actions → Android APK** (or run it with *Run workflow*).
2. When it finishes, download the **Quanttum-Android-APK** artifact and unzip it.
3. Copy the `.apk` to your phone (use `app-arm64-v8a-release.apk` for almost every phone made since 2016; `app-universal-release.apk` works on all).
4. Open it and allow "install unknown apps" for your file manager when asked.

To build it yourself: install Android Studio, open the `android/` folder, press Run.

## Honest notes
- First version, built without being able to compile it where it was written. If the first
  GitHub build shows a compile error, paste the log and it gets fixed.
- First launch unpacks Python and FFmpeg, so it takes a few seconds.
- The app is signed with a debug key (fine for installing yourself; Play Store needs a real key).
- Sites that demand a login or detect bots (YouTube sometimes does) can fail. Try *Update yt-dlp*.
- Only download what you have the right to download.
- It uses the open-source library `youtubedl-android` (Apache-2.0), which bundles yt-dlp (Unlicense) and FFmpeg (LGPL/GPL).
