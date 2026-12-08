"""Titkosított széf: scrypt kulcsszármaztatás + AES-256-GCM.

A széf egyetlen JSON fájl, amelyben csak a titkosított adat, a só és a
nonce van. A mesterjelszót a program sehol nem tárolja.
"""
from __future__ import annotations

import base64
import hmac
import json
import os
import secrets
import shutil
import time
import uuid
from dataclasses import asdict, dataclass, field

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

FORMAT = "jelszoszef"
FORMAT_VERSION = 1
AAD = b"jelszoszef-v1"
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2 ** 16, 8, 1
TRASH_DAYS = 30


class WrongPassword(Exception):
    pass


class VaultCorrupt(Exception):
    pass


@dataclass
class Entry:
    title: str = ""
    username: str = ""
    password: str = ""
    url: str = ""
    category: str = ""
    notes: str = ""
    favorite: bool = False
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    created: float = field(default_factory=time.time)
    updated: float = field(default_factory=time.time)
    pw_changed: float = 0.0          # a jelszó utolsó cseréje (0 = ismeretlen → created)
    history: list = field(default_factory=list)
    fields: list = field(default_factory=list)   # [{"name": ..., "value": ..., "hidden": bool}]
    deleted: float = 0.0                          # lomtárba helyezés ideje (csak a lomtárban)
    kind: str = ""                                # "" = jelszó / fiók, "wifi" = Wi-Fi hálózat
    wifi_security: str = "WPA"                    # WPA (WPA2/WPA3 is), WEP, nopass
    wifi_hidden: bool = False

    @property
    def is_wifi(self) -> bool:
        return self.kind == "wifi"  # [{"password": ..., "changed": ts}], legújabb elöl

    @property
    def pw_since(self) -> float:
        return self.pw_changed or self.created

    @classmethod
    def from_dict(cls, d: dict) -> "Entry":
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in d.items() if k in known})


def _b64(b: bytes) -> str:
    return base64.b64encode(b).decode("ascii")


def _unb64(s: str) -> bytes:
    return base64.b64decode(s.encode("ascii"))


def _derive(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return Scrypt(salt=salt, length=32, n=n, r=r, p=p).derive(password.encode("utf-8"))


class Vault:
    def __init__(self, path: str):
        self.path = path
        self.entries: list[Entry] = []
        self.trash: list[Entry] = []
        self._key: bytes | None = None
        self._salt: bytes | None = None
        self._kdf = {"n": SCRYPT_N, "r": SCRYPT_R, "p": SCRYPT_P}

    # --- állapot ---------------------------------------------------------
    def exists(self) -> bool:
        return os.path.isfile(self.path)

    @property
    def is_unlocked(self) -> bool:
        return self._key is not None

    # --- műveletek -------------------------------------------------------
    def create(self, master: str) -> None:
        self._kdf = {"n": SCRYPT_N, "r": SCRYPT_R, "p": SCRYPT_P}
        self._salt = secrets.token_bytes(16)
        self._key = _derive(master, self._salt, **self._kdf)
        self.entries = []
        self.trash = []
        self.save()

    def unlock(self, master: str) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if data.get("format") != FORMAT:
                raise VaultCorrupt("Ismeretlen fájlformátum")
            kdf = data["kdf"]
            salt = _unb64(data["salt"])
            nonce = _unb64(data["nonce"])
            ct = _unb64(data["data"])
            params = {"n": int(kdf["n"]), "r": int(kdf["r"]), "p": int(kdf["p"])}
        except WrongPassword:
            raise
        except VaultCorrupt:
            raise
        except Exception as ex:  # noqa: BLE001
            raise VaultCorrupt(str(ex)) from ex

        key = _derive(master, salt, **params)
        try:
            plain = AESGCM(key).decrypt(nonce, ct, AAD)
        except InvalidTag:
            raise WrongPassword() from None
        payload = json.loads(plain.decode("utf-8"))
        self.entries = [Entry.from_dict(e) for e in payload.get("entries", [])]
        self.trash = [Entry.from_dict(e) for e in payload.get("trash", [])]
        self.purge_trash()
        self._key, self._salt, self._kdf = key, salt, params

    def verify(self, master: str) -> bool:
        if not self.is_unlocked:
            return False
        return hmac.compare_digest(_derive(master, self._salt, **self._kdf), self._key)

    def change_master(self, old: str, new: str) -> None:
        if not self.verify(old):
            raise WrongPassword()
        self._kdf = {"n": SCRYPT_N, "r": SCRYPT_R, "p": SCRYPT_P}
        self._salt = secrets.token_bytes(16)
        self._key = _derive(new, self._salt, **self._kdf)
        self.save()

    def clone_session(self) -> "Vault":
        """Új Vault ugyanazzal a kulccsal (a gyorskereső külön munkamenetéhez)."""
        v = Vault(self.path)
        v._key, v._salt, v._kdf = self._key, self._salt, dict(self._kdf)
        v.entries = list(self.entries)
        v.trash = list(self.trash)
        return v

    def reload(self) -> None:
        """Friss adatok a fájlból a meglévő kulccsal (jelszó nélkül).
        Ha közben a mesterjelszó megváltozott, WrongPassword-öt dob."""
        if not self.is_unlocked:
            raise WrongPassword()
        with open(self.path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if _unb64(data["salt"]) != self._salt:
            self.lock()
            raise WrongPassword()
        try:
            plain = AESGCM(self._key).decrypt(_unb64(data["nonce"]), _unb64(data["data"]), AAD)
        except InvalidTag:
            self.lock()
            raise WrongPassword() from None
        payload = json.loads(plain.decode("utf-8"))
        self.entries = [Entry.from_dict(e) for e in payload.get("entries", [])]
        self.trash = [Entry.from_dict(e) for e in payload.get("trash", [])]

    def lock(self) -> None:
        self._key = None
        self.entries = []
        self.trash = []

    # --- lomtár ----------------------------------------------------------
    def move_to_trash(self, entry_id: str) -> None:
        for e in self.entries:
            if e.id == entry_id:
                e.deleted = time.time()
                self.trash.insert(0, e)
        self.entries = [e for e in self.entries if e.id != entry_id]

    def restore_from_trash(self, entry_id: str) -> None:
        for e in self.trash:
            if e.id == entry_id:
                e.deleted = 0.0
                self.entries.append(e)
        self.trash = [e for e in self.trash if e.id != entry_id]

    def purge_trash(self, days: int = TRASH_DAYS) -> int:
        limit = time.time() - days * 86400
        before = len(self.trash)
        self.trash = [e for e in self.trash if e.deleted >= limit]
        return before - len(self.trash)

    def save(self) -> None:
        if not self.is_unlocked:
            raise RuntimeError("A széf zárolva van")
        payload = json.dumps(
            {"entries": [asdict(e) for e in self.entries],
             "trash": [asdict(e) for e in self.trash]}, ensure_ascii=False
        ).encode("utf-8")
        nonce = secrets.token_bytes(12)
        ct = AESGCM(self._key).encrypt(nonce, payload, AAD)
        doc = {
            "format": FORMAT,
            "version": FORMAT_VERSION,
            "kdf": {"name": "scrypt", **self._kdf},
            "salt": _b64(self._salt),
            "nonce": _b64(nonce),
            "data": _b64(ct),
        }
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(doc, f)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(self.path):
            shutil.copy2(self.path, self.path + ".bak")
        os.replace(tmp, self.path)
