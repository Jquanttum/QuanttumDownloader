# Getting the Android app to people

Files in this repo that support this: `fastlane/metadata/android/en-US/` (store texts, icon, feature graphic),
`docs/privacy.html` (privacy policy, published at https://jquanttum.github.io/QuanttumDownloader/privacy.html),
`fdroid/com.quanttum.downloader.yml` (draft F-Droid entry), and the release workflow, which now also attaches a Play-format
`.aab` bundle to every Android release.

## Read this first: Google Play and YouTube downloaders
Google Play's developer policy prohibits apps that facilitate unauthorized downloading of streaming content, and video
downloaders are generally not on Play. A rejection, or a removal after approval, can put the whole developer account at risk.
Do not use a Play account you want to keep for other apps. Check the current policy text at
https://support.google.com/googleplay/android-developer/ before paying or submitting. F-Droid and IzzyOnDroid are the normal
homes for open-source downloaders, so do those first.

## A. F-Droid (recommended)
What it needs: open-source licence (MIT, done), source on a public host (done), builds with Gradle from source (done), no
proprietary tracking (none).
1. Fork https://gitlab.com/fdroid/fdroiddata and copy `fdroid/com.quanttum.downloader.yml` to `metadata/com.quanttum.downloader.yml`.
2. Read their inclusion policy and the "Submitting to F-Droid Quick Start Guide" and run their lint (`fdroid lint`, `fdroid build`) if you can; reviewers will tell you what to change.
3. Open a merge request. Expect questions about the bundled yt-dlp/FFmpeg binaries (they come from the open-source `youtubedl-android` library on Maven Central; the same library is used by Seal, which is on F-Droid) and about anti-feature labels (network use).
4. Store texts and images are read automatically from `fastlane/metadata/android/en-US/`. Add **phone screenshots** in `.../images/phoneScreenshots/1.png, 2.png...` (take them on your phone; real screenshots only).
5. F-Droid signs with its own key unless the build is reproducible, so people cannot update from your GitHub APK to the F-Droid one without uninstalling. This is normal.

## B. IzzyOnDroid (fastest)
Serves your own signed APKs straight from GitHub Releases.
1. Open an inclusion request in their repository (https://gitlab.com/IzzyOnDroid/repo, "Requests for inclusion") linking https://github.com/Jquanttum/QuanttumDownloader.
2. Requirements: open source, APKs attached to releases (done), signed by you (done). They may ask for a single APK; if so, publish the arm64 one only or an additional universal one.
3. Updates appear automatically when you publish a new release.

## C. Google Play (only if you accept the risk above)
1. Create a developer account at https://play.google.com/console ($25 one-time, ID verification).
2. New personal accounts must run a **closed test with at least 12 testers opted in for 14 days in a row** before applying for production: https://support.google.com/googleplay/android-developer/answer/14151465. Recruit testers first.
3. Create the app, enable **Play App Signing**, and upload the `.aab` from the latest Release. Your current release key becomes the **upload key**. Keep `keys.zip` safe.
4. Store listing: copy from `fastlane/metadata/android/en-US/` (title, short and full description), upload `images/icon.png` (512 x 512) and `images/featureGraphic.png` (1024 x 500), add at least two real phone screenshots, and set the privacy policy URL to https://jquanttum.github.io/QuanttumDownloader/privacy.html.
5. **Data safety form** (answer from what the app really does): collects no user data; shares no user data; no data sold; data is not required to use the app. (Declare network use as part of normal operation. Re-check this form whenever the app changes.)
6. Content rating questionnaire (answer truthfully; the app lets users download content from the web), Ads: none, Target audience: 18+ is safest for a general downloader.
7. App access: no login needed. Foreground-service declaration: type `dataSync`, used to keep downloads running while the app is in the background.
8. Policy declarations: the downloading behaviour is the part likely to be reviewed. Describe it accurately: a tool that downloads content the user has the right to download; DRM content is not supported.
9. Test, then apply for production when the 14 days are complete. Each release after that: bump `versionCode` in `android/app/build.gradle.kts`, run the Android release workflow, upload the new `.aab`.

## What I could not do for you
Create accounts, take real screenshots, submit forms, or confirm that any store will accept the app. Those steps are yours.
