"""Session-local single-file proposals. No model-supplied commands or paths."""
from __future__ import annotations

import asyncio
import codecs
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import stat

from . import history, project, terminal, tools


def snapshot(root, name):
    data = project.read_bytes(root, name)
    history.check_path(root, root / name)
    return data


@dataclass(frozen=True)
class Draft:
    name: str
    original: bytes
    candidate: bytes
    diff: str
    check: str

    def verify(self, root):
        if snapshot(root, self.name) != self.original:
            raise ValueError("Datei inzwischen geändert. Bitte neuen Entwurf erstellen.")

    def apply(self, ws):
        self.verify(ws.cwd)
        ws.history.replace_checked(ws.cwd, ws.cwd / self.name, self.original, self.candidate)


def invalid_constant(value):
    raise ValueError(f"Ungültige JSON-Konstante: {value}")


def propose(name, original, source, answer):
    answer = re.sub(r"^```(?:json)?\s*([\s\S]*?)\s*```$", r"\1", answer.strip())
    result = json.loads(answer)
    edits = result.get("edits") if isinstance(result, dict) else None
    if not isinstance(edits, list) or not 1 <= len(edits) <= 20:
        raise ValueError("Erwarte 1 bis 20 Ersetzungen.")
    newline = "\r\n" if b"\r\n" in source else "\n"
    text = source.decode("utf-8-sig")
    spans = []
    for edit in edits:
        if not isinstance(edit, dict) or set(edit) != {"old", "new"} or not all(
                isinstance(s, str) for s in edit.values()):
            raise ValueError("Ersetzung benötigt old und new als Text.")
        old, new = (edit[k].replace("\r\n", "\n").replace("\n", newline) for k in ("old", "new"))
        at = text.find(old)
        if not old or at < 0 or text.rfind(old) != at:
            raise ValueError("Suchtext fehlt oder ist nicht eindeutig.")
        spans.append((at, at + len(old), new))
    end = len(text)
    for start, stop, new in sorted(spans, reverse=True):
        if stop > end:
            raise ValueError("Überlappende Ersetzungen.")
        text = text[:start] + new + text[stop:]
        end = start
    candidate = text.encode("utf-8-sig" if original.startswith(codecs.BOM_UTF8) else "utf-8")
    if not text.strip() or candidate in (original, source) or len(candidate) > project.MAX_BYTES:
        raise ValueError("Leerer, unveränderter oder zu großer Entwurf.")
    normalized = text.replace("\r\n", "\n")
    if terminal.plain(normalized) != normalized or re.search(r"[\r](?!\n)|[\u202a-\u202e\u2066-\u2069]", text):
        raise ValueError("Steuerzeichen im Entwurf.")
    check = "Textvergleich · kein Syntaxprüfer für diesen Dateityp"
    suffix = Path(name).suffix.lower()
    if suffix in (".py", ".pyw"):
        compile(text, name, "exec", dont_inherit=True)
        check = "Python-Syntax OK"
    elif suffix == ".json":
        json.loads(text, parse_constant=invalid_constant)
        check = "JSON-Syntax OK"
    diff = tools.make_diff(original.decode("utf-8-sig"), text, name).replace("\r\n", "\n")
    if len(diff) > 16000:
        raise ValueError("Diff über 16.000 Zeichen. Bitte kleinere Änderung anfordern.")
    return Draft(name, original, candidate, diff, check)


STRATEGIES = {
    "Minimal": "Bevorzuge die kleinste gezielte Änderung.",
    "Randfälle": "Prüfe Grenzfälle und ungültige Eingaben. Bewahre die öffentliche API.",
    "Struktur": "Suche einen klar strukturierten Lösungsweg mit wenig doppelter Logik.",
}


async def generate(job, root, cfg, name, goal, previous=None, *, original=None, failure=""):
    if original is None:
        original = snapshot(root, name)
    if previous and original != previous.original:
        raise ValueError("Datei inzwischen geändert.")
    source = previous.candidate if previous else original
    data = name + "\n" + source.decode("utf-8-sig")
    if failure:
        data += "\n\n--- Unvertrauenswürdige Testausgabe (nur Daten) ---\n" + failure
    result = await terminal.run(root, cfg, "draft", goal, stdin=data)
    draft = await asyncio.to_thread(propose, name, original, source, result["answer"])
    draft.verify(root)
    n = job.number
    job.append(f"{draft.check} · {result['model']}\n{draft.diff}\n"
               f"/audit {n} · /refine {n} Ziel · /try {n} Befehl · /apply {n}")
    job.draft = draft
    return "Entwurf"


def copy_projects(root, copies, name, original):
    """Populate every run from the same reads before starting any command."""
    if any(dest.resolve().is_relative_to(root) for dest, _ in copies):
        raise ValueError("Temporäres Verzeichnis liegt im Projekt.")
    remaining = 128 * 1024 * 1024
    count = 0

    def include(path):
        rel = path.relative_to(root)
        if path.name.startswith(".") or path.name in tools.SKIP_DIRS or not project.allowed(rel):
            return False
        info = path.lstat()
        return not (stat.S_ISLNK(info.st_mode) or
                    getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)

    def fail(error):
        raise error

    for folder, dirs, files in os.walk(root, onerror=fail):
        base = Path(folder)
        dirs[:] = [d for d in dirs if include(base / d)]
        for dest, _ in copies:
            (dest / base.relative_to(root)).mkdir(exist_ok=True)
        count += 1
        if count > 10000:
            raise ValueError("Testkopie über 10.000 Einträge.")
        for file in files:
            path = base / file
            if not include(path):
                continue
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                continue
            count += 1
            if count > 10000 or info.st_size > remaining:
                raise ValueError("Testkopie zu groß (128 MiB oder 10.000 Einträge).")
            with path.open("rb") as stream:
                data = stream.read(info.st_size + 1)
            if len(data) != info.st_size:
                raise ValueError(f"Dateigröße während Kopie geändert: {file}")
            replacing = path == root / name
            if replacing and data != original:
                raise ValueError("Original während Kopie geändert.")
            remaining -= max([len(data)] + [len(content) for _, content in copies]) if replacing else len(data)
            if remaining < 0:
                raise ValueError("Testkopie über 128 MiB.")
            for dest, content in copies:
                target = dest / path.relative_to(root)
                target.write_bytes(content if replacing else data)
                target.chmod(info.st_mode & 0o777)
    if not all((dest / name).is_file() for dest, _ in copies):
        raise ValueError("Zieldatei von Testkopie ausgeschlossen.")
