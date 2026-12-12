"""Párbeszédablakok: elem szerkesztése, generátor, import, mesterjelszó, megerősítés."""
from __future__ import annotations

import os
import sys
import time
from dataclasses import replace

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QScrollArea,
                               QHeaderView, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
                               QSlider, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import excel_io, icons, theme
from .passwords import HISTORY_MAX, age_days, age_text, domain_of, generate_password, strength
from .vault import Entry, WrongPassword
from .widgets import StrengthRow, add_reveal_action, ghost_button, mono_font


def _base_layout(dlg: QDialog, title: str, subtitle: str = "") -> QVBoxLayout:
    v = QVBoxLayout(dlg)
    v.setContentsMargins(28, 24, 28, 22)
    v.setSpacing(12)
    t = QLabel(title)
    t.setObjectName("DialogTitle")
    v.addWidget(t)
    if subtitle:
        s = QLabel(subtitle)
        s.setObjectName("Muted")
        s.setWordWrap(True)
        v.addWidget(s)
    v.addSpacing(4)
    return v


def _buttons(v: QVBoxLayout, ok_text: str, ok_name: str = "Primary", cancel_text="Mégse"):
    v.addSpacing(6)
    h = QHBoxLayout()
    h.addStretch()
    cancel = QPushButton(cancel_text)
    ok = QPushButton(ok_text)
    ok.setObjectName(ok_name)
    ok.setDefault(True)
    for b in (cancel, ok):
        b.setCursor(Qt.PointingHandCursor)
        b.setMinimumWidth(96)
    if cancel_text:
        h.addWidget(cancel)
    else:
        cancel.hide()
    h.addWidget(ok)
    v.addLayout(h)
    return ok, cancel


def keep_on_screen(dlg: QDialog, max_h: int | None = None) -> None:
    """Az ablak ne lógjon le a képernyőről: legfeljebb a képernyő magasságáig ér, a szülő fölé
    középre kerül, és teljesen a látható részen belül marad (Macen a menüsor alatt)."""
    par = dlg.parentWidget()
    scr = (dlg.screen() or QGuiApplication.primaryScreen()).availableGeometry()
    h = min(max_h or dlg.height(), scr.height() - 40)
    w = min(dlg.width(), scr.width() - 40)
    dlg.resize(w, h)
    fh = dlg.frameGeometry().height() - dlg.geometry().height()  # címsor magassága
    if par is not None and par.isVisible():
        c = par.frameGeometry().center()
    else:
        c = scr.center()
    x = min(max(c.x() - w // 2, scr.left() + 10), scr.right() - w - 10)
    y = min(max(c.y() - (h + fh) // 2, scr.top() + 10), scr.bottom() - h - fh - 10)
    dlg.move(x, max(y, scr.top()))


def _label(text: str) -> QLabel:
    l = QLabel(text.upper())
    l.setObjectName("FieldLabel")
    return l


# ---------------------------------------------------------------------------
class ConfirmDialog(QDialog):
    def __init__(self, parent, title, text, ok_text="Rendben", danger=False, cancel=True):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(420)
        v = _base_layout(self, title, text)
        ok, c = _buttons(v, ok_text, "Danger" if danger else "Primary", "Mégse" if cancel else "")
        ok.clicked.connect(self.accept)
        c.clicked.connect(self.reject)


def confirm(parent, title, text, ok_text="Rendben", danger=False) -> bool:
    return ConfirmDialog(parent, title, text, ok_text, danger).exec() == QDialog.Accepted


def info(parent, title, text) -> None:
    ConfirmDialog(parent, title, text, "Rendben", cancel=False).exec()


# ---------------------------------------------------------------------------
class GeneratorDialog(QDialog):
    def __init__(self, parent, use_mode=False):
        super().__init__(parent)
        self.setWindowTitle("Jelszógenerátor")
        self.setMinimumWidth(480)
        self.use_mode = use_mode
        v = _base_layout(self, "Jelszógenerátor",
                         "Erős, véletlenszerű jelszó a rendszer kriptográfiai véletlenszám-generátorával.")

        row = QHBoxLayout()
        self.out = QLineEdit()
        self.out.setObjectName("Mono")
        self.out.setReadOnly(True)
        self.out.setFont(mono_font(17))
        regen = ghost_button("refresh", "Új jelszó", 20)
        regen.clicked.connect(self.regenerate)
        row.addWidget(self.out, 1)
        row.addWidget(regen)
        v.addLayout(row)
        self.strength = StrengthRow()
        v.addWidget(self.strength)
        v.addSpacing(6)

        lrow = QHBoxLayout()
        lrow.addWidget(_label("Hossz"))
        lrow.addStretch()
        self.len_lbl = QLabel()
        self.len_lbl.setStyleSheet("font-weight: 700;")
        lrow.addWidget(self.len_lbl)
        v.addLayout(lrow)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(8, 64)
        self.slider.setValue(20)
        self.slider.valueChanged.connect(self.regenerate)
        v.addWidget(self.slider)

        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(10)
        self.cb_upper = QCheckBox("Nagybetűk (A–Z)")
        self.cb_lower = QCheckBox("Kisbetűk (a–z)")
        self.cb_digit = QCheckBox("Számok (0–9)")
        self.cb_sym = QCheckBox("Szimbólumok (!@#…)")
        self.cb_amb = QCheckBox("Összetéveszthető karakterek kihagyása (l, 1, O, 0)")
        for i, cb in enumerate([self.cb_upper, self.cb_lower, self.cb_digit, self.cb_sym]):
            cb.setChecked(True)
            cb.toggled.connect(self.regenerate)
            grid.addWidget(cb, i // 2, i % 2)
        self.cb_amb.setChecked(True)
        self.cb_amb.toggled.connect(self.regenerate)
        grid.addWidget(self.cb_amb, 2, 0, 1, 2)
        v.addLayout(grid)

        ok, c = _buttons(v, "Jelszó használata" if use_mode else "Másolás és bezárás",
                         cancel_text="Mégse" if use_mode else "Bezárás")
        ok.clicked.connect(self.accept)
        c.clicked.connect(self.reject)
        self.regenerate()

    def regenerate(self):
        self.len_lbl.setText(f"{self.slider.value()} karakter")
        pw = generate_password(self.slider.value(), self.cb_lower.isChecked(),
                               self.cb_upper.isChecked(), self.cb_digit.isChecked(),
                               self.cb_sym.isChecked(), self.cb_amb.isChecked())
        self.out.setText(pw)
        self.strength.set_password(pw)

    def password(self) -> str:
        return self.out.text()


# ---------------------------------------------------------------------------
FIELD_TEMPLATES = [
    ("PIN-kód", True), ("Ügyfélszám", False), ("Biztonsági kérdés", False), ("Válasz", True),
    ("Licenckulcs", True), ("Wi-Fi név", False), ("Szerver IP", False),
]


class CustomFieldsEditor(QWidget):
    """Saját mezők szerkesztése: név + érték + típus (Szöveg / Rejtett) + törlés."""

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)
        inner = QWidget()
        self.rows_lay = QVBoxLayout(inner)
        self.rows_lay.setContentsMargins(0, 0, 0, 0)
        self.rows_lay.setSpacing(6)
        outer.addWidget(inner)
        self.rows: list[tuple] = []

        add = QPushButton("  Mező hozzáadása")
        add.setIcon(icons.icon("plus", theme.current["icon"], 15))
        add.setCursor(Qt.PointingHandCursor)
        add.clicked.connect(lambda: self.add_row(focus=True))
        top = QHBoxLayout()
        top.addWidget(add)
        top.addStretch()
        outer.addLayout(top)

        chips = FlowRow()
        for name, hidden in FIELD_TEMPLATES:
            b = QPushButton(f"+ {name}")
            b.setObjectName("Chip")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, n=name, h=hidden: self.add_row(n, "", h, focus_value=True))
            chips.add(b)
        outer.addWidget(chips)

    def add_row(self, name="", value="", hidden=False, focus=False, focus_value=False):
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        n = QLineEdit(name)
        n.setPlaceholderText("Mező neve")
        val = QLineEdit(value)
        val.setPlaceholderText("Érték")
        val.setFont(mono_font(13))
        typ = QComboBox()
        typ.addItems(["Szöveg", "Rejtett"])
        typ.setCurrentIndex(1 if hidden else 0)
        typ.setFixedWidth(108)

        def apply_type(i, le=val):
            le.setEchoMode(QLineEdit.Password if i == 1 else QLineEdit.Normal)

        typ.currentIndexChanged.connect(apply_type)
        apply_type(typ.currentIndex())
        rm = ghost_button("x", "Mező törlése", 15)
        h.addWidget(n, 4)
        h.addWidget(val, 5)
        h.addWidget(typ)
        h.addWidget(rm)
        item = (row, n, val, typ)
        self.rows.append(item)
        self.rows_lay.addWidget(row)
        rm.clicked.connect(lambda: self._remove(item))
        self._resize()
        if focus:
            n.setFocus()
        elif focus_value:
            val.setFocus()
        return item

    def _remove(self, item):
        self.rows.remove(item)
        self.rows_lay.removeWidget(item[0])
        item[0].hide()
        item[0].deleteLater()
        self._resize()

    def _resize(self):
        dlg = self.window()
        if hasattr(dlg, "_fit_height") and dlg.isVisible():
            QTimer.singleShot(0, dlg._fit_height)

    def fields(self) -> list:
        out = []
        for _, n, val, typ in self.rows:
            name, value = n.text().strip(), val.text()
            if name or value:
                out.append({"name": name or "Mező", "value": value, "hidden": typ.currentIndex() == 1})
        return out


class FlowRow(QWidget):
    """Egyszerű „tördelő” sor a sablon-gomboknak."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.items: list[QWidget] = []

    def add(self, w):
        w.setParent(self)
        self.items.append(w)
        self.updateGeometry()

    def _layout(self, width, apply=True):
        x = y = 0
        line_h = 0
        for w in self.items:
            sz = w.sizeHint()
            if x and x + sz.width() > width:
                x, y = 0, y + line_h + 6
                line_h = 0
            if apply:
                w.setGeometry(x, y, sz.width(), sz.height())
            x += sz.width() + 6
            line_h = max(line_h, sz.height())
        return y + line_h

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._layout(w, apply=False)

    def sizeHint(self):
        return QSize(400, self._layout(400, apply=False))

    def resizeEvent(self, ev):
        self._layout(self.width())


class EntryDialog(QDialog):
    def __init__(self, parent, entry: Entry | None, categories: list[str], kind: str = ""):
        super().__init__(parent)
        self.entry = entry
        self.kind = entry.kind if entry else kind
        title = "Elem szerkesztése" if entry else "Új elem"
        self.setWindowTitle(title)
        self.setMinimumWidth(560)
        outer = _base_layout(self, title)
        body = QWidget()
        body.setObjectName("EntryBody")
        body.setStyleSheet("#EntryBody { background: transparent; }")
        v = QVBoxLayout(body)
        v.setContentsMargins(0, 0, 10, 0)
        v.setSpacing(12)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setWidget(body)
        outer.addWidget(self._scroll, 1)
        self._body = body

        def field(label, w):
            lbl = _label(label)
            v.addWidget(lbl)
            v.addWidget(w)
            v.addSpacing(2)
            return lbl

        # típusválasztó: Jelszó / fiók  vagy  Wi-Fi hálózat
        trow = QHBoxLayout()
        trow.setSpacing(6)
        self.t_acc = QPushButton("  Jelszó / fiók")
        self.t_acc.setIcon(icons.icon("key", theme.current["icon"], 15))
        self.t_wifi = QPushButton("  Wi-Fi hálózat")
        self.t_wifi.setIcon(icons.icon("wifi", theme.current["icon"], 15))
        for b, k in ((self.t_acc, ""), (self.t_wifi, "wifi")):
            b.setObjectName("SegBtn")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, kk=k: self._set_kind(kk))
            trow.addWidget(b)
        trow.addStretch()
        v.addLayout(trow)
        v.addSpacing(2)

        self.title_ed = QLineEdit()
        self.title_ed.setPlaceholderText("pl. Gmail, Netbank, Wi-Fi")
        field("Név / Oldal", self.title_ed)

        self.user_ed = QLineEdit()
        self.user_ed.setPlaceholderText("felhasználónév vagy e-mail")
        self.user_lbl = field("Felhasználónév", self.user_ed)

        v.addWidget(_label("Jelszó"))
        prow = QHBoxLayout()
        self.pw_ed = QLineEdit()
        self.pw_ed.setEchoMode(QLineEdit.Password)
        self.pw_ed.setFont(mono_font(14))
        add_reveal_action(self.pw_ed)
        gen = QPushButton("  Generálás")
        gen.setIcon(icons.icon("wand", theme.current["icon"], 16))
        gen.setCursor(Qt.PointingHandCursor)
        gen.clicked.connect(self._generate)
        prow.addWidget(self.pw_ed, 1)
        prow.addWidget(gen)
        v.addLayout(prow)
        self.strength = StrengthRow()
        self.pw_ed.textChanged.connect(self.strength.set_password)
        v.addWidget(self.strength)
        v.addSpacing(2)

        self.url_ed = QLineEdit()
        self.url_ed.setPlaceholderText("https://…")
        self.url_lbl = field("Webcím", self.url_ed)

        self.sec_lbl = _label("Titkosítás")
        v.addWidget(self.sec_lbl)
        srow = QHBoxLayout()
        self.sec = QComboBox()
        self.sec.addItem("WPA / WPA2 / WPA3 (a legtöbb router)", "WPA")
        self.sec.addItem("WEP (régi)", "WEP")
        self.sec.addItem("Nincs jelszó (nyílt hálózat)", "nopass")
        self.wifi_hidden = QCheckBox("Rejtett hálózat")
        srow.addWidget(self.sec, 1)
        srow.addSpacing(10)
        srow.addWidget(self.wifi_hidden)
        self.sec_row = QWidget()
        self.sec_row.setLayout(srow)
        srow.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.sec_row)

        self.cat = QComboBox()
        self.cat.setEditable(True)
        self.cat.addItems([""] + categories)
        self.cat.lineEdit().setPlaceholderText("pl. E-mail, Pénzügy, Munka")
        field("Kategória", self.cat)

        self.notes = QPlainTextEdit()
        self.notes.setFixedHeight(70)
        self.notes.setPlaceholderText("Bármi egyéb infó…")
        field("Megjegyzés", self.notes)

        v.addWidget(_label("Saját mezők"))
        self.cf = CustomFieldsEditor(self)
        v.addWidget(self.cf)
        v.addSpacing(2)

        self.fav = QCheckBox("Kedvenc")
        v.addWidget(self.fav)

        self.err = QLabel()
        self.err.setObjectName("Error")
        self.err.hide()
        v.addWidget(self.err)

        ok, c = _buttons(outer, "Mentés")
        ok.clicked.connect(self._accept)
        c.clicked.connect(self.reject)

        if entry:
            self.title_ed.setText(entry.title)
            self.user_ed.setText(entry.username)
            self.pw_ed.setText(entry.password)
            self.url_ed.setText(entry.url)
            self.cat.setCurrentText(entry.category)
            self.notes.setPlainText(entry.notes)
            self.fav.setChecked(entry.favorite)
            for f in entry.fields:
                self.cf.add_row(f.get("name", ""), f.get("value", ""), bool(f.get("hidden")))
            i = self.sec.findData(entry.wifi_security)
            self.sec.setCurrentIndex(max(0, i))
            self.wifi_hidden.setChecked(entry.wifi_hidden)
        self.strength.set_password(self.pw_ed.text())
        self._set_kind(self.kind)

    def _set_kind(self, kind: str):
        self.kind = kind
        wifi = kind == "wifi"
        self.t_acc.setChecked(not wifi)
        self.t_wifi.setChecked(wifi)
        self.user_lbl.setText(("Hálózat neve (SSID)" if wifi else "Felhasználónév").upper())
        self.user_ed.setPlaceholderText("pl. CsrgNet – pontosan úgy, ahogy a telefon mutatja"
                                        if wifi else "felhasználónév vagy e-mail")
        self.title_ed.setPlaceholderText("pl. Otthoni Wi-Fi" if wifi else "pl. Gmail, Netbank")
        for w in (self.url_lbl, self.url_ed):
            w.setVisible(not wifi)
        for w in (self.sec_lbl, self.sec_row):
            w.setVisible(wifi)
        if self.isVisible():
            QTimer.singleShot(0, self._fit_height)

    def showEvent(self, ev):
        super().showEvent(ev)
        self._fit_height()

    def _fit_height(self):
        scr = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        want = self._body.sizeHint().height() + 150
        self.resize(max(self.width(), 560), min(want, scr.height() - 80))
        keep_on_screen(self)  # a Mentés gomb mindig látsszon

    def _generate(self):
        dlg = GeneratorDialog(self, use_mode=True)
        if dlg.exec() == QDialog.Accepted:
            self.pw_ed.setText(dlg.password())
            self.pw_ed.setEchoMode(QLineEdit.Normal)

    def _accept(self):
        if self.kind == "wifi" and not self.user_ed.text().strip():
            self.err.setText("Add meg a hálózat nevét (SSID).")
            self.err.show()
            self.user_ed.setFocus()
            return
        if self.kind != "wifi" and not (self.title_ed.text().strip() or self.url_ed.text().strip()):
            self.err.setText("Adj meg legalább egy nevet vagy webcímet.")
            self.err.show()
            self.title_ed.setFocus()
            return
        self.accept()

    def result_entry(self) -> Entry:
        vals = dict(
            title=self.title_ed.text().strip() or domain_of(self.url_ed.text()),
            username=self.user_ed.text().strip(),
            password=self.pw_ed.text(),
            url=self.url_ed.text().strip(),
            category=self.cat.currentText().strip(),
            notes=self.notes.toPlainText().strip(),
            favorite=self.fav.isChecked(),
            fields=self.cf.fields(),
            updated=time.time(),
            kind=self.kind,
            wifi_security=self.sec.currentData() if self.kind == "wifi" else "WPA",
            wifi_hidden=self.wifi_hidden.isChecked() if self.kind == "wifi" else False,
        )
        if self.kind == "wifi":
            vals["url"] = ""
            if not vals["title"]:
                vals["title"] = vals["username"] or "Wi-Fi"
        now = time.time()
        if self.entry is None:
            return Entry(pw_changed=now, **vals)
        extra = {}
        old = self.entry.password
        if vals["password"] != old:
            hist = list(self.entry.history)
            if old:
                hist.insert(0, {"password": old, "changed": self.entry.pw_since})
            extra = {"history": hist[:HISTORY_MAX], "pw_changed": now}
        return replace(self.entry, **vals, **extra)


# ---------------------------------------------------------------------------
class ImportDialog(QDialog):
    NONE = "— nincs —"

    def __init__(self, parent, path: str, rows: list[list[str]], existing: list[Entry]):
        super().__init__(parent)
        self.rows = rows
        self.existing_entries = list(existing)
        self.existing = set()
        for e in existing:
            self.existing.update(self._keys(e))
        self.updates: list = []  # (meglévő elem, új jelszó) – ha a frissítés be van kapcsolva
        self.setWindowTitle("Importálás")
        self.resize(820, 640)
        v = _base_layout(self, "Importálás táblázatból",
                         f"{os.path.basename(path)}  ·  {len(rows)} sor. Ellenőrizd, melyik "
                         "oszlop mit tartalmaz — a programnak a legtöbbször sikerül kitalálnia.")

        self.fmt_lbl = QLabel()
        self.fmt_lbl.setStyleSheet(f"color: {theme.current['success']}; font-weight: 600;")
        self.fmt_lbl.hide()
        v.addWidget(self.fmt_lbl)
        self.cb_header = QCheckBox("Az első sor fejléc (oszlopnevek)")
        self.cb_header.setChecked(True)
        self.cb_header.toggled.connect(self._reload_columns)
        v.addWidget(self.cb_header)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)
        self.combos: dict[str, QComboBox] = {}
        for i, (key, label) in enumerate(excel_io.FIELDS):
            box = QWidget()
            bl = QVBoxLayout(box)
            bl.setContentsMargins(0, 0, 0, 0)
            bl.setSpacing(4)
            bl.addWidget(_label(label))
            cb = QComboBox()
            cb.currentIndexChanged.connect(self._update_preview)
            bl.addWidget(cb)
            self.combos[key] = cb
            grid.addWidget(box, i // 3, i % 3)
        v.addLayout(grid)
        v.addSpacing(4)

        v.addWidget(_label("Előnézet"))
        self.table = QTableWidget()
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.NoSelection)
        self.table.verticalHeader().hide()
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        v.addWidget(self.table, 1)

        self.cb_dupes = QCheckBox("A széfben már meglévő elemek kihagyása")
        self.cb_dupes.setChecked(True)
        self.cb_dupes.toggled.connect(self._update_summary)
        self.cb_show = QCheckBox("Jelszavak mutatása az előnézetben")
        self.cb_show.toggled.connect(self._update_preview)
        self.cb_update = QCheckBox("Ha ugyanannál az oldalnál ugyanaz a felhasználó, de más a jelszó: "
                                   "a következő lépésben fiókonként választhatom ki, melyik maradjon")
        self.cb_update.setChecked(True)
        self.cb_update.toggled.connect(self._update_summary)
        opts = QHBoxLayout()
        opts.addWidget(self.cb_dupes)
        opts.addStretch()
        opts.addWidget(self.cb_show)
        v.addLayout(opts)
        v.addWidget(self.cb_update)

        self.summary = QLabel()
        self.summary.setObjectName("Muted")
        v.addWidget(self.summary)

        self.ok, c = _buttons(v, "Importálás")
        self.ok.clicked.connect(self.accept)
        c.clicked.connect(self.reject)
        self._reload_columns()

    # --
    def _data_rows(self):
        return self.rows[1:] if self.cb_header.isChecked() else self.rows

    def _reload_columns(self):
        width = len(self.rows[0]) if self.rows else 0
        letters = excel_io.column_names(width)
        self.extra_map = {}
        self.fmt_lbl.hide()
        if self.cb_header.isChecked() and self.rows:
            names = [f"{h or letters[i]}" for i, h in enumerate(self.rows[0])]
            det = excel_io.detect_format(self.rows[0])
            if det:
                fmt_name, guess = det
                self.extra_map = {k: v for k, v in guess.items() if k.startswith("_")}
                self.fmt_lbl.setText(f"✓  Felismert formátum: {fmt_name}")
                self.fmt_lbl.show()
            else:
                guess = excel_io.guess_mapping(self.rows[0])
        else:
            names = letters
            guess = {k: None for k, _ in excel_io.FIELDS}
        for key, cb in self.combos.items():
            cb.blockSignals(True)
            cb.clear()
            cb.addItems([self.NONE] + names)
            idx = guess.get(key)
            cb.setCurrentIndex(0 if idx is None else idx + 1)
            cb.blockSignals(False)
        self._update_preview()

    def mapping(self) -> dict[str, int | None]:
        m = {k: (cb.currentIndex() - 1 if cb.currentIndex() > 0 else None)
             for k, cb in self.combos.items()}
        m.update(getattr(self, "extra_map", {}))
        return m

    def _update_preview(self):
        entries = excel_io.rows_to_entries(self._data_rows()[:50], self.mapping())
        cols = excel_io.FIELDS
        self.table.clear()
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels([l for _, l in cols])
        self.table.setRowCount(len(entries))
        for r, e in enumerate(entries):
            for c, (key, _) in enumerate(cols):
                val = excel_io.cell_text(e, key)
                if key == "fields" and not self.cb_show.isChecked():
                    val = "\n".join(f"{f['name']}: ••••" if f.get("hidden") else
                                     f"{f['name']}: {f['value']}" for f in e.fields)
                if key == "password" and val and not self.cb_show.isChecked():
                    val = "•" * 10
                self.table.setItem(r, c, QTableWidgetItem(val.replace("\n", " ")))
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Interactive)
        hh.setStretchLastSection(True)
        for c, w in enumerate([150, 170, 120, 170, 110, 160]):
            self.table.setColumnWidth(c, w)
        self._update_summary()

    @staticmethod
    def _keys(e: Entry) -> set:
        """Ismétlődés-kulcsok: azonos név+felhasználó+jelszó, VAGY azonos domain+felhasználó+jelszó."""
        user, pw = e.username.casefold(), e.password
        keys = {("t", e.title.casefold(), user, pw)}
        dom = domain_of(e.url)
        if dom:
            parts = dom.split(".")
            keys.add(("d", ".".join(parts[-2:]), user, pw))  # accounts.google.com ~ google.com
        return keys

    @staticmethod
    def _site_user(e: Entry) -> tuple:
        """Ugyanaz a fiók? – azonos oldal (domain vagy név) + azonos felhasználónév."""
        dom = domain_of(e.url)
        site = ".".join(dom.split(".")[-2:]) if dom else e.title.casefold().strip()
        return (site, e.username.casefold().strip())

    def entries(self) -> list[Entry]:
        """Az új elemek. Mellékhatás: self.updates = a frissítendő meglévő elemek."""
        out = excel_io.rows_to_entries(self._data_rows(), self.mapping())
        self.updates = []
        if self.cb_dupes.isChecked():
            seen = set(self.existing)
            uniq = []
            for e in out:
                ks = self._keys(e)
                if not (ks & seen):
                    seen.update(ks)
                    uniq.append(e)
            out = uniq
        if self.cb_update.isChecked() and out:
            by_acc = {}
            for x in self.existing_entries:
                if x.username and not x.is_wifi:
                    by_acc.setdefault(self._site_user(x), x)
            rest, done = [], set()
            for e in out:
                k = self._site_user(e)
                old = by_acc.get(k) if e.username and e.password else None
                if old is not None and k not in done:
                    if old.password != e.password:
                        self.updates.append((old, e))
                    done.add(k)
                    continue  # nem kerül be másodszor
                rest.append(e)
            out = rest
        return out

    def _update_summary(self):
        m = self.mapping()
        total = len(excel_io.rows_to_entries(self._data_rows(), m))
        n = len(self.entries())
        u = len(self.updates)
        txt = f"<b>{n}</b> új elem kerül importálásra"
        if u:
            txt += f" · <b>{u}</b> fióknál eltér a jelszó – a következő lépésben választasz"
        if total - n - u:
            txt += f" · {total - n - u} már megvan, kihagyva"
        if m.get("password") is None:
            txt += f" · <span style='color:{theme.current['warn']}'>Nincs kiválasztva jelszó oszlop!</span>"
        self.summary.setText(txt)
        self.ok.setEnabled(n + u > 0)
        self.ok.setText("Tovább" if u else "Importálás")


# ---------------------------------------------------------------------------
class ConflictDialog(QDialog):
    """Importálás: ugyanaz a fiók (oldal + felhasználó), de más a jelszó – fiókonként választás.

    A böngészős CSV-ben nincs dátum, ezért a program nem tudhatja, melyik az újabb. Amit tud:
    - ha az importált jelszó a meglévő elem Előzményeiben már szerepel, az importált a RÉGEBBI;
    - a széfben lévő jelszónál látszik, mikor állították be.
    Az eredmény: self.decisions = [(döntés, meglévő elem, importált elem)], döntés: keep / import / both.
    """
    KEEP, IMPORT, BOTH = "keep", "import", "both"

    def __init__(self, parent, conflicts: list):
        super().__init__(parent)
        self.conflicts = conflicts
        self.setWindowTitle("Eltérő jelszavak")
        self.setMinimumSize(760, 560)
        v = _base_layout(
            self, f"{len(conflicts)} fióknál eltér a jelszó",
            "Ezeknél ugyanaz az oldal és a felhasználónév, de a széfben és a fájlban más a jelszó. "
            "A fájlban nincs dátum, ezért válaszd ki, melyik maradjon. "
            "A nem választott jelszó sem vész el: az elem Előzményeibe kerül.")
        # gyors gombok
        top = QHBoxLayout()
        top.setSpacing(8)
        for text, kind in (("Mind: a széfben lévő", self.KEEP), ("Mind: az importált", self.IMPORT),
                           ("Mind: mindkettő marad", self.BOTH)):
            b = QPushButton(text)
            b.setObjectName("Chip")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=kind: self._set_all(k))
            top.addWidget(b)
        top.addStretch()
        self.cb_show = QCheckBox("Jelszavak mutatása")
        self.cb_show.toggled.connect(self._refresh_labels)
        top.addWidget(self.cb_show)
        v.addLayout(top)

        inner = QWidget()
        iv = QVBoxLayout(inner)
        iv.setContentsMargins(0, 0, 6, 0)
        iv.setSpacing(10)
        self.rows = []  # (gombcsoport, {kind: gomb}, meglévő, importált)
        for old, new in conflicts:
            iv.addWidget(self._row(old, new))
        iv.addStretch()
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setWidget(inner)
        v.addWidget(sc, 1)

        self.summary = QLabel()
        self.summary.setObjectName("Muted")
        v.addWidget(self.summary)
        ok, c = _buttons(v, "Importálás")
        ok.clicked.connect(self.accept)
        c.clicked.connect(self.reject)
        self._refresh_labels()

    def showEvent(self, ev):
        super().showEvent(ev)
        QTimer.singleShot(0, lambda: keep_on_screen(self))

    # -- egy fiók sora --------------------------------------------------------
    def _row(self, old: Entry, new: Entry) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        cv = QVBoxLayout(card)
        cv.setContentsMargins(16, 12, 16, 12)
        cv.setSpacing(8)
        head = QLabel(f"<b>{_esc(old.title)}</b>  <span style='color:{theme.current['text3']}'>"
                      f"{_esc(old.username)}</span>")
        cv.addWidget(head)
        in_history = any(h.get("password") == new.password for h in old.history)
        hint = ""
        if in_history:
            hint = ("💡 Az importált jelszó ennél az elemnél korábban már szerepelt – "
                    "valószínűleg a széfben lévő az újabb.")
        elif old.pw_since and age_days(old.pw_since) <= 30:
            hint = f"💡 A széfben lévő jelszót nemrég állították be ({age_text(old.pw_since)})."
        if hint:
            hl = QLabel(hint)
            hl.setObjectName("Faint")
            hl.setWordWrap(True)
            cv.addWidget(hl)
        h = QHBoxLayout()
        h.setSpacing(8)
        grp = QButtonGroup(card)
        grp.setExclusive(True)
        btns = {}
        for kind in (self.KEEP, self.IMPORT, self.BOTH):
            b = QPushButton()
            b.setObjectName("SegBtn")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(58 if kind != self.BOTH else 40)
            b.setStyleSheet("text-align: left; padding: 6px 12px;")
            grp.addButton(b)
            btns[kind] = b
            b.toggled.connect(lambda _=False: self._update_summary())
        h.addWidget(btns[self.KEEP], 1)
        h.addWidget(btns[self.IMPORT], 1)
        cv.addLayout(h)
        cv.addWidget(btns[self.BOTH], 0, Qt.AlignLeft)
        btns[self.KEEP].setChecked(True)  # alapból semmi nem változik
        self.rows.append((grp, btns, old, new))
        return card

    def _pw_text(self, pw: str) -> str:
        return pw if self.cb_show.isChecked() else "•" * min(max(len(pw), 8), 14)

    def _refresh_labels(self):
        for _grp, btns, old, new in self.rows:
            _s, so, _c = strength(old.password)
            _s, sn, _c = strength(new.password)
            when = f" · beállítva {age_text(old.pw_since)}" if old.pw_since else ""
            btns[self.KEEP].setText(f"A széfben lévő marad\n{self._pw_text(old.password)}   ({so}{when})")
            btns[self.IMPORT].setText(f"Az importált legyen\n{self._pw_text(new.password)}   ({sn})")
            btns[self.BOTH].setText("Mindkettő maradjon (külön elemként)")
        self._update_summary()

    def _set_all(self, kind: str):
        for _grp, btns, _o, _n in self.rows:
            btns[kind].setChecked(True)

    def _update_summary(self):
        if not hasattr(self, "summary"):
            return
        n = {k: 0 for k in (self.KEEP, self.IMPORT, self.BOTH)}
        for _grp, btns, _o, _n in self.rows:
            for k, b in btns.items():
                if b.isChecked():
                    n[k] += 1
        self.summary.setText(f"Marad a széfben lévő: <b>{n[self.KEEP]}</b> · lecserélődik az importáltra: "
                             f"<b>{n[self.IMPORT]}</b> · mindkettő marad: <b>{n[self.BOTH]}</b>")

    @property
    def decisions(self) -> list:
        out = []
        for _grp, btns, old, new in self.rows:
            kind = next(k for k, b in btns.items() if b.isChecked())
            out.append((kind, old, new))
        return out


def _esc(t: str) -> str:
    return (t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------------------------------------------------------------------
class HotkeyCaptureDialog(QDialog):
    """Egyéni gyorskereső-billentyű: a felhasználó lenyomja a kívánt kombinációt."""
    _MOD_KEYS = None

    def __init__(self, parent):
        super().__init__(parent)
        from PySide6.QtGui import QKeySequence  # noqa: F401
        self.setWindowTitle("Egyéni billentyű")
        self.setMinimumWidth(480)
        mac = sys.platform == "darwin"
        v = _base_layout(
            self, "Egyéni billentyűkombináció",
            "Nyomd le egyszerre a billentyűket, amelyekkel a gyorskeresőt meg szeretnéd nyitni. "
            + ("Legalább egy módosító kell (⌘ Command, ⌃ Control vagy ⌥ Option), pl. ⌥ + Szóköz."
               if mac else "Legalább egy módosító kell (Ctrl vagy Alt), pl. Ctrl + Alt + P."))
        self.show_lbl = QLabel("Várom a billentyűket…")
        self.show_lbl.setAlignment(Qt.AlignCenter)
        self.show_lbl.setMinimumHeight(70)
        self.show_lbl.setFont(mono_font(22))
        self.show_lbl.setObjectName("Card")
        self.show_lbl.setStyleSheet(
            f"background: {theme.current['surface2']}; border: 1px dashed {theme.current['accent']};"
            " border-radius: 12px;")
        v.addWidget(self.show_lbl)
        self.msg = QLabel("")
        self.msg.setObjectName("Muted")
        self.msg.setWordWrap(True)
        self.msg.setMinimumHeight(44)
        self.msg.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        v.addWidget(self.msg)
        self.ok, c = _buttons(v, "Beállítás")
        self.ok.setEnabled(False)
        self.ok.setDefault(False)
        self.ok.setAutoDefault(False)
        c.setAutoDefault(False)
        for b in (self.ok, c):
            b.setFocusPolicy(Qt.NoFocus)  # a lenyomott billentyűk ne a gombokat nyomják meg
        self.ok.clicked.connect(self.accept)
        c.clicked.connect(self.reject)
        self.result_key = None
        self.setFocusPolicy(Qt.StrongFocus)

    def showEvent(self, ev):
        super().showEvent(ev)
        self.setFocus()
        self.grabKeyboard()

    def done(self, r):
        self.releaseKeyboard()
        super().done(r)

    def keyPressEvent(self, ev):
        from PySide6.QtGui import QKeySequence
        from . import hotkey
        k = ev.key()
        if k in (Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta, Qt.Key_AltGr, 0, Qt.Key_unknown):
            mods = ev.modifiers()
            part = QKeySequence(int(mods.value) if hasattr(mods, "value") else int(mods)).toString(
                QKeySequence.NativeText)
            self.show_lbl.setText((part or "") + " …")
            return
        mods = ev.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.ShiftModifier | Qt.MetaModifier)
        if k == Qt.Key_Escape and not mods:
            self.reject()
            return
        nmods = hotkey.native_mods(mods)
        strong = nmods & ~(512 if sys.platform == "darwin" else 4)  # a Shift önmagában kevés
        vk = ev.nativeVirtualKey()
        text = QKeySequence(ev.keyCombination()).toString(QKeySequence.NativeText)
        self.show_lbl.setText(text or "?")
        if not strong:
            self.msg.setText("Ehhez kell legalább egy módosító billentyű is "
                             + ("(⌘, ⌃ vagy ⌥)." if sys.platform == "darwin" else "(Ctrl vagy Alt)."))
            self.ok.setEnabled(False)
            self.result_key = None
            return
        if not vk:
            self.msg.setText("Ezt a billentyűt nem tudom figyelni – válassz másikat.")
            self.ok.setEnabled(False)
            self.result_key = None
            return
        self.result_key = hotkey.make_custom(nmods, vk, text)
        self.msg.setText("Ha jó, nyomd meg a Beállítás gombot. Ha nem, nyomj le másik kombinációt.")
        self.ok.setEnabled(True)


# ---------------------------------------------------------------------------
class ChangeMasterDialog(QDialog):
    def __init__(self, parent, vault):
        super().__init__(parent)
        self.vault = vault
        self.setWindowTitle("Mesterjelszó módosítása")
        self.setMinimumWidth(440)
        v = _base_layout(self, "Mesterjelszó módosítása",
                         "A széf az új jelszóval újratitkosításra kerül.")
        self.old = QLineEdit()
        self.new = QLineEdit()
        self.new2 = QLineEdit()
        for le, lbl in ((self.old, "Jelenlegi mesterjelszó"), (self.new, "Új mesterjelszó"),
                        (self.new2, "Új mesterjelszó újra")):
            le.setEchoMode(QLineEdit.Password)
            add_reveal_action(le)
            v.addWidget(_label(lbl))
            v.addWidget(le)
        self.strength = StrengthRow()
        self.new.textChanged.connect(self.strength.set_password)
        v.addWidget(self.strength)
        self.err = QLabel()
        self.err.setObjectName("Error")
        self.err.setWordWrap(True)
        self.err.hide()
        v.addWidget(self.err)
        ok, c = _buttons(v, "Módosítás")
        ok.clicked.connect(self._submit)
        c.clicked.connect(self.reject)

    def _fail(self, msg):
        self.err.setText(msg)
        self.err.show()

    def _submit(self):
        if len(self.new.text()) < 8:
            return self._fail("Az új mesterjelszó legalább 8 karakter legyen.")
        if self.new.text() != self.new2.text():
            return self._fail("A két új jelszó nem egyezik.")
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.vault.change_master(self.old.text(), self.new.text())
        except WrongPassword:
            QGuiApplication.restoreOverrideCursor()
            return self._fail("A jelenlegi mesterjelszó hibás.")
        except Exception as ex:  # noqa: BLE001
            QGuiApplication.restoreOverrideCursor()
            return self._fail(f"Nem sikerült menteni: {ex}")
        QGuiApplication.restoreOverrideCursor()
        self.accept()


# ---------------------------------------------------------------------------
class PasswordPrompt(QDialog):
    def __init__(self, parent, title, text, error=""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(420)
        v = _base_layout(self, title, text)
        self.pw = QLineEdit()
        self.pw.setEchoMode(QLineEdit.Password)
        add_reveal_action(self.pw)
        v.addWidget(self.pw)
        if error:
            e = QLabel(error)
            e.setObjectName("Error")
            v.addWidget(e)
        ok, c = _buttons(v, "Megnyitás")
        ok.clicked.connect(self.accept)
        c.clicked.connect(self.reject)
        self.pw.returnPressed.connect(self.accept)


def ask_password(parent, title, text, error="") -> str | None:
    d = PasswordPrompt(parent, title, text, error)
    return d.pw.text() if d.exec() == QDialog.Accepted else None


# ---------------------------------------------------------------------------
class HistoryDialog(QDialog):
    """Korábbi jelszavak: megjelenítés, másolás, visszaállítás."""

    def __init__(self, parent, entry: Entry, on_copy, on_restore):
        super().__init__(parent)
        self.setWindowTitle("Jelszó-előzmények")
        self.setMinimumWidth(520)
        v = _base_layout(self, "Jelszó-előzmények",
                         f"{entry.title} – korábbi jelszavak (legfeljebb {HISTORY_MAX} marad meg).")
        fmt = "%Y. %m. %d."
        for i, h in enumerate(entry.history):
            row = QHBoxLayout()
            row.setSpacing(6)
            val = QLabel("•" * 12)
            val.setFont(mono_font(15))
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            when = QLabel(f"beállítva: {time.strftime(fmt, time.localtime(h.get('changed', 0)))}"
                          if h.get("changed") else "")
            when.setObjectName("Faint")
            col = QVBoxLayout()
            col.setSpacing(2)
            col.addWidget(val)
            col.addWidget(when)
            row.addLayout(col, 1)
            eye = ghost_button("eye", "Megjelenítés", 17)
            eye.clicked.connect(lambda _=False, l=val, p=h["password"]:
                                l.setText(p if l.text().startswith("•") else "•" * 12))
            cp = ghost_button("copy", "Másolás", 17)
            cp.clicked.connect(lambda _=False, p=h["password"]: on_copy(p))
            rs = QPushButton("Visszaállítás")
            rs.setCursor(Qt.PointingHandCursor)
            rs.clicked.connect(lambda _=False, idx=i: (on_restore(idx), self.accept()))
            for w in (eye, cp):
                row.addWidget(w)
            row.addWidget(rs)
            v.addLayout(row)
        ok, c = _buttons(v, "Bezárás", cancel_text="")
        ok.clicked.connect(self.accept)


# ---------------------------------------------------------------------------
BROWSERS = {
    "chrome": {
        "name": "Chrome / Brave / Opera",
        "export": [
            "Nyisd meg a böngészőt, és írd be a címsorba: <b>chrome://password-manager/settings</b> "
            "(Brave: brave://password-manager/settings, Opera: opera://settings/passwords)",
            "Kattints a <b>Jelszavak exportálása</b> → <b>Letöltés fájlba</b> lehetőségre.",
            "A gép a Windows-jelszavadat / PIN-kódodat (Macen a felhasználói jelszót) kéri, "
            "majd elment egy <b>…jelszavak.csv</b> fájlt (általában a Letöltések mappába).",
        ],
        "delete": [
            "Címsor: <b>chrome://settings/clearBrowserData</b> → <b>Speciális</b> fül",
            "Időtartam: <b>Minden idő</b>, és csak a <b>Jelszavak és más bejelentkezési adatok</b> legyen bepipálva",
            "<b>Adatok törlése</b>",
        ],
        "off": "chrome://password-manager/settings → <b>Jelszavak mentésének felajánlása</b> kikapcsolása",
    },
    "edge": {
        "name": "Microsoft Edge",
        "export": [
            "Írd be a címsorba: <b>edge://settings/passwords</b>",
            "A jelszavak listája fölött a <b>⋯</b> (Továbbiak) menü → <b>Jelszavak exportálása</b>.",
            "A Windows-jelszó / PIN megadása után elmenti a <b>.csv</b> fájlt.",
        ],
        "delete": [
            "Címsor: <b>edge://settings/clearBrowserData</b>",
            "Időtartam: <b>Minden idő</b>, csak a <b>Jelszavak</b> legyen bepipálva → <b>Törlés most</b>",
        ],
        "off": "edge://settings/passwords → <b>Jelszavak mentésének felajánlása</b> kikapcsolása",
    },
    "firefox": {
        "name": "Firefox",
        "export": [
            "Írd be a címsorba: <b>about:logins</b>",
            "Jobb fent a <b>⋯</b> menü → <b>Jelszavak exportálása…</b> (régebbi verzióban: Bejelentkezések exportálása…)",
            "Erősítsd meg, és mentsd el a <b>.csv</b> fájlt.",
        ],
        "delete": [
            "about:logins → jobb fent <b>⋯</b> → <b>Összes jelszó eltávolítása…</b>",
        ],
        "off": "about:preferences#privacy → <b>Weboldalak jelszavainak mentésének felajánlása</b> kikapcsolása",
    },
    "safari": {
        "name": "Safari / Mac Jelszavak",
        "export": [
            "macOS 15 vagy újabb: nyisd meg a <b>Jelszavak</b> alkalmazást → <b>Fájl</b> menü → "
            "<b>Összes jelszó exportálása…</b>",
            "Régebbi macOS-en: <b>Safari</b> → <b>Fájl</b> → <b>Exportálás</b> → <b>Jelszavak…</b>",
            "Mentsd el a <b>.csv</b> fájlt.",
        ],
        "delete": [
            "Jelszavak alkalmazás → kattints a listába → <b>⌘A</b> (mind kijelölése) → <b>Törlés</b>",
            "<b>Figyelem:</b> ha iCloud-kulcskarikát használsz, ez az iPhone-odról is törli őket. "
            "Ha a telefonon még kellenek, ezt a lépést hagyd ki.",
        ],
        "off": "Safari → Beállítások → <b>Automatikus kitöltés</b> → <b>Felhasználónevek és jelszavak</b> kikapcsolása",
    },
}


def _steps(items: list[str]) -> QLabel:
    html = "".join(f"<p style='margin:0 0 8px 0'><b>{i}.</b>&nbsp; {t}</p>" for i, t in enumerate(items, 1))
    l = QLabel(html)
    l.setWordWrap(True)
    l.setTextFormat(Qt.RichText)
    l.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return l


class BrowserImportWizard(QDialog):
    """1. böngésző kiválasztása + export lépései → CSV kiválasztása (a többit a főablak intézi)."""

    def __init__(self, parent, start_import):
        super().__init__(parent)
        self.start_import = start_import
        self.setWindowTitle("Jelszavak átköltöztetése böngészőből")
        self.setMinimumWidth(600)
        v = _base_layout(self, "Jelszavak átköltöztetése böngészőből",
                         "A böngészőben mentett jelszavak kevésbé védettek – hozd át őket a széfbe, "
                         "aztán töröld őket a böngészőből.")
        v.addWidget(_label("1. Melyik böngészőt használod?"))
        row = QGridLayout()
        row.setSpacing(6)
        self.btns = {}
        for i, (key, b) in enumerate(BROWSERS.items()):
            btn = QPushButton(b["name"])
            btn.setObjectName("SegBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self._pick(k))
            row.addWidget(btn, i // 2, i % 2)
            self.btns[key] = btn
        v.addLayout(row)
        v.addSpacing(6)
        v.addWidget(_label("2. Exportáld a jelszavakat CSV fájlba"))
        self.steps_box = QVBoxLayout()
        v.addLayout(self.steps_box)
        note = QLabel("A menüpontok neve verziótól függően kicsit eltérhet.")
        note.setObjectName("Faint")
        v.addWidget(note)
        v.addSpacing(6)
        v.addWidget(_label("3. Válaszd ki az elmentett fájlt"))
        pick = QPushButton("  CSV fájl kiválasztása…")
        pick.setObjectName("Primary")
        pick.setIcon(icons.icon("import", "#ffffff", 16))
        pick.setCursor(Qt.PointingHandCursor)
        pick.setMinimumHeight(40)
        pick.clicked.connect(self._choose)
        v.addWidget(pick)
        ok, c = _buttons(v, "Mégse", "", cancel_text="")
        ok.clicked.connect(self.reject)
        import sys
        self._pick("safari" if sys.platform == "darwin" else "chrome")

    def _pick(self, key):
        self.browser = key
        for k, b in self.btns.items():
            b.setChecked(k == key)
        while self.steps_box.count():
            w = self.steps_box.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.steps_box.addWidget(_steps(BROWSERS[key]["export"]))
        self._refit()

    def _refit(self):
        for delay in (0, 30):
            QTimer.singleShot(delay, lambda: self.resize(self.width(), self.heightForWidth(self.width())
                                                         if self.layout().hasHeightForWidth()
                                                         else self.sizeHint().height()))

    def _choose(self):
        from PySide6.QtCore import QStandardPaths
        from PySide6.QtWidgets import QFileDialog
        start = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
        path, _ = QFileDialog.getOpenFileName(self, "Exportált jelszavak (CSV)", start,
                                              "CSV fájl (*.csv);;Minden fájl (*)")
        if path:
            self.accept()
            self.start_import(path, self.browser)


class BrowserCleanupDialog(QDialog):
    """Import után: a CSV törlése + jelszavak törlése a böngészőből."""

    def __init__(self, parent, count: int, csv_path: str, browser: str, on_info):
        super().__init__(parent)
        self.csv_path = csv_path
        self.on_info = on_info
        b = BROWSERS.get(browser, BROWSERS["chrome"])
        self.setWindowTitle("Importálás kész")
        self.setMinimumWidth(560)
        v = _base_layout(self, f"✓  {count} jelszó átkerült a széfbe",
                         "Még két dolog van hátra, hogy a jelszavak ne maradjanak szem előtt:")
        v.addWidget(_label("1. Töröld az exportált CSV fájlt"))
        warn = QLabel(f"Ebben a fájlban minden jelszó <b>olvashatóan</b> szerepel:<br>"
                      f"<span style='font-family:monospace'>{os.path.basename(csv_path)}</span>")
        warn.setObjectName("Warn")
        warn.setWordWrap(True)
        v.addWidget(warn)
        self.del_btn = QPushButton("  CSV fájl törlése most")
        self.del_btn.setObjectName("Danger")
        self.del_btn.setIcon(icons.icon("trash", "#ffffff", 15))
        self.del_btn.setCursor(Qt.PointingHandCursor)
        self.del_btn.clicked.connect(self._delete_csv)
        v.addWidget(self.del_btn, 0, Qt.AlignLeft)
        tip = QLabel("Tipp: utána a Kukát / Lomtárat is ürítsd ki, ha a fájl oda került.")
        tip.setObjectName("Faint")
        v.addWidget(tip)
        v.addSpacing(8)
        v.addWidget(_label(f"2. Töröld a jelszavakat a böngészőből ({b['name']})"))
        v.addWidget(_steps(b["delete"]))
        v.addWidget(_label("3. Kapcsold ki, hogy a böngésző felajánlja a mentést"))
        v.addWidget(_steps([b["off"]]))
        ok, c = _buttons(v, "Kész", cancel_text="")
        ok.clicked.connect(self.accept)

    def _delete_csv(self):
        if not confirm(self, "CSV törlése", f"Véglegesen törlöd ezt a fájlt?\n{self.csv_path}",
                       "Törlés", danger=True):
            return
        try:
            os.remove(self.csv_path)
            self.del_btn.setText("  Törölve")
            self.del_btn.setEnabled(False)
            self.on_info("CSV fájl törölve")
        except OSError as ex:
            info(self, "Nem sikerült törölni", str(ex))
