"""Automatikus begépelés az előzőleg aktív ablakba (vágólap nélkül).

Windows: SendInput (Unicode), az előző ablakot GetForegroundWindow-val jegyezzük meg.
macOS:   CGEvent billentyűesemények; egyszeri engedély kell
         (Rendszerbeállítások → Adatvédelem és biztonság → Kisegítő lehetőségek).
"""
from __future__ import annotations

import sys
import time

TAB = "\t"


# --- Windows ----------------------------------------------------------------
def _win_types():
    import ctypes
    from ctypes import wintypes

    ULONG_PTR = ctypes.c_size_t

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class _U(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    return ctypes, INPUT, KEYBDINPUT


def win_foreground() -> int:
    if not sys.platform.startswith("win"):
        return 0
    import ctypes
    return int(ctypes.windll.user32.GetForegroundWindow() or 0)


def win_foreground_other() -> int:
    """Az előtérben lévő ablak, ha az NEM a Jelszószéfé (különben 0)."""
    if not sys.platform.startswith("win"):
        return 0
    try:
        import ctypes
        import ctypes.wintypes
        import os
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        if not hwnd:
            return 0
        pid = ctypes.wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return 0 if pid.value == os.getpid() else int(hwnd)
    except Exception:  # noqa: BLE001
        return 0


def _win_send(text: str, hwnd: int) -> None:
    ctypes, INPUT, KEYBDINPUT = _win_types()
    user32 = ctypes.windll.user32
    if hwnd:
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.15)
    KEYUP, UNICODE = 0x0002, 0x0004

    def key(vk=0, scan=0, flags=0):
        i = INPUT()
        i.type = 1  # INPUT_KEYBOARD
        i.u.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
        return i

    events = []
    for ch in text:
        if ch == TAB:
            events += [key(vk=0x09), key(vk=0x09, flags=KEYUP)]
            continue
        units = ch.encode("utf-16-le")
        for j in range(0, len(units), 2):
            code = int.from_bytes(units[j:j + 2], "little")
            events += [key(scan=code, flags=UNICODE), key(scan=code, flags=UNICODE | KEYUP)]
    arr = (INPUT * len(events))(*events)
    user32.SendInput(len(events), arr, ctypes.sizeof(INPUT))


# --- macOS ------------------------------------------------------------------
def mac_trusted(prompt: bool = False) -> bool:
    """Van-e Kisegítő lehetőségek engedély (prompt=True esetén a rendszer meg is kérdezi)."""
    import ctypes
    import ctypes.util
    ax = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
    if not prompt:
        ax.AXIsProcessTrusted.restype = ctypes.c_bool
        return bool(ax.AXIsProcessTrusted())
    cf = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreFoundation"))
    cf.CFStringCreateWithCString.restype = ctypes.c_void_p
    cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
    cf.CFDictionaryCreate.restype = ctypes.c_void_p
    cf.CFDictionaryCreate.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
                                      ctypes.POINTER(ctypes.c_void_p), ctypes.c_long,
                                      ctypes.c_void_p, ctypes.c_void_p]
    key = cf.CFStringCreateWithCString(None, b"AXTrustedCheckOptionPrompt", 0x08000100)
    true = ctypes.c_void_p.in_dll(cf, "kCFBooleanTrue")
    keys = (ctypes.c_void_p * 1)(key)
    vals = (ctypes.c_void_p * 1)(true.value)
    d = cf.CFDictionaryCreate(None, keys, vals, 1,
                              ctypes.addressof(ctypes.c_void_p.in_dll(cf, "kCFTypeDictionaryKeyCallBacks")),
                              ctypes.addressof(ctypes.c_void_p.in_dll(cf, "kCFTypeDictionaryValueCallBacks")))
    ax.AXIsProcessTrustedWithOptions.restype = ctypes.c_bool
    ax.AXIsProcessTrustedWithOptions.argtypes = [ctypes.c_void_p]
    return bool(ax.AXIsProcessTrustedWithOptions(d))


def mac_hide_app():
    """Az app elrejtése → a macOS az előző programot hozza előre."""
    from .agent import _mac_objc
    ctypes, objc, addr, nsapp = _mac_objc()
    f = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(addr)
    f(nsapp, objc.sel_registerName(b"hide:"), None)


def _mac_send(text: str) -> None:
    import ctypes
    cg = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
    cg.CGEventCreateKeyboardEvent.restype = ctypes.c_void_p
    cg.CGEventCreateKeyboardEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_bool]
    cg.CGEventKeyboardSetUnicodeString.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_uint16)]
    cg.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
    cg.CFRelease.argtypes = [ctypes.c_void_p]
    for ch in text:
        for down in (True, False):
            if ch == TAB:
                ev = cg.CGEventCreateKeyboardEvent(None, 48, down)
            else:
                units = ch.encode("utf-16-le")
                n = len(units) // 2
                buf = (ctypes.c_uint16 * n)(*[int.from_bytes(units[j:j + 2], "little") for j in range(0, len(units), 2)])
                ev = cg.CGEventCreateKeyboardEvent(None, 0, down)
                cg.CGEventKeyboardSetUnicodeString(ev, n, buf)
            cg.CGEventPost(0, ev)  # kCGHIDEventTap
            cg.CFRelease(ev)
        time.sleep(0.004)


# --- közös ------------------------------------------------------------------
def supported() -> bool:
    return sys.platform.startswith("win") or sys.platform == "darwin"


def type_text(text: str, target_hwnd: int = 0) -> None:
    """A hívó előtte elrejti a saját ablakát; ez a függvény már csak gépel."""
    if sys.platform.startswith("win"):
        _win_send(text, target_hwnd)
    elif sys.platform == "darwin":
        _mac_send(text)
    else:
        raise RuntimeError("Ezen a rendszeren a begépelés nem támogatott.")
