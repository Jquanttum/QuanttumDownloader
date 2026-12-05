# PyInstaller spec for Quanttum Downloader.
#   build:  pyinstaller --noconfirm QuanttumDownloader.spec        (or run build_exe.bat)
#   result: dist/QuanttumDownloader/QuanttumDownloader.exe   (folder build: fast start, easy to zip)
# To ship FFmpeg with the app, put ffmpeg.exe and ffprobe.exe in a folder called "ffmpeg" next to the exe.
import re
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ICON = "assets/icon.ico"

# Windows file properties (right-click the exe > Properties > Details), taken from app/config.py.
VERSION = re.search(r'APP_VERSION\s*=\s*"([\d.]+)"', Path("app/config.py").read_text(encoding="utf-8")).group(1)
_v = (tuple(int(x) for x in VERSION.split(".")) + (0, 0, 0, 0))[:4]
VERSION_FILE = Path("build") / "version_info.txt"
VERSION_FILE.parent.mkdir(exist_ok=True)
VERSION_FILE.write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={_v}, prodvers={_v}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'Quanttum'),
      StringStruct('FileDescription', 'Quanttum Downloader'),
      StringStruct('FileVersion', '{VERSION}'),
      StringStruct('InternalName', 'QuanttumDownloader'),
      StringStruct('LegalCopyright', 'Copyright (c) 2026 Quanttum. MIT licence.'),
      StringStruct('OriginalFilename', 'QuanttumDownloader.exe'),
      StringStruct('ProductName', 'Quanttum Downloader'),
      StringStruct('ProductVersion', '{VERSION}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
""", encoding="utf-8")

# yt-dlp loads its site extractors by name, so they must be collected explicitly.
hidden = collect_submodules("yt_dlp") + ["yt_dlp.compat._legacy", "yt_dlp.compat._deprecated"]
# yt-dlp-ejs holds the scripts that solve YouTube's challenges (installed by yt-dlp[default]).
try:
    hidden += collect_submodules("yt_dlp_ejs")
    ejs_data = collect_data_files("yt_dlp_ejs")
except Exception:
    ejs_data = []

# Qt modules the app never uses; excluding them keeps the download small.
excluded_qt = [
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick", "PySide6.QtQml",
    "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.QtQuick3D", "PySide6.Qt3DCore", "PySide6.Qt3DRender",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtDesigner",
    "PySide6.QtBluetooth", "PySide6.QtNfc", "PySide6.QtSensors", "PySide6.QtSerialPort", "PySide6.QtPositioning",
    "PySide6.QtLocation", "PySide6.QtRemoteObjects", "PySide6.QtScxml", "PySide6.QtSpatialAudio",
    "PySide6.QtWebChannel", "PySide6.QtWebSockets", "PySide6.QtHttpServer", "PySide6.QtGraphs",
    "tkinter", "unittest", "pydoc", "test",
]

a = Analysis(
    ["main.py"],
    pathex=["."],
    datas=[("assets/icon.png", "assets"), ("web", "web")] + ejs_data,   # web = the phone remote page
    hiddenimports=hidden,
    excludes=excluded_qt,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="QuanttumDownloader",
    console=False,
    icon=ICON if sys.platform == "win32" else None,
    version=str(VERSION_FILE) if sys.platform == "win32" else None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="QuanttumDownloader")
