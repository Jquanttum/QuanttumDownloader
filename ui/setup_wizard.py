"""First-run walkthrough: folder, look and quality, FFmpeg, and a few everyday switches."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QProgressBar, QStackedWidget, QVBoxLayout,
    QWidget,
)

from app import ffmpeg_setup
from app.config import APP_NAME, AUDIO_FORMATS, VIDEO_QUALITIES, Settings, resolve_ffmpeg
from app.errors import AppError
from app.signals import signals
from ui.dialogs import show_error
from ui.styles import apply_theme
from ui.widgets import ScrollSafeComboBox, ToggleSwitch, logo_pixmap, make_label, primary_button, secondary_button

log = logging.getLogger("quanttum.setup")

STEPS = ["Welcome", "Save location", "Look & quality", "FFmpeg", "Finish"]


class _FfmpegSignals(QObject):
    progress = Signal(int, int)
    done = Signal(str)
    failed = Signal(str)


class _Flag:
    cancel = False


def _ffmpeg_job(sig: _FfmpegSignals, flag: _Flag) -> None:   # module level: see app/workers.py for why
    try:
        path = ffmpeg_setup.install_ffmpeg(lambda d, t: sig.progress.emit(d, t), lambda: flag.cancel)
    except ffmpeg_setup.Cancelled:
        sig.failed.emit("")
    except AppError as exc:
        sig.failed.emit(exc.message)
    except Exception:  # noqa: BLE001
        log.exception("FFmpeg setup failed")
        sig.failed.emit("Something went wrong while installing FFmpeg. The details were saved to the log.")
    else:
        sig.done.emit(str(path))


class _FfmpegWorker(QRunnable):
    def __init__(self, sig: _FfmpegSignals, flag: _Flag) -> None:
        super().__init__()
        self._args = (sig, flag)

    def run(self) -> None:
        _ffmpeg_job(*self._args)


def _human(n: int) -> str:
    return f"{n / 1048576:.0f} MB"


class SetupWizard(QDialog):
    """Modal walkthrough. ``exec()`` returns once the user finishes or skips; settings are saved either way."""

    def __init__(self, settings: Settings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.s = settings
        self.setWindowTitle(f"Set up {APP_NAME}")
        self.setModal(True)
        self.setFixedSize(660, 540)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._flag = _Flag()
        self._sig = _FfmpegSignals(self)
        self._sig.progress.connect(self._on_progress)
        self._sig.done.connect(self._on_ffmpeg_done)
        self._sig.failed.connect(self._on_ffmpeg_failed)
        self._installing = False
        self._folder = settings.download_dir
        self._choice: dict[str, object] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(34, 26, 34, 22)
        root.setSpacing(14)
        self.dots = make_label("", "Dim")
        root.addWidget(self.dots)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        for build in (self._welcome, self._folder_page, self._look_page, self._ffmpeg_page, self._finish_page):
            self.stack.addWidget(build())
        row = QHBoxLayout()
        self.skip_btn = secondary_button("Skip setup")
        self.back_btn = secondary_button("Back")
        self.next_btn = primary_button("Get started")
        row.addWidget(self.skip_btn)
        row.addStretch(1)
        row.addWidget(self.back_btn)
        row.addWidget(self.next_btn)
        root.addLayout(row)
        self.skip_btn.clicked.connect(self._skip)
        self.back_btn.clicked.connect(lambda: self.go(self.stack.currentIndex() - 1))
        self.next_btn.clicked.connect(self._next)
        self.go(0)

    # -- pages -----------------------------------------------------------------------
    @staticmethod
    def _page(title: str, intro: str) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        lay.addWidget(make_label(title, "MediaTitle", wrap=True))
        if intro:
            lay.addWidget(make_label(intro, "Dim", wrap=True))
        return page, lay

    def _welcome(self) -> QWidget:
        page, lay = self._page(f"Welcome to {APP_NAME}", "A few quick choices and you're ready. "
                               "Everything can be changed later in Settings.")
        logo = QLabel()
        logo.setPixmap(logo_pixmap(84))
        logo.setFixedHeight(92)
        lay.insertWidget(0, logo)
        for text in ("Save videos and audio from YouTube and any other site yt-dlp supports.",
                     "Queue many links, pick playlist items, schedule downloads for the night.",
                     "If a download breaks half-way, resume it or keep what was saved."):
            lay.addWidget(make_label("•  " + text, "", wrap=True))
        lay.addStretch(1)
        lay.addWidget(make_label("Only download content you have the right to save.", "Dim", wrap=True))
        return page

    def _folder_page(self) -> QWidget:
        page, lay = self._page("Where should downloads go?", "You can pick a different folder for any single "
                               "download later.")
        row = QHBoxLayout()
        self.folder_edit = QLineEdit(self._folder)
        self.folder_edit.setReadOnly(True)
        browse = secondary_button("Browse…", "folder")
        browse.clicked.connect(self._browse_folder)
        row.addWidget(self.folder_edit, 1)
        row.addWidget(browse)
        lay.addLayout(row)
        lay.addStretch(1)
        return page

    def _look_page(self) -> QWidget:
        page, lay = self._page("Look and defaults", "These are only starting points.")
        self.theme_combo = ScrollSafeComboBox()
        self.theme_combo.addItems(["Dark", "Light", "System"])
        self.theme_combo.setCurrentIndex({"dark": 0, "light": 1, "system": 2}.get(self.s.theme, 0))
        self.theme_combo.currentIndexChanged.connect(
            lambda i: apply_theme(QApplication.instance(), ("dark", "light", "system")[i]))   # live preview
        self.quality_combo = ScrollSafeComboBox()
        self.quality_combo.addItems(VIDEO_QUALITIES)
        self.quality_combo.setCurrentText(str(self.s.get("video_quality")))
        self.audio_combo = ScrollSafeComboBox()
        self.audio_combo.addItems(AUDIO_FORMATS)
        self.audio_combo.setCurrentText(str(self.s.get("audio_format")))
        for label, combo in (("Theme", self.theme_combo), ("Default video quality", self.quality_combo),
                             ("Default audio format", self.audio_combo)):
            r = QHBoxLayout()
            r.addWidget(make_label(label, ""), 1)
            combo.setMinimumWidth(200)
            r.addWidget(combo)
            lay.addLayout(r)
        lay.addStretch(1)
        return page

    def _ffmpeg_page(self) -> QWidget:
        page, lay = self._page("FFmpeg", "FFmpeg is a free helper that joins video and audio for the best quality, "
                               "converts to MP3, and trims clips. Basic downloads work without it.")
        self.ff_status = make_label("", "", wrap=True)
        lay.addWidget(self.ff_status)
        self.ff_bar = QProgressBar()
        self.ff_bar.setTextVisible(False)
        self.ff_bar.hide()
        lay.addWidget(self.ff_bar)
        row = QHBoxLayout()
        self.ff_download = primary_button("Download FFmpeg for me", "download")
        self.ff_choose = secondary_button("I already have it…", "folder")
        self.ff_cancel = secondary_button("Cancel")
        self.ff_cancel.hide()
        row.addWidget(self.ff_download)
        row.addWidget(self.ff_choose)
        row.addWidget(self.ff_cancel)
        row.addStretch(1)
        lay.addLayout(row)
        self.ff_download.clicked.connect(self._start_ffmpeg)
        self.ff_choose.clicked.connect(self._choose_ffmpeg)
        self.ff_cancel.clicked.connect(self._cancel_ffmpeg)
        lay.addStretch(1)
        self._refresh_ffmpeg()
        return page

    def _finish_page(self) -> QWidget:
        page, lay = self._page("All set", "Three everyday switches, then you're done.")
        self.toggles: dict[str, ToggleSwitch] = {}
        for key, text in (("check_updates", "Check for yt-dlp updates now and then (keeps sites working)"),
                          ("clipboard_detection", "Notice links I copy and offer to analyse them"),
                          ("close_to_tray", "Keep running in the tray when I close the window")):
            r = QHBoxLayout()
            r.addWidget(make_label(text, "", wrap=True), 1)
            t = ToggleSwitch(bool(self.s.get(key)))
            self.toggles[key] = t
            r.addWidget(t)
            lay.addLayout(r)
        lay.addSpacing(6)
        lay.addWidget(make_label("Handy shortcuts:  Ctrl+L focus the link box  ·  Ctrl+Shift+V paste and analyse  ·  "
                                 "Ctrl+1…6 switch pages.", "Dim", wrap=True))
        lay.addStretch(1)
        return page

    # -- navigation --------------------------------------------------------------------
    def go(self, index: int) -> None:
        index = max(0, min(index, len(STEPS) - 1))
        self.stack.setCurrentIndex(index)
        self.dots.setText("   ".join(("●" if i == index else "○") for i in range(len(STEPS))) + f"      {STEPS[index]}")
        self.back_btn.setVisible(index > 0)
        last = index == len(STEPS) - 1
        self.next_btn.setText("Finish" if last else ("Get started" if index == 0 else "Next"))
        self.next_btn.setEnabled(not self._installing)

    def _next(self) -> None:
        if self.stack.currentIndex() == len(STEPS) - 1:
            self._finish()
        else:
            self.go(self.stack.currentIndex() + 1)

    # -- actions ------------------------------------------------------------------------
    def _browse_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Choose download folder", self._folder)
        if chosen:
            self._folder = chosen
            self.folder_edit.setText(chosen)

    def _refresh_ffmpeg(self) -> None:
        found = resolve_ffmpeg(self.s.ffmpeg_path)
        self.ff_status.setText(f"✓  FFmpeg is ready ({found})" if found else
                               "FFmpeg wasn't found on this computer." + (
                                   "" if ffmpeg_setup.download_supported() else
                                   " Install it with your package manager, or choose it below."))
        self.ff_download.setVisible(not found and ffmpeg_setup.download_supported() and not self._installing)
        self.ff_choose.setVisible(not found and not self._installing)

    def _choose_ffmpeg(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose ffmpeg", "", "ffmpeg (ffmpeg*);;All files (*)")
        if not path:
            return
        if not Path(path).name.lower().startswith("ffmpeg"):
            show_error(self, "Not FFmpeg", "Please choose the file named ffmpeg (ffmpeg.exe on Windows).")
            return
        self.s.set("ffmpeg_path", path)
        signals.setting_changed.emit("ffmpeg_path", path)
        self._refresh_ffmpeg()

    def _start_ffmpeg(self) -> None:
        self._installing = True
        self._flag.cancel = False
        self.ff_bar.setRange(0, 0)
        self.ff_bar.show()
        self.ff_cancel.show()
        self.ff_status.setText("Downloading FFmpeg…")
        self._refresh_ffmpeg()
        self.next_btn.setEnabled(False)
        self._pool.start(_FfmpegWorker(self._sig, self._flag))

    def _cancel_ffmpeg(self) -> None:
        self._flag.cancel = True

    def _on_progress(self, done: int, total: int) -> None:
        if total:
            self.ff_bar.setRange(0, total)
            self.ff_bar.setValue(done)
            self.ff_status.setText(f"Downloading FFmpeg… {_human(done)} of {_human(total)}")
        else:
            self.ff_status.setText(f"Downloading FFmpeg… {_human(done)}")

    def _end_install(self) -> None:
        self._installing = False
        self.ff_bar.hide()
        self.ff_cancel.hide()
        self.next_btn.setEnabled(True)

    def _on_ffmpeg_done(self, _path: str) -> None:
        self._end_install()
        self._refresh_ffmpeg()

    def _on_ffmpeg_failed(self, message: str) -> None:
        self._end_install()
        self._refresh_ffmpeg()
        if message:
            self.ff_status.setText(message)

    def _save(self, key: str, value: object) -> None:
        self.s.set(key, value)
        signals.setting_changed.emit(key, value)

    def _finish(self) -> None:
        try:
            Path(self._folder).mkdir(parents=True, exist_ok=True)
        except OSError:
            show_error(self, "Folder not usable", "Quanttum Downloader can't write to that folder. "
                       "Please go back and choose another one.")
            self.go(1)
            return
        self._save("download_dir", self._folder)
        self._save("theme", ("dark", "light", "system")[self.theme_combo.currentIndex()])
        self._save("video_quality", self.quality_combo.currentText())
        self._save("audio_format", self.audio_combo.currentText())
        for key, toggle in self.toggles.items():
            self._save(key, toggle.isChecked())
        self._save("setup_done", True)
        self.accept()

    def _skip(self) -> None:
        apply_theme(QApplication.instance(), self.s.theme)   # undo the live theme preview
        self._save("setup_done", True)
        self.reject()

    def reject(self) -> None:   # the window's X counts as skipping
        if self._installing:
            self._flag.cancel = True
        if not self.s.get("setup_done"):
            apply_theme(QApplication.instance(), self.s.theme)
            self._save("setup_done", True)
        super().reject()
