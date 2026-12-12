"""Jelszoszef-kod.zip + Jelszoszef-frissites.json készítése (a GitHub-kiadás futtatja).

Használat:  python3 tools/frissites_csomag.py <célmappa>
A program ezekből frissíti magát telepítés nélkül (lásd jelszoszef/frissites.py).
A json „megjegyzes” mezője a KIADAS.md első „> ” kezdetű sora (rövid, egysoros összefoglaló).
"""
import datetime
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

GYOKER = Path(__file__).resolve().parent.parent


def main(cel: str) -> None:
    cel = Path(cel)
    cel.mkdir(parents=True, exist_ok=True)
    verzio = re.search(r'__version__ = "([^"]+)"', (GYOKER / "jelszoszef/__init__.py").read_text("utf-8"))[1]
    indito = int(re.search(r"INDITO_VERZIO = (\d+)", (GYOKER / "main.py").read_text("utf-8"))[1])
    megj = ""
    kiadas = GYOKER / "KIADAS.md"
    if kiadas.exists():
        for sor in kiadas.read_text("utf-8").splitlines():
            if sor.startswith("> "):
                megj = sor[2:].strip()
                break
    zip_ut = cel / "Jelszoszef-kod.zip"
    with zipfile.ZipFile(zip_ut, "w", zipfile.ZIP_DEFLATED) as z:
        for mappa in ("jelszoszef", "assets"):
            for f in sorted((GYOKER / mappa).rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc":
                    zi = zipfile.ZipInfo(f.relative_to(GYOKER).as_posix(), (2026, 1, 1, 0, 0, 0))
                    zi.compress_type = zipfile.ZIP_DEFLATED
                    z.writestr(zi, f.read_bytes())
    info = {"verzio": verzio, "min_indito": indito, "kod": zip_ut.name,
            "sha256": hashlib.sha256(zip_ut.read_bytes()).hexdigest(),
            "megjegyzes": megj, "oldal": "https://leventecsorgo.art/jelszoszef.html",
            "datum": datetime.date.today().isoformat()}
    (cel / "Jelszoszef-frissites.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "kiadas")
