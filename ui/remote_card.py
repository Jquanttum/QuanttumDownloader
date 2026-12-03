"""Settings card for the phone remote: switch, pairing code (QR), link and port."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSpinBox, QVBoxLayout, QWidget

from app.qr import QRTooLong, encode
from ui.remote_controller import RemoteController
from ui.widgets import Card, ToggleSwitch, divider, make_label, secondary_button, setting_row


def qr_pixmap(text: str, size: int = 190) -> QPixmap | None:
    """Draw ``text`` as a QR code on a white square (black on white scans best, in any theme)."""
    try:
        matrix = encode(text)
    except QRTooLong:
        return None
    n = len(matrix)
    quiet = 4
    ratio = 2.0
    pm = QPixmap(int(size * ratio), int(size * ratio))
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.GlobalColor.white)
    p = QPainter(pm)
    cell = size / (n + 2 * quiet)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#000000"))
    for y, row in enumerate(matrix):
        for x, dark in enumerate(row):
            if dark:
                p.drawRect(QRectF((x + quiet) * cell, (y + quiet) * cell, cell + 0.4, cell + 0.4))
    p.end()
    return pm


class PhoneRemoteCard(Card):
    def __init__(self, controller: RemoteController) -> None:
        super().__init__()
        self.c = controller
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 10)
        lay.setSpacing(0)
        lay.addWidget(make_label("Phone remote", "CardTitle"))
        lay.addSpacing(4)

        self.toggle = ToggleSwitch(controller.enabled)
        self.toggle.toggled.connect(controller.set_enabled)
        lay.addWidget(setting_row(
            "Control downloads from your phone",
            "Add links, watch progress and save finished files from a phone on the same Wi-Fi. "
            "Downloads still run on this computer.", self.toggle))

        self.pair = QWidget()
        pl = QHBoxLayout(self.pair)
        pl.setContentsMargins(0, 8, 0, 14)
        pl.setSpacing(18)
        self.qr = QLabel()
        self.qr.setFixedSize(190, 190)
        pl.addWidget(self.qr, 0, Qt.AlignmentFlag.AlignTop)
        side = QVBoxLayout()
        side.setSpacing(6)
        side.addWidget(make_label("Scan this with your phone's camera", "RowTitle"))
        self.link = make_label("", "Dim", wrap=True)
        self.link.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        side.addWidget(self.link)
        btns = QHBoxLayout()
        self.copy_btn = secondary_button("Copy link", "clipboard")
        self.reset_btn = secondary_button("New code")
        self.reset_btn.setToolTip("Creates a new code. Phones paired with the old one are disconnected.")
        btns.addWidget(self.copy_btn)
        btns.addWidget(self.reset_btn)
        btns.addStretch(1)
        side.addLayout(btns)
        side.addWidget(make_label(
            "Anyone with this code can control your downloads, so keep it private. Use it on a network you "
            "trust, such as your home Wi-Fi. Windows may ask to allow network access: choose Private networks.",
            "Dim", wrap=True))
        side.addStretch(1)
        pl.addLayout(side, 1)
        lay.addWidget(divider())
        lay.addWidget(self.pair)

        self.status = make_label("", "Dim", wrap=True)
        self.port = QSpinBox()
        self.port.setRange(1024, 65535)
        self.port.setValue(controller.port)
        self.port.setFixedWidth(110)
        self.port.editingFinished.connect(lambda: controller.set_port(self.port.value()))
        lay.addWidget(divider())
        lay.addWidget(setting_row("Port", "Change it only if another program already uses this one.", self.port))
        lay.addWidget(self.status)
        lay.addSpacing(8)

        self.copy_btn.clicked.connect(self._copy)
        self.reset_btn.clicked.connect(controller.reset_token)
        controller.changed.connect(self.refresh)
        self.refresh()

    def _copy(self) -> None:
        links = self.c.links()
        if links:
            QGuiApplication.clipboard().setText(links[0])

    def refresh(self) -> None:
        if self.toggle.isChecked() != self.c.enabled:
            self.toggle.blockSignals(True)
            self.toggle.setChecked(self.c.enabled)
            self.toggle.blockSignals(False)
        links = self.c.links()
        self.pair.setVisible(bool(links))
        if links:
            pm = qr_pixmap(links[0])
            if pm is not None:
                self.qr.setPixmap(pm)
            others = f"\nOther addresses: {', '.join(l.split('/')[2] for l in links[1:])}" if len(links) > 1 else ""
            self.link.setText(links[0] + others)
            self.status.setText("On. Open the link or scan the code on your phone.")
        else:
            self.status.setText(self.c.error or "Off.")
        self.status.setProperty("state", "bad" if self.c.error else "")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
