"""Pendrive-os biztonsági mentés: jelszóval védett Excel + titkosított széffájl,
valamint a háttérprogram automatikus indítása és vezérlése.

Semmi nem használ internetet: a háttérprogram és a főprogram csak a gépen
belül (helyi socketen) beszél egymással.
"""
from __future__ import annotations

import getpass
import io
import os
import plistlib
import subprocess
import sys
import time

from PySide6.QtNetwork import QLocalSocket

from .excel_io import export_xlsx
from .passwords import normalize
from .vault import Vault

DRIVE_LABEL = "BIZTMENTES"
INTERVAL_CHOICES = [(1, "Naponta"), (7, "Hetente"), (14, "Kéthetente"), (30, "Havonta"),
                    (90, "Negyedévente")]
DEFAULT_INTERVAL = 30
SNOOZE_HOURS = 24
BACKUP_DIR = "Jelszoszef"
XLSX_NAME = "Jelszoszef_mentes.xlsx"
JSZF_NAME = "Jelszoszef_mentes.jszf"
MAC_LABEL = "hu.leventecsorgo.jelszoszef.agent"
WIN_RUN_NAME = "JelszoszefMentes"


def instance_name() -> str:
    user = "".join(c for c in getpass.getuser() if c.isalnum()) or "user"
    return f"jelszoszef-{user}"


# --- pendrive felismerése -------------------------------------------------
def _key(s: str) -> str:
    return "".join(c for c in normalize(s) if c.isalnum())


def _list_volumes() -> list[tuple[str, str]]:
    """(gyökér, név) párok – csak helyi meghajtók, hálózati (NAS) és CD nem.

    Szándékosan nem a QStorageInfo-t használjuk: az a hálózati meghajtóknál
    másodpercekig is blokkolhat.
    """
    out: list[tuple[str, str]] = []
    if sys.platform.startswith("win"):
        import ctypes
        import string
        k32 = ctypes.windll.kernel32
        k32.SetErrorMode(0x0001 | 0x8000)  # ne jöjjön fel „Helyezzen be lemezt” ablak
        mask = k32.GetLogicalDrives()
        for i, letter in enumerate(string.ascii_uppercase):
            if not mask & (1 << i):
                continue
            root = f"{letter}:\\"
            if k32.GetDriveTypeW(root) not in (2, 3):  # 2 = cserélhető, 3 = helyi
                continue
            buf = ctypes.create_unicode_buffer(261)
            if k32.GetVolumeInformationW(root, buf, 261, None, None, None, None, 0):
                out.append((root, buf.value))
    elif sys.platform == "darwin":
        try:
            for name in os.listdir("/Volumes"):
                out.append((os.path.join("/Volumes", name), name))
        except OSError:
            pass
    else:
        for base in (f"/media/{getpass.getuser()}", f"/run/media/{getpass.getuser()}", "/mnt"):
            try:
                for name in os.listdir(base):
                    out.append((os.path.join(base, name), name))
            except OSError:
                pass
    return out


def find_backup_drive() -> str | None:
    """A BIZTMENTES / Bizt.mentes nevű (pont, szóköz, kis-nagybetű mindegy) írható meghajtó."""
    want = _key(DRIVE_LABEL)
    for root, label in _list_volumes():
        if label and _key(label) == want and os.access(root, os.W_OK):
            return root
    return None


def interval_days(settings) -> int:
    try:
        return int(settings.value("backup_interval_days", DEFAULT_INTERVAL))
    except (TypeError, ValueError):
        return DEFAULT_INTERVAL


def interval_label(days: int) -> str:
    return dict(INTERVAL_CHOICES).get(days, f"{days} naponta")


# --- maga a mentés ---------------------------------------------------------
def _atomic_write(path: str, data: bytes) -> None:
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def make_backup(vault_path: str, master: str, drive_root: str, progress=lambda pct, msg: None) -> tuple[int, str]:
    """Visszaad: (elemek száma, célmappa). WrongPassword-öt dob hibás jelszónál.

    A titkosítatlan Excel csak a memóriában létezik, lemezre/pendrive-ra
    kizárólag a jelszóval védett változat kerül.
    """
    import msoffcrypto
    from msoffcrypto.format.ooxml import OOXMLFile
    from openpyxl import load_workbook

    progress(8, "Széf feloldása…")
    v = Vault(vault_path)
    v.unlock(master)
    try:
        entries = sorted(v.entries, key=lambda e: normalize(e.title))
        progress(30, "Excel táblázat készítése…")
        plain = io.BytesIO()
        export_xlsx(entries, plain)
        plain.seek(0)

        progress(50, "Excel titkosítása jelszóval…")
        enc = io.BytesIO()
        OOXMLFile(plain).encrypt(master, enc)
        data = enc.getvalue()
        plain.close()

        progress(68, "Mentés a pendrive-ra…")
        dest = os.path.join(drive_root, BACKUP_DIR)
        os.makedirs(dest, exist_ok=True)
        xlsx_path = os.path.join(dest, XLSX_NAME)
        _atomic_write(xlsx_path, data)
        with open(vault_path, "rb") as f:
            _atomic_write(os.path.join(dest, JSZF_NAME), f.read())

        progress(86, "Ellenőrzés…")
        with open(xlsx_path, "rb") as f:
            of = msoffcrypto.OfficeFile(f)
            of.load_key(password=master)
            check = io.BytesIO()
            of.decrypt(check)
        check.seek(0)
        rows = load_workbook(check, read_only=True).active.max_row - 1
        if rows != len(entries):
            raise RuntimeError(f"Ellenőrzési hiba: {rows} sor a mentésben, {len(entries)} a széfben")
        progress(100, "Kész")
        return len(entries), dest
    finally:
        v.lock()


# --- háttérprogram indítása / automatikus indulás --------------------------
def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def agent_command() -> list[str]:
    if is_frozen():
        return [sys.executable, "--agent"]
    main = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
    return [sys.executable, main, "--agent"]


def _mac_plist_path() -> str:
    return os.path.expanduser(f"~/Library/LaunchAgents/{MAC_LABEL}.plist")


def enable_autostart() -> None:
    if not is_frozen():
        return  # fejlesztés közben ne regisztráljon automatikus indítást
    cmd = agent_command()
    if sys.platform.startswith("win"):
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                            winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, WIN_RUN_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(cmd))
    elif sys.platform == "darwin":
        path = _mac_plist_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            plistlib.dump({"Label": MAC_LABEL, "ProgramArguments": cmd, "RunAtLoad": True,
                           "ProcessType": "Interactive"}, f)


def disable_autostart() -> None:
    if sys.platform.startswith("win"):
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                                winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, WIN_RUN_NAME)
        except OSError:
            pass
    elif sys.platform == "darwin":
        try:
            os.remove(_mac_plist_path())
        except OSError:
            pass


def send_to_instance(msg: str, timeout_ms: int = 500) -> bool:
    """Ha már fut egy példány, átküldi neki az üzenetet (show / backup / quit)."""
    if sys.platform.startswith("win"):
        try:  # engedjük, hogy a futó példány előtérbe hozza az ablakát
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        except Exception:  # noqa: BLE001
            pass
    s = QLocalSocket()
    s.connectToServer(instance_name())
    if not s.waitForConnected(timeout_ms):
        return False
    s.write(msg.encode())
    s.flush()
    s.waitForBytesWritten(timeout_ms)
    s.disconnectFromServer()
    return True


def last_backup_text(settings) -> str:
    settings.sync()
    ts = float(settings.value("last_usb_backup", 0) or 0)
    if not ts:
        return "még nem volt"
    return time.strftime("%Y. %m. %d. %H:%M", time.localtime(ts))

