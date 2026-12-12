# -*- mode: python ; coding: utf-8 -*-
# PyInstaller recept Windowsra és macOS-re:  pyinstaller --noconfirm Jelszoszef.spec
import sys

APP = "Jelszoszef"
import re
VERSION = re.search(r'"(.+?)"', open("jelszoszef/__init__.py", encoding="utf-8").read()).group(1)
icon = "assets/icon.icns" if sys.platform == "darwin" else "assets/icon.ico"

from PyInstaller.utils.hooks import collect_submodules

# A kód a weboldalról frissülhet telepítés nélkül (ha a felhasználó bekapcsolja), ezért minden
# olyan szabványos modult becsomagolunk, amit egy későbbi verzió használhat.
_EXTRA = ["xml.etree.ElementTree", "sqlite3", "csv", "uuid", "statistics", "hashlib", "ssl",
          "urllib.request", "urllib.parse", "http.client", "email", "decimal", "fractions",
          "difflib", "textwrap", "string", "tempfile", "glob", "fnmatch", "base64", "html",
          "html.parser", "configparser", "calendar", "locale", "gzip", "queue",
          "concurrent.futures", "dataclasses", "enum", "functools", "itertools", "collections",
          "typing", "random", "secrets", "webbrowser", "certifi", "unicodedata", "copy", "zipfile",
          "shutil", "pathlib", "datetime", "json", "hmac", "struct", "math",
          "PySide6.QtNetwork", "PySide6.QtSvg", "PySide6.QtPrintSupport"]

a = Analysis(
    ["main.py"],
    datas=[("assets", "assets")],
    hiddenimports=(collect_submodules("jelszoszef") + collect_submodules("cryptography")
                   + collect_submodules("openpyxl") + collect_submodules("msoffcrypto")
                   + collect_submodules("segno") + _EXTRA),
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtQml", "PySide6.QtQuick",
              "PySide6.Qt3DCore", "PySide6.QtMultimedia", "PySide6.QtCharts"],
)
# Fölösleges, nagy Qt-részek kihagyása (kisebb letöltés; ablakos programhoz nem kellenek):
#   opengl32sw.dll ~20 MB szoftveres OpenGL-tartalék, Qt-fordítások, QML/Quick/PDF modulok
_SKIP = ("opengl32sw", "qt6pdf", "qt6quick", "qt6qml", "qt6virtualkeyboard", "qtvirtualkeyboard",
         "/translations/", "qtwebengine", "qt6designer", "qt6multimedia")


def _keep(entry):
    name = (entry[0] + "|" + str(entry[1])).replace("\\", "/").lower()
    return not any(x in name for x in _SKIP)


a.binaries = [b for b in a.binaries if _keep(b)]
a.datas = [d for d in a.datas if _keep(d)]

pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=APP, console=False,
          icon=icon, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name=APP, upx=False)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Jelszószéf.app",
        icon=icon,
        bundle_identifier="hu.leventecsorgo.jelszoszef",
        info_plist={
            "CFBundleDisplayName": "Jelszószéf",
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSHighResolutionCapable": True,
            "NSRequiresAquaSystemAppearance": False,
            "LSApplicationCategoryType": "public.app-category.utilities",
        },
    )
