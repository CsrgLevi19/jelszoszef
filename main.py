"""Jelszószéf — indítófájl."""
import os
import sys

from PySide6.QtCore import QSettings, QStandardPaths
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication

from jelszoszef import backup, theme
from jelszoszef.agent import Agent
from jelszoszef.widgets import resource_path

APP_NAME = "Jelszoszef"


def vault_path() -> str:
    base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "szef.jszf")


def selftest() -> int:
    """Indítási próba (a GitHub-os építés minden kiadás előtt lefuttatja): betölti az összes
    modult – a titkosítót is –, létrehoz és megnyit egy próbaszéfet, majd kilép. 0 = rendben."""
    import tempfile
    from jelszoszef import dialogs, main_window, quick  # noqa: F401  (minden modul betöltődik)
    from jelszoszef.vault import Entry, Vault
    d = tempfile.mkdtemp()
    v = Vault(os.path.join(d, "proba.jszf"))
    v.create("Proba-1234!")
    v.entries.append(Entry(title="proba", username="u", password="p"))
    v.save()
    w = Vault(v.path)
    w.unlock("Proba-1234!")
    assert w.entries and w.entries[0].title == "proba"
    print("JELSZOSZEF-SELFTEST-OK")
    return 0


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    background = "--agent" in sys.argv  # gépindításkor: csak tálca/menüsor, ablak nélkül
    QApplication.setApplicationName(APP_NAME)
    QApplication.setApplicationDisplayName("Jelszószéf")
    QApplication.setOrganizationName("")
    app = QApplication(sys.argv)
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
