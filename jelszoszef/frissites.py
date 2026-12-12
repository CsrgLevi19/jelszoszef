"""
Automatikus frissítés a weboldalról (leventecsorgo.art) – CSAK ha a felhasználó bekapcsolja
(Beállítások → Frissítések keresése). Alapból ki van kapcsolva, mert a Jelszószéf alapelve, hogy
nem csatlakozik az internethez. Bekapcsolva is csak egy kis leírófájlt tölt le (verziószám,
ellenőrzőkód); semmilyen adatot nem küld, a széfhez nem nyúl.

Kiadás: a GitHub (CsrgLevi19/jelszoszef) minden új verziónál elkészíti a telepítőket,
a kódcsomagot (Jelszoszef-kod.zip) és a leírófájlt (Jelszoszef-frissites.json).
A weboldalra akkor kerülnek ki, amikor a Portfólió-feltöltőben megnyomod a
„Frissítés és feltöltés” gombot. Csak ettől kezdve látja a program az új verziót.

Bekapcsolva a program induláskor és félóránként letölti a Jelszoszef-frissites.json-t (a háttérben,
nem fagy meg tőle semmi). Ha újabb verzió van:
  - ha elég a kód cseréje → „Frissítés most”: a zip letöltődik, kicsomagolódik a gép
    beállításmappájába (kod/<verzió>), és a program újraindul az új kóddal;
  - ha új telepítő kell (min_indito > a telepített indító) → „Letöltés”: megnyílik a
    programoldal, onnan kell az új telepítőt letölteni.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import sys
import threading
import time
import zipfile
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal

from . import __version__ as VERZIO

# (JELSZOSZEF_FRISSITES_URL: csak teszteléshez, más címről is lehet frissíteni)
ALAP_URL = os.environ.get("JELSZOSZEF_FRISSITES_URL", "https://leventecsorgo.art/letoltes/")
INFO_FAJL = "Jelszoszef-frissites.json"
KOD_FAJL = "Jelszoszef-kod.zip"
OLDAL = "https://leventecsorgo.art/jelszoszef.html"
UA = f"Jelszoszef/{VERZIO}"
CSOMAG = "jelszoszef"


def v(s: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", s or "0"))


def beall_mappa() -> Path:
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        alap = Path(os.environ["APPDATA"])
    elif sys.platform == "darwin":
        alap = Path.home() / "Library" / "Application Support"
    else:
        alap = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return alap / "Jelszoszef"  # ugyanez a mappa, ahol a széf (szef.jszf) is van


def kod_mappa() -> Path:
    return beall_mappa() / "kod"


def indito_verzio() -> int:
    import __main__
    return int(getattr(__main__, "INDITO_VERZIO", 1))


def ertelmez(adat: bytes) -> dict | None:
    """A letöltött json → újabb kiadás adatai, vagy None (ha nincs újabb / hibás)."""
    try:
        info = json.loads(adat.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(info, dict) or v(info.get("verzio", "0")) <= v(VERZIO):
        return None
    info["kell_build"] = int(info.get("min_indito", 1)) > indito_verzio()
    info.setdefault("oldal", OLDAL)
    return info


# ------------------------------------------------------------------ letöltés
class Letolto(QObject):
    """Egy fájl letöltése a háttérben. Jelek: kesz(bytes), hiba(str), halad(int %)."""
    kesz = Signal(bytes)
    hiba = Signal(str)
    halad = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._nam = None
        self._valasz = None

    def indit(self, url: str, ido: int = 30):
        url = f"{url}{'&' if '?' in url else '?'}t={int(time.time())}"  # ne gyorsítótárból jöjjön
        try:
            from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest
        except ImportError:
            threading.Thread(target=self._urllib, args=(url, ido), daemon=True).start()
            return
        if self._nam is None:
            self._nam = QNetworkAccessManager(self)
        k = QNetworkRequest(QUrl(url))
        k.setRawHeader(b"User-Agent", UA.encode())
        k.setRawHeader(b"Cache-Control", b"no-cache")
        k.setAttribute(QNetworkRequest.RedirectPolicyAttribute,
                       QNetworkRequest.NoLessSafeRedirectPolicy)
        k.setTransferTimeout(ido * 1000)
        self._valasz = r = self._nam.get(k)
        r.downloadProgress.connect(
            lambda kap, ossz: self.halad.emit(int(kap * 100 / ossz)) if ossz > 0 else None)
        r.finished.connect(lambda: self._vege(r))

    def _vege(self, r):
        from PySide6.QtNetwork import QNetworkReply, QNetworkRequest
        kod = r.attribute(QNetworkRequest.HttpStatusCodeAttribute)
        if r.error() != QNetworkReply.NoError or (kod and int(kod) >= 400):
            self.hiba.emit(r.errorString() or f"HTTP {kod}")
        else:
            self.kesz.emit(bytes(r.readAll().data()))
        r.deleteLater()

    def _urllib(self, url: str, ido: int):
        import urllib.request
        try:
            ctx = None
            try:
                import ssl
                import certifi
                ctx = ssl.create_default_context(cafile=certifi.where())
            except Exception:
                pass
            k = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
            with urllib.request.urlopen(k, timeout=ido, context=ctx) as r:
                self.kesz.emit(r.read())
        except Exception as e:  # noqa: BLE001
            self.hiba.emit(str(e))


# ------------------------------------------------------------------ telepítés
def telepit(info: dict, adat: bytes) -> None:
    """A letöltött kódcsomag ellenőrzése és kicsomagolása; utána újraindítás kell."""
    sha = (info.get("sha256") or "").lower()
    if sha and hashlib.sha256(adat).hexdigest() != sha:
        raise ValueError("A letöltött frissítés sérült (nem egyezik az ellenőrzőkód). "
                         "Próbáld újra később.")
    cel = kod_mappa() / info["verzio"]
    tmp = cel.with_name(cel.name + ".uj")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    with zipfile.ZipFile(io.BytesIO(adat)) as z:
        for nev in z.namelist():
            if nev.startswith("/") or ".." in Path(nev).parts:
                raise ValueError(f"Hibás fájlnév a frissítésben: {nev}")
        z.extractall(tmp)
    if not (tmp / CSOMAG / "__init__.py").exists():
        raise ValueError(f"A frissítés hiányos (nincs benne {CSOMAG}/__init__.py).")
    shutil.rmtree(cel, ignore_errors=True)
    tmp.rename(cel)
    (kod_mappa() / "aktiv.json").write_text(json.dumps(
        {"verzio": info["verzio"], "mappa": str(cel),
         "min_indito": int(info.get("min_indito", 1))}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    # régi letöltött verziók takarítása (az aktuálist és az újat megtartjuk)
    for d in kod_mappa().iterdir():
        if d.is_dir() and d.name not in {info["verzio"], VERZIO}:
            shutil.rmtree(d, ignore_errors=True)


def ujraindit() -> None:
    from PySide6.QtCore import QProcess
    from PySide6.QtWidgets import QApplication
    os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    fagyasztott = getattr(sys, "frozen", False)
    app_csomag = Path(sys.executable).resolve().parents[2] if fagyasztott else None
    args = [a for a in sys.argv[1:] if a not in ("--agent", "--restart")] + ["--restart"]
    if fagyasztott and sys.platform == "darwin" and app_csomag.suffix == ".app":
        # Macen az .app csomagot indítjuk újra (különben nem a Dockból futna)
        QProcess.startDetached("/bin/sh", ["-c", f'sleep 1; open -n "{app_csomag}" --args --restart'])
    elif fagyasztott:
        QProcess.startDetached(sys.executable, args)
    else:
        QProcess.startDetached(sys.executable, [sys.argv[0]] + args)
    QApplication.instance().quit()
