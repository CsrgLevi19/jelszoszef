# Jelszószéf – telepítés és frissítés

Ez a leírás arra az esetre szól, ha hónapok múlva újra elő kell venni a programot.

---

## 1. Egyszeri előkészület (gépenként csak egyszer)

### Windows
1. Töltsd le a **Pythont** a python.org oldalról (3.12 vagy 3.13, „Windows installer 64-bit”).
2. A telepítő **első képernyőjén pipáld be: „Add python.exe to PATH”**, utána Install Now.
3. Ennyi az egész. Inno Setup nem kell.

### Mac
1. Töltsd le a **Pythont** a python.org oldalról (3.12 vagy 3.13, „macOS 64-bit universal2 installer”), és telepítsd.
   A Mac saját `python3` parancsát ne használd, mert az régi verzió vagy csak egy üres hivatkozás.
2. Ennyi az egész.

---

## 2. Első telepítés

### Windows
1. Csomagold ki a `Jelszoszef.zip` fájlt egy állandó helyre, például ide: `Dokumentumok\Programjaim\jelszoszef`.
   **Ne a Letöltések mappában dolgozz vele, és ne a zipen belülről indítsd!**
2. Kattints duplán a **`build_windows.bat`** fájlra.
   - Első alkalommal 3–5 percig tart, mert letölti a szükséges csomagokat.
   - A végén magától lefut a `telepites_windows.bat` is.
3. Kész: a **Jelszószéf** ikon ott van a Start menüben és az Asztalon.

### Mac
1. Csomagold ki a `Jelszoszef.zip` fájlt egy állandó helyre, például ide: `Dokumentumok/Programjaim/jelszoszef`.
2. Kattints **jobb gombbal** a **`build_mac.command`** fájlra, és válaszd a **Megnyitás** → **Megnyitás** lehetőséget.
   - Csak az első alkalommal kell jobb klikk, mert a macOS a letöltött scripteket elsőre nem engedi dupla kattintással futtatni.
   - Ha az sem engedi: *Rendszerbeállítások → Adatvédelem és biztonság → lent: „Megnyitás mindenképp”*.
   - Ha a Mac azt írja, hogy a fájl nem futtatható, nyiss egy Terminált, és írd be: `bash ` (szóközzel a végén), húzd be a `build_mac.command` fájlt az ablakba, majd nyomj Entert.
3. Első alkalommal 3–5 percig tart, a végén pedig a script az **Alkalmazások** mappába telepíti a programot, és el is indítja.
4. Kész: a **Jelszószéf** a Launchpadben és az Alkalmazások mappában található.
   Tipp: amíg fut, kattints jobb gombbal a Dock-ikonjára, és válaszd a *Beállítások → Megtartás a Dockban* lehetőséget.

---

## 3. Frissítés (ha változott a program kódja)

A frissítés mindig ugyanígy megy:

1. **Előtte érdemes biztonsági mentést készíteni:** a programban *Beállítások → Titkosított mentés fájlba…*
2. Cseréld ki a megváltozott fájlokat a projektmappában, vagy csomagold ki az új zipet **ugyanabba a mappába**, és engedd felülírni a fájlokat.
   - Az új zip mellé ne csinálj új mappát, mert akkor a csomagokat is újra le kell töltenie.
3. Futtasd újra a scriptet:
   - Windows: **`build_windows.bat`** (dupla kattintás)
   - Mac: **`build_mac.command`** (dupla kattintás)
4. A script bezárja a futó programot (a háttérben futó példányt is), felülírja a régit, és elindítja az újat.

**A jelszavaid frissítéskor nem vesznek el**, mert nem a program mappájában vannak (lásd az 5. pontot).

### Verziószám
A verziószám a `jelszoszef/__init__.py` fájlban van (például `__version__ = "1.1.0"`). Frissítéskor érdemes megemelni, például `1.1.1`-re.
Az aktuális verzió a programban a *Beállítások* menü alján látszik, így ellenőrizheted, hogy tényleg az új fut-e.

---

## 4. Ha csak újratelepíteni akarod (a kód nem változott)

- Windows: `telepites_windows.bat`
- Mac: `telepites_mac.command`

Ezek nem fordítják újra a programot, csak a már elkészült változatot (a `dist` mappából) másolják a helyére.

---

## 5. Hol vannak a jelszavaid?

| | Mappa |
|---|---|
| Windows | `%APPDATA%\Jelszoszef\szef.jszf` (írd be az Intéző címsorába) |
| Mac | `~/Library/Application Support/Jelszoszef/szef.jszf` (Finder → Ugrás → Ugrás a mappához…) |

- Mellette van egy `szef.jszf.bak` fájl is, ez a mentés előtti változat.
- A program menüjéből is elérhető: *Beállítások → Széf mappájának megnyitása*.

### A széf átvitele másik gépre (például Windowsról Macre)
1. A régi gépen: *Beállítások → Titkosított mentés fájlba…*, így kapsz egy `.jszf` fájlt.
2. Az új gépen indítsd el egyszer a programot, hozz létre egy tetszőleges mesterjelszót, majd zárd be.
3. A `.jszf` fájlt másold be az új gépen a fenti mappába **`szef.jszf`** néven, felülírva a meglévőt.
4. Indítsd el a programot, és a **régi mesterjelszóval** nyisd meg.

A másik lehetőség az Excel-export, majd az import. Ez is működik, de az exportált fájl titkosítatlan, ezért utána töröld.

---

## 6. Pendrive-os biztonsági mentés (emlékeztetővel)

**Előkészület (egyszer):** nevezd át a pendrive-ot **BIZTMENTES** névre.
- Windows: Intéző → jobb klikk a meghajtón → Átnevezés. Pontot a Windows nem enged a meghajtó nevében.
- Mac: Finderben kattints a pendrive nevére, és írd át.
- A program a kis- és nagybetűket, a szóközt és a pontot figyelmen kívül hagyja, ezért a *Bizt mentes* és a *biztmentes* is jó név.

**Működés:**
- A program a gép indulásakor magától elindul a háttérben: Windowson a tálcán (jobb alul), Macen a felső menüsorban jelenik meg az ikonja. Az ablak bezárásakor a széf lezárul, de a program a háttérben tovább fut.
- Ha eljön a mentés ideje, jobb alul megjelenik ez az üzenet: *„Itt az ideje biztonsági mentést csinálni!”*
- **A gyakoriság beállítása:** *Beállítások → Mentési emlékeztető*. Választható: naponta, hetente, kéthetente, havonta (ez az alapértelmezés), negyedévente vagy kikapcsolva. Az idő mindig a legutolsó pendrive-mentéstől számít, és ha még soha nem volt mentés, az emlékeztető rögtön megjelenik.
- Ha bedugod a **BIZTMENTES** pendrive-ot, a mentés magától elindul. A program elkéri a mesterjelszót, egy csík mutatja a haladást, a végén pedig kiírja: **„Kész”**.
- A pendrive-ot bármikor bedughatod, nem kell megvárni az emlékeztetőt.
- A „Később” gombra kattintva a program másnap szól újra.

**Mi kerül a pendrive-ra** (a `Jelszoszef` mappába, mindig felülírva az előzőt):
| Fájl | Mi ez |
|---|---|
| `Jelszoszef_mentes.xlsx` | Excel-táblázat az összes jelszóval, **jelszóval védve: a jelszava a mesterjelszó**. Bármelyik gépen megnyílik Excellel. |
| `Jelszoszef_mentes.jszf` | A titkosított széffájl, ugyanaz, mint az 5. pontban leírt fájl. |

A titkosítatlan táblázat soha nem kerül a lemezre, csak a memóriában létezik.

**Kézi mentés:** Beállítások → *Mentés pendrive-ra most…* (vagy jobb klikk a tálcaikonon).
**Kikapcsolás:** *Beállítások → Mentési emlékeztető → Kikapcsolva*. Ha a gyorskeresőt is kikapcsolod, a program a gép indulásakor sem indul el.
**Kilépés a programból:** jobb klikk a tálca- vagy menüsor-ikonon → Kilépés.

### Visszaállítás a pendrive-ról
- **Excelből:** a programban *Importálás* → válaszd ki a `Jelszoszef_mentes.xlsx` fájlt. A program elkéri a jelszavát (ez a mesterjelszó), és közvetlenül beolvassa, titkosítatlan ideiglenes fájl nélkül.
- **Széffájlból:** ugyanúgy megy, mint az 5. pontban leírt átvitel másik gépre.

---

## 7. Gyorskereső (billentyűparanccsal, bármelyik programból)

- Nyomd meg a **Ctrl + Shift + Szóköz** kombinációt (Macen *Control ⌃ + Shift + Szóköz*). Jobb alul feljön egy kis keresőablak.
- A mesterjelszót **csak egyszer kéri, utána 1 óráig nem**, akárhányszor használod. Ha a főablakban oldottad fel a széfet, akkor onnantól számít az 1 óra. A főablak automatikus zárolása ezt nem szakítja meg, a **Zárolás** gomb (Ctrl+L) viszont a gyorskeresőt is azonnal lezárja.
- Induláskor csak a keresőmező látszik. Írd be például: *gmail*. A találatok egymás alatt jelennek meg, a **↑ ↓** nyilakkal választhatsz, az **Enter** megnyitja a kijelöltet, de kattintani is lehet.
- A megnyitott elemnél a **felhasználónév / e-mail**, a **jelszó** és a **saját mezők** egy-egy sorban látszanak. Amelyik sorra kattintasz, az kerül a vágólapra. Az **Enter** a jelszót másolja.
- **Begépelés (vágólap nélkül):** minden sor mellett van egy billentyűzet ikon. Erre kattintva az ablak eltűnik, és a program begépeli az értéket oda, ahol előtte a kurzor volt.
  - A **Belépés begépelése** gomb (vagy a **Ctrl+Enter**) a felhasználónevet, egy Tab-ot és a jelszót gépeli be. Ehhez előbb kattints a weboldalon a felhasználónév mezőbe, és csak utána nyisd meg a gyorskeresőt. Entert nem nyom, a belépés gombra te kattintasz.
  - **Macen** az első begépelésnél egyszeri engedély kell: *Rendszerbeállítások → Adatvédelem és biztonság → Kisegítő lehetőségek* → kapcsold be a **Jelszószéf** mellett. Ezt a program fel is ajánlja.
- **Esc**: vissza a találatokhoz, még egy Esc bezárja az ablakot. Ugyanaz a billentyűparancs is bezárja.
- A billentyűparancs átállítható vagy kikapcsolható: *Beállítások → Gyorskereső billentyű*. Ha egy másik program már használja, a program szól, és válassz másikat.
- A gyorskereső akkor is működik, ha a főablak be van zárva. Ilyenkor a program a háttérben fut, és az ikonja a tálcán vagy a menüsorban látszik.

---

## 7/b. Jelszavak átköltöztetése böngészőből

*Importálás… → Böngészőből (Chrome, Edge, Firefox, Safari)…*

1. Válaszd ki, melyik böngészőt használod. A program leírja, hol találod benne a **Jelszavak exportálása** menüpontot.
2. Az exportált **.csv** fájlt válaszd ki. A program felismeri a formátumot, az előnézetben mindent ellenőrizhetsz, és a már meglévő elemeket nem veszi fel újra.
3. A végén segít **törölni a CSV fájlt** (benne minden jelszó olvashatóan szerepel), és leírja, hogyan töröld a jelszavakat **a böngészőből**, illetve hogyan kapcsold ki, hogy a böngésző felajánlja a mentést.

Extra: a Firefox-exportból a jelszavak kora is átjön, a Safari-exportban lévő kétlépcsős kulcsok pedig rejtett saját mezőként (*2FA kulcs*) kerülnek be.

---

## 8. Lomtár

- Egy elem törlésekor (kuka ikon) az elem a **Lomtárba** kerül, és **30 napig visszaállítható**. A Lomtár a bal oldali sáv alján, az *Importálás…* fölött található.
- A Lomtárban kijelölt elemnél két gomb van: **Visszaállítás** és **Végleges törlés**. A lista alján a **Lomtár ürítése** gombbal mindent véglegesen törölhetsz.
- A 30 napnál régebben törölt elemeket a program magától véglegesen törli.
- A lomtár tartalma nem kerül bele a pendrive-os mentésbe és az Excel-exportba.

---

## 9. Wi-Fi hálózatok és QR-kód

- Új elemnél (vagy egy meglévő szerkesztésekor) a tetején válaszd a **Wi-Fi hálózat** típust. Ilyenkor a mezők: *Név* (pl. Otthoni Wi-Fi), *Hálózat neve (SSID)*, *Jelszó*, *Titkosítás* (szinte mindig WPA/WPA2/WPA3), valamint egy *Rejtett hálózat* jelölő.
- A Wi-Fi elemek a listában zöld Wi-Fi ikonnal jelennek meg.
- A **QR-kód megjelenítése vendégeknek** gombra kattintva egy QR-kód jelenik meg. A vendég beolvassa a telefon kamerájával, és jelszó begépelése nélkül csatlakozik.
- **Nyomtatás:** kb. 9 cm széles kártyát nyomtat a QR-kóddal, a hálózat nevével, és ha bejelölöd, a jelszóval is. **Mentés képként:** ugyanezt a kártyát PNG-képbe menti.
- A hálózat nevét pontosan úgy írd be, ahogy a telefon mutatja, mert a kis- és nagybetű számít.

---

## 10. Eltávolítás

**Előbb:** a programban állítsd *Kikapcsolva* értékre a *Beállítások → Mentési emlékeztető* és a *Beállítások → Gyorskereső billentyű* menüt, hogy a gép indulásakor ne próbáljon elindulni, majd lépj ki a programból (jobb klikk a tálcaikonon → Kilépés).

**Windows:**
1. Töröld a `%LOCALAPPDATA%\Programs\Jelszoszef` mappát.
2. Töröld a két parancsikont, az Asztalon és a Start menüben lévőt.

**Mac:** húzd a Kukába az *Alkalmazások → Jelszószéf* appot.

A jelszavaidat tartalmazó fájl (5. pont) ilyenkor is megmarad. Ha azt is törölni akarod, azt külön kell megtenned.

---

## 11. Gyakori hibák

| Hiba | Megoldás |
|---|---|
| „Failed to load Python DLL” | Rossz exe-t indítottál: a `build` mappában csak munkafájlok vannak. A valódi program a `dist\Jelszoszef\` mappában van, vagy indítsd a Start menüből. |
| „Nem találom a Pythont” | Telepítsd újra a Pythont, Windowson az „Add to PATH” opcióval. |
| A build félúton hibával leáll | Töröld a projektmappában a `.venv`, `build` és `dist` mappát, majd futtasd újra a scriptet. |
| Mac: „nem nyitható meg, mert ismeretlen fejlesztőtől származik” | Ez csak a scriptre vonatkozhat, az appra nem, mert azt a telepítő engedélyezi. Jobb klikk → Megnyitás. |
| Nem indul a mentés a pendrive bedugásakor | Ellenőrizd a pendrive nevét (BIZTMENTES), és hogy fut-e a program (látszik-e az ikonja a tálcán vagy a menüsorban). A pendrive nem lehet írásvédett. A bedugás után 2–3 másodperc, mire a program észreveszi. |
| Mac: nem látszik a menüsor-ikon a gép indulásakor | Indítsd el egyszer kézzel a programot, ez újra beállítja az automatikus indulást. |
| Nem jön elő a gyorskereső | Nézd meg, hogy fut-e a program (látszik-e az ikonja a tálcán vagy a menüsorban). Ha igen, válassz másik billentyűt: *Beállítások → Gyorskereső billentyű*, mert lehet, hogy egy másik program már lefoglalta. |
| A telefon nem csatlakozik a Wi-Fi QR-kóddal | Ellenőrizd, hogy a hálózat neve (SSID) betűre pontos-e, és jó-e a titkosítás típusa (a legtöbb routernél WPA). |
| A begépelés nem a jó helyre ír | Kattints előbb a weboldal mezőjébe, és csak utána nyomd meg a gyorskereső billentyűjét, mert a program oda gépel, ahol előtte a kurzor volt. Macen ellenőrizd a Kisegítő lehetőségek engedélyt. |
| Elfelejtett mesterjelszó | Nem állítható vissza, ez a titkosítás lényege. Ha van friss Excel-exportod, abból újra importálhatod az adatokat egy új széfbe. |

---

## 12. Kiadás a weboldalra (letölthető változat)

- **Windows:** `kiadas_windows.bat` → `kiadas\Jelszoszef-Windows.zip`. A zipben van egy `Telepites.bat` a felhasználóknak, és egy `OLVASSEL.txt`.
- **Mac:** `kiadas_mac.command` → `kiadas/Jelszoszef-Mac.dmg`
- A méret és az SHA-256 ellenőrzőkód a `kiadas/adatok-*.txt` fájlban van, ezeket kell beírni a `jelszoszef.html` oldalsávjába.
- A Cloudflare Pages legfeljebb 25 MiB-os fájlt fogad el. A script szól, ha a fájl ennél nagyobb. A részletek a weboldal-csomag `FELTOLTES.txt` fájljában vannak.

---

## 13. Mi micsoda a mappában

```
build_windows.bat      Windows: fordítás + telepítés  ← ezt használod
telepites_windows.bat  Windows: csak telepítés
build_mac.command      Mac: fordítás + telepítés      ← ezt használod
telepites_mac.command  Mac: csak telepítés
kiadas_windows.bat     Windows: letölthető zip a weboldalra
kiadas_mac.command     Mac: letölthető dmg a weboldalra
main.py, jelszoszef\   a program forráskódja
assets\                ikonok
Jelszoszef.spec        PyInstaller-beállítás (nem kell hozzányúlni)
.venv\, build\, dist\, kiadas\  a build hozza létre őket, nyugodtan törölhetők
```
