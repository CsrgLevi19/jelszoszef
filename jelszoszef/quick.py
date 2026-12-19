"""Gyorskereső: billentyűparanccsal előhívható kis ablak a jobb alsó sarokban.

Keresés → találatok egymás alatt → kattintás → felhasználónév / jelszó /
saját mezők sorai, mindegyik egy kattintással másolható.
"""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import (QApplication, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout,
                               QWidget)

import sys

from . import autotype, icons, theme
from .passwords import USERNAME_ONLY, domain_of, match_rank, normalize
from .vault import WrongPassword
from .widgets import add_reveal_action, app_pixmap, avatar_pixmap, ghost_button, mono_font

ROLE_ENTRY = Qt.UserRole + 1
MAX_ROWS = 5
SESSION_SECONDS = 60 * 60  # egyszer beírt jelszó után 1 óráig nem kér újra


class _Sig(QObject):
    unlocked = Signal(object)


class CopyRow(QPushButton):
    """Egy kattintható sor: CÍMKE  érték  [másolás ikon]."""

    def __init__(self, label: str, shown: str, mono=False):
        super().__init__()
        self.setObjectName("CopyRow")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(52)
        h = QHBoxLayout(self)
        h.setContentsMargins(14, 6, 12, 6)
        h.setSpacing(10)
        col = QVBoxLayout()
        col.setSpacing(1)
        lbl = QLabel(label.upper())
        lbl.setObjectName("FieldLabel")
        lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.val = QLabel(shown)
        self.val.setAttribute(Qt.WA_TransparentForMouseEvents)
        if mono:
            self.val.setFont(mono_font(15))
        else:
            self.val.setStyleSheet("font-size: 14px;")
        col.addWidget(lbl)
        col.addWidget(self.val)
        h.addLayout(col, 1)
        ic = QLabel()
        ic.setPixmap(icons.pixmap("copy", theme.current["icon"], 17))
        ic.setAttribute(Qt.WA_TransparentForMouseEvents)
        h.addWidget(ic)


class QuickSearch(QWidget):
    def __init__(self, agent):
        # NoDropShadowWindowHint: Macen a rendszer a teljes (átlátszó) ablak köré sötét keretes
        # árnyékot rajzolt – a kártyának saját, puha árnyéka van, a rendszeré nem kell.
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.NoDropShadowWindowHint)
        self.agent = agent
        self.entry = None
        self.setAttribute(Qt.WA_TranslucentBackground)
        # Macen a „segédablakokat” (Qt.Tool) a rendszer elrejti, amint másik programba kattintasz –
        # de az automatikus kitöltéshez épp a böngésző mezőjébe kell kattintani, aztán vissza ide.
        # Ez a kapcsoló nyitva tartja, amíg X-szel vagy Esc-kel be nem zárod.
        self.setAttribute(Qt.WA_MacAlwaysShowToolWindow, True)
        # Windows: amíg nyitva van, figyeljük, melyik másik ablakba kattintottál utoljára – oda gépelünk
        self._fg_timer = QTimer(self)
        self._fg_timer.setInterval(250)
        self._fg_timer.timeout.connect(self._track_foreground)
        self.setFixedWidth(420)
        c = theme.current
        self._sig = _Sig()
        self._sig.unlocked.connect(self._on_unlocked)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)
        card = QFrame()
        card.setObjectName("QuickCard")
        card.setStyleSheet(
            f"#QuickCard {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 16px; }}"
            f"QPushButton#CopyRow {{ background: {c['surface2']}; border: 1px solid {c['border']};"
            f" border-radius: 12px; text-align: left; padding: 0; }}"
            f"QPushButton#CopyRow:hover {{ border-color: {c['accent']}; }}"
            f"QPushButton#CopyRow:pressed {{ background: {c['selection']}; }}"
            f"QPushButton#TypeBtn {{ background: {c['surface2']}; border: 1px solid {c['border']};"
            f" border-radius: 12px; padding: 0; }}"
            f"QPushButton#TypeBtn:hover {{ border-color: {c['accent']}; }}")
        sh = QGraphicsDropShadowEffect(card)
        sh.setBlurRadius(36)
        sh.setOffset(0, 8)
        sh.setColor(QColor(0, 0, 0, 110))
        card.setGraphicsEffect(sh)
        outer.addWidget(card)
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 14, 12, 14)
        v.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(8)
        logo = QLabel()
        logo.setPixmap(app_pixmap(22))
        self.title = QLabel("Gyorskereső")
        self.title.setStyleSheet("font-size: 14px; font-weight: 700;")
        self.hint = QLabel()
        self.hint.setObjectName("Faint")
        close = ghost_button("x", "Bezárás (Esc)", 14)
        close.clicked.connect(self.hide_popup)
        head.addWidget(logo)
        head.addWidget(self.title)
        head.addStretch()
        head.addWidget(self.hint)
        head.addWidget(close)
        v.addLayout(head)

        # zárolt állapot
        self.pw = QLineEdit()
        self.pw.setEchoMode(QLineEdit.Password)
        self.pw.setPlaceholderText("Mesterjelszó a feloldáshoz")
        add_reveal_action(self.pw)
        self.pw.returnPressed.connect(self._unlock)
        v.addWidget(self.pw)

        # keresés
        self.search = QLineEdit()
        self.search.setObjectName("Search")
        self.search.setPlaceholderText("Keresés… pl. gmail")
        self.search.addAction(icons.icon("search", c["text3"], 16), QLineEdit.LeadingPosition)
        # Macen a gépelés közbeni ablak-átméretezés miatt az utolsó betű „felugrott” → a listát
        # egy pillanattal később töltjük (nem minden billentyűre azonnal), és kikapcsoljuk a
        # gépelési javaslatokat (a beírt szöveg amúgy is jelszó-közeli adat).
        self._fill_timer = QTimer(self)
        self._fill_timer.setSingleShot(True)
        self._fill_timer.setInterval(60)
        self._fill_timer.timeout.connect(self._fill)
        self.search.textChanged.connect(lambda: self._fill_timer.start())
        self.search.setInputMethodHints(Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase | Qt.ImhSensitiveData)
        self.search.installEventFilter(self)
        v.addWidget(self.search)

        from .main_window import EntryDelegate
        self.list = QListWidget()
        self.list.setObjectName("Entries")
        self.list.setItemDelegate(EntryDelegate(self.list, lambda e: False))
        self.list.setMouseTracking(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.itemClicked.connect(lambda it: self.show_entry(it.data(ROLE_ENTRY)))
        self.list.setFocusPolicy(Qt.NoFocus)
        v.addWidget(self.list)
        self.empty = QLabel("Nincs találat")
        self.empty.setObjectName("Faint")
        self.empty.setAlignment(Qt.AlignCenter)
        v.addWidget(self.empty)

        # részletek
        self.detail = QWidget()
        dv = QVBoxLayout(self.detail)
        dv.setContentsMargins(0, 0, 0, 0)
        dv.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(10)
        back = QPushButton("←")
        back.setObjectName("SideBtn")
        back.setToolTip("Vissza a találatokhoz (Esc)")
        back.setCursor(Qt.PointingHandCursor)
        back.setFixedWidth(34)
        back.clicked.connect(self.back_to_list)
        self.d_avatar = QLabel()
        tcol = QVBoxLayout()
        tcol.setSpacing(0)
        self.d_title = QLabel()
        self.d_title.setStyleSheet("font-size: 15px; font-weight: 700;")
        self.d_sub = QLabel()
        self.d_sub.setObjectName("Faint")
        tcol.addWidget(self.d_title)
        tcol.addWidget(self.d_sub)
        top.addWidget(back)
        top.addWidget(self.d_avatar)
        top.addLayout(tcol, 1)
        dv.addLayout(top)
        self.rows_box = QVBoxLayout()
        self.rows_box.setSpacing(6)
        dv.addLayout(self.rows_box)
        v.addWidget(self.detail)

        self.status = QLabel()
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        self.status_timer = QTimer(self, singleShot=True, interval=4000)
        self.status_timer.timeout.connect(lambda: self._set_status("", None))
        self._busy = False
        self.prev_hwnd = 0
        self.session_vault = None
        self.session_until = 0.0
        self.session_timer = QTimer(self, singleShot=True)
        self.session_timer.timeout.connect(self.end_session)

    # --- 1 órás munkamenet ------------------------------------------------
    def start_session(self, vault):
        """Feloldás után (akár a főablakban, akár itt) 1 óráig nem kér jelszót."""
        import time
        if self.session_vault is not None and time.time() < self.session_until:
            # már fut egy munkamenet – csak frissítjük a kulcsot, a lejárat marad
            self.session_vault = vault.clone_session()
            return
        self.session_vault = vault.clone_session()
        self.session_until = time.time() + SESSION_SECONDS
        self.session_timer.start(SESSION_SECONDS * 1000)

    def end_session(self):
        if self.session_vault is not None:
            self.session_vault.lock()
        self.session_vault = None
        self.session_until = 0.0
        self.session_timer.stop()
        self.on_locked()

    def _session_ok(self) -> bool:
        import time
        v = self.session_vault
        if v is None or not v.is_unlocked or time.time() >= self.session_until:
            if v is not None:
                self.end_session()
            return False
        try:
            v.reload()  # mindig a legfrissebb adatok (pl. ha a főablakban szerkesztettél)
        except Exception:  # noqa: BLE001
            self.end_session()
            return False
        return True

    # --- megjelenítés -------------------------------------------------------
    @property
    def vault(self):
        from .vault import Vault
        return self.session_vault or Vault(self.agent.vault_path)

    def toggle(self):
        if self.isVisible():
            self.hide_popup()
        else:
            self.show_popup()

    def show_popup(self):
        if not self.isVisible():
            self.prev_hwnd = autotype.win_foreground()  # ide gépelünk majd vissza
        self.status.setText("")
        if self._session_ok():
            self._mode_search(reset=True)
        else:
            self._mode_locked()
        self.show()
        self.raise_()
        self.agent.activate_self()
        self.activateWindow()
        QTimer.singleShot(30, self._focus)
        if sys.platform.startswith("win"):
            self._fg_timer.start()

    def _track_foreground(self):
        if not self.isVisible():
            self._fg_timer.stop()
            return
        h = autotype.win_foreground_other()
        if h:
            self.prev_hwnd = h

    def hideEvent(self, ev):
        self._fg_timer.stop()
        super().hideEvent(ev)

    def hide_popup(self):
        self.hide()
        self.entry = None

    def on_locked(self):
        """A széf lezárult (automatikusan vagy kézzel) → a látható adatok eltűnnek."""
        if self.isVisible():
            self._mode_locked()
        self.entry = None

    def _focus(self):
        (self.pw if self.pw.isVisible() else self.search).setFocus()
        self.activateWindow()

    def _fit(self):
        lay = self.layout()
        lay.invalidate()
        lay.activate()
        h = lay.heightForWidth(self.width()) if lay.hasHeightForWidth() else lay.sizeHint().height()
        self.setFixedHeight(max(h, lay.minimumSize().height()))
        geo = (QGuiApplication.primaryScreen() or QApplication.screens()[0]).availableGeometry()
        self.move(geo.right() - self.width() + 1, geo.bottom() - self.height() + 1)

    def _refit(self):
        self._fit()
        QTimer.singleShot(0, self._fit)

    def _mode_locked(self, err=""):
        self.title.setText("Gyorskereső – zárolva")
        self.hint.setText("")
        for w in (self.search, self.list, self.empty, self.detail):
            w.hide()
        self.pw.show()
        self.pw.setEnabled(True)
        self.pw.clear()
        self._set_status(err, "danger" if err else None)
        self._refit()

    def _mode_search(self, reset=False):
        self.title.setText("Gyorskereső")
        self.hint.setText("↑↓  Enter  ·  Esc")
        self.pw.hide()
        self.detail.hide()
        self.search.show()
        if reset:
            self.search.clear()
        self._fill()

    # --- feloldás -----------------------------------------------------------
    def _unlock(self):
        if self._busy or not self.pw.text():
            return
        pw = self.pw.text()
        self.pw.clear()
        self.pw.setEnabled(False)
        self._busy = True
        self._set_status("Feloldás…", None)
        from .vault import Vault
        vault = Vault(self.agent.vault_path)
        self._pending = vault

        def work():
            try:
                vault.unlock(pw)
                self._sig.unlocked.emit(None)
            except Exception as ex:  # noqa: BLE001
                self._sig.unlocked.emit(ex)

        threading.Thread(target=work, daemon=True).start()

    def _on_unlocked(self, ex):
        self._busy = False
        if ex is None:
            import time
            self.end_session()
            self.session_vault = self._pending
            self.session_until = time.time() + SESSION_SECONDS
            self.session_timer.start(SESSION_SECONDS * 1000)
            self._set_status("", None)
            self._mode_search(reset=True)
            QTimer.singleShot(30, self._focus)
        else:
            self._mode_locked("Hibás mesterjelszó." if isinstance(ex, WrongPassword) else f"Hiba: {ex}")
            QTimer.singleShot(30, self._focus)

    # --- keresés ------------------------------------------------------------
    def _fill(self):
        if not self.vault.is_unlocked:
            return
        q = normalize(self.search.text())
        if not q:
            self.list.clear()
            self.list.hide()
            self.empty.setText("Kezdd el gépelni a keresett nevet…")
            self.empty.setVisible(True)
            self._refit()
            return
        ranked = []
        for e in self.vault.entries:
            r = match_rank(e, q)
            if r is not None:
                ranked.append((r, normalize(e.title), e))
        # A gyorskereső a fiókot keresi: ha a név/webcím egyezik, a csak felhasználónévben
        # egyezőket (pl. „gmail” egy gmail-es címmel regisztrált oldalnál) nem mutatjuk.
        if any(r < USERNAME_ONLY for r, _, _ in ranked):
            ranked = [x for x in ranked if x[0] < USERNAME_ONLY]
        ranked.sort(key=lambda x: (x[0], x[1]))
        items = [e for _, _, e in ranked]
        self.list.clear()
        for e in items:
            it = QListWidgetItem()
            it.setData(ROLE_ENTRY, e)
            self.list.addItem(it)
        if items:
            self.list.setCurrentRow(0)
        n = min(len(items), MAX_ROWS)
        self.list.setFixedHeight(max(n, 1) * 64 + 4)
        self.list.setVisible(bool(items))
        self.empty.setVisible(not items)
        self.empty.setText("Nincs találat")
        self._refit()

    def _open_current(self):
        it = self.list.currentItem()
        if it is not None:
            self.show_entry(it.data(ROLE_ENTRY))

    def eventFilter(self, obj, ev):
        if obj is self.search and ev.type() == ev.Type.KeyPress:
            k = ev.key()
            if k in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Down, Qt.Key_Up) and self._fill_timer.isActive():
                self._fill_timer.stop()  # gyors gépelés után azonnal Enter: előbb frissüljön a lista
                self._fill()
            if k in (Qt.Key_Return, Qt.Key_Enter):
                self._open_current()  # az Enter itt elfogy – nem másol rögtön jelszót is
                return True
            if k in (Qt.Key_Down, Qt.Key_Up) and self.list.count():
                row = self.list.currentRow() + (1 if k == Qt.Key_Down else -1)
                self.list.setCurrentRow(max(0, min(self.list.count() - 1, row)))
                return True
        return False

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape:
            if self.detail.isVisible():
                self.back_to_list()
            else:
                self.hide_popup()
            return
        if self.detail.isVisible() and ev.key() in (Qt.Key_Return, Qt.Key_Enter) and self.entry:
            if ev.modifiers() & (Qt.ControlModifier | Qt.MetaModifier):
                self._type_login()
            else:
                self._copy(self.entry.password, "Jelszó", True)
            return
        super().keyPressEvent(ev)

    # --- részletek ----------------------------------------------------------
    def show_entry(self, e):
        self.entry = e
        self.hint.setText("Enter: jelszó másolása  ·  Esc")
        self.search.hide()
        self.list.hide()
        self.empty.hide()
        self.d_avatar.setPixmap(avatar_pixmap(e.title, 34, 9, "wifi" if e.is_wifi else None))
        self.d_title.setText(e.title)
        self.d_sub.setText(domain_of(e.url) or e.category or "")
        while self.rows_box.count():
            w = self.rows_box.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        rows = []
        if e.username:
            rows.append(("Hálózat neve (SSID)" if e.is_wifi else "Felhasználónév / e-mail",
                         e.username, e.username, False, False))
        if e.password:
            rows.append(("Jelszó", "•" * 12, e.password, True, True))
        for f in e.fields:
            hidden = bool(f.get("hidden"))
            val = f.get("value", "")
            if val:
                rows.append((f.get("name") or "Mező", "•" * 8 if hidden else val, val, hidden, hidden))
        can_type = autotype.supported()
        if can_type and e.username and e.password and not e.is_wifi:
            login = QPushButton("  Belépés begépelése  (név ⇥ jelszó)")
            login.setObjectName("Primary")
            login.setIcon(icons.icon("keyboard", "#ffffff", 16))
            login.setCursor(Qt.PointingHandCursor)
            login.setToolTip("Kattints előbb a weboldal felhasználónév mezőjébe – ide gépeli be (Ctrl+Enter)")
            login.clicked.connect(self._type_login)
            self.rows_box.addWidget(login)
        for label, shown, value, mono, secret in rows:
            line = QWidget()
            lh = QHBoxLayout(line)
            lh.setContentsMargins(0, 0, 0, 0)
            lh.setSpacing(6)
            r = CopyRow(label, shown, mono)
            r.setToolTip("Kattintás: másolás a vágólapra")
            r.clicked.connect(lambda _=False, v=value, l=label, s=secret: self._copy(v, l, s))
            lh.addWidget(r, 1)
            if can_type:
                t = QPushButton()
                t.setObjectName("TypeBtn")
                t.setIcon(icons.icon("keyboard", theme.current["icon"], 18))
                t.setIconSize(QSize(18, 18))
                t.setFixedSize(46, 52)
                t.setCursor(Qt.PointingHandCursor)
                t.setToolTip("Begépelés az előző ablakba (vágólap nélkül)")
                t.clicked.connect(lambda _=False, v=value, l=label: self._type(v, l))
                lh.addWidget(t)
            self.rows_box.addWidget(line)
        if not rows:
            self.rows_box.addWidget(QLabel("Ennél az elemnél nincs másolható adat."))
        self.detail.show()
        self.setFocus()
        self._refit()

    def back_to_list(self):
        self.entry = None
        self.detail.hide()
        self.hint.setText("↑↓  Enter  ·  Esc")
        self.search.show()
        self.list.setVisible(self.list.count() > 0)
        self.empty.setVisible(self.list.count() == 0)
        self.search.setFocus()
        self.search.selectAll()
        self._refit()

    def _copy(self, value: str, label: str, secret: bool):
        if not self.vault.is_unlocked:
            return
        self.agent.ensure_window().copy(value, label, secret=secret)
        msg = f"✓  {label} másolva"
        if secret:
            msg += " – 30 mp múlva törlődik a vágólapról"
        self._set_status(msg, "success")

    # --- begépelés ---------------------------------------------------------
    def _type_login(self):
        e = self.entry
        if e and e.username and e.password:
            self._type(e.username + autotype.TAB + e.password, "Belépési adatok")
        elif e and e.password:
            self._type(e.password, "Jelszó")

    def _type(self, text: str, label: str):
        if not self.vault.is_unlocked or not text:
            return
        if sys.platform == "darwin":
            try:
                if not autotype.mac_trusted():
                    autotype.mac_trusted(prompt=True)
                    self._set_status("Egyszeri engedély kell: Rendszerbeállítások → Adatvédelem és "
                                     "biztonság → Kisegítő lehetőségek → kapcsold be a Jelszószéfet, "
                                     "majd próbáld újra.", "warn")
                    return
            except Exception:  # noqa: BLE001
                pass
        target = self.prev_hwnd
        self.hide()
        if sys.platform == "darwin":
            try:
                autotype.mac_hide_app()
            except Exception:  # noqa: BLE001
                pass

        def go():
            try:
                autotype.type_text(text, target)
            except Exception as ex:  # noqa: BLE001
                self.show_popup()
                self._set_status(f"Nem sikerült begépelni: {ex}", "danger")

        QTimer.singleShot(350, go)

    def _set_status(self, text, color_key):
        c = theme.current
        self.status.setText(text)
        self.status.setStyleSheet(f"color: {c[color_key]}; font-weight: 600;" if color_key
                                  else f"color: {c['text2']};")
        self.status.setVisible(bool(text))
        if text and color_key == "success":
            self.status_timer.start()
        self._refit()
