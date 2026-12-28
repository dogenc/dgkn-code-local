"""Encrypted, project-bound connection recipes. Credentials stay with their provider."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from . import config, links

MAGIC = b"DGKN-V1"
NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,47}")
LIMIT = 32768


def directory(root):
    key = hashlib.sha256(os.fsencode(os.path.normcase(str(root.resolve())))).hexdigest()
    base = config.CONFIG_DIR / "vault"
    folder = base / key
    if base.is_symlink() or folder.is_symlink():
        raise ValueError("Keine Symlinks im Tresor.")
    return folder


def path_for(root, name):
    if not NAME.fullmatch(name):
        raise ValueError("Profilname: 1–48 Kleinbuchstaben, Zahlen, - oder _, zuerst Buchstabe oder Zahl.")
    path = directory(root) / (name + ".dgknvault")
    if path.is_symlink():
        raise ValueError("Keine Symlinks im Tresor.")
    return path


def names(root):
    return sorted(p.stem for p in directory(root).glob("*.dgknvault")
                  if NAME.fullmatch(p.stem) and not p.is_symlink() and p.is_file())


def recipe(link):
    if link.provider:
        argument = link.provider.label.lower()
    elif link.database:
        argument = 'sqlite "' + str(link.database.relative_to(link.root)) + '"'
    elif link.service:
        argument = (link.service + " " + link.target).rstrip()
    else:
        argument = "mcp " + link.label.removeprefix("MCP · ")
    # Detect changes to MCP command/allowlist without copying command arguments.
    digest = hashlib.sha256(link.preview().encode()).hexdigest()
    return dict(argument=argument, repo=link.repo, fingerprint=digest)


def cipher(password, salt):
    key = Scrypt(salt=salt, length=32, n=2**17, r=8, p=1).derive(password.encode())
    return AESGCM(key)


def aad(path):
    return MAGIC + b":" + path.parent.name.encode() + b":" + path.stem.encode()


def save(link, name, password):
    if len(password.strip()) < 16:
        raise ValueError("Mindestens 16 Zeichen für die Passphrase wählen.")
    path = path_for(link.root, name)
    path.parent.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    salt, nonce = os.urandom(16), os.urandom(12)
    raw = json.dumps(recipe(link)).encode()
    data = MAGIC + salt + nonce + cipher(password, salt).encrypt(nonce, raw, aad(path))
    if len(data) > LIMIT:
        raise ValueError("Profil zu groß.")
    # Publish only complete files, never replace an existing profile.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        try:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
            out.close()
            os.link(out.name, path)
        except FileExistsError:
            raise ValueError("Profil existiert bereits. Anderen Namen wählen.") from None
        finally:
            out.close()
            os.unlink(out.name)


def read(root, name, password):
    path = path_for(root, name)
    if not path.is_file():
        raise ValueError("Profil nicht gefunden.")
    with path.open("rb") as f:
        blob = f.read(LIMIT + 1)
    if not blob.startswith(MAGIC) or not len(MAGIC) + 44 <= len(blob) <= LIMIT:
        raise ValueError("Ungültiges Profilformat.")
    data = blob[len(MAGIC):]
    try:
        return json.loads(cipher(password, data[:16]).decrypt(data[16:28], data[28:], aad(path)))
    except InvalidTag:
        raise ValueError("Falsche Passphrase oder verändertes Profil.") from None


async def restore(root, entry):
    link = await links.prepare(root, entry["argument"])
    if recipe(link) != entry:
        raise ValueError("Ziel oder Konfiguration geändert. Verbindung erneut manuell prüfen.")
    return link
