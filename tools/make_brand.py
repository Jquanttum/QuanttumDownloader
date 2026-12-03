"""Render the brand files from ui/brand.py:  python tools/make_brand.py   (needs Pillow for the .ico)

Writes assets/icon.png, assets/icon.ico, docs/logo.png and the installer artwork in installer/.
"""
from __future__ import annotations

import io
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ui.brand import INDIGO, mark_pixmap, paint_mark  # noqa: E402

app = QApplication.instance() or QApplication([])


def png_bytes(size: int) -> bytes:
    img = mark_pixmap(size, ratio=1.0).toImage()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def wizard_image(w: int, h: int, path: Path, text: bool) -> None:
    img = QImage(w, h, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    grad = QLinearGradient(0, 0, w, h)
    grad.setColorAt(0, QColor("#1E1B4B"))
    grad.setColorAt(1, QColor(INDIGO))
    p.fillRect(0, 0, w, h, grad)
    size = min(w - 36, 96) if text else w - 8
    p.translate((w - size) / 2, 28 if text else 4)
    paint_mark(p, size)
    p.resetTransform()
    if text:
        p.setPen(QColor("#FFFFFF"))
        f = QFont("Segoe UI", 15)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(8, 150, w - 16, 60), Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextWordWrap,
                   "Quanttum\nDownloader")
        p.setPen(QColor("#C7D2FE"))
        f2 = QFont("Segoe UI", 9)
        p.setFont(f2)
        p.drawText(QRectF(10, h - 70, w - 20, 50), Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextWordWrap,
                   "Video and audio,\nsaved your way.")
    p.end()
    img.save(str(path), "BMP")


def main() -> None:
    (ROOT / "assets").mkdir(exist_ok=True)
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "installer").mkdir(exist_ok=True)
    (ROOT / "assets" / "icon.png").write_bytes(png_bytes(512))
    (ROOT / "docs" / "logo.png").write_bytes(png_bytes(256))
    from PIL import Image
    sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    imgs = [Image.open(io.BytesIO(png_bytes(s))).convert("RGBA") for s in sizes]
    imgs[-1].save(ROOT / "assets" / "icon.ico", format="ICO", sizes=[(s, s) for s in sizes], append_images=imgs[:-1])
    wizard_image(164, 314, ROOT / "installer" / "wizard.bmp", True)
    wizard_image(55, 55, ROOT / "installer" / "wizard_small.bmp", False)
    print("brand files written")


if __name__ == "__main__":
    main()
