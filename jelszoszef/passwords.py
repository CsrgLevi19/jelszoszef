"""Jelszó-generálás és erősségbecslés."""
from __future__ import annotations

import math
import secrets
import string
import unicodedata
from functools import lru_cache
from urllib.parse import urlparse

COMMON = {
    "123456", "12345678", "123456789", "password", "jelszo", "jelszó", "qwerty",
    "qwertz", "111111", "abc123", "admin", "letmein", "iloveyou", "000000",
    "1234", "12345", "1234567890", "password1", "asd123", "asdasd",
}

AMBIGUOUS = set("Il1O0o")
SYMBOLS = "!@#$%&*?-_=+.:;"


def generate_password(length: int = 20, lower=True, upper=True, digits=True,
                      symbols=True, avoid_ambiguous=True) -> str:
    pools = []
    if lower:
        pools.append(string.ascii_lowercase)
    if upper:
        pools.append(string.ascii_uppercase)
    if digits:
        pools.append(string.digits)
    if symbols:
        pools.append(SYMBOLS)
    if not pools:
        pools.append(string.ascii_lowercase)
    if avoid_ambiguous:
        pools = ["".join(c for c in p if c not in AMBIGUOUS) for p in pools]
    rng = secrets.SystemRandom()
    chars = [rng.choice(p) for p in pools]  # minden kiválasztott típusból legalább egy
    alphabet = "".join(pools)
    chars += [rng.choice(alphabet) for _ in range(max(length, len(pools)) - len(chars))]
    rng.shuffle(chars)
    return "".join(chars)


@lru_cache(maxsize=4096)
def strength(pw: str) -> tuple[int, str, str]:
    """(pontszám 0–4, felirat, színkulcs)."""
    if not pw:
        return -1, "", "text3"
    if pw.lower() in COMMON or len(set(pw)) <= 2:
        return 0, "Nagyon gyenge", "danger"
    pool = 0
    if any(c.islower() for c in pw):
        pool += 26
    if any(c.isupper() for c in pw):
        pool += 26
    if any(c.isdigit() for c in pw):
        pool += 10
    if any(not c.isalnum() for c in pw):
        pool += 32
    bits = len(pw) * math.log2(max(pool, 2))
    if bits < 28:
        return 0, "Nagyon gyenge", "danger"
    if bits < 40:
        return 1, "Gyenge", "danger"
    if bits < 60:
        return 2, "Közepes", "warn"
    if bits < 80:
        return 3, "Erős", "success"
    return 4, "Nagyon erős", "success"


def is_weak(pw: str) -> bool:
    return bool(pw) and strength(pw)[0] <= 1


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or ""))
    return "".join(c for c in s if not unicodedata.combining(c)).casefold().strip()


def domain_of(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    if "://" not in url:
        url = "https://" + url
    host = urlparse(url).hostname or ""
    return host[4:] if host.startswith("www.") else host


def open_url(url: str) -> str:
    url = (url or "").strip()
    return url if "://" in url else "https://" + url


OLD_DAYS = 365
HISTORY_MAX = 10


def age_days(ts: float) -> int:
    import time
    return max(0, int((time.time() - ts) // 86400))


def age_text(ts: float) -> str:
    d = age_days(ts)
    if d == 0:
        return "ma"
    if d < 31:
        return f"{d} napja"
    months = d // 30
    if months < 12:
        return f"{months} hónapja"
    y, m = divmod(months, 12)
    return f"{y} éve" + (f" {m} hónapja" if m else "")


# --- keresés: mi számít "igazi" találatnak --------------------------------------------
# 0 = a név ezzel kezdődik, 1 = a név vagy a webcím tartalmazza,
# 2 = kategória / megjegyzés / saját mező, 3 = csak a felhasználónévben (pl. „gmail” egy
# gmail-es címmel regisztrált fióknál) – ezek a lista végére kerülnek.
USERNAME_ONLY = 3


def match_rank(e, q: str) -> int | None:
    """Mennyire jó találat az elem a (már normalize-olt) keresőszóra; None = nincs találat."""
    if not q:
        return 1
    title = normalize(e.title)
    if title.startswith(q):
        return 0
    if q in title or q in normalize(e.url) or q in normalize(domain_of(e.url)):
        return 1
    extra = " ".join([e.category, e.notes] + [f.get("name", "") + " " + ("" if f.get("hidden") else f.get("value", ""))
                                               for f in getattr(e, "fields", [])])
    if q in normalize(extra):
        return 2
    if q in normalize(e.username):
        return USERNAME_ONLY
    return None
