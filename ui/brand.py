"""The Quanttum Downloader mark: a "Q" ring whose tail is a download arrow. One drawing routine is used
for the window icon, the in-app logo, the installer artwork and the generated .ico/.png files."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

BLUE = "#3B82F6"
VIOLET = "#7C3AED"
INDIGO = "#312E81"
ACCENT = "#67E8F9"      # the arrow


def paint_mark(p: QPainter, size: float, background: bool = True) -> None:
    """Draw the mark into a ``size`` x ``size`` square at the painter's origin."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if background:
        grad = QLinearGradient(0, 0, size, size)
        grad.setColorAt(0.0, QColor(BLUE))
        grad.setColorAt(0.55, QColor("#6D5AF0"))
        grad.setColorAt(1.0, QColor(VIOLET))
        p.setBrush(QBrush(grad))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.225, size * 0.225)
        shine = QLinearGradient(0, 0, 0, size * 0.55)       # soft light from the top edge
        shine.setColorAt(0.0, QColor(255, 255, 255, 46))
        shine.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(QBrush(shine))
        p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.225, size * 0.225)
    p.scale(size / 100.0, size / 100.0)

    ring = QPen(QColor("#FFFFFF"), 9.5)
    ring.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(ring)
    p.setBrush(Qt.BrushStyle.NoBrush)
    # open at the bottom, where the arrow leaves the ring (Qt angles: 1/16 degree, counter-clockwise from 3 o'clock)
    p.drawArc(QRectF(24, 16, 52, 52), 322 * 16, 256 * 16)

    arrow = QPen(QColor(ACCENT), 9.5)
    arrow.setCapStyle(Qt.PenCapStyle.RoundCap)
    arrow.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(arrow)
    p.drawLine(QPointF(50, 31), QPointF(50, 81))
    head = QPainterPath(QPointF(38, 69.5))
    head.lineTo(QPointF(50, 81.5))
    head.lineTo(QPointF(62, 69.5))
    p.drawPath(head)
    p.restore()


def mark_pixmap(size: int, background: bool = True, ratio: float = 2.0) -> QPixmap:
    pm = QPixmap(int(size * ratio), int(size * ratio))
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    paint_mark(p, size, background)
    p.end()
    return pm
