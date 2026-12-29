"""assets/icon.svg -> icon.png and icon.ico (run after changing the SVG)."""
import sys
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QSize
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

app = QGuiApplication(sys.argv)
folder = Path(__file__).resolve().parent.parent / "mediafetch" / "assets"
image = QImage(QSize(512, 512), QImage.Format.Format_ARGB32)
image.fill(0)
painter = QPainter(image)
QSvgRenderer(str(folder / "icon.svg")).render(painter)
painter.end()
image.save(str(folder / "icon.png"))
Image.open(folder / "icon.png").save(folder / "icon.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
