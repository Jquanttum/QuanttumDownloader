"""Find unfinished downloads left in the download folder and turn them into watchable files."""

from __future__ import annotations

from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtWidgets import QDialog, QHBoxLayout, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from app.config import resolve_ffmpeg
from app.manager import DownloadManager, _RecoverSignals, _RecoverWorker
from app.media_info import human_size
from app.recover import RecoverResult, scan_unfinished
from ui.widgets import make_label, primary_button, secondary_button


class RecoverDialog(QDialog):
    def __init__(self, manager: DownloadManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Recover unfinished downloads")
        self.setMinimumSize(560, 420)
        self.manager = manager
        self.folder = manager.settings.download_dir
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._sig = _RecoverSignals(self)
        self._sig.done.connect(self._done)
        self._sig.failed.connect(self._failed)
        self._groups: list[tuple[str, list[str], int]] = []
        self._pending = 0

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(12)
        lay.addWidget(make_label("Recover unfinished downloads", "MediaTitle"))
        self.info = make_label("", "Dim")
        self.info.setWordWrap(True)
        lay.addWidget(self.info)
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        self.result = make_label("", "Dim")
        self.result.setWordWrap(True)
        lay.addWidget(self.result)
        row = QHBoxLayout()
        row.addStretch(1)
        self.close_btn = secondary_button("Close")
        self.go_btn = primary_button("Recover selected")
        row.addWidget(self.close_btn)
        row.addWidget(self.go_btn)
        lay.addLayout(row)
        self.close_btn.clicked.connect(self.accept)
        self.go_btn.clicked.connect(self._start)
        self.scan()

    def scan(self) -> None:
        self.list.clear()
        self._groups = scan_unfinished(self.folder)
        for name, parts, size in self._groups:
            item = QListWidgetItem(f"{name}   ·   {human_size(size)} saved")
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.list.addItem(item)
        self.go_btn.setEnabled(bool(self._groups))
        self.info.setText(
            f"Looked in {self.folder}. Each item below stopped before it finished. Recovering makes a copy "
            "you can play (named “… (partial)”) and keeps the original so you can still finish it later."
            if self._groups else f"No unfinished downloads were found in {self.folder}.")

    def _start(self) -> None:
        picked = [self._groups[i] for i in range(self.list.count())
                  if self.list.item(i).checkState() == Qt.CheckState.Checked]
        if not picked:
            return
        self.go_btn.setEnabled(False)
        self.result.setText("Working…")
        self._messages: list[str] = []
        self._pending = len(picked)
        for i, (_name, parts, _size) in enumerate(picked):
            self._pool.start(_RecoverWorker(i, parts, str(resolve_ffmpeg(self.manager.settings.ffmpeg_path) or ""), self._sig))

    def _finish_one(self, message: str) -> None:
        self._messages.append(message)
        self._pending -= 1
        self.result.setText("\n".join(self._messages[-6:]) + ("" if self._pending else "\nDone."))
        if not self._pending:
            self.go_btn.setEnabled(True)

    def _done(self, _i: int, res: RecoverResult) -> None:
        names = ", ".join(f.rsplit("/", 1)[-1].rsplit("\\", 1)[-1] for f in res.files)
        self._finish_one(f"Saved: {names}")

    def _failed(self, _i: int, message: str) -> None:
        self._finish_one(message)
