"""Offline inspection of Apple backup indexes. Never open payload files."""
from __future__ import annotations

from contextlib import closing
from hashlib import sha256
from pathlib import Path
import re
import sqlite3
import time

from . import ios

CONTROL = ("Info.plist", "Manifest.plist", "Status.plist", "Manifest.db")
MAX_BYTES = 2 * 1024**3
MAX_FILES = 1_000_000


def stamp(folder):
    state = {}
    for name in CONTROL:
        path = folder / name
        if path.is_symlink():
            raise ValueError(f"{name}: Dateilinks sind nicht zulässig.")
        if path.exists():
            st = path.stat()
            if not path.is_file() or st.st_size > MAX_BYTES:
                raise ValueError(f"{name}: reguläre Datei bis 2 GiB erforderlich.")
            state[name] = (st.st_ino, st.st_size, st.st_mtime_ns)
    return state


def fingerprint(path, size):
    digest = sha256()
    with path.open("rb") as stream:
        while size:
            block = stream.read(min(size, 1024**2))
            if not block:
                raise ValueError("Datei während der Prüfung verkürzt.")
            size -= len(block)
            digest.update(block)
    return digest.hexdigest()


def index(path):
    deadline = time.monotonic() + 30
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA temp_store=MEMORY")
        db.set_progress_handler(lambda: int(time.monotonic() > deadline), 5000)
        if hasattr(db, "setlimit"):
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8 * 1024**2)
        table = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='Files'").fetchone()
        if not table or not re.match(r"CREATE\s+TABLE\b", table[0] or "", re.I):
            raise ValueError("Files-Tabelle fehlt.")
        count, = db.execute("SELECT count(*) FROM Files WHERE flags=1").fetchone()
        if count > MAX_FILES:
            raise ValueError("Mehr als eine Million Dateieinträge.")
        domains = set()
        keys = set()
        apps = set()
        media = 0
        for key, domain in db.execute("SELECT fileID, domain FROM Files WHERE flags=1"):
            if (not isinstance(key, str) or not re.fullmatch("[0-9a-fA-F]{40}", key)
                    or not isinstance(domain, str) or not 0 < len(domain) <= 512):
                raise ValueError("Ungültige Dateieinträge.")
            keys.add(bytes.fromhex(key))
            domains.add(domain)
            if domain.startswith("AppDomain-"):
                apps.add(domain)
            if domain in ("CameraRollDomain", "MediaDomain"):
                media += 1
            if len(domains) > 50000:
                raise ValueError("Zu viele Domains.")
        if len(keys) != count:
            raise ValueError("Doppelte Datei-IDs.")
        return dict(files=count, domains=len(domains), app_domains=len(apps), media_entries=media), keys


def scan(folder):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("Einen lokalen Backup-Ordner ohne Verknüpfung wählen.")
    folder = folder.resolve()
    before = stamp(folder)
    metadata, encrypted = ios.backup_metadata(folder)
    db = folder / "Manifest.db"
    report = {"metadata": metadata, "sha256": {}, "inventory": None}
    keys = None
    if "Manifest.db" not in before:
        report["warning"] = "Manifest.db fehlt."
    elif encrypted is True:
        report["warning"] = "Backup verschlüsselt. Dateiinventar nicht lesbar."
    elif any((folder / ("Manifest.db" + ext)).exists() for ext in ("-wal", "-journal")):
        report["warning"] = "WAL oder Journal vorhanden. Abgeschlossene Sicherung verwenden."
    else:
        try:
            report["inventory"], keys = index(db)
        except (sqlite3.Error, ValueError):
            report["warning"] = "Index ungültig, nicht lesbar oder Prüflimit erreicht."
    for name, (_, size, _) in before.items():
        report["sha256"][name] = fingerprint(folder / name, size)
    if before != stamp(folder):
        raise ValueError("Backup während der Prüfung geändert. Erneut mit ruhender Kopie prüfen.")
    return report, keys


def inspect(*folders):
    """Only public summary fields leave the function, never file IDs or domains."""
    if len(folders) not in (1, 2):
        raise ValueError("Ein oder zwei Backup-Ordner angeben.")
    try:
        first, a = scan(Path(folders[0]).expanduser())
        result = {"A": first}
        if len(folders) == 2:
            second, b = scan(Path(folders[1]).expanduser())
            if a is None or b is None:
                raise ValueError("Vergleich benötigt zwei lesbare, unverschlüsselte Dateiinventare.")
            common = sum(k in b for k in a)
            result.update(B=second, comparison=dict(only_a=len(a)-common, only_b=len(b)-common,
                                                    common=common))
        return result
    except (OSError, RuntimeError):
        raise ValueError("Backup nicht erreichbar. Ordner und Leserechte prüfen.") from None


def render(result):
    rows = []
    for label in ("A", "B"):
        if label not in result:
            continue
        item = result[label]
        rows.append(f"{label} · {item['metadata']}")
        if item["inventory"] is not None:
            rows.append("{files} Dateieinträge · {domains} Domains · {app_domains} App-Domains · "
                        "{media_entries} Medieneinträge".format(**item["inventory"]))
        else:
            rows.append("Kein Inventar · " + item["warning"])
        rows.extend(f"SHA-256 {name}  {value}" for name, value in item["sha256"].items())
    if "comparison" in result:
        rows.append("Datei-IDs · nur A: {only_a} · nur B: {only_b} · beide: {common}".format(**result["comparison"]))
        rows.append("Gleiche IDs belegen keine gleichen Inhalte.")
    return "\n".join(rows)
