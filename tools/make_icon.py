"""Alkalmazásikon generálása (assets/icon.png, icon.ico, icon.icns).

Futtatás:  python tools/make_icon.py
"""
import os
import sys

from PySide6.QtCore import QByteArray, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets")

SHIELD = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#ffffff" '
          'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'
          '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1'
          'c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>'
          '<circle cx="12" cy="10.6" r="2.1" fill="#ffffff" stroke="none"/>'
          '<path d="M12 12.2v3.6" stroke-width="2.2"/></svg>')


def render(size=1024) -> QImage:
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    m = size * 0.098  # macOS stílusú belső margó
    rect = QRectF(m, m, size - 2 * m, size - 2 * m)
    g = QLinearGradient(rect.topLeft(), rect.bottomRight())
    g.setColorAt(0, QColor("#8b7bff"))
    g.setColorAt(1, QColor("#4f5bea"))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawRoundedRect(rect, rect.width() * 0.225, rect.width() * 0.225)
    # finom fény a tetején
    hl = QLinearGradient(QPointF(0, rect.top()), QPointF(0, rect.center().y()))
    hl.setColorAt(0, QColor(255, 255, 255, 46))
    hl.setColorAt(1, QColor(255, 255, 255, 0))
    p.setBrush(hl)
    p.drawRoundedRect(rect, rect.width() * 0.225, rect.width() * 0.225)
    s = rect.width() * 0.62
    QSvgRenderer(QByteArray(SHIELD.encode())).render(
        p, QRectF(rect.center().x() - s / 2, rect.center().y() - s / 2, s, s))
    p.end()
    return img


def main():
    QGuiApplication(sys.argv)
    os.makedirs(OUT, exist_ok=True)
    png = os.path.join(OUT, "icon.png")
    render(1024).save(png)
    try:
        from PIL import Image
        im = Image.open(png)
        im.save(os.path.join(OUT, "icon.ico"),
                sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        im.save(os.path.join(OUT, "icon.icns"))
    except Exception as ex:  # noqa: BLE001
        print("Pillow-konverzió kihagyva:", ex)
    print("Kész:", OUT)


if __name__ == "__main__":
    main()
