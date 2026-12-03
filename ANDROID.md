# Quanttum for Android

A real, native Android app. It runs **yt-dlp and FFmpeg on the phone itself**, so it works
without your PC, your Wi-Fi network, or any server. Needs Android 10 or newer.

## What it does
- Paste a link, or use **Share → Quanttum** from the browser or any app.
- **Single videos** (title, thumbnail, length) and **playlists / channels** (tick the videos you want, up to 200).
- Video **Best / 1080p / 720p / 480p / 360p**, or audio **MP3 / M4A**. H.264 + AAC is preferred so files play everywhere.
- Background downloads with a progress notification and a "finished" notification.
- **Pause / Resume / Cancel / Retry**; partial data is kept so resuming continues where it stopped.
- Expired links are refreshed automatically (up to 3 times) when a download dies part-way.
- **Save partial**: if a download fails or is paused, copy what was downloaded so far into Downloads (works best for single-file downloads; may not play in every app).
- **Open** and **Share** finished files. Saved in **Downloads/Quanttum** (no storage permission needed).
- **Settings**: default quality, 1–3 downloads at once, Wi-Fi only, embed subtitles, weekly yt-dlp auto-update.
- First-run walkthrough, splash screen, duplicate-link detection, "Update yt-dlp now" in the menu.

## Getting the app
**Releases (easiest):** tag a commit `android-v0.2.0` (or run *Actions → Android release* by hand and type the tag).
GitHub then builds the app and attaches the APKs to a Release you can download from the Releases page:
- `...-arm64-v8a.apk` — almost every phone since 2016
- `...-armeabi-v7a.apk` — older 32-bit phones
- `...-x86_64.apk` — emulators and Chromebooks

**Every push:** *Actions → Android APK* builds the same files into a downloadable artifact.

Open the APK on the phone and allow "install unknown apps" when asked.
To build it yourself: install Android Studio, open the `android/` folder, press Run.

## Honest notes
- Written without being able to compile it in the sandbox. Version 0.1 built fine on GitHub; if this version shows a
  compile error in the build log, paste it and it gets fixed.
- Playlist listing and "Save partial" are new and have not been tried on a real phone yet.
- The app is signed with a debug key (fine for installing yourself; the Play Store needs a real key).
- Sites that demand a login or detect bots (YouTube sometimes does) can fail. Try *Update yt-dlp now*.
- Only download what you have the right to download.
- Built on `youtubedl-android` (Apache-2.0), which bundles yt-dlp (Unlicense) and FFmpeg (LGPL/GPL).

## Signing key (for clean updates)
Releases are signed with a private key stored as GitHub secrets (`ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`,
`ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`). With them set, every release is signed with the same key, so each new version
installs over the old one. Without them the build falls back to the debug key. Keep a backup of the `.jks` file and its
password: if you lose them, future updates cannot install over existing copies. Switching from the debug key to this key
once requires uninstalling the older build first (Android refuses a different signature); the app's downloads in
Downloads/Quanttum are kept.
