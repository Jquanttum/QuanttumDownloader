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


def maskable_png(size: int) -> bytes:
    """Full-bleed version for Android's adaptive icons: the mark sits in the middle 60% (the safe zone)."""
    from PySide6.QtGui import QBrush, QPixmap
    pm = QPixmap(size, size)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor("#3B82F6"))
    grad.setColorAt(0.55, QColor("#6D5AF0"))
    grad.setColorAt(1.0, QColor("#7C3AED"))
    p.fillRect(0, 0, size, size, QBrush(grad))
    inner = size * 0.62
    p.translate((size - inner) / 2, (size - inner) / 2)
    paint_mark(p, inner, background=False)
    p.end()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    pm.toImage().save(buf, "PNG")
    return bytes(buf.data())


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
    web = ROOT / "web" / "icons"
    web.mkdir(parents=True, exist_ok=True)
    for name, size in (("icon-192.png", 192), ("icon-512.png", 512), ("apple-touch-icon.png", 180), ("favicon.png", 48)):
        (web / name).write_bytes(png_bytes(size))
    (web / "icon-maskable-512.png").write_bytes(maskable_png(512))
    print("brand files written")


if __name__ == "__main__":
    main()
