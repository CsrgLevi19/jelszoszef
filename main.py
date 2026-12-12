"""Jelszószéf — indító.

Ez a fájl ritkán változik. A program kódja (jelszoszef mappa) frissíthető a weboldalról, ha a
felhasználó bekapcsolja a frissítések keresését: ha a gép beállításmappájában van újabb letöltött
kód (Jelszoszef/kod/aktiv.json), azt indítja, különben a beépítettet. Hibás frissítésnél
visszaáll a beépített kódra. A széf (szef.jszf) ugyanott marad, a frissítés nem nyúl hozzá.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

APP_NAME = "Jelszoszef"

# Csak akkor kell emelni, ha a frissítéshez új Python-csomag vagy be nem csomagolt modul kell
# (ilyenkor a felhasználóknak az új telepítőt kell letölteniük a weboldalról).
INDITO_VERZIO = 1


def _v(s):
    return tuple(int(x) for x in re.findall(r"\d+", s or "0"))


def _beall_mappa() -> Path:
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        alap = Path(os.environ["APPDATA"])
    elif sys.platform == "darwin":
        alap = Path.home() / "Library" / "Application Support"
    else:
        alap = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return alap / APP_NAME


def _kiurit():
    for k in list(sys.modules):
        if k == "jelszoszef" or k.startswith("jelszoszef."):
            del sys.modules[k]


def _frissitett_kod():
    """Ha van újabb letöltött kód, azt teszi elérhetővé; visszaadja a mappáját."""
    try:
        import jelszoszef
        beepitett = jelszoszef.__version__
        a = json.loads((_beall_mappa() / "kod" / "aktiv.json").read_text(encoding="utf-8"))
        mappa = Path(a["mappa"])
        if (int(a.get("min_indito", 1)) > INDITO_VERZIO or _v(a["verzio"]) <= _v(beepitett)
                or not (mappa / "jelszoszef" / "__init__.py").exists()):
            return None
        _kiurit()
        sys.path.insert(0, str(mappa))
        import jelszoszef as uj
        if _v(uj.__version__) != _v(a["verzio"]):
            raise ImportError("verzió eltérés")
        return str(mappa)
    except Exception:
        return None


def _visszaallas(kod):
    if kod in sys.path:
        sys.path.remove(kod)
    _kiurit()


def vault_path() -> str:
    from PySide6.QtCore import QStandardPaths
    base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "szef.jszf")


def selftest() -> int:
    """Indítási próba (a GitHub-os építés minden kiadás előtt lefuttatja): betölti az összes
    modult – a titkosítót és a frissítőt is –, létrehoz és megnyit egy próbaszéfet, majd kilép."""
    import importlib
    import pkgutil
    import tempfile
    import jelszoszef
    for m in pkgutil.iter_modules(jelszoszef.__path__):
        importlib.import_module(f"jelszoszef.{m.name}")
    from PySide6.QtNetwork import QNetworkAccessManager  # noqa: F401 – a frissítéshez kell
    from jelszoszef.vault import Entry, Vault
    from jelszoszef.widgets import resource_path
    assert os.path.exists(resource_path("assets/icon.png")), "hiányzik az ikon"
    d = tempfile.mkdtemp()
    v = Vault(os.path.join(d, "proba.jszf"))
    v.create("Proba-1234!")
    v.entries.append(Entry(title="proba", username="u", password="p"))
    v.save()
    w = Vault(v.path)
    w.unlock("Proba-1234!")
    assert w.entries and w.entries[0].title == "proba"
    print(f"JELSZOSZEF-SELFTEST-OK {jelszoszef.__version__}", flush=True)
    return 0


def main():
    kod = _frissitett_kod()
    try:
        from jelszoszef import backup, theme
        from jelszoszef.agent import Agent
        from jelszoszef.widgets import resource_path
    except Exception:
        if not kod:
            raise
        _visszaallas(kod)  # hibás frissítés → beépített kód
        from jelszoszef import backup, theme
        from jelszoszef.agent import Agent
        from jelszoszef.widgets import resource_path

    if "--selftest" in sys.argv:
        sys.exit(selftest())

    from PySide6.QtCore import QSettings
    from PySide6.QtGui import QFont, QIcon
    from PySide6.QtWidgets import QApplication

    background = "--agent" in sys.argv  # gépindításkor: csak tálca/menüsor, ablak nélkül
    QApplication.setApplicationName(APP_NAME)
    QApplication.setApplicationDisplayName("Jelszószéf")
    QApplication.setOrganizationName("")
    app = QApplication(sys.argv)
    if "--restart" in sys.argv:
        # frissítés utáni újraindítás: megvárjuk, hogy a régi példány kilépjen (max. 10 mp)
        for _ in range(40):
            if not backup.send_to_instance("ping"):
                break
            time.sleep(0.25)
    if backup.send_to_instance("ping" if background else "show"):
        return  # már fut egy példány – azt hozzuk előre
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon(resource_path("assets/icon.png")))
    if sys.platform.startswith("win"):
        app.setFont(QFont("Segoe UI", 10))

    settings = QSettings(QSettings.IniFormat, QSettings.UserScope, APP_NAME, APP_NAME)
    theme.set_theme(settings.value("theme", "dark"))
    theme.apply(app)

    agent = Agent(app, settings, vault_path(), show_window=not background)  # noqa: F841
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
