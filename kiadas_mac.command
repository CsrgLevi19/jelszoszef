#!/bin/bash
# Jelszószéf – letölthető .dmg készítése a weboldalra (Mac).
cd "$(dirname "$0")" || exit 1
fail() { echo ""; echo "*** HIBA: $1"; read -n 1 -s -r -p "Nyomj egy gombot..."; exit 1; }

PY=""
for c in python3.16 python3.15 python3.14 python3.13 python3.12 python3.11 python3.10 python3; do
  for p in /Library/Frameworks/Python.framework/Versions/*/bin/$c "/opt/homebrew/bin/$c" "/usr/local/bin/$c" "$HOME/.pyenv/shims/$c" "$(command -v $c 2>/dev/null)"; do
    if [ -x "$p" ] && "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' 2>/dev/null; then PY="$p"; break 2; fi
  done
done
[ -n "$PY" ] || fail "Nem találok legalább 3.10-es Pythont. Ellenőrzés: Terminálban  python3 --version  (python.org-ról telepítsd, ha 3.9 vagy régebbi)."
echo "Python: $PY ($("$PY" --version))"
[ -x .venv/bin/python ] || "$PY" -m venv .venv || fail "venv"
VPY=.venv/bin/python
$VPY -m pip install --upgrade pip >/dev/null || fail "pip"
$VPY -m pip install -r requirements.txt -r requirements-build.txt || fail "csomagok"
$VPY -m PyInstaller --noconfirm Jelszoszef.spec || fail "PyInstaller"
APP="dist/Jelszószéf.app"
[ -d "$APP" ] || fail "nem jött létre: $APP"
codesign --force --deep --sign - "$APP" >/dev/null 2>&1

ARCH=$(uname -m)
[ "$ARCH" = "arm64" ] && ARCH_NAME="Apple Silicon (M1 vagy újabb)" || ARCH_NAME="Intel"
mkdir -p kiadas
DMG="kiadas/Jelszoszef-Mac.dmg"
STAGE="kiadas/dmg"
rm -rf "$STAGE" "$DMG"; mkdir -p "$STAGE"
ditto "$APP" "$STAGE/Jelszószéf.app"
ln -s /Applications "$STAGE/Alkalmazások"
hdiutil create -volname "Jelszószéf" -srcfolder "$STAGE" -ov -format UDZO "$DMG" >/dev/null || fail "hdiutil"
rm -rf "$STAGE"

VER=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' jelszoszef/__init__.py)
SIZE=$(python3 -c "import os;print(f'{os.path.getsize(\"$DMG\")/1048576:.1f}'.replace('.',','))")
HASH=$(shasum -a 256 "$DMG" | cut -d' ' -f1)
printf "Verzió: %s\nMéret: %s MB\nProcesszor: %s\nSHA-256: %s\n" "$VER" "$SIZE" "$ARCH_NAME" "$HASH" | tee kiadas/adatok-mac.txt
if [ "$(stat -f%z "$DMG")" -gt 26214400 ]; then
  echo ""
  echo " FIGYELEM: 25 MB felett van! A Cloudflare Pages ezt nem fogadja el,"
  echo " máshol kell tárolni (lásd: weboldal FELTOLTES.txt)."
fi
echo ""
echo "=========================================================="
echo " KÉSZ: $DMG"
echo " A fenti adatokat írd be a jelszoszef.html oldalsávjába."
echo "=========================================================="
open kiadas
read -n 1 -s -r -p "Nyomj egy gombot a bezáráshoz..."
