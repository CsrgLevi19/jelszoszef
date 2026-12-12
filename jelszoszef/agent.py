"""Háttérprogram: havi mentési emlékeztető + 'Bizt.mentes' pendrive figyelése.

A tálcán (Windows) / menüsorban (Mac) fut, a széfet csak mentéskor, a
megadott mesterjelszóval nyitja meg, és utána azonnal lezárja.
"""
from __future__ import annotations

import sys
import threading
import time

from PySide6.QtCore import QObject, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QIcon
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import (QApplication, QFrame, QGraphicsDropShadowEffect, QHBoxLayout,
                               QLabel, QLineEdit, QMenu, QProgressBar, QPushButton,
                               QSystemTrayIcon, QVBoxLayout, QWidget)

from . import backup, icons, theme
from .vault import WrongPassword
from .widgets import add_reveal_action, app_pixmap, ghost_button, resource_path


# --- macOS: ne legyen Dock-ikon, de az ablak kaphasson fókuszt -------------
def _mac_objc():
    import ctypes
    import ctypes.util
    objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
    objc.objc_getClass.restype = ctypes.c_void_p
    objc.sel_registerName.restype = ctypes.c_void_p
    addr = ctypes.cast(objc.objc_msgSend, ctypes.c_void_p).value
    get = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(addr)
    nsapp = get(objc.objc_getClass(b"NSApplication"), objc.sel_registerName(b"sharedApplication"))
    return ctypes, objc, addr, nsapp


def mac_hide_dock_icon():
    if sys.platform != "darwin":
        return
    try:
        ctypes, objc, addr, nsapp = _mac_objc()
        f = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long)(addr)
        f(nsapp, objc.sel_registerName(b"setActivationPolicy:"), 1)  # Accessory
    except Exception:  # noqa: BLE001
        pass


def mac_set_policy(policy: int):
    """0 = normál (Dock-ikon), 1 = csak menüsor."""
    if sys.platform != "darwin":
        return
    try:
        ctypes, objc, addr, nsapp = _mac_objc()
        f = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long)(addr)
        f(nsapp, objc.sel_registerName(b"setActivationPolicy:"), policy)
    except Exception:  # noqa: BLE001
        pass


def mac_activate():
    if sys.platform != "darwin":
        return
    try:
        ctypes, objc, addr, nsapp = _mac_objc()
        f = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_bool)(addr)
        f(nsapp, objc.sel_registerName(b"activateIgnoringOtherApps:"), True)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
class _DriveWatcher(QObject):
    """Háttérszálon figyeli a pendrive-ot, a főszálat soha nem akasztja meg."""
    changed = Signal(object)  # gyökér vagy None

    def __init__(self, interval=2.0):
        super().__init__()
        self.current = None
        self._stop = threading.Event()
        self._interval = interval
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        first = True
        while not self._stop.is_set():
            try:
                d = backup.find_backup_drive()
            except Exception:  # noqa: BLE001
                d = None
            if d != self.current or first:
                self.current = d
                self.changed.emit(d)
                first = False
            self._stop.wait(self._interval)

    def stop(self):
        self._stop.set()


class _Emitter(QObject):
    progress = Signal(int, str)
    finished = Signal(object, object)  # (eredmény, hiba)


class BackupPopup(QWidget):
    """Jobb alsó sarokban megjelenő kártya: emlékeztető → jelszó → csík → Kész."""

    def __init__(self, agent: "Agent"):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.agent = agent
        self.state = "hidden"
        self.drive = None
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(400)
        c = theme.current

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)
        card = QFrame()
        card.setObjectName("PopupCard")
        card.setStyleSheet(f"#PopupCard {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 16px; }}")
        sh = QGraphicsDropShadowEffect(card)
        sh.setBlurRadius(36)
        sh.setOffset(0, 8)
        sh.setColor(QColor(0, 0, 0, 110))
        card.setGraphicsEffect(sh)
        outer.addWidget(card)

        v = QVBoxLayout(card)
        v.setContentsMargins(18, 16, 14, 16)
        v.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(10)
        self.icon = QLabel()
        self.icon.setPixmap(app_pixmap(26))
        self.title = QLabel()
        self.title.setStyleSheet("font-size: 15px; font-weight: 700;")
        self.title.setWordWrap(True)
        close = ghost_button("x", "Bezárás", 14)
        close.clicked.connect(self.on_later)
        head.addWidget(self.icon, 0, Qt.AlignTop)
        head.addWidget(self.title, 1)
        head.addWidget(close, 0, Qt.AlignTop)
        v.addLayout(head)

        self.msg = QLabel()
        self.msg.setObjectName("Muted")
        self.msg.setWordWrap(True)
        v.addWidget(self.msg)

        self.pw = QLineEdit()
        self.pw.setEchoMode(QLineEdit.Password)
        self.pw.setPlaceholderText("Mesterjelszó")
        add_reveal_action(self.pw)
        self.pw.returnPressed.connect(self.on_start)
        v.addWidget(self.pw)

        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.bar.setRange(0, 100)
        self.bar.setStyleSheet(
            f"QProgressBar {{ background: {c['surface2']}; border: none; border-radius: 4px; }}"
            f"QProgressBar::chunk {{ background: {c['accent']}; border-radius: 4px; }}")
        v.addWidget(self.bar)
        self.step = QLabel()
        self.step.setObjectName("Faint")
        self.step.setWordWrap(True)
        v.addWidget(self.step)

        self.err = QLabel()
        self.err.setObjectName("Error")
        self.err.setWordWrap(True)
        v.addWidget(self.err)

        btns = QHBoxLayout()
        btns.addStretch()
        self.btn_later = QPushButton("Később")
        self.btn_later.clicked.connect(self.on_later)
        self.btn_ok = QPushButton("Mentés")
        self.btn_ok.setObjectName("Primary")
        self.btn_ok.clicked.connect(self.on_start)
        for b in (self.btn_later, self.btn_ok):
            b.setCursor(Qt.PointingHandCursor)
        btns.addWidget(self.btn_later)
        btns.addWidget(self.btn_ok)
        v.addLayout(btns)

        self.hide_timer = QTimer(self, singleShot=True, interval=9000)
        self.hide_timer.timeout.connect(self._close)
        self.emitter = _Emitter()
        self.emitter.progress.connect(self._on_progress)
        self.emitter.finished.connect(self._on_finished)

    @property
    def busy(self) -> bool:
        return self.state in ("password", "progress")

    # --- megjelenítés ---
    def _layout(self, *, pw=False, bar=False, ok=None, later=None, err=""):
        self.pw.setVisible(pw)
        self.bar.setVisible(bar)
        self.step.setVisible(bar)
        self.err.setText(err)
        self.err.setVisible(bool(err))
        self.btn_ok.setVisible(ok is not None)
        if ok:
            self.btn_ok.setText(ok)
        self.btn_later.setVisible(later is not None)
        if later:
            self.btn_later.setText(later)
        self._fit()
        self.show()
        self.raise_()
        QTimer.singleShot(0, self._fit)  # a sortörések kiszámítása után még egyszer

    def _fit(self):
        lay = self.layout()
        lay.invalidate()
        lay.activate()
        h = lay.heightForWidth(self.width()) if lay.hasHeightForWidth() else lay.sizeHint().height()
        self.setFixedHeight(max(h, lay.minimumSize().height()))
        geo = (QGuiApplication.primaryScreen() or QApplication.screens()[0]).availableGeometry()
        self.move(geo.right() - self.width() + 1, geo.bottom() - self.height() + 1)

    def show_reminder(self, manual=False):
        self.hide_timer.stop()
        self.state = "reminder"
        self.title.setText("Mentés pendrive-ra" if manual else "Itt az ideje biztonsági mentést csinálni!")
        self.msg.setText(f"Dugd be a „{backup.DRIVE_LABEL}” nevű pendrive-ot — a mentés "
                         "automatikusan elindul, amint a gép észreveszi.")
        self._layout(later="Később")

    def ask_password(self, drive: str):
        self.hide_timer.stop()
        self.drive = drive
        self.state = "password"
        self.title.setText("Biztonsági mentés elindult")
        self.msg.setText(f"Észleltem a „{backup.DRIVE_LABEL}” pendrive-ot ({drive}).\n"
                         "Add meg a mesterjelszót — ezzel lesz védve az Excel-fájl is.")
        self.bar.setValue(3)
        self.step.setText("Mesterjelszóra vár…")
        self.pw.clear()
        self._layout(pw=True, bar=True, ok="Mentés", later="Mégse")
        self.agent.activate_self()
        self.activateWindow()
        QTimer.singleShot(50, self.pw.setFocus)

    # --- gombok ---
    def on_later(self):
        if self.state == "progress":
            return
        if self.state in ("reminder", "password"):
            self.agent.snooze()
        self._close()

    def _close(self):
        self.state = "hidden"
        self.pw.clear()
        self.hide()

    def on_start(self):
        if self.state != "password" or not self.pw.text():
            return
        master = self.pw.text()
        self.pw.clear()
        self.state = "progress"
        self.title.setText("Biztonsági mentés folyamatban…")
        self.msg.setText("Ne húzd ki a pendrive-ot, amíg el nem készül.")
        self._layout(bar=True)
        drive, vault_path = self.drive, self.agent.vault_path
        em = self.emitter

        def work():
            try:
                res = backup.make_backup(vault_path, master, drive,
                                         lambda p, m: em.progress.emit(p, m))
                em.finished.emit(res, None)
            except Exception as ex:  # noqa: BLE001
                em.finished.emit(None, ex)

        threading.Thread(target=work, daemon=True).start()

    def _on_progress(self, pct, msg):
        self.bar.setValue(pct)
        self.step.setText(msg)

    def _on_finished(self, res, ex):
        if ex is None:
            count, dest = res
            self.agent.mark_done()
            self.state = "done"
            self.title.setText("✓  Kész")
            self.msg.setText(f"{count} elem elmentve ide: {dest}\n"
                             "A pendrive kiadás után kihúzható.")
            self.bar.setValue(100)
            self.step.setText("Jelszóval védett Excel + titkosított széffájl")
            self._layout(bar=True, ok="Rendben")
            self.btn_ok.clicked.disconnect()
            self.btn_ok.clicked.connect(self._done_ok)
            self.hide_timer.start()
        elif isinstance(ex, WrongPassword):
            self.state = "password"
            self.title.setText("Biztonsági mentés elindult")
            self.bar.setValue(3)
            self.step.setText("Mesterjelszóra vár…")
            self._layout(pw=True, bar=True, ok="Mentés", later="Mégse", err="Hibás mesterjelszó.")
            self.activateWindow()
            QTimer.singleShot(50, self.pw.setFocus)
        else:
            self.state = "error"
            self.title.setText("A mentés nem sikerült")
            self.msg.setText(str(ex))
            self._layout(ok="Rendben")
            self.btn_ok.clicked.disconnect()
            self.btn_ok.clicked.connect(self._done_ok)

    def _done_ok(self):
        self.btn_ok.clicked.disconnect()
        self.btn_ok.clicked.connect(self.on_start)
        self._close()


# ---------------------------------------------------------------------------
class Agent(QObject):
    """Az egész alkalmazás vezérlője: tálca-ikon, emlékeztető, pendrive-figyelés,
    főablak megnyitása. Csak egy példány fut belőle."""

    def __init__(self, app: QApplication, settings, vault_path: str, show_window: bool):
        super().__init__()
        self.app = app
        self.settings = settings
        self.vault_path = vault_path
        self.win = None
        self._started = time.time()
        self._own_activate = 0.0
        app.setQuitOnLastWindowClosed(False)

        self.server = QLocalServer(self)
        QLocalServer.removeServer(backup.instance_name())
        self.server.listen(backup.instance_name())
        self.server.newConnection.connect(self._on_conn)

        self.popup = BackupPopup(self)
        self.tray = QSystemTrayIcon(QIcon(resource_path("assets/icon.png")), self)
        self.tray.setToolTip("Jelszószéf")
        self.menu = QMenu()
        self.menu.aboutToShow.connect(self._update_menu)
        self.menu.addAction("Jelszószéf megnyitása", self.show_main)
        self.act_quick = self.menu.addAction("Gyorskereső", lambda: self.quick.show_popup())
        self.menu.addAction("Mentés pendrive-ra most…", self.backup_now)
        self.menu.addSeparator()
        self.act_last = self.menu.addAction("")
        self.act_last.setEnabled(False)
        self.menu.addSeparator()
        self.menu.addAction("Kilépés", self.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._on_tray)
        self.tray.show()
        app.applicationStateChanged.connect(self._on_app_state)

        from .hotkey import GlobalHotkey
        from .quick import QuickSearch
        self.quick = QuickSearch(self)
        self.hotkey = GlobalHotkey()
        self.hotkey.activated.connect(self.quick.toggle)
        self.hotkey_ok = self.hotkey.register(self.hotkey_key)
        self._update_autostart()
        self.drive_present = None  # az első jelzésig nem tudjuk
        self.watcher = _DriveWatcher()
        self.watcher.changed.connect(self._on_drive)
        self.due_timer = QTimer(self, interval=60_000)
        self.due_timer.timeout.connect(self.check_due)
        self.due_timer.start()
        QTimer.singleShot(8000, self.check_due)

        if show_window:
            self.show_main()
        else:
            mac_set_policy(1)

    # --- beállítás ---
    @property
    def enabled(self) -> bool:
        self.settings.sync()
        return str(self.settings.value("agent_enabled", "true")).lower() in ("true", "1")

    def set_enabled(self, on: bool):
        self.settings.setValue("agent_enabled", "true" if on else "false")
        self.settings.sync()
        if not on and self.popup.state in ("reminder",):
            self.popup._close()
        self._update_autostart()

    # --- gyorskereső billentyű ---
    @property
    def hotkey_key(self) -> str:
        from .hotkey import DEFAULT
        self.settings.sync()
        return str(self.settings.value("quick_hotkey", DEFAULT))

    def set_hotkey(self, key: str) -> bool:
        self.settings.setValue("quick_hotkey", key)
        self.settings.sync()
        self.hotkey_ok = self.hotkey.register(key)
        self._update_autostart()
        return self.hotkey_ok

    @property
    def background_needed(self) -> bool:
        """Kell-e a háttérben futnia (emlékeztető vagy gyorskereső miatt)."""
        from .hotkey import is_active
        return self.enabled or is_active(self.hotkey_key)

    def _update_autostart(self):
        try:
            if self.background_needed:
                backup.enable_autostart()
            else:
                backup.disable_autostart()
        except Exception:  # noqa: BLE001
            pass

    def ensure_window(self):
        from .main_window import MainWindow
        if self.win is None:
            self.win = MainWindow(self.vault_path, self.settings, self)
        return self.win

    def _f(self, key) -> float:
        self.settings.sync()
        return float(self.settings.value(key, 0) or 0)

    def is_due(self) -> bool:
        last = self._f("last_usb_backup")
        if not last:
            # Még sosem volt mentés: az első emlékeztető a telepítéstől (első indítástól) számított
            # időköz után jön – ne ugorjon fel rögtön telepítés után.
            last = self._f("backup_first_seen")
            if not last:
                self.settings.setValue("backup_first_seen", time.time())
                self.settings.sync()
                return False
        return time.time() - last >= backup.interval_days(self.settings) * 86400

    def set_interval(self, days: int):
        self.settings.setValue("backup_interval_days", days)
        self.settings.sync()

    def snooze(self):
        self.settings.setValue("backup_snooze_until", time.time() + backup.SNOOZE_HOURS * 3600)
        self.settings.sync()

    def mark_done(self):
        self.settings.setValue("last_usb_backup", time.time())
        self.settings.setValue("backup_snooze_until", 0)
        self.settings.sync()

    # --- ablak ---
    def activate_self(self):
        self._own_activate = time.time()
        mac_activate()

    def show_main(self):
        self.ensure_window()
        mac_set_policy(0)
        self.win.showNormal()
        self.win.raise_()
        self.activate_self()
        self.win.activateWindow()

    def window_hidden(self):
        mac_set_policy(1)

    def quit(self):
        if self.popup.state == "progress":
            return
        if self.win is not None:
            self.win.lock()
            self.win.save_state()
        self.watcher.stop()
        self.hotkey.unregister()
        self.quick.hide()
        self.tray.hide()
        self.app.quit()

    def _on_tray(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) and sys.platform != "darwin":
            self.show_main()

    def _on_app_state(self, st):
        # macOS: ha a felhasználó a már futó appot nyitja meg (Dock/Finder/Launchpad)
        if sys.platform != "darwin" or st != Qt.ApplicationActive:
            return
        if time.time() - self._own_activate < 2 or time.time() - self._started < 6:
            return
        if (self.popup.isVisible() or self.quick.isVisible()
                or (self.win is not None and self.win.isVisible())):
            return
        self.show_main()

    # --- időzítők ---
    def check_due(self):
        if not self.enabled or self.popup.state != "hidden" or not self.is_due():
            return
        if time.time() < self._f("backup_snooze_until"):
            return
        drive = self.watcher.current
        if drive:
            self.popup.ask_password(drive)
        else:
            self.popup.show_reminder()

    def _on_drive(self, drive):
        first = self.drive_present is None
        if (drive and not first and not self.drive_present and self.enabled
                and not self.popup.busy and self.popup.state != "done"):
            self.popup.ask_password(drive)  # bedugták → automatikus indulás
        elif drive and self.popup.state == "reminder":
            self.popup.ask_password(drive)
        self.drive_present = drive is not None

    # --- műveletek ---
    def backup_now(self):
        if self.popup.busy:
            self.popup.raise_()
            return
        drive = self.watcher.current
        if drive:
            self.popup.ask_password(drive)
        else:
            self.popup.show_reminder(manual=True)

    def _update_menu(self):
        from .hotkey import is_active, label
        key = self.hotkey_key
        self.act_quick.setText("Gyorskereső" + (f"   ({label(key)})" if is_active(key) else ""))
        self.act_last.setText(f"Utolsó pendrive-mentés: {backup.last_backup_text(self.settings)}")

    def _on_conn(self):
        sock = self.server.nextPendingConnection()

        def read():
            msg = bytes(sock.readAll()).decode(errors="ignore").strip()
            if msg == "show":
                self.show_main()
            elif msg == "backup":
                self.backup_now()
            elif msg == "quit":
                self.quit()

        sock.readyRead.connect(read)
