"""Private, bounded state for the managed command surface."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sqlite3
import time
from contextlib import contextmanager
from cryptography.fernet import Fernet

from . import config, intent

READ = {"status", "audit", "metrics", "nodes", "tasks"}
DEV = READ | {
    "ask",
    "plan",
    "review",
    "repair",
    "test",
    "plugin",
    "remember",
    "recall",
    "forget",
    "bench",
    "soak",
    "undo",
}
ROLES = {"viewer": READ, "developer": DEV, "admin": DEV | {"update", "rollback"}}


def role():
    return os.environ.get("DGKN_ROLE", "developer")


def authorize(action):
    if action not in ROLES.get(role(), set()):
        raise PermissionError(f"{role()} cannot perform {action}")


def directory():
    p = config.CONFIG_DIR / "operations"
    if p.is_symlink():
        raise ValueError("Invalid state directory")
    p.mkdir(parents=True, exist_ok=True, mode=0o700)
    return p


def key(name):
    value = os.getenv("DGKN_" + name.upper() + "_KEY")
    if value:
        raw = value.encode("ascii")
    else:
        path = directory() / (name + ".key")
        if not path.exists():
            try:
                with os.fdopen(
                    os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb"
                ) as stream:
                    stream.write(Fernet.generate_key())
            except FileExistsError:
                pass
        if path.is_symlink():
            raise ValueError("Invalid key path")
        raw = path.read_bytes()
    Fernet(raw)
    return raw


@contextmanager
def database():
    path = directory() / "state.sqlite"
    if path.is_symlink():
        raise ValueError("Invalid database")
    db = sqlite3.connect(path, timeout=10)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY AUTOINCREMENT, expires INTEGER, body BLOB)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, entry TEXT, mac TEXT)"
            )
            yield db
    finally:
        db.close()


def record(action, status, elapsed=0, **stats):
    with database() as db:
        seq, last = db.execute(
            "SELECT id, mac FROM events ORDER BY id DESC LIMIT 1"
        ).fetchone() or (0, "")
        data = json.dumps(
            dict(
                id=seq + 1,
                ts=int(time.time()),
                role=role(),
                action=action,
                status=status,
                ms=round(elapsed * 1000),
                **stats,
            ),
            sort_keys=True,
        )
        mac = hmac.digest(key("audit"), (last + data).encode(), "sha256").hex()
        db.execute("INSERT INTO events VALUES(?,?,?)", (seq + 1, data, mac))
        return mac


def verify(anchor=""):
    secret = key("audit")
    last = ""
    count = 0
    found = not anchor
    with database() as db:
        for i, data, tag in db.execute("SELECT * FROM events ORDER BY id"):
            count += 1
            expected = hmac.digest(secret, (last + data).encode(), "sha256").hex()
            if i != count or not hmac.compare_digest(expected, tag):
                raise ValueError(f"Audit mismatch at {count}")
            found |= anchor == tag
            last = tag
    if not found:
        raise ValueError("Missing external checkpoint")
    return {"events": count, "checkpoint": last}


def metrics():
    summary = {}
    with database() as db:
        for (data,) in db.execute(
            "SELECT entry FROM events ORDER BY id DESC LIMIT 1000"
        ):
            e = json.loads(data)
            if e["status"] == "start":
                continue
            row = summary.setdefault(
                e["action"], dict(count=0, errors=0, total_ms=0, tokens=0, peak_rss=0)
            )
            row["count"] += 1
            row["errors"] += int(e["status"] != "ok")
            row["total_ms"] += e["ms"]
            row["tokens"] += e.get("tokens", 0)
            row["peak_rss"] = max(row["peak_rss"], e.get("rss", 0))
    for row in summary.values():
        row["error_rate"] = round(row["errors"] / row["count"], 4)
        row["mean_ms"] = round(row["total_ms"] / row["count"])
    return summary


def memory(action, text):
    authorize(action)
    now = int(time.time())
    cipher = Fernet(key("memory"))
    with database() as db:
        db.execute("DELETE FROM notes WHERE expires<=?", (now,))
        if action == "remember":
            if not text.strip() or len(text.encode()) > 4096 or intent.has_secret(text):
                raise ValueError("Empty, sensitive or oversized note")
            row = db.execute(
                "INSERT INTO notes(expires,body) VALUES(?,?)",
                (now + 90 * 86400, cipher.encrypt(text.encode())),
            )
            db.execute(
                "DELETE FROM notes WHERE id NOT IN (SELECT id FROM notes ORDER BY id DESC LIMIT 250)"
            )
            return {"id": row.lastrowid}
        if action == "forget":
            return {
                "deleted": db.execute(
                    "DELETE FROM notes WHERE id=?", (int(text),)
                ).rowcount
            }
        words = set(text.casefold().split())
        hits = []
        for i, body in db.execute("SELECT id, body FROM notes ORDER BY id DESC"):
            note = cipher.decrypt(body).decode()
            score = sum(w in note.casefold() for w in words)
            if score or not words:
                hits.append((score, i, note))
        return sorted(hits, reverse=True)[:10]


def project_key(root):
    return hashlib.sha256(str(root.resolve()).encode()).hexdigest()
