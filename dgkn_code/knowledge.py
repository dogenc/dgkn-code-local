"""Private per-project full-text search and compact, explicitly reusable repair notes."""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3

from . import config, project, session, tools


@contextmanager
def database(root):
    folder = config.CONFIG_DIR / "knowledge"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    file = folder / (session._key(root) + ".sqlite3")
    if file.is_symlink():
        raise ValueError("Verlinkter Index ist gesperrt.")
    db = sqlite3.connect(file, timeout=5)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS files(path PRIMARY KEY,digest)")
        db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(path, line UNINDEXED, body)")
        db.execute("CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, error, solution, UNIQUE(error,solution))")
        with db:
            yield db
    finally:
        db.close()


def index(root):
    changed, total, limited = 0, 0, False
    seen = set()
    with database(root) as db:
        old = dict(db.execute("SELECT path,digest FROM files"))
        for folder, dirs, files in os.walk(root):
            base = Path(folder)
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in tools.SKIP_DIRS
                             and d not in ("vendor", "coverage", "out") and not (base / d).is_symlink()
                             and project.allowed(Path(d)))
            for name in sorted(files):
                path = base / name
                if name.startswith(".") or (name not in project.MANIFESTS and
                                           path.suffix.lower() not in project.SOURCE | {".md", ".rst"}):
                    continue
                rel = path.relative_to(root).as_posix()
                try:
                    if path.is_symlink() or path.stat().st_nlink != 1:
                        continue
                    data = project.read_bytes(root, rel)
                    body = data.decode("utf-8-sig")
                except (OSError, ValueError):
                    continue
                total += len(data)
                if len(seen) >= project.MAX_FILES or total > 32 * 1024 * 1024:
                    limited = True
                    break
                seen.add(rel)
                digest = hashlib.sha256(data).hexdigest()
                if old.get(rel) == digest:
                    continue
                changed += 1
                db.execute("DELETE FROM chunks WHERE path=?", (rel,))
                db.execute("INSERT OR REPLACE INTO files VALUES (?,?)", (rel, digest))
                lines = body.splitlines()
                for i in range(0, len(lines), 32):
                    chunk = "\n".join(lines[i:i+36])[:6000]
                    db.execute("INSERT INTO chunks VALUES (?,?,?)", (rel, i+1, chunk))
            if limited:
                break
        for rel in set(old) - seen:
            db.execute("DELETE FROM chunks WHERE path=?", (rel,))
            db.execute("DELETE FROM files WHERE path=?", (rel,))
    return f"{len(seen)} Dateien · {changed} aktualisiert" + (" · Auszug wegen Größenlimit" if limited else "")


def words(query):
    return list(dict.fromkeys(w for w in re.findall(r"[^\W_]{3,}", query.casefold())
                              if w not in {"und", "die", "der", "den", "mit", "das", "bitte", "the", "für"}))[:12]


def find(root, query, budget=6000):
    terms = words(query)
    if not terms:
        return ""
    rows = []
    with database(root) as db:
        match = " OR ".join('"' + t + '"*' for t in terms)
        hits = db.execute("SELECT path,line,body FROM chunks WHERE chunks MATCH ? ORDER BY rank LIMIT 12", (match,))
        for path, line, body in hits:
            try:
                current = project.read_bytes(root, path)
                if (root / path).stat().st_nlink != 1:
                    continue
            except (OSError, ValueError):
                continue
            if db.execute("SELECT digest FROM files WHERE path=?", (path,)).fetchone() != (
                    hashlib.sha256(current).hexdigest(),):
                continue
            rows.append(f"{path}:{line}\n" + tools.truncate(body, max(300, budget // 3)))
            if len(rows) == 3:
                break
    return "\n\n".join(rows)[:budget]


def learn(root, error, solution):
    if not error.strip() or not solution.strip() or len(error) + len(solution) > 1800:
        raise ValueError("/learn Fehler | Lösung (zusammen bis 1.800 Zeichen)")
    with database(root) as db:
        db.execute("INSERT OR IGNORE INTO notes(error,solution) VALUES (?,?)", (error.strip(), solution.strip()))
        db.execute("DELETE FROM notes WHERE id NOT IN (SELECT id FROM notes ORDER BY id DESC LIMIT 200)")


def remember_report(root, report):
    if not report or not report.changes or "Testlauf bestanden" not in report.summary():
        return
    failed = {c["command"]: c for c in report.commands if c["test"] and c["state"] == "fehlgeschlagen"}
    for last in reversed(report.commands):
        prior = failed.get(last["command"])
        if prior and last["state"] == "bestanden" and prior["revision"] < last["revision"] == len(report.changes):
            # Store identifiers and locations only, never raw command lines or logs.
            facts = re.findall(r"\b[A-Za-z]+(?:Error|Exception)\b|\btest_[A-Za-z0-9_]+", prior["output"])
            files = [c["path"] for c in report.changes[prior["revision"]:] if project.allowed(Path(c["path"]))
                     and not Path(c["path"]).is_absolute()]
            if facts and files:
                learn(root, " ".join(dict.fromkeys(facts))[:300],
                      "Gleicher Testaufruf danach erfolgreich. Änderungen prüfen in " + ", ".join(files)[:700])
            break


def recall(root, query):
    terms = words(query)
    with database(root) as db:
        rows = db.execute("SELECT id,error,solution FROM notes ORDER BY id DESC").fetchall()
    scored = [(sum(term in (err+" "+fix).casefold() for term in terms), key, err, fix)
              for key, err, fix in rows]
    return "\n".join(f"#{key} {err} → {fix}" for score, key, err, fix in sorted(scored, reverse=True)[:5]
                     if score or not query)


def clear(root):
    with database(root) as db:
        for table in ("files", "chunks", "notes"):
            db.execute(f"DELETE FROM {table}")
