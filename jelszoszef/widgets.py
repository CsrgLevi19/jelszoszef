"""Közös, újrahasznosítható UI elemek."""
from __future__ import annotations

import os
import sys
import zlib

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPixmap
from PySide6.QtWidgets import (QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit, QSizePolicy,
                               QToolButton, QVBoxLayout, QWidget)

from . import icons, theme
from .passwords import strength

AVATAR_COLORS = ["#6c7bff", "#ec5f97", "#1fae9b", "#f39c3d", "#a259e6", "#3d9be9",
                 "#e8554e", "#4cb963", "#8c6e5d", "#d6489a", "#22a8d8", "#7559d9"]


def resource_path(rel: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, rel)


def app_pixmap(size: int) -> QPixmap:
    pm = QPixmap(resource_path("assets/icon.png"))
    if pm.isNull():
        return pm
    dpr = 2
    pm = pm.scaled(size * dpr, size * dpr, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    pm.setDevicePixelRatio(dpr)
    return pm


def avatar_color(text: str) -> str:
    return AVATAR_COLORS[zlib.crc32((text or "").strip().lower().encode()) % len(AVATAR_COLORS)]


WIFI_COLOR = "#14a88f"


def draw_avatar(p: QPainter, rect: QRect, text: str, radius: float, icon: str | None = None) -> None:
    if icon:
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(WIFI_COLOR))
        p.drawRoundedRect(QRectF(rect), radius, radius)
        s = int(rect.height() * 0.56)
        pm = icons.pixmap(icon, "#ffffff", s, stroke=2.4)
        p.drawPixmap(rect.x() + (rect.width() - s) // 2, rect.y() + (rect.height() - s) // 2, pm)
        p.restore()
        return
    letter = next((ch for ch in (text or "") if ch.isalnum()), "?").upper()
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(avatar_color(text)))
    p.drawRoundedRect(QRectF(rect), radius, radius)
    f = QFont(p.font())
    f.setPixelSize(max(8, int(rect.height() * 0.44)))
    f.setWeight(QFont.Bold)
    p.setFont(f)
    p.setPen(QColor("#ffffff"))
    p.drawText(rect, Qt.AlignCenter, letter)
    p.restore()


def avatar_pixmap(text: str, size: int, radius: float, icon: str | None = None) -> QPixmap:
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.scale(dpr, dpr)
    draw_avatar(p, QRect(0, 0, size, size), text, radius, icon)
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def mono_font(px: int = 15) -> QFont:
    f = QFontDatabase.systemFont(QFontDatabase.FixedFont)
    f.setPixelSize(px)
    return f


def ghost_button(icon_name: str, tooltip: str = "", size: int = 18, color: str | None = None) -> QToolButton:
    b = QToolButton()
    b.setObjectName("Ghost")
    b.setIcon(icons.icon(icon_name, color or theme.current["icon"], size))
    b.setIconSize(QSize(size, size))
    b.setCursor(Qt.PointingHandCursor)
    b.setToolTip(tooltip)
    return b


def add_reveal_action(le: QLineEdit) -> None:
    c = theme.current["icon"]
    act = le.addAction(icons.icon("eye", c, 16), QLineEdit.TrailingPosition)
    act.setToolTip("Megjelenítés / elrejtés")

    def toggle():
        hidden = le.echoMode() == QLineEdit.Password
        le.setEchoMode(QLineEdit.Normal if hidden else QLineEdit.Password)
        act.setIcon(icons.icon("eye-off" if hidden else "eye", c, 16))

    act.triggered.connect(toggle)


def divider() -> QFrame:
    f = QFrame()
    f.setObjectName("Divider")
    return f


class StrengthBar(QWidget):
    """4 szegmenses erősségjelző."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(6)
        self.score, self.label, self.color_key = -1, "", "text3"

    def set_password(self, pw: str) -> None:
        self.score, self.label, self.color_key = strength(pw)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        gap, n = 5, 4
        w = (self.width() - gap * (n - 1)) / n
        filled = 0 if self.score < 0 else max(1, self.score)
        for i in range(n):
            col = theme.current[self.color_key] if i < filled else theme.current["surface2"]
            p.setBrush(QColor(col))
            p.drawRoundedRect(QRectF(i * (w + gap), 0, w, self.height()), 3, 3)


class StrengthRow(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(10)
        self.bar = StrengthBar()
        self.lbl = QLabel()
        self.lbl.setObjectName("Faint")
        self.lbl.setMinimumWidth(86)
        h.addWidget(self.bar, 1)
        h.addWidget(self.lbl)

    def set_password(self, pw: str) -> None:
        self.bar.set_password(pw)
        self.lbl.setText(self.bar.label)
        self.lbl.setStyleSheet(f"color: {theme.current[self.bar.color_key]}; font-weight: 600;")


class Toast(QLabel):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setAlignment(Qt.AlignCenter)
        self.hide()
        self.effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effect)
        self.anim = QPropertyAnimation(self.effect, b"opacity", self)
        self.anim.setDuration(180)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.timer = QTimer(self, singleShot=True, interval=2400, timeout=self._fade_out)

    def show_message(self, text: str) -> None:
        self.setText(text)
        self.adjustSize()
        par = self.parentWidget()
        self.move((par.width() - self.width()) // 2, par.height() - self.height() - 28)
        self.raise_()
        self.show()
        self.anim.stop()
        if getattr(self, "_hide_connected", False):
            self.anim.finished.disconnect(self.hide)
            self._hide_connected = False
        self.anim.setStartValue(self.effect.opacity() if self.isVisible() else 0.0)
        self.anim.setEndValue(1.0)
        self.anim.start()
        self.timer.start()

    def _fade_out(self):
        self.anim.stop()
        self.anim.setStartValue(1.0)
        self.anim.setEndValue(0.0)
        if not getattr(self, "_hide_connected", False):
            self.anim.finished.connect(self.hide)
            self._hide_connected = True
        self.anim.start()


class FieldCard(QFrame):
    """Címke + érték + akciógombok egy kártyán."""

    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 13, 12, 13)
        v.setSpacing(5)
        self.lbl = QLabel(label.upper())
        self.lbl.setObjectName("FieldLabel")
        row = QHBoxLayout()
        row.setSpacing(2)
        self.value = QLabel()
        self.value.setObjectName("FieldValue")
        self.value.setWordWrap(True)
        self.value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.value.setMinimumWidth(50)
        self.btns = QHBoxLayout()
        self.btns.setSpacing(2)
        row.addWidget(self.value, 1)
        row.addLayout(self.btns)
        v.addWidget(self.lbl)
        v.addLayout(row)
        self.extra = QVBoxLayout()
        self.extra.setSpacing(6)
        v.addLayout(self.extra)

    def add_button(self, icon_name: str, tip: str, cb) -> QToolButton:
        b = ghost_button(icon_name, tip, 17)
        b.clicked.connect(cb)
        self.btns.addWidget(b, 0, Qt.AlignTop)
        return b
