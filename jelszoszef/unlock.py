"""Feloldó / első indításkor széf-létrehozó képernyő."""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from .vault import Vault, VaultCorrupt, WrongPassword
from .widgets import StrengthRow, add_reveal_action, app_pixmap


class _Sig(QObject):
    done = Signal(object)


class UnlockPage(QWidget):
    unlocked = Signal()

    def __init__(self, vault: Vault, parent=None):
        super().__init__(parent)
        self.setObjectName("UnlockPage")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.vault = vault
        self.create_mode = False
        self._busy = False
        self._sig = _Sig()
        self._sig.done.connect(self._on_done)

        outer = QVBoxLayout(self)
        outer.addStretch(1)
        h = QHBoxLayout()
        h.addStretch(1)
        card = QFrame()
        card.setObjectName("UnlockCard")
        card.setFixedWidth(410)
        h.addWidget(card)
        h.addStretch(1)
        outer.addLayout(h)
        outer.addStretch(1)

        v = QVBoxLayout(card)
        v.setContentsMargins(36, 36, 36, 30)
        v.setSpacing(12)
        logo = QLabel()
        logo.setPixmap(app_pixmap(72))
        logo.setAlignment(Qt.AlignCenter)
        v.addWidget(logo)
        v.addSpacing(4)
        self.title = QLabel()
        self.title.setObjectName("H1")
        self.title.setAlignment(Qt.AlignCenter)
        self.sub = QLabel()
        self.sub.setObjectName("Muted")
        self.sub.setAlignment(Qt.AlignCenter)
        self.sub.setWordWrap(True)
        v.addWidget(self.title)
        v.addWidget(self.sub)
        v.addSpacing(8)

        self.pw = QLineEdit()
        self.pw2 = QLineEdit()
        for le in (self.pw, self.pw2):
            le.setObjectName("Big")
            le.setEchoMode(QLineEdit.Password)
            add_reveal_action(le)
            le.returnPressed.connect(self.submit)
            v.addWidget(le)
        self.strength = StrengthRow()
        self.pw.textChanged.connect(self.strength.set_password)
        v.addWidget(self.strength)

        self.err = QLabel()
        self.err.setObjectName("Error")
        self.err.setWordWrap(True)
        self.err.setAlignment(Qt.AlignCenter)
        v.addWidget(self.err)

        self.btn = QPushButton()
        self.btn.setObjectName("Primary")
        self.btn.setMinimumHeight(44)
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.clicked.connect(self.submit)
        v.addWidget(self.btn)

        self.hint = QLabel()
        self.hint.setObjectName("Faint")
        self.hint.setWordWrap(True)
        self.hint.setAlignment(Qt.AlignCenter)
        v.addSpacing(4)
        v.addWidget(self.hint)
        self.reset()

    def reset(self):
        self.create_mode = not self.vault.exists()
        self.pw.clear()
        self.pw2.clear()
        self.err.clear()
        self.err.hide()
        if self.create_mode:
            self.title.setText("Üdv a Jelszószéfben!")
            self.sub.setText("Hozz létre egy mesterjelszót. Ez az egyetlen jelszó, "
                             "amit ezentúl meg kell jegyezned.")
            self.pw.setPlaceholderText("Új mesterjelszó (min. 8 karakter)")
            self.pw2.setPlaceholderText("Mesterjelszó újra")
            self.btn.setText("Széf létrehozása")
            self.hint.setText("A mesterjelszót a program sehol nem tárolja. "
                              "Ha elfelejted, az adatok nem állíthatók vissza.")
        else:
            self.title.setText("Széf zárolva")
            self.sub.setText("Add meg a mesterjelszót a feloldáshoz.")
            self.pw.setPlaceholderText("Mesterjelszó")
            self.btn.setText("Feloldás")
            self.hint.setText("AES-256 titkosítás · az adatok csak ezen a gépen vannak")
        self.pw2.setVisible(self.create_mode)
        self.strength.setVisible(self.create_mode)
        self.strength.set_password("")
        QTimer.singleShot(0, self.pw.setFocus)

    def _fail(self, msg):
        self.err.setText(msg)
        self.err.show()

    def submit(self):
        if self._busy:
            return
        pw = self.pw.text()
        if self.create_mode:
            if len(pw) < 8:
                return self._fail("A mesterjelszó legalább 8 karakter legyen.")
            if pw != self.pw2.text():
                return self._fail("A két jelszó nem egyezik.")
        elif not pw:
            return
        self._set_busy(True)
        create = self.create_mode

        def work():  # a kulcsszármaztatás háttérszálon fut, az ablak nem fagy le
            try:
                (self.vault.create if create else self.vault.unlock)(pw)
                self._sig.done.emit(None)
            except Exception as ex:  # noqa: BLE001
                self._sig.done.emit(ex)

        threading.Thread(target=work, daemon=True).start()

    def _set_busy(self, busy: bool):
        self._busy = busy
        self.btn.setEnabled(not busy)
        self.pw.setEnabled(not busy)
        self.pw2.setEnabled(not busy)
        if busy:
            self.err.hide()
            self.btn.setText("Létrehozás…" if self.create_mode else "Feloldás…")
        else:
            self.btn.setText("Széf létrehozása" if self.create_mode else "Feloldás")

    def _on_done(self, ex):
        self._set_busy(False)
        if ex is None:
            self.pw.clear()
            self.pw2.clear()
            self.unlocked.emit()
            return
        if isinstance(ex, WrongPassword):
            self._fail("Hibás mesterjelszó.")
        elif isinstance(ex, VaultCorrupt):
            self._fail(f"A széffájl sérült vagy nem olvasható ({ex}). "
                       "A mappában találsz egy .bak biztonsági másolatot.")
        else:
            self._fail(f"Hiba: {ex}")
        self.pw.setFocus()
        self.pw.selectAll()
