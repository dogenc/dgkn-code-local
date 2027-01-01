"""Project-scoped cleanup. Never infer ownership from a workspace filename."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import stat

from . import config, history, security, session, workbench

CACHE = re.compile(
    r"(?:preview-[0-9a-f]{20}-[0-9]+|[0-9a-f]{20}-(?:375|768|1440))\.png"
)


def folder(root):
    base = config.CONFIG_DIR.resolve()
    target = base / "workbench" / session._key(root)
    if target.resolve() != target or target.is_relative_to(root.resolve()):
        raise ValueError("Unsicherer Privatspeicher.")
    return target


def registry(root):
    path = folder(root) / "created.json"
    if path.is_symlink():
        raise ValueError("Verlinkte Dateiliste.")
    if not path.exists():
        return {}
    if not regular(path) or path.stat().st_size > 4_000_000:
        raise ValueError("Dateiliste unlesbar.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
        raise ValueError("Ungültige Dateiliste.")
    return data


def regular(path):
    info = path.lstat()
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and path.resolve() == path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def remember(root, change):
    history.check_path(root, change.path)
    name = change.path.relative_to(root).as_posix()
    rows = registry(root)
    if change.before is not None and rows.get(name) != digest(change.before):
        return
    rows.pop(name, None)
    rows[name] = digest(change.after)
    while len(rows) > 2000:
        rows.pop(next(iter(rows)))
    save(root, rows)


def save(root, rows):
    target = folder(root)
    target.mkdir(mode=0o700, parents=True, exist_ok=True)
    data = json.dumps(rows, ensure_ascii=False).encode()
    if len(data) > 4_000_000:
        raise ValueError("Dateiliste zu groß.")
    workbench.save(target / "created.json", data)


@dataclass(frozen=True)
class Item:
    kind: str
    path: Path
    name: str
    size: int
    stamp: tuple
    protected: bool

    @property
    def key(self):
        return digest(repr(self).encode())[:12]

    def line(self):
        suffix = " · geändert, geschützt" if self.protected else ""
        return f"{self.key} · {self.kind} · {self.size:,} B · {self.name!r}{suffix}"


def inspect(root, path, expected=None):
    if expected is not None:
        history.check_path(root, path)
    elif path.parent != folder(root) or not CACHE.fullmatch(path.name):
        raise ValueError("Kein Vorschau-Cache.")
    if not regular(path):
        raise ValueError("Verlinkte oder spezielle Datei.")
    info = path.stat()
    stamp = (info.st_dev, info.st_ino, info.st_mtime_ns, info.st_ctime_ns)
    if expected is None:
        return Item("Cache", path, path.name, info.st_size, stamp, False)
    protected = info.st_size > history.MAX_FILE or digest(path.read_bytes()) != expected
    return Item(
        "Projekt",
        path,
        path.relative_to(root).as_posix(),
        info.st_size,
        stamp,
        protected,
    )


def inventory(root):
    directory = folder(root)
    rows = []
    if directory.exists():
        for path in sorted(directory.iterdir()):
            if CACHE.fullmatch(path.name) and regular(path):
                rows.append(inspect(root, path))
    for name, expected in registry(root).items():
        try:
            rows.append(inspect(root, root / name, expected))
        except (ValueError, RuntimeError, OSError):
            continue
    return rows


def remove(root, items):
    records = registry(root)
    count = size = 0
    for item in items:
        expected = records.get(item.name) if item.kind == "Projekt" else None
        try:
            if item.protected or inspect(root, item.path, expected) != item:
                continue
            item.path.unlink()
        except (ValueError, RuntimeError, OSError):
            continue
        if expected is not None:
            records.pop(item.name, None)
            save(root, records)
        size += item.size
        count += 1
    return (
        f"{count} gelöscht · {size:,} B Dateigröße · {len(items) - count} übersprungen"
    )


def index_size(root):
    path = config.CONFIG_DIR.resolve() / "knowledge" / (session._key(root) + ".sqlite3")
    if path.is_relative_to(root.resolve()) or path.resolve() != path:
        raise ValueError("Unsicherer Indexpfad.")
    if not path.exists():
        return 0
    if not regular(path):
        raise ValueError("Verlinkter Index.")
    return path.stat().st_size


def clear_index(root):
    from . import knowledge

    before = index_size(root)
    if not before:
        return "Kein Suchindex vorhanden."
    with knowledge.database(root) as db:
        db.execute("DELETE FROM chunks")
        db.execute("DELETE FROM files")
        db.commit()
        db.execute("VACUUM")
    return f"Index geleert · Datenbank {before:,} → {index_size(root):,} B · Lösungsnotizen erhalten"


async def command(app, args):
    root = app.ws.cwd
    if args == ["index"]:
        if not index_size(root):
            return await app.info("Kein Suchindex vorhanden.")
        if (
            await app.ask_permission(
                "storage",
                {},
                "Suchindex leeren und verkleinern?",
                f"{root} · Lösungsnotizen bleiben erhalten. Automatische Indexierung wird deaktiviert.",
                security.Decision(allowed=False, danger=True),
            )
            != "yes"
            or app.ws.cwd != root
        ):
            return await app.info("Nichts gelöscht.")
        app.auto_index = False
        return await app.info(await asyncio.to_thread(clear_index, root))
    rows = await asyncio.to_thread(inventory, root)
    cache = [i for i in rows if i.kind == "Cache"]
    if not args or (len(args) == 1 and args[0].isdigit()):
        page = int(args[0]) if args else 1
        pages = max(1, (len(rows) + 29) // 30)
        if not 1 <= page <= pages:
            raise ValueError(f"Seite 1 bis {pages} wählen.")
        await app.info(
            f"{root} · {len(rows)} Dateien · {sum(i.size for i in rows):,} B"
            f" · davon Cache {sum(i.size for i in cache):,} B · zusätzlich Index inkl. Notizen {index_size(root):,} B · Seite {page}/{pages}\n"
            + "\n".join(i.line() for i in rows[(page - 1) * 30 : page * 30])
            + "\n/storage [Seite] · /storage show ID · /storage delete ID · /storage clean (nur Cache) · /storage index"
        )
        return
    if args == ["clean"]:
        items = cache
        if not items:
            return await app.info("Vorschau-Cache leer.")
        title = f"{len(items)} Vorschauen endgültig löschen?"
        detail = f"{folder(root)}\n{sum(i.size for i in items):,} B · nur gelistete Cache-PNGs"
    elif len(args) == 2 and args[0] in ("show", "delete"):
        items = [i for i in rows if i.key == args[1]]
        if len(items) != 1:
            raise ValueError("Datei fehlt oder wurde geändert. /storage neu aufrufen.")
        item = items[0]
        if args[0] == "show":
            if item.kind == "Cache":
                from .preview_screen import Gallery

                await app.push_screen_wait(
                    Gallery(root, item.name, [item.path], False, cached=True)
                )
                return
            with item.path.open("rb") as stream:
                data = stream.read(4097)
            return await app.info(
                item.line()
                + "\n"
                + data[:4096].decode("utf-8", "replace")
                + ("\n… gekürzt" if len(data) > 4096 else "")
            )
        if item.protected:
            raise ValueError(
                "Datei wurde außerhalb der erfassten Änderungen bearbeitet. Löschen gesperrt."
            )
        title = f"{item.kind} · Datei endgültig löschen?"
        detail = f"{str(item.path)!r}\n{item.line()}\nKein Papierkorb, kein /undo."
    else:
        raise ValueError("/storage [Seite|show ID|delete ID|clean|index]")
    decision = security.Decision(allowed=False, danger=True)
    if (
        await app.ask_permission("storage", {}, title, detail, decision) != "yes"
        or root != app.ws.cwd
    ):
        return await app.info("Nichts gelöscht.")
    await app.info(await asyncio.to_thread(remove, root, items))
