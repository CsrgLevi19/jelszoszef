#!/bin/bash
# Jelszószéf telepítése: a dist/Jelszószéf.app-ot az Alkalmazások mappába másolja.
# A jelszavaid (szef.jszf) külön helyen vannak, újratelepítéskor nem vesznek el.
cd "$(dirname "$0")" || exit 1
APP_NAME="Jelszószéf.app"
SRC="dist/$APP_NAME"

pause_exit() { echo ""; read -n 1 -s -r -p "Nyomj egy gombot a bezáráshoz..."; echo ""; exit "${1:-0}"; }

[ -d "$SRC" ] || { echo "HIBA: Nincs meg a $SRC – előbb futtasd a build_mac.command-ot."; pause_exit 1; }

# /Applications, ha írható; különben a saját ~/Applications mappa
if [ -w /Applications ]; then DEST_DIR="/Applications"; else DEST_DIR="$HOME/Applications"; mkdir -p "$DEST_DIR"; fi
DEST="$DEST_DIR/$APP_NAME"

echo "=== Telepítés ide: $DEST ==="
pkill -x Jelszoszef 2>/dev/null && sleep 1
rm -rf "$DEST"
ditto "$SRC" "$DEST" || { echo "HIBA: másolás sikertelen"; pause_exit 1; }

# Gatekeeper: karantén jelölés le, helyi (ad-hoc) aláírás – így nem kér „ismeretlen fejlesztő” engedélyt
xattr -cr "$DEST" 2>/dev/null
codesign --force --deep --sign - "$DEST" >/dev/null 2>&1

echo ""
echo "=========================================================="
echo " KÉSZ! Indítás: Launchpad / Alkalmazások → Jelszószéf"
echo " Tipp: indítás után jobb klikk a Dock ikonon →"
echo "       Beállítások → Megtartás a Dockban"
echo "=========================================================="
open "$DEST"
pause_exit 0
