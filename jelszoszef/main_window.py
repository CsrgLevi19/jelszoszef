"""Főablak: oldalsáv, lista, részletek."""
from __future__ import annotations

import os
import shutil
import sys
import time
from collections import Counter

from PySide6.QtCore import QEvent, QObject, QRect, QSize, QStandardPaths, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QActionGroup, QColor, QDesktopServices, QFont, QFontMetrics, QIcon, QKeySequence, QPainter
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu,
                               QPushButton, QScrollArea, QStackedLayout, QStackedWidget, QStyle,
                               QStyledItemDelegate, QVBoxLayout, QWidget)

from . import __version__, backup, dialogs, excel_io, frissites, icons, theme
from .passwords import (HISTORY_MAX, OLD_DAYS, USERNAME_ONLY, age_days, age_text, domain_of, is_weak, match_rank,
                        normalize, open_url)
from .unlock import UnlockPage
from .vault import Entry, Vault
from .widgets import (FieldCard, StrengthRow, Toast, app_pixmap, avatar_pixmap, draw_avatar,
                      ghost_button, mono_font)

ROLE_ENTRY = Qt.UserRole + 1
ROLE_KEY = Qt.UserRole + 2
ROLE_ICON = Qt.UserRole + 3
ROLE_COUNT = Qt.UserRole + 4
ROLE_HEADER = Qt.UserRole + 5

CLIP_SECONDS = 30
LOCK_CHOICES = [(1, "1 perc"), (5, "5 perc"), (15, "15 perc"), (30, "30 perc"), (0, "Soha (bezáráskor sem)")]


# ---------------------------------------------------------------------------
class NavDelegate(QStyledItemDelegate):
    def sizeHint(self, opt, idx):
        return QSize(opt.rect.width(), 34 if idx.data(ROLE_HEADER) else 36)

    def paint(self, p: QPainter, opt, idx):
        c = theme.current
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = opt.rect
        if idx.data(ROLE_HEADER):
            f = QFont(opt.font)
            f.setPixelSize(11)
            f.setWeight(QFont.Bold)
            f.setLetterSpacing(QFont.AbsoluteSpacing, 0.8)
            p.setFont(f)
            p.setPen(QColor(c["text3"]))
            p.drawText(r.adjusted(10, 10, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, idx.data(Qt.DisplayRole))
            p.restore()
            return
        sel = opt.state & QStyle.State_Selected
        hov = opt.state & QStyle.State_MouseOver
        if sel or hov:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c["selection"] if sel else c["surface2"]))
            p.drawRoundedRect(r.adjusted(0, 1, 0, -1), 8, 8)
        col = c["accent"] if sel else c["icon"]
        name = idx.data(ROLE_ICON)
        fill = "none"
        if name == "star" and sel:
            fill = col
        pm = icons.pixmap(name, col, 16, fill)
        p.drawPixmap(r.left() + 10, r.center().y() - 8, pm)
        f = QFont(opt.font)
        f.setPixelSize(13)
        f.setWeight(QFont.DemiBold if sel else QFont.Medium)
        p.setFont(f)
        p.setPen(QColor(c["text"] if sel else c["text2"]))
        count = str(idx.data(ROLE_COUNT) or "")
        text_rect = r.adjusted(36, 0, -40, 0)
        text = QFontMetrics(f).elidedText(idx.data(Qt.DisplayRole), Qt.ElideRight, text_rect.width())
        p.drawText(text_rect, Qt.AlignLeft | Qt.AlignVCenter, text)
        f.setPixelSize(12)
        f.setWeight(QFont.Medium)
        p.setFont(f)
        p.setPen(QColor(c["text3"]))
        p.drawText(r.adjusted(0, 0, -10, 0), Qt.AlignRight | Qt.AlignVCenter, count)
        p.restore()


class EntryDelegate(QStyledItemDelegate):
    def __init__(self, parent, dup_lookup):
        super().__init__(parent)
        self.dup_lookup = dup_lookup

    def sizeHint(self, opt, idx):
        return QSize(opt.rect.width(), 34 if idx.data(ROLE_HEADER) else 64)

    def paint(self, p: QPainter, opt, idx):
        c = theme.current
        if idx.data(ROLE_HEADER):  # elválasztó: „Csak a felhasználónévben szerepel”
            p.save()
            f = QFont(opt.font)
            f.setPixelSize(11)
            f.setWeight(QFont.DemiBold)
            f.setLetterSpacing(QFont.AbsoluteSpacing, 0.6)
            p.setFont(f)
            p.setPen(QColor(c["text3"]))
            p.drawText(opt.rect.adjusted(14, 10, -10, 0), Qt.AlignLeft | Qt.AlignVCenter, idx.data(Qt.DisplayRole))
            p.restore()
            return
        e: Entry = idx.data(ROLE_ENTRY)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = opt.rect.adjusted(0, 2, 0, -2)
        sel = opt.state & QStyle.State_Selected
        if sel or opt.state & QStyle.State_MouseOver:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c["selection"] if sel else c["surface"]))
            p.drawRoundedRect(r, 12, 12)
        av = QRect(r.left() + 12, r.center().y() - 19, 38, 38)
        draw_avatar(p, av, e.title, 10, "wifi" if e.is_wifi else None)

        right_pad = 14
        badges = []
        if e.favorite:
            badges.append(icons.pixmap("star", c["warn"], 14, c["warn"]))
        if is_weak(e.password) or self.dup_lookup(e):
            badges.append(icons.pixmap("alert", c["danger"], 14))
        bx = r.right() - right_pad
        for pm in badges:
            bx -= 14
            p.drawPixmap(bx, r.center().y() - 7, pm)
            bx -= 6
        tx = av.right() + 13
        tw = bx - tx - 6

        f = QFont(opt.font)
        f.setPixelSize(14)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor(c["text"]))
        p.drawText(QRect(tx, r.top() + 11, tw, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   QFontMetrics(f).elidedText(e.title, Qt.ElideRight, tw))
        f.setPixelSize(12)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(QColor(c["text2"]))
        sub = e.username or domain_of(e.url) or e.category or "—"
        p.drawText(QRect(tx, r.top() + 32, tw, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   QFontMetrics(f).elidedText(sub, Qt.ElideRight, tw))
        p.restore()


# ---------------------------------------------------------------------------
class DetailPanel(QWidget):
    def __init__(self, win: "MainWindow"):
        super().__init__()
        self.win = win
        self.entry: Entry | None = None
        self.revealed = False
        self.setObjectName("DetailPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        c = theme.current
        self.stack = QStackedLayout(self)

        # Üres állapot
        empty = QWidget()
        ev = QVBoxLayout(empty)
        ev.addStretch()
        ic = QLabel()
        ic.setPixmap(icons.pixmap("shield", c["text3"], 56, stroke=1.5))
        ic.setAlignment(Qt.AlignCenter)
        t = QLabel("Válassz egy elemet")
        t.setObjectName("H1")
        t.setAlignment(Qt.AlignCenter)
        s = QLabel("A részletek itt jelennek meg.\nÚj elemet a  +  gombbal vagy Excel-importtal adhatsz hozzá.")
        s.setObjectName("Muted")
        s.setAlignment(Qt.AlignCenter)
        ev.addWidget(ic)
        ev.addSpacing(10)
        ev.addWidget(t)
        ev.addWidget(s)
        ev.addStretch()
        self.stack.addWidget(empty)

        # Részletnézet
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("DetailContent")
        scroll.setWidget(content)
        v = QVBoxLayout(content)
        v.setContentsMargins(40, 34, 40, 30)
        v.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(16)
        self.avatar = QLabel()
        head.addWidget(self.avatar, 0, Qt.AlignTop)
        tv = QVBoxLayout()
        tv.setSpacing(6)
        self.title = QLabel()
        self.title.setObjectName("Title")
        self.title.setWordWrap(True)
        self.title.setTextInteractionFlags(Qt.TextSelectableByMouse)
        chips = QHBoxLayout()
        chips.setSpacing(6)
        self.chip_cat = QLabel()
        self.chip_cat.setObjectName("Chip")
        self.chip_dom = QLabel()
        self.chip_dom.setObjectName("Chip")
        chips.addWidget(self.chip_cat)
        chips.addWidget(self.chip_dom)
        chips.addStretch()
        tv.addWidget(self.title)
        tv.addLayout(chips)
        head.addLayout(tv, 1)
        self.fav_btn = ghost_button("star", "Kedvenc", 20)
        self.fav_btn.clicked.connect(lambda: self.entry and win.toggle_fav(self.entry))
        self.edit_btn = QPushButton("  Szerkesztés")
        self.edit_btn.setIcon(icons.icon("edit", c["icon"], 15))
        self.edit_btn.setCursor(Qt.PointingHandCursor)
        self.edit_btn.clicked.connect(lambda: self.entry and win.edit_entry(self.entry))
        self.del_btn = ghost_button("trash", "Lomtárba helyezés", 19, c["danger"])
        self.del_btn.clicked.connect(lambda: self.entry and win.delete_entry(self.entry))
        self.restore_btn = QPushButton("  Visszaállítás")
        self.restore_btn.setObjectName("Primary")
        self.restore_btn.setIcon(icons.icon("refresh", "#ffffff", 15))
        self.restore_btn.setCursor(Qt.PointingHandCursor)
        self.restore_btn.clicked.connect(lambda: self.entry and win.restore_entry(self.entry))
        self.purge_btn = QPushButton("Végleges törlés")
        self.purge_btn.setCursor(Qt.PointingHandCursor)
        self.purge_btn.clicked.connect(lambda: self.entry and win.purge_entry(self.entry))
        for b in (self.fav_btn, self.edit_btn, self.del_btn, self.restore_btn, self.purge_btn):
            head.addWidget(b, 0, Qt.AlignTop)
        v.addLayout(head)
        v.addSpacing(10)

        self.user_card = FieldCard("Felhasználónév")
        self.user_card.add_button("copy", "Másolás", lambda: win.copy(self.entry.username, "Felhasználónév"))
        v.addWidget(self.user_card)

        self.pw_card = FieldCard("Jelszó")
        self.pw_card.value.setFont(mono_font(16))
        self.eye_btn = self.pw_card.add_button("eye", "Megjelenítés", self.toggle_reveal)
        self.pw_card.add_button("copy", "Másolás", lambda: win.copy(self.entry.password, "Jelszó", secret=True))
        self.pw_strength = StrengthRow()
        self.pw_warn = QLabel()
        self.pw_warn.setObjectName("Warn")
        self.pw_warn.setWordWrap(True)
        self.pw_card.extra.addSpacing(4)
        self.pw_card.extra.addWidget(self.pw_strength)
        agerow = QHBoxLayout()
        agerow.setSpacing(8)
        self.pw_age = QLabel()
        self.pw_age.setObjectName("Faint")
        self.hist_btn = QPushButton()
        self.hist_btn.setObjectName("SideBtn")
        self.hist_btn.setIcon(icons.icon("clock", c["icon"], 14))
        self.hist_btn.setCursor(Qt.PointingHandCursor)
        self.hist_btn.clicked.connect(lambda: self.entry and win.show_history(self.entry))
        agerow.addWidget(self.pw_age)
        agerow.addStretch()
        agerow.addWidget(self.hist_btn)
        self.pw_card.extra.addLayout(agerow)
        self.pw_card.extra.addWidget(self.pw_warn)
        v.addWidget(self.pw_card)
        self.qr_btn = QPushButton("  QR-kód megjelenítése vendégeknek")
        self.qr_btn.setObjectName("Primary")
        self.qr_btn.setMinimumHeight(42)
        self.qr_btn.setIcon(icons.icon("qr", "#ffffff", 16))
        self.qr_btn.setCursor(Qt.PointingHandCursor)
        self.qr_btn.setToolTip("Beolvasással jelszó nélkül csatlakoznak – nyomtatható kártya is")
        self.qr_btn.clicked.connect(lambda: self.entry and win.show_wifi_qr(self.entry))
        v.addWidget(self.qr_btn)

        self.url_card = FieldCard("Webcím")
        self.url_card.value.setOpenExternalLinks(True)
        self.url_card.value.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.url_card.add_button("external", "Megnyitás böngészőben",
                                 lambda: QDesktopServices.openUrl(QUrl(open_url(self.entry.url))))
        self.url_card.add_button("copy", "Másolás", lambda: win.copy(self.entry.url, "Webcím"))
        v.addWidget(self.url_card)

        self.cf_box = QVBoxLayout()
        self.cf_box.setSpacing(12)
        v.addLayout(self.cf_box)
        self._cf_cards: list = []

        self.notes_card = FieldCard("Megjegyzés")
        self.notes_card.value.setStyleSheet("font-size: 14px;")
        self.notes_card.add_button("copy", "Másolás", lambda: win.copy(self.entry.notes, "Megjegyzés"))
        v.addWidget(self.notes_card)

        v.addSpacing(6)
        self.meta = QLabel()
        self.meta.setObjectName("Faint")
        v.addWidget(self.meta)
        v.addStretch()
        self.stack.addWidget(scroll)

        # Több elem kijelölve
        multi = QWidget()
        mv = QVBoxLayout(multi)
        mv.addStretch()
        mic = QLabel()
        mic.setPixmap(icons.pixmap("layers", c["accent"], 56, stroke=1.5))
        mic.setAlignment(Qt.AlignCenter)
        self.multi_title = QLabel()
        self.multi_title.setObjectName("H1")
        self.multi_title.setAlignment(Qt.AlignCenter)
        self.multi_sub = QLabel()
        self.multi_sub.setObjectName("Muted")
        self.multi_sub.setAlignment(Qt.AlignCenter)
        self.multi_sub.setWordWrap(True)
        mv.addWidget(mic)
        mv.addSpacing(10)
        mv.addWidget(self.multi_title)
        mv.addWidget(self.multi_sub)
        mv.addSpacing(18)
        brow = QHBoxLayout()
        brow.addStretch()
        self.multi_del = QPushButton()
        self.multi_del.setObjectName("Danger")
        self.multi_del.setMinimumHeight(42)
        self.multi_del.setCursor(Qt.PointingHandCursor)
        self.multi_del.clicked.connect(win.delete_selected)
        self.multi_restore = QPushButton()
        self.multi_restore.setObjectName("Primary")
        self.multi_restore.setMinimumHeight(42)
        self.multi_restore.setIcon(icons.icon("refresh", "#ffffff", 15))
        self.multi_restore.setCursor(Qt.PointingHandCursor)
        self.multi_restore.clicked.connect(win.restore_selected)
        self.multi_clear = QPushButton("Kijelölés megszüntetése")
        self.multi_clear.setMinimumHeight(42)
        self.multi_clear.setCursor(Qt.PointingHandCursor)
        self.multi_clear.clicked.connect(win.clear_selection)
        for b in (self.multi_restore, self.multi_del, self.multi_clear):
            brow.addWidget(b)
        brow.addStretch()
        mv.addLayout(brow)
        mv.addStretch()
        self.stack.addWidget(multi)

    def show_multi(self, n: int, in_trash: bool = False):
        self.entry = None
        self.multi_title.setText(f"{n} elem kijelölve")
        if in_trash:
            self.multi_sub.setText("Visszaállíthatod vagy véglegesen törölheted őket egyszerre.")
            self.multi_del.setText(f"  {n} elem végleges törlése")
        else:
            self.multi_sub.setText("A törölt elemek a Lomtárba kerülnek, és 30 napig visszaállíthatók.\n"
                                   "Tipp: Ctrl+A (Macen ⌘+A) az egész lista kijelölése.")
            self.multi_del.setText(f"  {n} elem törlése")
        self.multi_del.setIcon(icons.icon("trash", "#ffffff", 15))
        self.multi_restore.setText(f"  {n} elem visszaállítása")
        self.multi_restore.setVisible(in_trash)
        self.stack.setCurrentIndex(2)

    def _render_custom_fields(self, e: Entry):
        for card in self._cf_cards:
            self.cf_box.removeWidget(card)
            card.hide()
            card.deleteLater()
        self._cf_cards = []
        c = theme.current
        for f in e.fields:
            card = FieldCard(f.get("name") or "Mező")
            value = f.get("value", "")
            if f.get("hidden"):
                card.lbl.setText(card.lbl.text() + "   ·   REJTETT")
                card.value.setFont(mono_font(15))
                card.value.setText("•" * 8)
                state = {"shown": False}
                eye = card.add_button("eye", "Megjelenítés", lambda: None)

                def toggle(_=False, cv=card.value, val=value, st=state, b=eye):
                    st["shown"] = not st["shown"]
                    cv.setText(val if st["shown"] else "•" * 8)
                    b.setIcon(icons.icon("eye-off" if st["shown"] else "eye", c["icon"], 17))

                eye.clicked.disconnect()
                eye.clicked.connect(toggle)
                card.add_button("copy", "Másolás",
                                lambda _=False, val=value, nm=f.get("name"): self.win.copy(val, nm or "Mező", secret=True))
            else:
                card.value.setText(value)
                card.add_button("copy", "Másolás",
                                lambda _=False, val=value, nm=f.get("name"): self.win.copy(val, nm or "Mező"))
            self.cf_box.addWidget(card)
            self._cf_cards.append(card)

    def toggle_reveal(self):
        self.revealed = not self.revealed
        self._render_pw()

    def _render_pw(self):
        c = theme.current
        e = self.entry
        self.pw_card.value.setText(e.password if self.revealed else "•" * 12)
        self.eye_btn.setIcon(icons.icon("eye-off" if self.revealed else "eye", c["icon"], 17))

    def show_entry(self, e: Entry | None, dup_count: int = 0, in_trash: bool = False):
        self.entry = e
        for b in (self.fav_btn, self.edit_btn, self.del_btn):
            b.setVisible(not in_trash)
        for b in (self.restore_btn, self.purge_btn):
            b.setVisible(in_trash)
        if e is None:
            self.stack.setCurrentIndex(0)
            return
        c = theme.current
        if self.stack.currentIndex() == 0 or getattr(self, "_last_id", None) != e.id:
            self.revealed = False
        self._last_id = e.id
        self.stack.setCurrentIndex(1)
        self.avatar.setPixmap(avatar_pixmap(e.title, 64, 16, "wifi" if e.is_wifi else None))
        self.user_card.lbl.setText("HÁLÓZAT NEVE (SSID)" if e.is_wifi else "FELHASZNÁLÓNÉV")
        self.qr_btn.setVisible(e.is_wifi and not in_trash)
        self.title.setText(e.title)
        self.chip_cat.setText(e.category)
        self.chip_cat.setVisible(bool(e.category))
        dom = domain_of(e.url)
        if e.is_wifi:
            from .excel_io import kind_to_text
            dom = kind_to_text(e)
        self.chip_dom.setText(dom)
        self.chip_dom.setVisible(bool(dom))
        self.fav_btn.setIcon(icons.icon("star", c["warn"] if e.favorite else c["icon"], 20,
                                        c["warn"] if e.favorite else "none"))
        self.fav_btn.setToolTip("Eltávolítás a kedvencek közül" if e.favorite else "Kedvencekhez adás")

        self.user_card.setVisible(bool(e.username))
        self.user_card.value.setText(e.username)

        self.pw_card.setVisible(bool(e.password))
        if e.password:
            self._render_pw()
            self.pw_strength.set_password(e.password)
            days = age_days(e.pw_since)
            self.pw_age.setText(f"Utoljára módosítva: {age_text(e.pw_since)}")
            self.pw_age.setStyleSheet(f"color: {c['warn']}; font-weight: 600;" if days >= OLD_DAYS else "")
            self.hist_btn.setText(f" Előzmények ({len(e.history)})")
            self.hist_btn.setVisible(bool(e.history))
            warn = []
            if days >= OLD_DAYS:
                warn.append(f"Ezt a jelszót {age_text(e.pw_since)} nem cserélted.")
            if is_weak(e.password):
                warn.append("Gyenge jelszó — érdemes lecserélni.")
            if dup_count > 1:
                warn.append(f"Ez a jelszó {dup_count - 1} másik elemnél is szerepel.")
            self.pw_warn.setText("  ".join(warn))
            self.pw_warn.setVisible(bool(warn))

        self.url_card.setVisible(bool(e.url))
        if e.url:
            href = open_url(e.url).replace('"', "%22")
            self.url_card.value.setText(
                f'<a href="{href}" style="color:{c["accent"]}; text-decoration:none;">'
                f'{e.url.replace("<", "&lt;")}</a>')

        self._render_custom_fields(e)
        self.notes_card.setVisible(bool(e.notes))
        self.notes_card.value.setText(e.notes)
        fmt = "%Y. %m. %d. %H:%M"
        if in_trash:
            left = max(0, 30 - int((time.time() - e.deleted) // 86400))
            self.meta.setText(f"Lomtárba került: {time.strftime(fmt, time.localtime(e.deleted))}   ·   "
                              f"még {left} napig visszaállítható")
            return
        self.meta.setText(f"Létrehozva: {time.strftime(fmt, time.localtime(e.created))}   ·   "
                          f"Módosítva: {time.strftime(fmt, time.localtime(e.updated))}")


# ---------------------------------------------------------------------------
class ActivityFilter(QObject):
    def __init__(self, cb):
        super().__init__()
        self.cb = cb

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.KeyPress, QEvent.MouseButtonPress, QEvent.Wheel):
            self.cb()
        return False


# ---------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self, vault_path: str, settings, agent=None):
        super().__init__()
        self.agent = agent
        self.settings = settings
        self.vault = Vault(vault_path)
        self.setWindowTitle("Jelszószéf")
        self.setMinimumSize(980, 620)
        self.filter_key = ("all", None)
        self.selected_id: str | None = None
        self._dup_counts: Counter = Counter()

        self.lock_timer = QTimer(self, singleShot=True)
        self.lock_timer.timeout.connect(self.lock)
        self.clip_timer = QTimer(self, singleShot=True, interval=CLIP_SECONDS * 1000)
        self.clip_timer.timeout.connect(self._clear_clipboard)
        self._clip_text = None
        self.activity = ActivityFilter(self._on_activity)
        QApplication.instance().installEventFilter(self.activity)

        self._build_ui()
        self._build_actions()
        self.toast = Toast(self)

        geo = self.settings.value("geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        else:
            self.resize(1180, 740)

        # Frissítések keresése – csak ha a felhasználó bekapcsolta (alapból KI: offline program)
        self._upd_checker = None
        self._upd_info = None
        self._upd_skipped = None
        self._upd_running = False
        self._upd_ready = False
        self.upd_timer = QTimer(self, interval=30 * 60 * 1000)
        self.upd_timer.timeout.connect(self.check_update)
        if self.update_check_enabled:
            QTimer.singleShot(1500, self.check_update)
            self.upd_timer.start()

    # --- UI felépítése ---------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        cv = QVBoxLayout(central)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(0)
        cv.addWidget(self._build_update_bar())
        self.stack = QStackedWidget()
        cv.addWidget(self.stack, 1)
        self.setCentralWidget(central)
        self.unlock_page = UnlockPage(self.vault)
        self.unlock_page.unlocked.connect(self._on_unlocked)
        self.stack.addWidget(self.unlock_page)
        self.stack.addWidget(self._build_vault_page())

    def _side_btn(self, icon_name, text, cb=None) -> QPushButton:
        b = QPushButton("  " + text)
        b.setObjectName("SideBtn")
        b.setIcon(icons.icon(icon_name, theme.current["icon"], 16))
        b.setIconSize(QSize(16, 16))
        b.setCursor(Qt.PointingHandCursor)
        if cb:
            b.clicked.connect(cb)
        return b

    def _build_vault_page(self) -> QWidget:
        c = theme.current
        page = QWidget()
        page.setObjectName("Root")
        h = QHBoxLayout(page)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        # Oldalsáv
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(236)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(12, 18, 12, 12)
        sv.setSpacing(2)
        brand = QHBoxLayout()
        brand.setContentsMargins(6, 0, 0, 0)
        logo = QLabel()
        logo.setPixmap(app_pixmap(30))
        name = QLabel("Jelszószéf")
        name.setObjectName("AppName")
        brand.addWidget(logo)
        brand.addSpacing(4)
        brand.addWidget(name)
        brand.addStretch()
        sv.addLayout(brand)
        sv.addSpacing(16)

        self.nav = QListWidget()
        self.nav.setObjectName("Nav")
        self.nav.setItemDelegate(NavDelegate(self.nav))
        self.nav.setMouseTracking(True)
        self.nav.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.nav.itemSelectionChanged.connect(self._on_nav)
        sv.addWidget(self.nav, 1)

        sv.addSpacing(4)
        self.trash_btn = self._side_btn("trash", "Lomtár", self._open_trash)
        sv.addWidget(self.trash_btn)
        self.import_btn = self._side_btn("import", "Importálás…", self.import_menu)
        self.import_btn.setToolTip("Excel / CSV fájlból vagy böngészőből")
        sv.addWidget(self.import_btn)
        sv.addWidget(self._side_btn("export", "Exportálás", self.export_file))
        sv.addWidget(self._side_btn("wand", "Jelszógenerátor", self.open_generator))
        more = self._side_btn("more", "Beállítások")
        self.settings_menu = self._build_settings_menu()
        more.clicked.connect(lambda: self.settings_menu.exec(more.mapToGlobal(more.rect().topRight())))
        sv.addWidget(more)
        sv.addSpacing(4)
        lock = self._side_btn("lock", "Zárolás", self.lock_all)
        lock.setToolTip("Zárolás (Ctrl+L)")
        sv.addWidget(lock)

        # Lista panel
        lp = QFrame()
        lp.setObjectName("ListPanel")
        lp.setFixedWidth(350)
        lv = QVBoxLayout(lp)
        lv.setContentsMargins(14, 20, 14, 10)
        lv.setSpacing(12)
        top = QHBoxLayout()
        top.setContentsMargins(6, 0, 0, 0)
        tl = QVBoxLayout()
        tl.setSpacing(0)
        self.list_title = QLabel("Minden elem")
        self.list_title.setObjectName("H1")
        self.list_count = QLabel()
        self.list_count.setObjectName("Faint")
        tl.addWidget(self.list_title)
        tl.addWidget(self.list_count)
        top.addLayout(tl, 1)
        add = QPushButton("  Új")
        add.setObjectName("Primary")
        add.setIcon(icons.icon("plus", "#ffffff", 16))
        add.setCursor(Qt.PointingHandCursor)
        add.setToolTip("Új elem (Ctrl+N)")
        add.clicked.connect(self.new_entry)
        top.addWidget(add, 0, Qt.AlignVCenter)
        lv.addLayout(top)

        self.search = QLineEdit()
        self.search.setObjectName("Search")
        self.search.setPlaceholderText("Keresés…")
        self.search.addAction(icons.icon("search", c["text3"], 16), QLineEdit.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._on_search)
        lv.addWidget(self.search)

        self.list_stack = QStackedWidget()
        self.list = QListWidget()
        self.list.setObjectName("Entries")
        self.list.setItemDelegate(EntryDelegate(self.list, lambda e: self._dup_counts.get(e.password, 0) > 1))
        self.list.setMouseTracking(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.setSelectionMode(QListWidget.ExtendedSelection)  # Ctrl/Shift+kattintás, Ctrl+A
        self.list.currentItemChanged.connect(self._on_select)
        self.list.itemSelectionChanged.connect(self._on_selection_changed)
        del_act = QAction(self.list)
        del_act.setShortcuts([QKeySequence(Qt.Key_Delete), QKeySequence(Qt.Key_Backspace)])
        del_act.setShortcutContext(Qt.WidgetShortcut)
        del_act.triggered.connect(self.delete_selected)
        self.list.addAction(del_act)
        self.list.itemDoubleClicked.connect(
            lambda it: it.data(ROLE_ENTRY) and self.copy(it.data(ROLE_ENTRY).password, "Jelszó", secret=True))
        self.list_stack.addWidget(self.list)
        self.list_stack.addWidget(self._build_empty_vault())
        nores = QLabel("Nincs találat")
        nores.setObjectName("Muted")
        nores.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        nores.setContentsMargins(0, 40, 0, 0)
        self.list_stack.addWidget(nores)
        lv.addWidget(self.list_stack, 1)
        self.empty_trash_btn = QPushButton("  Lomtár ürítése")
        self.empty_trash_btn.setIcon(icons.icon("trash", c["danger"], 15))
        self.empty_trash_btn.setCursor(Qt.PointingHandCursor)
        self.empty_trash_btn.clicked.connect(self.empty_trash)
        self.empty_trash_btn.hide()
        lv.addWidget(self.empty_trash_btn)
        hint = QLabel("Dupla kattintás: jelszó másolása  ·  Ctrl/Shift+kattintás: több kijelölése"
                      if sys.platform != "darwin" else
                      "Dupla kattintás: jelszó másolása  ·  ⌘/Shift+kattintás: több kijelölése")
        hint.setWordWrap(True)
        hint.setObjectName("Faint")
        hint.setAlignment(Qt.AlignCenter)
        lv.addWidget(hint)

        self.detail = DetailPanel(self)
        h.addWidget(side)
        h.addWidget(lp)
        h.addWidget(self.detail, 1)
        return page

    def _build_empty_vault(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(10, 30, 10, 10)
        v.setSpacing(10)
        ic = QLabel()
        ic.setPixmap(icons.pixmap("sheet", theme.current["accent"], 44, stroke=1.6))
        ic.setAlignment(Qt.AlignCenter)
        t = QLabel("Még üres a széf")
        t.setObjectName("H1")
        t.setAlignment(Qt.AlignCenter)
        s = QLabel("Töltsd be a jelszavaidat egy Excel táblázatból, vagy add hozzá őket egyenként.")
        s.setObjectName("Muted")
        s.setWordWrap(True)
        s.setAlignment(Qt.AlignCenter)
        b1 = QPushButton("  Importálás Excelből")
        b1.setObjectName("Primary")
        b1.setIcon(icons.icon("import", "#ffffff", 16))
        b1.clicked.connect(self.import_file)
        b3 = QPushButton("  Importálás böngészőből")
        b3.setIcon(icons.icon("link", theme.current["icon"], 16))
        b3.clicked.connect(self.import_browser)
        b2 = QPushButton("  Minta Excel mentése")
        b2.setIcon(icons.icon("sheet", theme.current["icon"], 16))
        b2.clicked.connect(self.save_template)
        for b in (b1, b3, b2):
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(40)
        v.addWidget(ic)
        v.addWidget(t)
        v.addWidget(s)
        v.addSpacing(8)
        v.addWidget(b1)
        v.addWidget(b3)
        v.addWidget(b2)
        v.addStretch()
        return w

    def _build_settings_menu(self) -> QMenu:
        m = QMenu(self)
        m.addAction(icons.icon("key", theme.current["icon"], 16), "Mesterjelszó módosítása…",
                    self.change_master)
        sub = m.addMenu(icons.icon("clock", theme.current["icon"], 16), "Automatikus zárolás")
        grp = QActionGroup(sub)
        cur = int(self.settings.value("lock_minutes", 5))
        for mins, label in LOCK_CHOICES:
            a = QAction(label, sub, checkable=True)
            a.setChecked(mins == cur)
            a.triggered.connect(lambda _=False, mm=mins: self._set_lock_minutes(mm))
            grp.addAction(a)
            sub.addAction(a)
        # ikon ÉS pipa: a Qt egy elemen csak az egyiket rajzolja, ezért a pipa a sor jobb szélére kerül
        on = self.update_check_enabled
        upd = QAction(icons.icon("refresh", theme.current["icon"], 16),
                      "Frissítések keresése (internet)" + ("\t✓" if on else ""), m)
        upd.triggered.connect(lambda _=False, v=not on: self._set_update_check(v))
        m.addAction(upd)
        is_dark = theme.current["name"] == "dark"
        m.addAction(icons.icon("sun" if is_dark else "moon", theme.current["icon"], 16),
                    "Világos téma" if is_dark else "Sötét téma", self.toggle_theme)
        m.addSeparator()
        if self.agent is not None:
            m.addAction(icons.icon("usb", theme.current["icon"], 16), "Mentés pendrive-ra most…",
                        self.agent.backup_now)
            rsub = m.addMenu(icons.icon("clock", theme.current["icon"], 16), "Mentési emlékeztető")
            rgrp = QActionGroup(rsub)
            cur_days = backup.interval_days(self.settings) if self.agent.enabled else 0
            for days, label in [(0, "Kikapcsolva")] + backup.INTERVAL_CHOICES:
                a = QAction(label, rsub, checkable=True)
                a.setChecked(days == cur_days)
                a.triggered.connect(lambda _=False, d=days: self._set_reminder(d))
                rgrp.addAction(a)
                rsub.addAction(a)
                if days == 0:
                    rsub.addSeparator()
            from .hotkey import CHOICES, is_active, is_custom, label as hk_label
            qsub = m.addMenu(icons.icon("search", theme.current["icon"], 16), "Gyorskereső billentyű")
            qgrp = QActionGroup(qsub)
            cur_hk = self.agent.hotkey_key
            for key in list(CHOICES) + ["custom", "off"]:
                if key == "custom":
                    text = f"Egyéni: {hk_label(cur_hk)}  (módosítás…)" if is_custom(cur_hk) else "Egyéni…"
                    a = QAction(text, qsub, checkable=True)
                    a.setChecked(is_custom(cur_hk))
                    a.triggered.connect(self._custom_hotkey)
                else:
                    a = QAction(hk_label(key), qsub, checkable=True)
                    a.setChecked(key == cur_hk or (key == "off" and not is_active(cur_hk)))
                    a.triggered.connect(lambda _=False, k=key: self._set_hotkey(k))
                qgrp.addAction(a)
                qsub.addAction(a)
            last = m.addAction("")
            last.setEnabled(False)
            m.aboutToShow.connect(lambda: last.setText(
                "Utolsó pendrive-mentés: " + backup.last_backup_text(self.settings)))
            m.addSeparator()
        m.addAction(icons.icon("save", theme.current["icon"], 16),
                    "Titkosított mentés fájlba…", self.backup)
        m.addAction(icons.icon("sheet", theme.current["icon"], 16), "Minta Excel mentése…",
                    self.save_template)
        m.addAction(icons.icon("trash", theme.current["danger"], 16), "Összes elem törlése…",
                    lambda: self._unlocked_only(self.delete_all))
        m.addAction(icons.icon("folder", theme.current["icon"], 16), "Széf mappájának megnyitása",
                    lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(self.vault.path))))
        m.addSeparator()
        ver = m.addAction(f"Jelszószéf  {__version__}")
        ver.setEnabled(False)
        return m

    def _build_actions(self):
        defs = [
            ("Új elem", "Ctrl+N", self.new_entry),
            ("Keresés", "Ctrl+F", self._focus_search),
            ("Zárolás", "Ctrl+L", self.lock_all),
            ("Importálás…", "Ctrl+I", lambda: self.import_file()),
            ("Exportálás…", "Ctrl+E", self.export_file),
            ("Jelszó másolása", "Ctrl+Shift+C", self._copy_selected_pw),
        ]
        menubar = sys.platform == "darwin"
        fm = self.menuBar().addMenu("Széf") if menubar else None
        for text, key, cb in defs:
            a = QAction(text, self)
            a.setShortcut(QKeySequence(key))
            a.triggered.connect(lambda _=False, f=cb: self._unlocked_only(f))
            self.addAction(a)
            if fm:
                fm.addAction(a)

    # --- állapot ---------------------------------------------------------
    def _unlocked_only(self, f):
        if self.vault.is_unlocked:
            f()

    def _on_activity(self):
        if self.vault.is_unlocked:
            self._restart_lock_timer()

    def _restart_lock_timer(self):
        mins = int(self.settings.value("lock_minutes", 5))
        if mins > 0:
            self.lock_timer.start(mins * 60 * 1000)
        else:
            self.lock_timer.stop()

    def _set_lock_minutes(self, mins):
        self.settings.setValue("lock_minutes", mins)
        self._restart_lock_timer()
        self.toast.show_message("Automatikus zárolás: " + dict(LOCK_CHOICES)[mins])

    def _on_unlocked(self):
        if self.agent is not None:
            self.agent.quick.start_session(self.vault)
        self.filter_key = ("all", None)
        self.selected_id = None
        self.search.clear()
        self.refresh()
        self.stack.setCurrentIndex(1)
        self._restart_lock_timer()

    def lock_all(self):
        """Kézi zárolás: a gyorskereső 1 órás munkamenete is véget ér."""
        if self.agent is not None:
            self.agent.quick.end_session()
        self.lock()

    def lock(self):
        if not self.vault.is_unlocked:
            return
        for w in QApplication.topLevelWidgets():
            if isinstance(w, QDialog) and w.isVisible():
                w.reject()
        self.vault.lock()
        self.lock_timer.stop()
        if self.agent is not None and self.agent.quick.session_vault is None:
            self.agent.quick.on_locked()
        self.list.clear()
        self.detail.show_entry(None)
        self.search.clear()
        self.unlock_page.reset()
        self.stack.setCurrentIndex(0)

    def _save(self) -> bool:
        try:
            self.vault.save()
            return True
        except Exception as ex:  # noqa: BLE001
            dialogs.info(self, "Mentési hiba", f"Nem sikerült menteni a széfet:\n{ex}")
            return False

    # --- lista / szűrés --------------------------------------------------
    def _matches(self, e: Entry) -> bool:
        kind, val = self.filter_key
        if kind == "trash":
            return True
        if kind == "fav":
            return e.favorite
        if kind == "weak":
            return is_weak(e.password)
        if kind == "old":
            return bool(e.password) and age_days(e.pw_since) >= OLD_DAYS
        if kind == "dup":
            return bool(e.password) and self._dup_counts[e.password] > 1
        if kind == "cat":
            return e.category.strip() == val
        return True

    def refresh(self, select_id: str | None = None, keep_scroll: bool = False):
        es = self.vault.entries
        self._dup_counts = Counter(e.password for e in es if e.password)
        cats = sorted({e.category.strip() for e in es if e.category.strip()}, key=str.casefold)
        if self.filter_key[0] == "cat" and self.filter_key[1] not in cats:
            self.filter_key = ("all", None)

        self.nav.blockSignals(True)
        self.nav.clear()

        def add(key, text, icon_name, count):
            it = QListWidgetItem(text)
            it.setData(ROLE_KEY, key)
            it.setData(ROLE_ICON, icon_name)
            it.setData(ROLE_COUNT, count)
            self.nav.addItem(it)
            if key == self.filter_key:
                it.setSelected(True)
                self.nav.setCurrentItem(it)

        def header(text):
            it = QListWidgetItem(text)
            it.setData(ROLE_HEADER, True)
            it.setFlags(Qt.NoItemFlags)
            self.nav.addItem(it)

        add(("all", None), "Minden elem", "grid", len(es))
        add(("fav", None), "Kedvencek", "star", sum(e.favorite for e in es))
        header("BIZTONSÁG")
        add(("weak", None), "Gyenge jelszavak", "alert", sum(is_weak(e.password) for e in es))
        add(("dup", None), "Ismétlődő jelszavak", "layers",
            sum(1 for e in es if e.password and self._dup_counts[e.password] > 1))
        add(("old", None), "Régi jelszavak", "clock",
            sum(1 for e in es if e.password and age_days(e.pw_since) >= OLD_DAYS))
        if cats:
            header("KATEGÓRIÁK")
            cnt = Counter(e.category.strip() for e in es)
            for cat in cats:
                add(("cat", cat), cat, "folder", cnt[cat])
        n_trash = len(self.vault.trash)
        self.trash_btn.setText("  Lomtár" + (f"   ({n_trash})" if n_trash else ""))
        self._set_trash_active(self.filter_key[0] == "trash")
        self.nav.blockSignals(False)
        self._fill_list(select_id, keep_scroll)

    def _open_trash(self):
        self.filter_key = ("trash", None)
        self.nav.blockSignals(True)
        self.nav.clearSelection()
        self.nav.setCurrentItem(None)
        self.nav.blockSignals(False)
        self._set_trash_active(True)
        self._fill_list()

    def _set_trash_active(self, on: bool):
        self.trash_btn.setProperty("active", on)
        self.trash_btn.style().unpolish(self.trash_btn)
        self.trash_btn.style().polish(self.trash_btn)

    def _on_nav(self):
        it = self.nav.currentItem()
        if it is None or it.data(ROLE_HEADER):
            return
        self.filter_key = it.data(ROLE_KEY)
        self._set_trash_active(False)
        self._fill_list()

    def _fill_list(self, select_id: str | None = None, keep_scroll: bool = False):
        if not self.vault.is_unlocked:
            return
        titles = {"all": "Minden elem", "fav": "Kedvencek", "weak": "Gyenge jelszavak",
                  "dup": "Ismétlődő jelszavak", "old": "Régi jelszavak", "trash": "Lomtár"}
        kind, val = self.filter_key
        self.list_title.setText(val if kind == "cat" else titles[kind])
        q = normalize(self.search.text())
        items, rank = [], {}
        source = self.vault.trash if kind == "trash" else self.vault.entries
        for e in source:
            if not self._matches(e):
                continue
            r = match_rank(e, q)
            if r is None:
                continue
            rank[e.id] = r
            items.append(e)
        if kind == "trash" and not q:
            items.sort(key=lambda e: -e.deleted)
        elif q:  # a név/webcím találatok előre, a csak felhasználónévben egyezők a végére
            items.sort(key=lambda e: (rank[e.id], normalize(e.title)))
        else:
            items.sort(key=lambda e: normalize(e.title))

        want = select_id or self.selected_id
        scroll = self.list.verticalScrollBar().value()
        self.list.blockSignals(True)
        self.list.clear()
        current = None
        header_done = False
        for e in items:
            if q and rank[e.id] == USERNAME_ONLY and not header_done:
                header_done = True
                n_user = sum(1 for x in items if rank[x.id] == USERNAME_ONLY)
                h = QListWidgetItem(f"CSAK A FELHASZNÁLÓNÉVBEN SZEREPEL ({n_user})")
                h.setData(ROLE_HEADER, True)
                h.setFlags(Qt.NoItemFlags)
                self.list.addItem(h)
            it = QListWidgetItem()
            it.setData(ROLE_ENTRY, e)
            self.list.addItem(it)
            if e.id == want:
                current = it
        if current is None and self.list.count():
            current = self._first_entry_item()
        self.list.blockSignals(False)
        self.list_count.setText(f"{len(items)} elem" + ("  ·  30 nap után végleg törlődnek"
                                                         if kind == "trash" else ""))
        self.empty_trash_btn.setVisible(kind == "trash" and bool(items))

        if not self.vault.entries and kind != "trash":
            self.list_stack.setCurrentIndex(1)
        elif not items:
            self.list_stack.setCurrentIndex(2)
        else:
            self.list_stack.setCurrentIndex(0)

        if current is not None:
            self.list.setCurrentItem(current)
            if keep_scroll:  # törlés után maradjon ott a lista, ahol volt
                self.list.verticalScrollBar().setValue(scroll)
            self.list.scrollToItem(current)
            self._on_select(current)
        else:
            self._on_select(None)

    def _on_search(self):
        self.selected_id = None  # gépeléskor a legjobb találat legyen kijelölve
        self._fill_list()

    def _first_entry_item(self):
        for i in range(self.list.count()):
            if self.list.item(i).data(ROLE_ENTRY) is not None:
                return self.list.item(i)
        return None

    def _selected_entries(self) -> list:
        return [it.data(ROLE_ENTRY) for it in self.list.selectedItems() if it.data(ROLE_ENTRY) is not None]

    def _on_selection_changed(self):
        sel = self._selected_entries()
        if len(sel) > 1:
            self.detail.show_multi(len(sel), in_trash=self.filter_key[0] == "trash")
        elif self.detail.stack.currentIndex() == 2:  # többes nézetből vissza egy elemre
            self._on_select(self.list.currentItem())

    def _next_id_after(self, ids: set) -> str | None:
        """Törlés után ezt jelöljük ki: az első megmaradó elem a törölt(ek) után, különben előtte."""
        rows = [i for i in range(self.list.count()) if self.list.item(i).data(ROLE_ENTRY) is not None]
        ents = [self.list.item(i).data(ROLE_ENTRY) for i in rows]
        pos = [k for k, e in enumerate(ents) if e.id in ids]
        if not pos:
            return None
        for e in ents[max(pos) + 1:]:
            if e.id not in ids:
                return e.id
        for e in reversed(ents[:min(pos)]):
            if e.id not in ids:
                return e.id
        return None

    def _on_select(self, it, _prev=None):
        if len(self.list.selectedItems()) > 1:
            return
        e = it.data(ROLE_ENTRY) if it else None
        self.selected_id = e.id if e else self.selected_id
        self.detail.show_entry(e, self._dup_counts.get(e.password, 0) if e else 0,
                               in_trash=self.filter_key[0] == "trash")

    def clear_selection(self):
        cur = self.list.currentItem()
        self.list.clearSelection()
        if cur is not None:
            cur.setSelected(True)
        self._on_select(cur)

    def _focus_search(self):
        self.search.setFocus()
        self.search.selectAll()

    def _categories(self):
        return sorted({e.category.strip() for e in self.vault.entries if e.category.strip()},
                      key=str.casefold)

    # --- műveletek -------------------------------------------------------
    def copy(self, text: str, what: str, secret: bool = False):
        if not text:
            return
        QApplication.clipboard().setText(text)
        if secret:
            self._clip_text = text
            self.clip_timer.start()
            self.toast.show_message(f"{what} másolva — {CLIP_SECONDS} mp múlva törlődik a vágólapról")
        else:
            self.toast.show_message(f"{what} másolva")

    def _copy_selected_pw(self):
        if self.detail.entry:
            self.copy(self.detail.entry.password, "Jelszó", secret=True)

    def _clear_clipboard(self):
        cb = QApplication.clipboard()
        if self._clip_text and cb.text() == self._clip_text:
            cb.clear()
        self._clip_text = None

    def new_entry(self):
        dlg = dialogs.EntryDialog(self, None, self._categories())
        if self.filter_key[0] == "cat":
            dlg.cat.setCurrentText(self.filter_key[1])
        if dlg.exec() == QDialog.Accepted and self.vault.is_unlocked:
            e = dlg.result_entry()
            self.vault.entries.append(e)
            if self._save():
                if not self._matches(e):
                    self.filter_key = ("all", None)
                self.refresh(e.id)
                self.toast.show_message("Elem hozzáadva")

    def edit_entry(self, e: Entry):
        dlg = dialogs.EntryDialog(self, e, self._categories())
        if dlg.exec() == QDialog.Accepted and self.vault.is_unlocked:
            new = dlg.result_entry()
            self.vault.entries = [new if x.id == e.id else x for x in self.vault.entries]
            if self._save():
                self.refresh(new.id)
                self.toast.show_message("Módosítás mentve")

    def delete_entry(self, e: Entry):
        if not self.vault.is_unlocked:
            return
        nxt = self._next_id_after({e.id})
        self.vault.move_to_trash(e.id)
        self.selected_id = nxt
        if self._save():
            self.refresh(nxt, keep_scroll=True)
            self.toast.show_message(f"„{e.title}” a lomtárba került (30 napig visszaállítható)")

    def delete_selected(self):
        """Több kijelölt elem egyszerre: Lomtárba (lomtárban: végleges törlés)."""
        if not self.vault.is_unlocked:
            return
        sel = self._selected_entries()
        if not sel:
            return
        if self.filter_key[0] == "trash":
            self.purge_selected()
            return
        if len(sel) == 1:
            self.delete_entry(sel[0])
            return
        if not dialogs.confirm(self, "Kijelöltek törlése",
                               f"{len(sel)} elem a Lomtárba kerül. 30 napig visszaállíthatod őket.",
                               f"{len(sel)} elem törlése", danger=True):
            return
        ids = {e.id for e in sel}
        nxt = self._next_id_after(ids)
        for i in ids:
            self.vault.move_to_trash(i)
        self.selected_id = nxt
        if self._save():
            self.refresh(nxt, keep_scroll=True)
            self.toast.show_message(f"{len(ids)} elem a lomtárba került (30 napig visszaállítható)")

    def restore_selected(self):
        sel = self._selected_entries()
        if not sel or not self.vault.is_unlocked:
            return
        ids = {e.id for e in sel}
        nxt = self._next_id_after(ids)
        for i in ids:
            self.vault.restore_from_trash(i)
        self.selected_id = nxt
        if self._save():
            self.refresh(nxt, keep_scroll=True)
            self.toast.show_message(f"{len(ids)} elem visszaállítva")

    def purge_selected(self):
        sel = self._selected_entries()
        if not sel:
            return
        if not dialogs.confirm(self, "Végleges törlés", f"{len(sel)} elem végleges törlése.\n"
                               "Ez már nem vonható vissza.", "Végleges törlés", danger=True):
            return
        if not self.vault.is_unlocked:
            return
        ids = {e.id for e in sel}
        nxt = self._next_id_after(ids)
        self.vault.trash = [x for x in self.vault.trash if x.id not in ids]
        self.selected_id = nxt
        if self._save():
            self.refresh(nxt, keep_scroll=True)
            self.toast.show_message(f"{len(ids)} elem véglegesen törölve")

    def delete_all(self):
        """Az egész lista a Lomtárba – pl. ha rossz fájlt importáltál, és másikra cserélnéd."""
        n = len(self.vault.entries)
        if not n or not self.vault.is_unlocked:
            if not n:
                dialogs.info(self, "Üres a széf", "Nincs mit törölni.")
            return
        if not dialogs.confirm(
                self, "Összes elem törlése",
                f"Mind a {n} elem a Lomtárba kerül, és a széf üres lesz.\n\n"
                "30 napig visszaállíthatod őket a Lomtárból. Ha végleg el akarod távolítani őket "
                "(pl. mert másik listát importálsz helyettük), utána nyisd meg a Lomtárat, és "
                "nyomd meg a „Lomtár ürítése” gombot.",
                f"Mind a {n} elem törlése", danger=True):
            return
        for e in list(self.vault.entries):
            self.vault.move_to_trash(e.id)
        self.selected_id = None
        if self._save():
            self.filter_key = ("all", None)
            self.refresh()
            self.toast.show_message(f"{n} elem a lomtárba került")

    def restore_entry(self, e: Entry):
        nxt = self._next_id_after({e.id})
        self.vault.restore_from_trash(e.id)
        self.selected_id = nxt
        if self._save():
            self.refresh(nxt, keep_scroll=True)
            self.toast.show_message(f"„{e.title}” visszaállítva")

    def purge_entry(self, e: Entry):
        if dialogs.confirm(self, "Végleges törlés", f"Véglegesen törlöd: „{e.title}”?\n"
                           "Ez már nem vonható vissza.", "Végleges törlés", danger=True):
            if not self.vault.is_unlocked:
                return
            nxt = self._next_id_after({e.id})
            self.vault.trash = [x for x in self.vault.trash if x.id != e.id]
            self.selected_id = nxt
            if self._save():
                self.refresh(nxt, keep_scroll=True)
                self.toast.show_message("Véglegesen törölve")

    def empty_trash(self):
        n = len(self.vault.trash)
        if n and dialogs.confirm(self, "Lomtár ürítése", f"{n} elem végleges törlése. "
                                 "Ez nem vonható vissza.", "Lomtár ürítése", danger=True):
            if not self.vault.is_unlocked:
                return
            self.vault.trash = []
            if self._save():
                self.refresh()
                self.toast.show_message("Lomtár kiürítve")

    def toggle_fav(self, e: Entry):
        e.favorite = not e.favorite
        e.updated = time.time()
        if self._save():
            self.refresh(e.id)

    def show_wifi_qr(self, e: Entry):
        from .wifi import WifiQrDialog
        WifiQrDialog(self, e, self.toast.show_message).exec()

    def show_history(self, e: Entry):
        def restore(idx):
            if not self.vault.is_unlocked:
                return
            h = e.history[idx]
            now = time.time()
            new_hist = [x for i, x in enumerate(e.history) if i != idx]
            if e.password:
                new_hist.insert(0, {"password": e.password, "changed": e.pw_since})
            e.history = new_hist[:10]
            e.password = h["password"]
            e.pw_changed = now
            e.updated = now
            if self._save():
                self.refresh(e.id)
                self.toast.show_message("Korábbi jelszó visszaállítva")

        dialogs.HistoryDialog(self, e, lambda p: self.copy(p, "Régi jelszó", secret=True),
                              restore).exec()

    def open_generator(self):
        dlg = dialogs.GeneratorDialog(self)
        if dlg.exec() == QDialog.Accepted:
            self.copy(dlg.password(), "Jelszó", secret=True)

    def change_master(self):
        if dialogs.ChangeMasterDialog(self, self.vault).exec() == QDialog.Accepted:
            self.toast.show_message("Mesterjelszó módosítva")

    def _docs_dir(self):
        return QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)

    def import_menu(self):
        m = QMenu(self)
        m.addAction(icons.icon("sheet", theme.current["icon"], 16), "Excel / CSV fájlból…",
                    self.import_file)
        m.addAction(icons.icon("globe" if "globe" in icons.PATHS else "link", theme.current["icon"], 16),
                    "Böngészőből (Chrome, Edge, Firefox, Safari)…", self.import_browser)
        btn = self.import_btn
        m.exec(btn.mapToGlobal(btn.rect().topRight()))

    def import_browser(self):
        dialogs.BrowserImportWizard(self, self._browser_import).exec()

    def _browser_import(self, path: str, browser: str):
        n = self.import_file(path)
        if n:
            dialogs.BrowserCleanupDialog(self, n, path, browser, self.toast.show_message).exec()

    def import_file(self, path: str | None = None) -> int:
        if not path:
            path, _ = QFileDialog.getOpenFileName(
                self, "Táblázat importálása", self._docs_dir(),
                "Táblázatok (*.xlsx *.xlsm *.csv);;Minden fájl (*)")
        if not path:
            return 0
        password, error = None, ""
        while True:
            try:
                rows = excel_io.read_table(path, password)
                break
            except excel_io.PasswordRequired as ex:
                if password is not None:
                    error = "Hibás jelszó."
                password = dialogs.ask_password(
                    self, "Jelszóval védett táblázat",
                    "Ez az Excel jelszóval védett (pl. a pendrive-os mentés). "
                    "Add meg a jelszavát — ez általában a mesterjelszó.", error)
                if password is None:
                    return 0
            except Exception as ex:  # noqa: BLE001
                dialogs.info(self, "Nem sikerült beolvasni", str(ex))
                return 0
        if not rows:
            dialogs.info(self, "Üres táblázat", "A fájl első munkalapján nem található adat.")
            return 0
        dlg = dialogs.ImportDialog(self, path, rows, self.vault.entries)
        if dlg.exec() == QDialog.Accepted and self.vault.is_unlocked:
            new = dlg.entries()
            decisions = []
            if dlg.updates:  # ugyanaz a fiók, más jelszó → fiókonként dönt a felhasználó
                cd = dialogs.ConflictDialog(self, dlg.updates)
                if cd.exec() != QDialog.Accepted:
                    self.toast.show_message("Importálás megszakítva – semmi nem változott")
                    return 0
                decisions = cd.decisions
            if not self.vault.is_unlocked:
                return 0
            now = time.time()
            changed = 0
            by_id = {x.id: x for x in self.vault.entries}
            for kind, old, imp in decisions:
                x = by_id.get(old.id)
                if x is None:
                    continue
                if kind == "import":  # az importált lesz az aktuális, a régi az előzményekbe
                    if x.password:
                        x.history.insert(0, {"password": x.password, "changed": x.pw_since})
                        del x.history[HISTORY_MAX:]
                    x.password, x.pw_changed, x.updated = imp.password, now, now
                    changed += 1
                elif kind == "keep":  # a meglévő marad, az importált az előzményekbe (ha még nincs ott)
                    if imp.password and all(h.get("password") != imp.password for h in x.history):
                        item = {"password": imp.password, "changed": 0}
                        if len(x.history) >= HISTORY_MAX:
                            x.history[-1] = item  # tele van: a legrégebbi helyére
                        else:
                            x.history.append(item)
                        x.updated = now
                else:  # mindkettő: az importált külön elemként
                    new.append(imp)
            self.vault.entries.extend(new)
            if self._save():
                self.filter_key = ("all", None)
                self.refresh(new[0].id if new else None)
                msg = f"{len(new)} új elem importálva"
                if changed:
                    msg += f", {changed} jelszó lecserélve"
                self.toast.show_message(msg)
                return len(new) + changed
        return 0

    def export_file(self):
        if not self.vault.entries:
            return dialogs.info(self, "Exportálás", "A széf még üres, nincs mit exportálni.")
        if not dialogs.confirm(
                self, "Exportálás titkosítás nélkül",
                "Az exportált Excel / CSV fájlban a jelszavak olvasható formában lesznek. "
                "Tárold biztonságos helyen, és töröld, ha már nincs rá szükség.",
                "Tovább az exportáláshoz"):
            return
        default = os.path.join(self._docs_dir(), f"jelszavak_{time.strftime('%Y-%m-%d')}.xlsx")
        path, flt = QFileDialog.getSaveFileName(self, "Exportálás", default,
                                                "Excel munkafüzet (*.xlsx);;CSV (*.csv)")
        if not path:
            return
        is_csv = path.lower().endswith(".csv") or (flt.startswith("CSV") and not path.lower().endswith(".xlsx"))
        if is_csv and not path.lower().endswith(".csv"):
            path += ".csv"
        if not is_csv and not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        entries = sorted(self.vault.entries, key=lambda e: normalize(e.title))
        try:
            (excel_io.export_csv if is_csv else excel_io.export_xlsx)(entries, path)
        except Exception as ex:  # noqa: BLE001
            return dialogs.info(self, "Exportálási hiba", str(ex))
        self.toast.show_message(f"{len(entries)} elem exportálva: {os.path.basename(path)}")

    def save_template(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Minta Excel mentése", os.path.join(self._docs_dir(), "jelszo_minta.xlsx"),
            "Excel munkafüzet (*.xlsx)")
        if path:
            if not path.lower().endswith(".xlsx"):
                path += ".xlsx"
            excel_io.write_template(path)
            self.toast.show_message("Minta elmentve — töltsd ki, majd importáld")

    def backup(self):
        default = os.path.join(self._docs_dir(), f"jelszoszef_mentes_{time.strftime('%Y-%m-%d')}.jszf")
        path, _ = QFileDialog.getSaveFileName(self, "Titkosított biztonsági mentés", default,
                                              "Jelszószéf mentés (*.jszf)")
        if path:
            shutil.copy2(self.vault.path, path)
            self.toast.show_message("Biztonsági mentés kész (a mesterjelszóval nyitható)")

    def toggle_theme(self):
        new = "light" if theme.current["name"] == "dark" else "dark"
        self.settings.setValue("theme", new)
        theme.set_theme(new)
        theme.apply(QApplication.instance())
        unlocked = self.vault.is_unlocked
        old = self.stack
        self._build_ui()
        old.deleteLater()
        self.toast.raise_()
        if unlocked:
            self.refresh(self.selected_id)
            self.stack.setCurrentIndex(1)

    def _custom_hotkey(self):
        prev = self.agent.hotkey_key
        self.agent.hotkey.unregister()  # felvétel közben a régi ne nyissa meg a gyorskeresőt
        dlg = dialogs.HotkeyCaptureDialog(self)
        if dlg.exec() == QDialog.Accepted and dlg.result_key:
            if not self._set_hotkey(dlg.result_key):
                self.agent.set_hotkey(prev)  # foglalt → vissza a régire
        else:
            self.agent.hotkey.register(prev)
        self._build_actions_menu_refresh()

    def _set_hotkey(self, key: str) -> bool:
        from .hotkey import is_active, label as hk_label
        ok = self.agent.set_hotkey(key)
        self._build_actions_menu_refresh()
        if not is_active(key):
            self.toast.show_message("Gyorskereső billentyű kikapcsolva")
        elif ok:
            self.toast.show_message(f"Gyorskereső: {hk_label(key)}")
        else:
            self.toast.show_message(f"A(z) {hk_label(key)} már foglalt egy másik programnál – válassz másikat")
        return ok

    def _set_reminder(self, days: int):
        if days == 0:
            self.agent.set_enabled(False)
            self.toast.show_message("Mentési emlékeztető kikapcsolva")
            return
        self.agent.set_interval(days)
        self.agent.set_enabled(True)
        due = "most esedékes" if self.agent.is_due() else "beállítva"
        self.toast.show_message(f"Mentési emlékeztető: {backup.interval_label(days).lower()} ({due})")
        QTimer.singleShot(1500, self.agent.check_due)

    # --- frissítés a weboldalról ------------------------------------------
    @property
    def update_check_enabled(self) -> bool:
        return str(self.settings.value("update_check", "0")) in ("1", "true", "True")

    def _set_update_check(self, on: bool):
        if on and not dialogs.confirm(
                self, "Frissítések keresése",
                "Bekapcsolva a Jelszószéf indításkor és félóránként megnézi a weboldalon "
                "(leventecsorgo.art), van-e új verzió. Csak egy kis leírófájlt tölt le "
                "(verziószám, ellenőrzőkód) – semmilyen adatot nem küld, a széfhez nem nyúl.\n\n"
                "Ha van új verzió, felül egy sáv jelzi, és egy kattintással frissíthetsz.",
                "Bekapcsolás"):
            self._build_actions_menu_refresh()
            return
        self.settings.setValue("update_check", 1 if on else 0)
        if on:
            self.upd_timer.start()
            self.check_update()
            self.toast.show_message("Frissítések keresése bekapcsolva")
        else:
            self.upd_timer.stop()
            self.update_bar.hide()
            self.toast.show_message("Frissítések keresése kikapcsolva – a program nem csatlakozik az internethez")
        self._build_actions_menu_refresh()

    def _build_actions_menu_refresh(self):
        # a menüt újraépítjük, hogy a pipa a valós állapotot mutassa (pl. ha a kérdésre Mégse volt)
        QTimer.singleShot(0, lambda: setattr(self, "settings_menu", self._build_settings_menu()))

    def _build_update_bar(self) -> QWidget:
        c = theme.current
        bar = QFrame()
        bar.setObjectName("UpdateBar")
        bar.setStyleSheet(f"QFrame#UpdateBar {{ background: {c['accent']}; }}"
                          f" QFrame#UpdateBar QLabel {{ color: {c['accent_text']}; }}")
        h = QHBoxLayout(bar)
        h.setContentsMargins(16, 8, 12, 8)
        h.setSpacing(12)
        ic = QLabel()
        ic.setPixmap(icons.pixmap("refresh", c["accent_text"], 18))
        h.addWidget(ic)
        self.update_text = QLabel("")
        self.update_text.setWordWrap(True)
        h.addWidget(self.update_text, 1)
        self.update_btn = QPushButton("Frissítés most")
        self.update_btn.setCursor(Qt.PointingHandCursor)
        self.update_btn.setStyleSheet(
            f"QPushButton {{ background: {c['accent_text']}; color: {c['accent']}; border: none;"
            f" border-radius: 8px; padding: 6px 14px; font-weight: 700; }}")
        self.update_btn.clicked.connect(self.install_update)
        h.addWidget(self.update_btn)
        self.update_later = QPushButton("Később")
        self.update_later.setCursor(Qt.PointingHandCursor)
        self.update_later.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {c['accent_text']}; border: 1px solid "
            f"{c['accent_text']}; border-radius: 8px; padding: 5px 12px; }}")
        self.update_later.clicked.connect(self.skip_update)
        h.addWidget(self.update_later)
        bar.hide()
        self.update_bar = bar
        return bar

    def check_update(self):
        if not self.update_check_enabled or self._upd_running or self._upd_ready:
            return
        if self._upd_checker is None:
            self._upd_checker = frissites.Letolto(self)
            self._upd_checker.kesz.connect(self._update_info)
        self._upd_checker.indit(frissites.ALAP_URL + frissites.INFO_FAJL, 20)

    def _update_info(self, data):
        if self._upd_running or self._upd_ready:
            return
        info = frissites.ertelmez(data)
        self._upd_info = info
        if not info or info.get("verzio") == self._upd_skipped:
            self.update_bar.hide()
            return
        note = f" – {info['megjegyzes']}" if info.get("megjegyzes") else ""
        if info["kell_build"]:
            self.update_text.setText(f"<b>Új verzió érhető el: {info['verzio']}</b>{note}<br>"
                                     "Ehhez az új telepítőt kell letölteni a weboldalról.")
            self.update_btn.setText("Letöltés")
        else:
            self.update_text.setText(f"<b>Frissítés érhető el: {info['verzio']}</b>  (most: {__version__}){note}")
            self.update_btn.setText("Frissítés most")
        self.update_btn.setEnabled(True)
        self.update_later.show()
        self.update_bar.show()

    def skip_update(self):
        if self._upd_info:
            self._upd_skipped = self._upd_info.get("verzio")
        self.update_bar.hide()

    def install_update(self):
        info = self._upd_info
        if self._upd_ready:
            self._restart_now()
            return
        if not info or self._upd_running:
            return
        if info["kell_build"]:
            QDesktopServices.openUrl(QUrl(info.get("oldal") or frissites.OLDAL))
            return
        self._upd_running = True
        self.update_btn.setEnabled(False)
        self.update_later.hide()
        self.update_text.setText(f"<b>A {info['verzio']} letöltése…</b>")
        dl = frissites.Letolto(self)
        dl.halad.connect(lambda pct: self.update_text.setText(f"<b>A {info['verzio']} letöltése… {pct}%</b>"))
        dl.kesz.connect(lambda data: self._update_downloaded(info, data))
        dl.hiba.connect(self._update_failed)
        dl.indit(frissites.ALAP_URL + info.get("kod", frissites.KOD_FAJL), 120)

    def _update_downloaded(self, info, data):
        try:
            frissites.telepit(info, data)
        except Exception as e:  # noqa: BLE001
            self._update_failed(str(e))
            return
        self._upd_running = False
        self._upd_ready = True
        self._restart_now()

    def _restart_now(self):
        if self.agent is not None and self.agent.popup.state == "progress":
            self.update_text.setText("<b>Frissítés letöltve.</b> A pendrive-os mentés után indítsd újra.")
            self.update_btn.setText("Újraindítás")
            self.update_btn.setEnabled(True)
            return
        self.update_text.setText("<b>Újraindítás…</b> A széfet újra fel kell oldanod.")
        QApplication.processEvents()
        if self.vault.is_unlocked:
            self.lock()
        self.save_state()
        if self.agent is not None:  # tálca-ikon, gyorsbillentyű elengedése
            self.agent.watcher.stop()
            self.agent.hotkey.unregister()
            self.agent.quick.hide()
            self.agent.tray.hide()
            self.agent.server.close()  # az új példány ne ezt találja meg
        frissites.ujraindit()

    def _update_failed(self, msg):
        self._upd_running = False
        self.update_btn.setEnabled(True)
        self.update_later.show()
        if self._upd_info:
            self.update_text.setText(f"<b>Frissítés érhető el: {self._upd_info['verzio']}</b>  (most: {__version__})")
        dialogs.info(self, "A frissítés nem sikerült",
                     f"{msg}\n\nNézd meg, van-e internet, és próbáld újra egy perc múlva.")

    # --- ablak -----------------------------------------------------------
    def save_state(self):
        self.settings.setValue("geometry", self.saveGeometry())
        self._clear_clipboard()

    def closeEvent(self, ev):
        self.save_state()
        never = int(self.settings.value("lock_minutes", 5)) == 0
        bg = self.agent is not None and self.agent.background_needed
        if not (never and bg):
            self.lock()  # bezáráskor lezárul – kivéve ha az automatikus zárolás „Soha”
        if bg:
            ev.ignore()
            self.hide()
            if not self.settings.value("tray_hint_shown"):
                self.settings.setValue("tray_hint_shown", 1)
                where = "a menüsorban" if sys.platform == "darwin" else "a tálcán (jobb alul)"
                self.agent.tray.showMessage(
                    "A Jelszószéf a háttérben fut",
                    f"{'A széf nyitva marad (automatikus zárolás: Soha).' if never else 'A széf lezárva.'} A gyorskereső és a mentési emlékeztető miatt {where} tovább fut. "
                    "Kilépés: jobb klikk az ikonon → Kilépés.",
                    QIcon(), 6000)
            self.agent.window_hidden()
            return
        super().closeEvent(ev)
        if self.agent is not None:
            self.agent.quit()
