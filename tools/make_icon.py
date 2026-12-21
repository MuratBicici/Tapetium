"""python tools/make_icon.py   ->   src/tapetium/icon.png and packaging/tapetium.ico"""

import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPolygonF

HERE = Path(__file__).resolve().parent.parent


def gradient(x1, y1, x2, y2, first, last):
    g = QLinearGradient(x1, y1, x2, y2)
    g.setColorAt(0, QColor(first))
    g.setColorAt(1, QColor(last))
    return g


def draw(size: int) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 256, size / 256)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(gradient(0, 0, 256, 256, "#2a2f52", "#12141f"))
    p.drawRoundedRect(QRectF(8, 8, 240, 240), 58, 58)
    p.setBrush(QColor("#4b5388"))
    for x in (32, 164):
        p.drawRoundedRect(QRectF(x, 84, 60, 88), 14, 14)
    card = QPainterPath()
    card.addRoundedRect(QRectF(56, 60, 144, 136), 24, 24)
    p.setBrush(gradient(0, 60, 0, 196, "#ba94db", "#f4c6d7"))
    p.drawPath(card)
    p.setClipPath(card)
    p.setBrush(QColor("#fff3e4"))
    p.drawEllipse(QPointF(158, 100), 17, 17)
    for color, points in (("#6a73b8", ((40, 200), (104, 112), (168, 200))), ("#39406f", ((96, 200), (158, 142), (220, 200)))):
        p.setBrush(QColor(color))
        p.drawPolygon(QPolygonF([QPointF(*xy) for xy in points]))
    p.end()
    return image


def png(size: int) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    draw(size).save(buffer, "PNG")
    return bytes(buffer.data().data())


app = QGuiApplication(sys.argv)
draw(256).save(str(HERE / "src" / "tapetium" / "icon.png"))
sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
pictures = [png(size) for size in sizes]
header, offset = struct.pack("<HHH", 0, 1, len(sizes)), 6 + 16 * len(sizes)
for size, data in zip(sizes, pictures, strict=True):
    header += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
    offset += len(data)
(HERE / "packaging" / "tapetium.ico").write_bytes(header + b"".join(pictures))
