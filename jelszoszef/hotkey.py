"""Globális billentyűparancs (bármelyik programból működik).

Windows: RegisterHotKey (WM_HOTKEY)
macOS:   Carbon RegisterEventHotKey – nem kér külön engedélyt (Kisegítő lehetőségek)
"""
from __future__ import annotations

import sys

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QWidget

# (felirat, Windows-módosítók, Windows-billentyűkód, Mac-módosítók, Mac-billentyűkód)
#   Windows: MOD_ALT=1, MOD_CONTROL=2, MOD_SHIFT=4, MOD_NOREPEAT=0x4000
#   Mac:     cmdKey=256, shiftKey=512, optionKey=2048, controlKey=4096
CHOICES = {
    "ctrl+shift+space": ("Ctrl + Shift + Szóköz", 2 | 4, 0x20, 4096 | 512, 49),
    "ctrl+shift+k": ("Ctrl + Shift + K", 2 | 4, 0x4B, 4096 | 512, 40),
    "ctrl+shift+l": ("Ctrl + Shift + L", 2 | 4, 0x4C, 4096 | 512, 37),
    "ctrl+shift+j": ("Ctrl + Shift + J", 2 | 4, 0x4A, 4096 | 512, 38),
}
DEFAULT = "ctrl+shift+space"

# Egyéni billentyű (a felhasználó nyomja le): "custom:<natív módosítók>:<natív billentyűkód>:<felirat>"
# A natív kódok a saját gépre vonatkoznak (Windows: VK-kód, Mac: Carbon-kód) – a beállítás amúgy is
# gépenként tárolódik. Így a magyar billentyűzetkiosztásnál is a ténylegesen lenyomott gomb lesz az.
CUSTOM = "custom:"


def make_custom(native_mods: int, native_key: int, text: str) -> str:
    return f"{CUSTOM}{native_mods}:{native_key}:{text}"


def parse_custom(key: str):
    try:
        _, mods, vk, text = key.split(":", 3)
        return int(mods), int(vk), text
    except (ValueError, AttributeError):
        return None


def is_custom(key: str) -> bool:
    return isinstance(key, str) and key.startswith(CUSTOM) and parse_custom(key) is not None


def is_active(key: str) -> bool:
    return key in CHOICES or is_custom(key)


def label(key: str) -> str:
    if is_custom(key):
        return parse_custom(key)[2]
    if key not in CHOICES:
        return "Kikapcsolva"
    text = CHOICES[key][0]
    return text.replace("Ctrl", "Control ⌃") if sys.platform == "darwin" else text


def native_mods(qt_mods) -> int:
    """Qt módosítók → a rendszer saját módosító-bitjei.
    Macen a Qt „Ctrl”-ja a ⌘ Command, a „Meta” a ⌃ Control billentyű."""
    from PySide6.QtCore import Qt
    m = 0
    if sys.platform == "darwin":
        if qt_mods & Qt.ControlModifier:
            m |= 256    # cmdKey
        if qt_mods & Qt.ShiftModifier:
            m |= 512    # shiftKey
        if qt_mods & Qt.AltModifier:
            m |= 2048   # optionKey
        if qt_mods & Qt.MetaModifier:
            m |= 4096   # controlKey
    else:
        if qt_mods & Qt.AltModifier:
            m |= 1      # MOD_ALT
        if qt_mods & Qt.ControlModifier:
            m |= 2      # MOD_CONTROL
        if qt_mods & Qt.ShiftModifier:
            m |= 4      # MOD_SHIFT
        if qt_mods & Qt.MetaModifier:
            m |= 8      # MOD_WIN
    return m


class _WinHotkeyWindow(QWidget):
    def __init__(self, cb):
        super().__init__()
        self.cb = cb

    def nativeEvent(self, event_type, message):
        try:
            import ctypes.wintypes
            msg = ctypes.wintypes.MSG.from_address(int(message))
            if msg.message == 0x0312:  # WM_HOTKEY
                self.cb()
                return True, 0
        except Exception:  # noqa: BLE001
            pass
        return False, 0


class GlobalHotkey(QObject):
    activated = Signal()

    def __init__(self):
        super().__init__()
        self._key = None
        self._win = None
        self._mac_ref = None
        self._mac_handler = None
        self._mac_cb = None

    def register(self, key: str | None) -> bool:
        self.unregister()
        if not key or not is_active(key):
            return True
        if is_custom(key):
            mods, vk, _ = parse_custom(key)
            wmod, wvk, mmod, mvk = mods, vk, mods, vk
        else:
            _, wmod, wvk, mmod, mvk = CHOICES[key]
        try:
            if sys.platform.startswith("win"):
                import ctypes
                if self._win is None:
                    self._win = _WinHotkeyWindow(self.activated.emit)
                    self._win.winId()  # natív ablak létrehozása (nem jelenik meg)
                ok = ctypes.windll.user32.RegisterHotKey(int(self._win.winId()), 1, wmod | 0x4000, wvk)
                if ok:
                    self._key = key
                return bool(ok)
            if sys.platform == "darwin":
                return self._mac_register(mmod, mvk, key)
        except Exception:  # noqa: BLE001
            return False
        return False

    def unregister(self):
        if self._key is None:
            return
        try:
            if sys.platform.startswith("win"):
                import ctypes
                ctypes.windll.user32.UnregisterHotKey(int(self._win.winId()), 1)
            elif sys.platform == "darwin" and self._mac_ref:
                self._carbon.UnregisterEventHotKey(self._mac_ref)
                self._mac_ref = None
        except Exception:  # noqa: BLE001
            pass
        self._key = None

    # --- macOS / Carbon ----------------------------------------------------
    def _mac_register(self, mods: int, keycode: int, key: str) -> bool:
        import ctypes
        carbon = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/Carbon.framework/Carbon")
        self._carbon = carbon

        def fourcc(s: str) -> int:
            return int.from_bytes(s.encode("ascii"), "big")

        class EventTypeSpec(ctypes.Structure):
            _fields_ = [("eventClass", ctypes.c_uint32), ("eventKind", ctypes.c_uint32)]

        class EventHotKeyID(ctypes.Structure):
            _fields_ = [("signature", ctypes.c_uint32), ("id", ctypes.c_uint32)]

        carbon.GetApplicationEventTarget.restype = ctypes.c_void_p
        target = carbon.GetApplicationEventTarget()

        if self._mac_handler is None:
            HANDLER = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)

            def _cb(_call_ref, _event, _user):
                self.activated.emit()
                return 0

            self._mac_cb = HANDLER(_cb)  # referencia megtartása, különben a GC eltakarítja
            spec = EventTypeSpec(fourcc("keyb"), 5)  # kEventHotKeyPressed
            handler_ref = ctypes.c_void_p()
            carbon.InstallEventHandler.argtypes = [ctypes.c_void_p, HANDLER, ctypes.c_uint32,
                                                   ctypes.POINTER(EventTypeSpec), ctypes.c_void_p,
                                                   ctypes.POINTER(ctypes.c_void_p)]
            err = carbon.InstallEventHandler(target, self._mac_cb, 1, ctypes.byref(spec), None,
                                             ctypes.byref(handler_ref))
            if err != 0:
                return False
            self._mac_handler = handler_ref

        ref = ctypes.c_void_p()
        carbon.RegisterEventHotKey.argtypes = [ctypes.c_uint32, ctypes.c_uint32, EventHotKeyID,
                                               ctypes.c_void_p, ctypes.c_uint32,
                                               ctypes.POINTER(ctypes.c_void_p)]
        err = carbon.RegisterEventHotKey(keycode, mods, EventHotKeyID(fourcc("JSZF"), 1), target, 0,
                                         ctypes.byref(ref))
        if err != 0:
            return False
        self._mac_ref = ref
        self._key = key
        return True
