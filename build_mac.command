#!/bin/bash
# Jelszószéf – macOS build + telepítés egy lépésben.
# Indítás: dupla kattintás Finderben (első alkalommal: jobb klikk → Megnyitás).
cd "$(dirname "$0")" || exit 1

fail() { echo ""; echo "*** HIBA: $1"; echo "Másold ki a fenti szöveget, és küldd el."; read -n 1 -s -r -p "Nyomj egy gombot a bezáráshoz..."; exit 1; }

echo "=== Jelszószéf macOS build ==="
echo ""

# --- Python keresése (min. 3.10) ---
PY=""
for c in python3.16 python3.15 python3.14 python3.13 python3.12 python3.11 python3.10 python3; do
  for p in /Library/Frameworks/Python.framework/Versions/*/bin/$c "/opt/homebrew/bin/$c" "/usr/local/bin/$c" "$HOME/.pyenv/shims/$c" "$(command -v $c 2>/dev/null)"; do
    if [ -x "$p" ] && "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' 2>/dev/null; then
      PY="$p"; break 2
    fi
  done
done
[ -n "$PY" ] || fail "Nem találok legalább 3.10-es Pythont. Telepítsd a python.org-ról (macOS 64-bit universal2 installer), majd futtasd újra."
echo "Python: $PY ($("$PY" --version))"

if [ ! -x .venv/bin/python ]; then
  echo "Virtuális környezet létrehozása..."
  "$PY" -m venv .venv || fail "Nem sikerült létrehozni a .venv mappát."
fi
VPY=.venv/bin/python

echo ""
echo "=== Csomagok telepítése ==="
$VPY -m pip install --upgrade pip || fail "pip frissítés"
$VPY -m pip install -r requirements.txt -r requirements-build.txt || fail "csomagok telepítése"

echo ""
echo "=== Program fordítása (PyInstaller) ==="
$VPY -m PyInstaller --noconfirm Jelszoszef.spec || fail "PyInstaller"
[ -d "dist/Jelszószéf.app" ] || fail "nem jött létre a dist/Jelszószéf.app"

echo ""
bash "./telepites_mac.command" --from-build
