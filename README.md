# Jelszószéf

Saját, offline jelszókezelő Windowsra és macOS-re. Python + Qt (PySide6).

- **Titkosítás:** scrypt kulcsszármaztatás + AES-256-GCM. A mesterjelszót sehol nem tárolja a program.
- **Excel-import:** `.xlsx` / `.csv`. Az oszlopokat (Név, Felhasználó, Jelszó, Webcím, Kategória, Megjegyzés) magától felismeri, az előnézetben át is állíthatod őket. A már meglévő elemeket átugorja.
- **Export:** `.xlsx` vagy `.csv` (pontosvesszővel tagolt, a magyar Excel jól megnyitja). A program figyelmeztet, hogy az exportált fájl **nincs titkosítva**.
- **Biztonság:** gyenge és ismétlődő jelszavak szűrője, automatikus zárolás (1–30 perc vagy soha), a vágólapra másolt jelszó 30 mp után törlődik.
- **Pendrive-os mentés:** állítható gyakoriságú emlékeztető; a *BIZTMENTES* pendrive bedugásakor magától jelszóval védett Excel-mentést és széfmásolatot készít. Internetet nem használ.
- **Saját mezők:** PIN-kód, ügyfélszám, biztonsági kérdés stb. szöveges vagy rejtett mezőként; jelszó-előzmények és jelszókor-figyelés.
- **Gyorskereső:** Ctrl+Shift+Szóköz bárhonnan → kis ablak jobb alul, találatok, egy kattintásos másolás. **Lomtár** 30 napig.
- **Wi-Fi elemek:** QR-kód vendégeknek, nyomtatható kártya. A gyorskereső 1 óráig nem kér újra jelszót.
- **Böngészős átköltöztetés** (Chrome, Edge, Firefox, Safari) varázslóval; **begépelés** a gyorskeresőből vágólap nélkül.
- **Továbbiak:** kategóriák, kedvencek, keresés (ékezetek nélkül is talál), jelszógenerátor, sötét és világos téma, titkosított biztonsági mentés.

## A széf helye
| Rendszer | Mappa |
|---|---|
| Windows | `%APPDATA%\Jelszoszef\szef.jszf` |
| macOS | `~/Library/Application Support/Jelszoszef/szef.jszf` |

Minden mentésnél készül egy `szef.jszf.bak` előző verzió is.
A *Beállítások → Titkosított biztonsági mentés* egy másolatot ment, ami csak a mesterjelszóval nyitható meg. Egy másik gépre úgy viheted át a széfet, hogy ezt a fájlt `szef.jszf` néven bemásolod a fenti mappába.

## Futtatás fejlesztés közben
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS: source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Telepítés és frissítés
Részletes leírás: **[TELEPITES.md](TELEPITES.md)**

- Windows: `build_windows.bat` (fordítás + telepítés)
- Mac: `build_mac.command` (fordítás + telepítés)

## Az ikon újragenerálása
```bash
python tools/make_icon.py
```

## Felépítés
```
main.py                  indítás, téma, a széf útvonala
jelszoszef/vault.py      titkosítás, mentés, betöltés
jelszoszef/excel_io.py   Excel/CSV import-export, oszlopfelismerés
jelszoszef/passwords.py  generátor, erősségbecslés
jelszoszef/main_window.py  főablak (oldalsáv, lista, részletek)
jelszoszef/dialogs.py    szerkesztő, import, generátor, mesterjelszó
jelszoszef/unlock.py     feloldó képernyő
jelszoszef/agent.py      tálcaikon, emlékeztető, pendrive-figyelés
jelszoszef/quick.py      gyorskereső ablak
jelszoszef/hotkey.py     globális billentyűparancs (Windows / Mac)
jelszoszef/wifi.py       Wi-Fi QR-kód, vendégkártya
jelszoszef/autotype.py   begépelés (Windows SendInput / Mac CGEvent)
jelszoszef/backup.py     a pendrive-os mentés és az automatikus indulás
jelszoszef/theme.py      színek és stíluslap (sötét/világos)
```
