"""
Малює значок програми з одного файлу icon.svg: для Windows, для macOS і для вікна.

    uv run python packaging/icons.py     після зміни icon.svg оновлює omyn/assets/icon.png
"""

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

DRAWING = Path(__file__).with_name("icon.svg")
IN_WINDOW = Path(__file__).parents[1] / "omyn" / "assets" / "icon.png"
WINDOWS = [16, 24, 32, 48, 64, 128, 256]
MAC = {"icp4": 16, "icp5": 32, "ic07": 128, "ic08": 256, "ic09": 512, "ic10": 1024, "ic11": 32, "ic12": 64, "ic13": 256}
FIELD = 0.1  # поле навколо значка: на Mac воно потрібне, а у Windows лише зменшило б його


def png(size: int, field: float = 0) -> bytes:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    drawing = QSvgRenderer(str(DRAWING))
    assert drawing.isValid(), DRAWING
    outside = (FIELD - field) * size / (1 - 2 * FIELD)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    drawing.render(painter, QRectF(-outside, -outside, size + 2 * outside, size + 2 * outside))
    painter.end()
    file = QBuffer()
    file.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(file, "PNG")
    return bytes(file.data().data())


def ico() -> bytes:
    """https://en.wikipedia.org/wiki/ICO_(file_format), картинки всередині — PNG."""
    pictures = [png(size) for size in WINDOWS]
    start = 6 + 16 * len(pictures)
    rows = b""
    for size, picture in zip(WINDOWS, pictures, strict=True):
        rows += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(picture), start)
        start += len(picture)
    return struct.pack("<HHH", 0, 1, len(pictures)) + rows + b"".join(pictures)


def icns() -> bytes:
    """https://en.wikipedia.org/wiki/Apple_Icon_Image_format, картинки всередині — PNG."""
    pictures = b""
    for name, size in MAC.items():
        picture = png(size, FIELD)
        pictures += name.encode() + struct.pack(">I", len(picture) + 8) + picture
    return b"icns" + struct.pack(">I", len(pictures) + 8) + pictures


if __name__ == "__main__":
    IN_WINDOW.write_bytes(png(256))
