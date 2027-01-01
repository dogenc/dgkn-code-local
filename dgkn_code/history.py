"""In-memory history for project edits and bundles, independent of Git."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import stat
import tempfile

from . import security

MAX_FILE = 2_000_000
MAX_TOTAL = 20_000_000


@dataclass(frozen=True)
class Change:
    path: Path
    before: bytes | None
    after: bytes
    mode: int

    @property
    def changes(self):
        return (self,)


@dataclass(frozen=True)
class Group:
    changes: tuple[Change, ...]


def check_path(root: Path, path: Path):
    if (path == root or not path.is_relative_to(root) or path.resolve() != path
            or any(p.lower() == ".git" or security.is_sensitive(Path(p))
                   for p in path.relative_to(root).parts)):
        raise ValueError("Kein sicherer Projektpfad für den Checkpoint.")
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_nlink != 1)):
        raise ValueError("Verlinkte oder spezielle Datei.")


def check_content(root, path, expected):
    check_path(root, path)
    if expected is None:
        matches = not os.path.lexists(path)
    else:
        matches = (path.exists() and path.stat().st_size == len(expected)
                   and path.read_bytes() == expected)
    if not matches:
        raise ValueError(f"{path.name} wurde zwischenzeitlich geändert. Abbruch ohne Überschreiben.")


def replace_group(root, group, forward):
    """Check all originals before writing, then recheck each before rename and rollback."""
    steps = []
    for change in group.changes:
        before, after = ((change.before, change.after) if forward else (change.after, change.before))
        check_content(root, change.path, before)
        steps.append((change.path, before, after))
    done = []
    try:
        for path, before, after in steps:
            replace_file(path, after, lambda: check_content(root, path, before))
            done.append((path, before, after))
            check_content(root, path, after)
    except (OSError, ValueError, RuntimeError) as error:
        failed = []
        for path, before, after in reversed(done):
            try:
                check_content(root, path, after)
                replace_file(path, before, lambda: check_content(root, path, after))
            except (OSError, ValueError, RuntimeError):
                failed.append(str(path.relative_to(root)))
        if failed:
            raise OSError("Rücknahme unvollständig. Bitte manuell prüfen: " + ", ".join(failed)) from error
        raise


def readback(path, expected):
    with path.open("rb") as stream:
        if stream.read(len(expected)+1) != expected:
            raise OSError("Rücklesefehler. Gespeicherte Datei weicht vom Entwurf ab.")


class History:
    def __init__(self):
        self.storage_root = None
        self.past: list[Change | Group] = []
        self.future: list[Change | Group] = []

    def write(self, root: Path, path: Path, data: bytes) -> str:
        # Keep the existing write policy even for files outside the history's scope.
        tracked = len(data) <= MAX_FILE
        old = None
        try:
            check_path(root, path)
            if path.exists() and tracked:
                with path.open("rb") as stream:
                    old = stream.read(MAX_FILE + 1)
                tracked = len(old) <= MAX_FILE
        except (ValueError, OSError):
            tracked = False
        path.write_bytes(data)
        readback(path, data)
        if tracked and old == data:
            return ""
        self.future.clear()
        if not tracked:
            return "\nKein Checkpoint für diese Datei (Größe, Pfad oder Zugriff)."
        self._record(Change(path, old, data, stat.S_IMODE(path.stat().st_mode)))
        return ""

    def replace_checked(self, root: Path, path: Path, before: bytes, after: bytes):
        def verify():
            check_path(root, path)
            if path.stat().st_size != len(before) or path.read_bytes() != before:
                raise ValueError("Datei inzwischen geändert. Abbruch ohne Überschreiben.")

        verify()
        if max(len(before), len(after)) > MAX_FILE:
            raise ValueError("Datei zu groß für den Checkpoint.")
        mode = replace_file(path, after, verify)
        self.future.clear()
        check_content(root, path, after)
        self._record(Change(path, before, after, mode))

    def replace_many(self, root, edits):
        changes = []
        for path, before, after in edits:
            check_path(root, path)
            if before is None or max(len(before), len(after)) > MAX_FILE:
                raise ValueError("Paket benötigt bestehende Dateien innerhalb des Checkpoint-Limits.")
            changes.append(Change(path, before, after, stat.S_IMODE(path.stat().st_mode)))
        if not 2 <= len(changes) <= 5 or len({c.path for c in changes}) != len(changes):
            raise ValueError("Ein Paket benötigt zwei bis fünf unterschiedliche Dateien.")
        group = Group(tuple(changes))
        replace_group(root, group, True)
        self.future.clear()
        self._record(group)

    def _record(self, change):
        self.past.append(change)
        if self.storage_root is not None:
            from . import storage
            for item in change.changes:
                try:
                    storage.remember(self.storage_root, item)
                except (OSError, ValueError, RuntimeError):
                    pass  # An optional cleanup record must not invalidate an applied edit.
        while len(self.past) > 40 or sum(len(c.before or b"") + len(c.after) for item in self.past
                                         for c in item.changes) > MAX_TOTAL:
            self.past.pop(0)

    def peek(self, root: Path, redo: bool):
        stack = self.future if redo else self.past
        if not stack:
            raise ValueError("Kein passender Checkpoint in dieser Sitzung.")
        item = stack[-1]
        for change in item.changes:
            check_content(root, change.path, change.before if redo else change.after)
        return item

    def apply(self, root: Path, redo: bool, confirmed: Change | Group):
        if self.peek(root, redo) is not confirmed:
            raise ValueError("Checkpoint seit Vorschau geändert.")
        if isinstance(confirmed, Group):
            replace_group(root, confirmed, redo)
        else:
            path = confirmed.path
            data = confirmed.after if redo else confirmed.before
            if data is None:
                from send2trash import send2trash
                send2trash(str(path))
            elif redo and confirmed.before is None:
                with path.open("xb") as stream:
                    stream.write(data)
                path.chmod(confirmed.mode)
            else:
                replace_file(path, data, lambda: self.peek(root, redo))
        source, target = (self.future, self.past) if redo else (self.past, self.future)
        target.append(source.pop())


def replace_file(path, data, verify):
    mode = stat.S_IMODE(path.stat().st_mode)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_bytes(data)
        readback(temp, data)
        temp.chmod(mode)
        verify()
        os.replace(temp, path)
        return mode
    finally:
        temp.unlink(missing_ok=True)
