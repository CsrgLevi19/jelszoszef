"""Sötét és világos téma: színek + Qt stíluslap."""
from __future__ import annotations

from string import Template

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QMenu
from PySide6.QtGui import QColor, QPalette

from . import icons

DARK = dict(
    name="dark", bg="#0f1116", sidebar="#13161d", surface="#181c24", surface2="#20252f",
    border="#2a303c", text="#e9ecf2", text2="#a0a8b8", text3="#6b7384", icon="#a0a8b8",
    accent="#7b8cff", accent_hover="#95a2ff", accent_text="#ffffff", danger="#ff6b6b",
    success="#3ecf8e", warn="#f5b84a", selection="#252d45", input="#12151b",
)
LIGHT = dict(
    name="light", bg="#f6f7f9", sidebar="#eef0f4", surface="#ffffff", surface2="#f1f3f7",
    border="#dfe3ea", text="#151922", text2="#566073", text3="#949cab", icon="#566073",
    accent="#5b67f1", accent_hover="#4853d8", accent_text="#ffffff", danger="#e5484d",
    success="#17955c", warn="#c98208", selection="#e6e9ff", input="#ffffff",
)

current: dict = dict(DARK)


def set_theme(name: str) -> None:
    current.clear()
    current.update(LIGHT if name == "light" else DARK)


QSS = Template(r"""
* { outline: 0; }
QWidget { color: $text; font-size: 13px; }
QMainWindow, QDialog, #Root, #UnlockPage { background: $bg; }
#Sidebar { background: $sidebar; border-right: 1px solid $border; }
#ListPanel { background: $bg; border-right: 1px solid $border; }
#DetailPanel, #DetailContent { background: $bg; }
QScrollArea { background: transparent; border: none; }

QLabel#AppName { font-size: 16px; font-weight: 700; }
QLabel#H1 { font-size: 20px; font-weight: 700; }
QLabel#Title { font-size: 24px; font-weight: 700; }
QLabel#DialogTitle { font-size: 18px; font-weight: 700; }
QLabel#Muted { color: $text2; }
QLabel#Faint { color: $text3; font-size: 12px; }
QLabel#FieldLabel { color: $text3; font-size: 11px; font-weight: 700; letter-spacing: 0.6px; }
QLabel#FieldValue { font-size: 15px; }
QLabel#Error { color: $danger; font-weight: 600; }
QLabel#Warn { color: $warn; font-weight: 600; }
QLabel#Chip { background: $surface2; color: $text2; border: 1px solid $border; border-radius: 10px; padding: 2px 9px; font-size: 12px; }
QLabel#Toast { background: $text; color: $bg; padding: 11px 18px; border-radius: 12px; font-weight: 600; }

QListWidget#Nav, QListWidget#Entries { background: transparent; border: none; }

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox {
    background: $input; border: 1px solid $border; border-radius: 10px;
    padding: 8px 11px; selection-background-color: $accent; selection-color: #ffffff;
}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus { border: 1px solid $accent; }
QLineEdit#Search { background: $surface; padding: 8px 8px; }
QLineEdit#Big { font-size: 15px; padding: 11px 12px; }
QLineEdit#Mono { font-size: 17px; padding: 12px 14px; }
QComboBox::drop-down { border: none; width: 28px; }
QComboBox::down-arrow { image: url($chevron); width: 14px; height: 14px; }
QComboBox QAbstractItemView {
    background: $surface; border: 1px solid $border; border-radius: 8px; padding: 4px;
    selection-background-color: $selection; selection-color: $text;
}

QPushButton {
    background: $surface2; border: 1px solid $border; border-radius: 10px;
    padding: 8px 15px; font-weight: 600;
}
QPushButton:hover { background: $border; }
QPushButton:disabled { color: $text3; }
QPushButton#Primary { background: $accent; color: $accent_text; border: 1px solid $accent; }
QPushButton#Primary:hover { background: $accent_hover; border-color: $accent_hover; }
QPushButton#Primary:disabled { background: $surface2; border-color: $border; color: $text3; }
QPushButton#Danger { background: $danger; color: #ffffff; border: 1px solid $danger; }
QPushButton#Danger:hover { background: $danger; border-color: $text; }
QPushButton#SegBtn { background: transparent; border: 1px solid $border; border-radius: 10px; padding: 7px 14px; color: $text2; }
QPushButton#SegBtn:hover { color: $text; }
QPushButton#SegBtn:checked { background: $selection; border-color: $accent; color: $text; }
QPushButton#SideBtn {
    background: transparent; border: none; text-align: left; padding: 8px 10px;
    color: $text2; border-radius: 8px; font-weight: 500;
}
QPushButton#SideBtn:hover { background: $surface2; color: $text; }
QPushButton#SideBtn[active="true"] { background: $selection; color: $text; font-weight: 600; }
QPushButton#SideBtn::menu-indicator { width: 0; image: none; }
QPushButton#Chip {
    background: transparent; border: 1px dashed $border; border-radius: 9px;
    padding: 4px 10px; font-size: 12px; font-weight: 500; color: $text2;
}
QPushButton#Chip:hover { border-color: $accent; color: $text; }
QToolButton#Ghost { background: transparent; border: none; padding: 6px; border-radius: 8px; }
QToolButton#Ghost:hover { background: $surface2; }
QToolButton#Ghost:pressed { background: $border; }

QFrame#Card { background: $surface; border: 1px solid $border; border-radius: 14px; }
QFrame#UnlockCard { background: $surface; border: 1px solid $border; border-radius: 20px; }
QFrame#Divider { background: $border; max-height: 1px; min-height: 1px; border: none; }

QCheckBox { spacing: 9px; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 6px; border: 1px solid $border; background: $input; }
QCheckBox::indicator:hover { border-color: $accent; }
QCheckBox::indicator:checked { background: $accent; border-color: $accent; image: url($check); }

QSlider::groove:horizontal { height: 6px; background: $surface2; border-radius: 3px; }
QSlider::sub-page:horizontal { background: $accent; border-radius: 3px; }
QSlider::handle:horizontal { background: #ffffff; border: 3px solid $accent; width: 12px; height: 12px; margin: -6px 0; border-radius: 9px; }

QTableWidget {
    background: $surface; border: 1px solid $border; border-radius: 12px;
    gridline-color: $border; alternate-background-color: $surface2;
}
QTableWidget::item { padding: 4px 8px; }
QHeaderView::section {
    background: $surface2; color: $text2; border: none; border-bottom: 1px solid $border;
    padding: 7px 8px; font-weight: 700;
}
QTableCornerButton::section { background: $surface2; border: none; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: $border; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: $text3; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: $border; border-radius: 4px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }

QMenu { background: $surface; border: 1px solid $border; border-radius: 10px; padding: 6px; }
QMenu::item { padding: 7px 26px 7px 12px; border-radius: 6px; }
QMenu::icon { padding-left: 10px; }
QMenu::item:selected { background: $selection; }
QMenu::separator { height: 1px; background: $border; margin: 5px 8px; }
QMenu::indicator { width: 14px; height: 14px; left: 6px; }
QMenu::indicator:checked { image: url($check_accent); }
QToolTip { background: $surface2; color: $text; border: 1px solid $border; padding: 5px 9px; border-radius: 6px; }
""")


def qss() -> str:
    c = current
    return QSS.substitute(
        **c,
        chevron=icons.png_file("chevron-down", c["text2"], 14),
        check=icons.png_file("check", "#ffffff", 14, 3.0),
        check_accent=icons.png_file("check", c["accent"], 14, 3.0),
    )


def apply(app) -> None:
    c = current
    # Macen a Qt alapból elrejti a menüikonokat (egyes macOS-verziókon mégis látszanak) – mindenhol mutassuk
    from PySide6.QtCore import Qt
    app.setAttribute(Qt.AA_DontShowIconsInMenus, False)
    pal = QPalette()
    for role, key in [
        (QPalette.Window, "bg"), (QPalette.WindowText, "text"), (QPalette.Base, "input"),
        (QPalette.AlternateBase, "surface2"), (QPalette.Text, "text"),
        (QPalette.Button, "surface2"), (QPalette.ButtonText, "text"),
        (QPalette.Highlight, "accent"), (QPalette.ToolTipBase, "surface2"),
        (QPalette.ToolTipText, "text"), (QPalette.PlaceholderText, "text3"),
        (QPalette.Link, "accent"),
    ]:
        pal.setColor(role, QColor(c[key]))
    pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    app.setPalette(pal)
    app.setStyleSheet(qss())
    install_rounded_menus(app)
    try:  # Qt 6.8+: natív címsor is igazodjon (macOS / Windows 11)
        app.styleHints().setColorScheme(
            Qt.ColorScheme.Light if c["name"] == "light" else Qt.ColorScheme.Dark)
    except Exception:  # noqa: BLE001
        pass


class RoundedMenus(QObject):
    """A legördülő menük sarkai is legyenek kerekek (átlátszó ablakháttér + QSS sugár)."""

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Polish and isinstance(obj, QMenu) and not obj.property("_rounded"):
            obj.setProperty("_rounded", True)
            obj.setWindowFlags(obj.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
            obj.setAttribute(Qt.WA_TranslucentBackground, True)
        return False


_rounded = None


def install_rounded_menus(app) -> None:
    global _rounded
    if _rounded is None:
        _rounded = RoundedMenus()
        app.installEventFilter(_rounded)
