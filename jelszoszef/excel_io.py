"""Excel / CSV import és export."""
from __future__ import annotations

import csv
import datetime as _dt
import os

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .passwords import domain_of, normalize
from .vault import Entry

FIELDS = [
    ("title", "Név / Oldal"),
    ("username", "Felhasználónév"),
    ("password", "Jelszó"),
    ("url", "Webcím"),
    ("category", "Kategória"),
    ("notes", "Megjegyzés"),
    ("fields", "Saját mezők"),
    ("kind", "Típus"),
]
FIELD_LABELS = dict(FIELDS)

# Fejléc-szinonimák (ékezet nélkül, kisbetűvel összehasonlítva)
SYNONYMS = {
    "title": ["nev", "név", "oldal", "weboldal", "szolgaltatas", "szolgaltato", "fiok",
              "megnevezes", "cim nev", "name", "title", "site", "account", "service", "app",
              "alkalmazas", "program"],
    "username": ["felhasznalo", "felhasznalonev", "felhasznaloi nev", "user", "username",
                 "login", "loginnev", "bejelentkezes", "email", "e-mail", "e mail", "azonosito",
                 "fiok nev"],
    "password": ["jelszo", "password", "pass", "pw", "pwd", "jelszavak", "kod"],
    "url": ["url", "link", "webcim", "web", "website", "cim", "honlap", "domain", "oldal url"],
    "kind": ["tipus", "type", "elem tipus", "fajta"],
    "category": ["kategoria", "csoport", "mappa", "category", "folder", "group",
                 "cimke", "tag"],
    "fields": ["sajat mezok", "sajat mezo", "egyedi mezok", "extra mezok", "custom fields",
               "tovabbi adatok"],
    "notes": ["megjegyzes", "megjegyzesek", "leiras", "notes", "note", "comment", "egyeb",
              "info", "extra"],
}


def _cell_to_str(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "igen" if v else "nem"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, (_dt.datetime, _dt.date)):
        return v.isoformat()
    return str(v).strip()


class PasswordRequired(Exception):
    """Jelszóval védett Excel – jelszó kell a megnyitáshoz."""


def _open_xlsx(path: str, password: str | None):
    """Sima vagy jelszóval védett .xlsx megnyitása (a visszafejtés csak memóriában)."""
    import io
    with open(path, "rb") as f:
        head = f.read(8)
    if head != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":  # nem titkosított (sima zip)
        return path
    import msoffcrypto
    with open(path, "rb") as f:
        of = msoffcrypto.OfficeFile(f)
        if not of.is_encrypted():
            return path
        if not password:
            raise PasswordRequired()
        try:
            of.load_key(password=password)
            out = io.BytesIO()
            of.decrypt(out)
        except Exception:  # noqa: BLE001
            raise PasswordRequired("Hibás jelszó") from None
    out.seek(0)
    return out


def read_table(path: str, password: str | None = None) -> list[list[str]]:
    """Az első munkalap (vagy CSV) összes nem üres sora szövegként."""
    ext = os.path.splitext(path)[1].lower()
    rows: list[list[str]] = []
    if ext == ".csv":
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            sample = f.read(4096)
            f.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
            except csv.Error:
                dialect = csv.excel
            for r in csv.reader(f, dialect):
                rows.append([_cell_to_str(c) for c in r])
    elif ext in (".xlsx", ".xlsm"):
        wb = load_workbook(_open_xlsx(path, password), read_only=True, data_only=True)
        ws = wb.worksheets[0]
        for r in ws.iter_rows(values_only=True):
            rows.append([_cell_to_str(c) for c in r])
        wb.close()
    elif ext == ".xls":
        raise ValueError("A régi .xls formátum nem támogatott. Nyisd meg Excelben, és mentsd "
                         "el .xlsx formátumban (Fájl → Mentés másként).")
    else:
        raise ValueError("Csak .xlsx, .xlsm és .csv fájl importálható.")

    rows = [r for r in rows if any(c for c in r)]
    width = max((len(r) for r in rows), default=0)
    # Üres oszlopok levágása a végéről
    while width and all((len(r) < width or not r[width - 1]) for r in rows):
        width -= 1
    return [(r + [""] * width)[:width] for r in rows]


def column_names(width: int) -> list[str]:
    return [f"{get_column_letter(i + 1)} oszlop" for i in range(width)]


# Böngészők / jelszókezelők rögzített CSV-formátumai: (név, kötelező oszlopok, mezők)
#   a "_otp" és "_pwtime" különleges kulcsok: 2FA kulcs ill. a jelszó utolsó cseréje
BROWSER_FORMATS = [
    ("Google Chrome / Edge / Brave / Opera", {"name", "url", "username", "password"},
     {"title": "name", "url": "url", "username": "username", "password": "password", "notes": "note"}),
    ("Mozilla Firefox", {"url", "username", "password", "httprealm"},
     {"url": "url", "username": "username", "password": "password", "_pwtime": "timepasswordchanged"}),
    ("Safari / Apple Jelszavak", {"title", "url", "username", "password"},
     {"title": "title", "url": "url", "username": "username", "password": "password",
      "notes": "notes", "_otp": "otpauth"}),
    ("Bitwarden", {"login_username", "login_password"},
     {"title": "name", "url": "login_uri", "username": "login_username", "password": "login_password",
      "notes": "notes", "category": "folder", "_otp": "login_totp"}),
]


def detect_format(headers: list[str]) -> tuple[str, dict] | None:
    """Ha a fejléc egy ismert böngésző-exportra illik: (név, mapping)."""
    h = [str(x or "").strip().lower() for x in headers]
    hs = set(h)
    for name, required, cols in BROWSER_FORMATS:
        if required <= hs:
            mapping: dict[str, int | None] = {k: None for k, _ in FIELDS}
            for key, col in cols.items():
                mapping[key] = h.index(col) if col in hs else None
            return name, mapping
    return None


def guess_mapping(headers: list[str]) -> dict[str, int | None]:
    norm = [normalize(h).replace("_", " ").replace(".", "") for h in headers]
    mapping: dict[str, int | None] = {}
    used: set[int] = set()
    # Először pontos egyezés, utána részleges
    for exact in (True, False):
        for key, syns in SYNONYMS.items():
            if mapping.get(key) is not None:
                continue
            for i, h in enumerate(norm):
                if i in used or not h:
                    continue
                hit = any((h == normalize(s)) if exact else (normalize(s) in h) for s in syns)
                if hit:
                    mapping[key] = i
                    used.add(i)
                    break
    for key, _ in FIELDS:
        mapping.setdefault(key, None)
    return mapping


HIDDEN_TAG = " [rejtett]"


def fields_to_text(fields: list) -> str:
    """Saját mezők egy cellába: soronként 'Név: érték', a rejtettek '[rejtett]' jelöléssel."""
    out = []
    for f in fields or []:
        name = f.get("name", "") + (HIDDEN_TAG if f.get("hidden") else "")
        out.append(f"{name}: {f.get('value', '')}")
    return "\n".join(out)


def text_to_fields(text: str) -> list:
    fields = []
    for line in (text or "").splitlines():
        if ":" not in line:
            continue
        name, value = line.split(":", 1)
        name = name.strip()
        hidden = name.endswith(HIDDEN_TAG.strip())
        if hidden:
            name = name[: -len(HIDDEN_TAG.strip())].strip()
        if name or value.strip():
            fields.append({"name": name, "value": value.strip(), "hidden": hidden})
    return fields


SEC_LABELS = {"WPA": "WPA", "WEP": "WEP", "nopass": "nyílt"}


def kind_to_text(e: Entry) -> str:
    if e.kind != "wifi":
        return ""
    return f"Wi-Fi ({SEC_LABELS.get(e.wifi_security, 'WPA')})" + (", rejtett" if e.wifi_hidden else "")


def text_to_kind(text: str) -> dict:
    t = normalize(text).replace("-", "").replace(" ", "")
    if "wifi" not in t and "wlan" not in t:
        return {"kind": ""}
    sec = "WEP" if "wep" in t else ("nopass" if ("nyilt" in t or "nopass" in t or "open" in t) else "WPA")
    return {"kind": "wifi", "wifi_security": sec, "wifi_hidden": "rejtett" in t or "hidden" in t}


def cell_text(e: Entry, key: str) -> str:
    if key == "kind":
        return kind_to_text(e)
    v = getattr(e, key)
    return fields_to_text(v) if key == "fields" else (v or "")


_MULTI_TLD = {"co", "com", "org", "net", "gov", "ac", "edu"}


def pretty_title(title: str) -> str:
    """'www.netflix.com' → 'Netflix', 'accounts.google.com' → 'Google'. Más nevet nem bánt."""
    t = (title or "").strip()
    if " " in t or "." not in t or not all(c.isalnum() or c in ".-:/" for c in t):
        return t
    host = domain_of(t)
    parts = [p for p in host.split(".") if p]
    if len(parts) < 2:
        return t
    name = parts[-2]
    if name in _MULTI_TLD and len(parts) >= 3:  # pl. valami.co.uk
        name = parts[-3]
    return name[:1].upper() + name[1:]


def rows_to_entries(rows: list[list[str]], mapping: dict[str, int | None]) -> list[Entry]:
    out = []
    mapping = dict(mapping)
    otp_i = mapping.pop("_otp", None)
    time_i = mapping.pop("_pwtime", None)
    for r in rows:
        vals = {k: (r[i] if i is not None and i < len(r) else "") for k, i in mapping.items()}
        for k, _ in FIELDS:
            vals.setdefault(k, "")
        otp = r[otp_i].strip() if otp_i is not None and otp_i < len(r) else ""
        pw_time = 0.0
        if time_i is not None and time_i < len(r):
            try:
                t = float(r[time_i])
                pw_time = t / 1000 if t > 1e11 else t  # Firefox: ezredmásodperc
            except ValueError:
                pass
        if not (vals["title"] or vals["username"] or vals["password"] or vals["url"]):
            continue
        if not vals["title"]:
            vals["title"] = domain_of(vals["url"]) or vals["username"] or "Névtelen"
        vals["title"] = pretty_title(vals["title"])
        vals["fields"] = text_to_fields(vals.get("fields", ""))
        if otp:
            vals["fields"].append({"name": "2FA kulcs", "value": otp, "hidden": True})
        vals.update(text_to_kind(vals.pop("kind", "")))
        if pw_time > 0:
            vals["pw_changed"] = pw_time
        out.append(Entry(**vals))
    return out


def _date(e: Entry) -> str:
    ts = getattr(e, "pw_since", 0)
    return _dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts else ""


def export_xlsx(entries: list[Entry], path: str) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Jelszavak"
    ws.append([label for _, label in FIELDS] + ["Kedvenc", "Jelszó utolsó cseréje"])
    for e in entries:
        ws.append([cell_text(e, k) for k, _ in FIELDS] + ["igen" if e.favorite else "", _date(e)])
    head_fill = PatternFill("solid", fgColor="2B2F45")
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = head_fill
        c.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 22
    widths = [28, 30, 24, 34, 16, 40, 34, 14, 10, 20]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    # A jelszó oszlop legyen szöveg, hogy az Excel ne alakítsa számmá
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.number_format = "@"
            if c.value and "\n" in str(c.value):
                c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    wb.save(path)


def export_csv(entries: list[Entry], path: str) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow([label for _, label in FIELDS] + ["Kedvenc", "Jelszó utolsó cseréje"])
        for e in entries:
            w.writerow([cell_text(e, k) for k, _ in FIELDS] + ["igen" if e.favorite else "", _date(e)])


def write_template(path: str) -> None:
    sample = [
        Entry(title="Gmail", username="pelda@gmail.com", password="Ide-jon-a-jelszo-1",
              url="https://mail.google.com", category="E-mail", notes="Kétlépcsős azonosítás bekapcsolva"),
        Entry(title="Netbank", username="12345678", password="Ide-jon-a-jelszo-2",
              url="https://www.otpbank.hu", category="Pénzügy"),
        Entry(title="Wi-Fi otthon", username="", password="Ide-jon-a-jelszo-3",
              category="Otthon", notes="SSID: OtthoniHalo"),
    ]
    export_xlsx(sample, path)
