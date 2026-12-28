"""In-memory history for individual project file writes, independent of Git."""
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


def check_path(root: Path, path: Path):
    if (path == root or not path.is_relative_to(root) or path.resolve() != path
            or any(p.lower() == ".git" or security.is_sensitive(Path(p))
                   for p in path.relative_to(root).parts)):
        raise ValueError("Kein sicherer Projektpfad für den Checkpoint.")
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_nlink != 1)):
        raise ValueError("Verlinkte oder spezielle Datei.")


class History:
    def __init__(self):
        self.past: list[Change] = []
        self.future: list[Change] = []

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
        self._record(Change(path, before, after, mode))

    def _record(self, change):
        self.past.append(change)
        while len(self.past) > 40 or sum(len(c.before or b"") + len(c.after) for c in self.past) > MAX_TOTAL:
            self.past.pop(0)

    def peek(self, root: Path, redo: bool):
        stack = self.future if redo else self.past
        if not stack:
            raise ValueError("Kein passender Checkpoint in dieser Sitzung.")
        item = stack[-1]
        check_path(root, item.path)
        expected = item.before if redo else item.after
        if expected is None:
            matches = not os.path.lexists(item.path)
        else:
            matches = (item.path.exists() and item.path.stat().st_size == len(expected)
                       and item.path.read_bytes() == expected)
        if not matches:
            raise ValueError(f"{item.path.name} wurde zwischenzeitlich geändert. Abbruch ohne Überschreiben.")
        return item

    def apply(self, root: Path, redo: bool, confirmed: Change):
        if self.peek(root, redo) is not confirmed:
            raise ValueError("Checkpoint seit Vorschau geändert.")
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
        temp.chmod(mode)
        verify()
        os.replace(temp, path)
        return mode
    finally:
        temp.unlink(missing_ok=True)
