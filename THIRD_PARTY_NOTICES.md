# Third-party software

Quanttum Downloader is released under the MIT licence (see `LICENSE`). It is built on these open-source projects,
each under its own licence:

| Project | Used for | Licence |
|---|---|---|
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | finding and downloading media | The Unlicense |
| [Qt for Python (PySide6)](https://doc.qt.io/qtforpython-6/) | the user interface | LGPL v3 |
| [FFmpeg](https://ffmpeg.org/) | joining, converting, trimming (not bundled; installed separately or downloaded by the setup step) | LGPL v2.1+ / GPL v2+ depending on the build |
| [PyInstaller](https://pyinstaller.org/) | packaging the Windows app | GPL v2+ with a linking exception for the packaged program |

The Windows installer is built with [Inno Setup](https://jrsoftware.org/isinfo.php).
