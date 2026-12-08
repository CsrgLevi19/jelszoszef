"""Wi-Fi QR-kód: megjelenítés, nyomtatható vendégkártya, mentés képként. Teljesen offline."""
from __future__ import annotations

import os

from PySide6.QtCore import QRectF, QStandardPaths, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout)

from . import icons, theme
from .vault import Entry


def _esc(s: str) -> str:
    for ch in ("\\", ";", ",", ":", '"'):
        s = s.replace(ch, "\\" + ch)
    return s


def wifi_payload(e: Entry) -> str:
    """A telefonok által ismert szabványos Wi-Fi QR szöveg."""
    sec = e.wifi_security if e.wifi_security in ("WPA", "WEP", "nopass") else "WPA"
    parts = [f"T:{sec}", f"S:{_esc(e.username)}"]
    if sec != "nopass":
        parts.append(f"P:{_esc(e.password)}")
    if e.wifi_hidden:
        parts.append("H:true")
    return "WIFI:" + ";".join(parts) + ";;"


def qr_image(text: str, size: int) -> QImage:
    import segno
    qr = segno.make(text, error="m", micro=False)
    rows = list(qr.matrix)
    n = len(rows)
    quiet = 2
    total = n + quiet * 2
    img = QImage(size, size, QImage.Format_RGB32)
    img.fill(QColor("#ffffff"))
    p = QPainter(img)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#111111"))
    cell = size / total
    for y, row in enumerate(rows):
        for x, v in enumerate(row):
            if v:
                p.drawRect(QRectF((x + quiet) * cell, (y + quiet) * cell, cell + 0.6, cell + 0.6))
    p.end()
    return img


def card_image(e: Entry, show_password: bool, width: int = 1200) -> QImage:
    """Nyomtatható / menthető vendégkártya (fehér háttér, nagy QR-kód)."""
    pad = int(width * 0.08)
    qr_size = width - 2 * pad
    height = int(width * 1.42)
    img = QImage(width, height, QImage.Format_RGB32)
    img.fill(QColor("#ffffff"))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    ink, muted = QColor("#111111"), QColor("#666666")

    f = QFont()
    f.setPixelSize(int(width * 0.06))
    f.setBold(True)
    p.setFont(f)
    p.setPen(ink)
    p.drawText(QRectF(0, pad * 0.6, width, width * 0.09), Qt.AlignCenter, "Wi-Fi")
    top = pad * 0.6 + width * 0.11
    p.drawImage(QRectF(pad, top, qr_size, qr_size), qr_image(wifi_payload(e), qr_size))
    y = top + qr_size + width * 0.03

    f.setPixelSize(int(width * 0.03))
    f.setBold(False)
    p.setFont(f)
    p.setPen(muted)
    p.drawText(QRectF(0, y, width, width * 0.05), Qt.AlignCenter, "HÁLÓZAT")
    y += width * 0.045
    f.setPixelSize(int(width * 0.055))
    f.setBold(True)
    p.setFont(f)
    p.setPen(ink)
    p.drawText(QRectF(pad, y, width - 2 * pad, width * 0.08), Qt.AlignCenter, e.username)
    y += width * 0.095
    if show_password and e.password and e.wifi_security != "nopass":
        f.setPixelSize(int(width * 0.03))
        f.setBold(False)
        p.setFont(f)
        p.setPen(muted)
        p.drawText(QRectF(0, y, width, width * 0.05), Qt.AlignCenter, "JELSZÓ")
        y += width * 0.045
        mf = QFont("Menlo, Consolas, monospace")
        mf.setStyleHint(QFont.Monospace)
        mf.setPixelSize(int(width * 0.05))
        p.setFont(mf)
        p.setPen(ink)
        p.drawText(QRectF(pad, y, width - 2 * pad, width * 0.08), Qt.AlignCenter, e.password)
        y += width * 0.09
    f.setPixelSize(int(width * 0.028))
    f.setBold(False)
    p.setFont(f)
    p.setPen(muted)
    p.drawText(QRectF(pad, height - pad * 0.9, width - 2 * pad, width * 0.05), Qt.AlignCenter,
               "Olvasd be a telefon kamerájával a csatlakozáshoz")
    p.end()
    return img


class WifiQrDialog(QDialog):
    def __init__(self, parent, e: Entry, on_info=None):
        super().__init__(parent)
        self.e = e
        self.on_info = on_info or (lambda msg: None)
        self.setWindowTitle(f"Wi-Fi QR-kód – {e.username}")
        self.setMinimumWidth(480)
        c = theme.current
        v = QVBoxLayout(self)
        v.setContentsMargins(28, 24, 28, 22)
        v.setSpacing(10)

        box = QLabel()
        box.setAlignment(Qt.AlignCenter)
        dpr = 2
        img = qr_image(wifi_payload(e), 300 * dpr)
        pm = QPixmap.fromImage(img)
        pm.setDevicePixelRatio(dpr)
        box.setPixmap(pm)
        box.setStyleSheet("background: #ffffff; border-radius: 14px; padding: 12px;")
        v.addWidget(box, 0, Qt.AlignHCenter)

        name = QLabel(e.username)
        name.setAlignment(Qt.AlignCenter)
        name.setStyleSheet("font-size: 18px; font-weight: 700;")
        v.addWidget(name)
        hint = QLabel("Olvasd be a telefon kamerájával, és rögtön csatlakozik –\njelszó begépelése nélkül.")
        hint.setObjectName("Muted")
        hint.setAlignment(Qt.AlignCenter)
        v.addWidget(hint)
        v.addSpacing(6)

        self.cb_pw = QCheckBox("A jelszó szövegként is legyen rajta a kártyán")
        self.cb_pw.setChecked(True)
        self.cb_pw.setVisible(e.wifi_security != "nopass")
        v.addWidget(self.cb_pw, 0, Qt.AlignHCenter)
        v.addSpacing(6)

        row = QHBoxLayout()
        row.addStretch()
        pr = QPushButton("  Nyomtatás")
        pr.setIcon(icons.icon("printer", c["icon"], 16))
        sv = QPushButton("  Mentés képként")
        sv.setIcon(icons.icon("image", c["icon"], 16))
        close = QPushButton("Bezárás")
        close.setObjectName("Primary")
        for b in (pr, sv, close):
            b.setCursor(Qt.PointingHandCursor)
            row.addWidget(b)
        row.addStretch()
        v.addLayout(row)
        pr.clicked.connect(self.print_card)
        sv.clicked.connect(self.save_png)
        close.clicked.connect(self.accept)

    def _card(self) -> QImage:
        return card_image(self.e, self.cb_pw.isChecked())

    def save_png(self):
        docs = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation)
        safe = "".join(ch for ch in self.e.username if ch.isalnum() or ch in "-_") or "wifi"
        path, _ = QFileDialog.getSaveFileName(self, "Mentés képként", os.path.join(docs, f"wifi_{safe}.png"),
                                              "PNG kép (*.png)")
        if path:
            if not path.lower().endswith(".png"):
                path += ".png"
            self._card().save(path, "PNG")
            self.on_info("Kép elmentve")

    def print_card(self):
        from PySide6.QtPrintSupport import QPrintDialog, QPrinter
        printer = QPrinter(QPrinter.HighResolution)
        dlg = QPrintDialog(printer, self)
        if dlg.exec() != QDialog.Accepted:
            return
        img = self._card()
        p = QPainter(printer)
        page = printer.pageRect(QPrinter.DevicePixel)
        # kb. 9 cm széles kártya a lap tetején, középen
        target_w = printer.resolution() * 9 / 2.54
        scale = min(target_w / img.width(), page.width() / img.width())
        w, h = img.width() * scale, img.height() * scale
        p.drawImage(QRectF((page.width() - w) / 2, printer.resolution() * 0.5, w, h), img)
        p.end()
        self.on_info("Nyomtatás elküldve")
