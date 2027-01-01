"""Werkzeuge, die das Modell aufrufen kann (Dateien, Suche, Shell, Web)."""
from __future__ import annotations

import asyncio
import difflib
import fnmatch
import html
import os
import re
import ssl
import sys
from pathlib import Path

import httpx

from . import devices, history
from .report import TaskReport

IS_WINDOWS = sys.platform == "win32"
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".mypy_cache",
             ".pytest_cache", "dist", "build", ".next", ".idea", ".vs", "target", ".tox"}
TEXT_LIMIT_BYTES = 2_000_000  # größere Dateien werden bei grep übersprungen


def ssl_context() -> ssl.SSLContext:
    """Zertifikate aus dem Windows-/System-Speicher statt certifi: funktioniert auch hinter
    Virenscannern/Firmen-Proxys, die HTTPS mit eigener Root-CA prüfen."""
    return ssl.create_default_context()


class Workspace:
    """Hält das aktuelle Arbeitsverzeichnis."""

    def __init__(self, cwd: Path, trusted: bool = False):
        self.cwd = cwd.resolve()
        self.trusted = trusted
        self.history = history.History()
        self.link = None
        self.failed_probes: set[str] = set()
        self.device_snapshot: dict = {}
        self.device_events: list[tuple[str, str, str]] = []

    def resolve(self, p: str | None) -> Path:
        if not p:
            return self.cwd
        path = Path(os.path.expandvars(os.path.expanduser(p)))
        if not path.is_absolute():
            path = self.cwd / path
        return path.resolve()


def _fn(name: str, desc: str, props: dict, required: list[str]) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": desc,
            "parameters": {"type": "object", "properties": props, "required": required},
        },
    }


SHELL_NAME = "PowerShell" if IS_WINDOWS else "bash"

TOOL_SCHEMAS: list[dict] = [
    _fn("preview_file", "Render local HTML, images, office documents, videos or PDFs after approval. "
        "Check the observations and first image if vision is available.", {"path":{"type":"string"}},["path"]),
    _fn("read_file", "Read a text file. Returns numbered lines. Use offset/limit for big files.",
        {"path": {"type": "string", "description": "File path (relative to cwd or absolute)"},
         "offset": {"type": "integer", "description": "First line, 1-based (default 1)"},
         "limit": {"type": "integer", "description": "Max lines (default 400)"}},
        ["path"]),
    _fn("write_file", "Create or fully overwrite a file with the given content. Parent folders are created.",
        {"path": {"type": "string"}, "content": {"type": "string", "description": "Complete file content"}},
        ["path", "content"]),
    _fn("edit_file", "Replace an exact text snippet in a file. old_text must occur exactly once "
        "(include surrounding lines to make it unique) unless replace_all is true. Read the file first. "
        "Copy old_text from read_file output WITHOUT the line number and tab. Returns the changed lines.",
        {"path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"},
         "replace_all": {"type": "boolean"}},
        ["path", "old_text", "new_text"]),
    _fn("list_dir", "List files and folders in a directory (non-recursive by default).",
        {"path": {"type": "string", "description": "Directory (default: cwd)"},
         "depth": {"type": "integer", "description": "Recursion depth 1-4 (default 1)"}},
        []),
    _fn("glob", "Find files by glob pattern, e.g. '**/*.py'.",
        {"pattern": {"type": "string"}, "path": {"type": "string", "description": "Base dir (default cwd)"}},
        ["pattern"]),
    _fn("grep", "Search file contents with a regular expression. Returns file:line: text.",
        {"pattern": {"type": "string", "description": "Python regex"},
         "path": {"type": "string", "description": "File or directory (default cwd)"},
         "file_glob": {"type": "string", "description": "Only files matching this, e.g. '*.ts'"},
         "ignore_case": {"type": "boolean"}},
        ["pattern"]),
    _fn("run_shell", f"Run a {SHELL_NAME} command in the current working directory and return stdout/stderr "
        "and exit code. Use for builds, tests, git, installing packages. Not for interactive programs.",
        {"command": {"type": "string"},
         "timeout": {"type": "integer", "description": "Seconds (default from settings)"}},
        ["command"]),
    _fn("windows_package", "Search Windows apps by name, then list/install/uninstall by exact WinGet ID. "
        "Verifies installed state before and after each change.",
        {"action": {"type": "string", "enum": ["search", "list", "install", "uninstall"]},
         "package": {"type": "string"}}, ["action", "package"]),
    _fn("trash_path", "Move one exact project-relative file or folder to the recycle bin after approval. "
        "Inspect folder contents first. No links, wildcards or project root.",
        {"path": {"type": "string"}}, ["path"]),
    _fn("screen_view", "Request one primary screen image. Wait for the next turn before clicking.", {}, []),
    _fn("camera_view", "Request one image from the default camera.", {}, []),
    _fn("desktop_key", "Send one navigation key to the unchanged foreground window. Verify the resulting image.",
        {"key": {"type": "string", "enum": ["tab","escape","left","up","right","down","pageup","pagedown","enter","space"]}}, ["key"]),
    _fn("desktop_click", "One left click on the last screen image. Coordinates normalized 0..999 from top left.",
        {axis: {"type": "integer", "minimum": 0, "maximum": 999} for axis in ("x", "y")}, ["x", "y"]),
    _fn("scan_devices", "List hardware, serial ports, displays, Home Assistant and ADB devices with changes (+ added, - removed, "
        "~ changed, = unchanged). Only current IDs with listed actions are controllable.", {}, []),
    _fn("control_device", "Send one listed action to a device from scan_devices.",
        {"device_id": {"type": "string"}, "action": {"type": "string", "enum": list(devices.LABELS)}},
        ["device_id", "action"]),
    _fn("fetch_url", "Download a web page or text resource (http/https) and return its readable text.",
        {"url": {"type": "string"}},
        ["url"]),
]

TOOL_NAMES = {t["function"]["name"] for t in TOOL_SCHEMAS}
DANGEROUS = {"write_file", "edit_file", "run_shell"}


# ---------------------------------------------------------------- Helfer

def _read_text(path: Path) -> str:
    data = path.read_bytes()
    if b"\x00" in data[:8000]:
        raise ValueError("Binärdatei – kann nicht als Text gelesen werden")
    for enc in ("utf-8", "utf-8-sig", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def _walk(base: Path):
    from .security import is_sensitive
    for root, dirs, files in os.walk(base):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith(".") or d in (".github",))
        for f in sorted(files):
            fp = Path(root) / f
            if not is_sensitive(fp):  # Geheimnis-Dateien nie durchsuchen
                yield fp


def make_diff(old: str, new: str, name: str, context: int = 3) -> str:
    lines = difflib.unified_diff(
        old.splitlines(keepends=True), new.splitlines(keepends=True),
        fromfile=f"a/{name}", tofile=f"b/{name}", n=context)
    return "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n" for line in lines)


LINE_PREFIX_RX = re.compile(r"^\s*\d+(\t|\| ?|: )")


def _repair_old_text(text: str, old: str, new: str) -> tuple[str, str] | None:
    """Häufige Kopierfehler kleiner Modelle reparieren – nur wenn das Ergebnis eindeutig passt:
    mitkopierte Zeilennummern ("12<Tab>code", "12| code") oder ein zusätzliches Leerzeichen vor jeder Zeile."""
    def strip_prefix(s: str) -> str | None:
        lines = s.split("\n")
        if not all(LINE_PREFIX_RX.match(line) or not line.strip() for line in lines):
            return None
        return "\n".join(LINE_PREFIX_RX.sub("", line, count=1) for line in lines)

    def strip_space(s: str) -> str | None:
        lines = s.split("\n")
        if not all(line.startswith(" ") or not line.strip() for line in lines):
            return None
        return "\n".join(line[1:] if line.startswith(" ") else line for line in lines)

    for fix in (strip_prefix, strip_space):
        o = fix(old)
        if o and text.count(o) == 1:
            n = fix(new)
            return o, (n if n is not None else new)
    return None


def _indent(s: str) -> str:
    return s[: len(s) - len(s.lstrip())]


def _fuzzy_lines(text: str, old: str, new: str) -> str | None:
    """Zeilenweiser Abgleich, der Leerzeichen-Fehler kleiner Modelle verzeiht – nur bei EINDEUTIGEM Treffer:
    1) Leerzeichen am Zeilenende egal, 2) Einrückung um einen festen Betrag verschoben (new wird mitverschoben)."""
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(nl)
    o = old.replace("\r\n", "\n").split("\n")
    n = new.replace("\r\n", "\n").split("\n")
    while o and not o[-1].strip():
        o.pop()
    while o and not o[0].strip():
        o.pop(0)
    if not o:
        return None
    k = len(o)
    for key in (str.rstrip, str.strip):
        want = [key(line) for line in o]
        hits = [i for i in range(len(lines) - k + 1) if [key(line) for line in lines[i:i + k]] == want]
        if len(hits) != 1:
            continue
        i = hits[0]
        window = lines[i:i + k]
        if key is str.strip:
            # Einrückungs-Differenz muss für alle nicht-leeren Zeilen gleich sein
            pairs = [(_indent(f), _indent(m)) for f, m in zip(window, o) if m.strip()]
            f0, m0 = pairs[0]
            if f0.startswith(m0):
                add, cut = f0[len(m0):], ""
            elif m0.startswith(f0):
                add, cut = "", m0[len(f0):]
            else:
                continue

            def shift(line: str) -> str:
                if not line.strip():
                    return line
                if cut and line.startswith(cut):
                    line = line[len(cut):]
                return add + line
            if any(shift(m).rstrip() != f.rstrip() for f, m in zip(window, o) if m.strip()):
                continue  # Einrückung nicht gleichmäßig verschoben -> lieber Fehler als falsch einrücken
            n = [shift(line) for line in n]
        return nl.join(lines[:i] + n + lines[i + k:])
    return None


def _closest_hint(text: str, old: str) -> str:
    """Zeigt dem Modell die ähnlichste Stelle der Datei, damit es nicht blind erneut rät."""
    lines = text.splitlines()
    o = old.replace("\r\n", "\n").split("\n")
    while o and not o[-1].strip():
        o.pop()
    if not o or len(lines) > 8000:
        return ""
    k, target = len(o), "\n".join(line.strip() for line in o)
    best, best_i = 0.0, -1
    for i in range(0, max(1, len(lines) - k + 1)):
        cand = "\n".join(line.strip() for line in lines[i:i + k])
        sm = difflib.SequenceMatcher(None, cand, target, autojunk=False)
        if sm.real_quick_ratio() <= best or sm.quick_ratio() <= best:
            continue
        r = sm.ratio()
        if r > best:
            best, best_i = r, i
    if best < 0.5 or best_i < 0:
        return ""
    a, b = max(0, best_i - 1), min(len(lines), best_i + k + 1)
    snippet = "\n".join(f"{j + 1}\t{lines[j]}" for j in range(a, b))
    return (f"\nMost similar place in the file (lines {best_i + 1}-{best_i + k}, {best:.0%} similar) - "
            f"copy old_text from here EXACTLY (without the line numbers):\n{snippet}")


def _edit_apply(text: str, old: str, new: str, replace_all: bool) -> str:
    if not old:
        raise ValueError("old_text darf nicht leer sein")
    count = text.count(old)
    if count == 0:
        # Toleranz für CRLF-Unterschiede
        if "\r\n" in text and old.replace("\r\n", "\n").replace("\n", "\r\n") in text:
            return _edit_apply(text, old.replace("\r\n", "\n").replace("\n", "\r\n"),
                               new.replace("\r\n", "\n").replace("\n", "\r\n"), replace_all)
        fixed = _repair_old_text(text, old, new)
        if fixed:
            return _edit_apply(text, fixed[0], fixed[1], replace_all)
        if not replace_all:
            fuzzy = _fuzzy_lines(text, old, new)
            if fuzzy is not None:
                return fuzzy
        raise ValueError("old_text nicht gefunden. Lies die Datei erneut und kopiere den Text exakt "
                         "(ohne Zeilennummern und ohne das Tab danach)." + _closest_hint(text, old))
    if count > 1 and not replace_all:
        raise ValueError(f"old_text kommt {count}x vor. Mehr Kontext angeben oder replace_all=true setzen.")
    return text.replace(old, new) if replace_all else text.replace(old, new, 1)


# ---------------------------------------------------------------- Vorschau (für Bestätigungsdialog)

def preview(ws: Workspace, name: str, args: dict) -> tuple[str, str]:
    """Liefert (Titel, Vorschautext/Diff) für gefährliche Aktionen."""
    try:
        if name == "run_shell":
            return f"Shell-Befehl ausführen in {ws.cwd}", args.get("command", "")
        path = ws.resolve(args.get("path"))
        rel = _rel(ws, path)
        if name == "write_file":
            new = args.get("content", "")
            if path.exists():
                return f"Datei überschreiben: {rel}", make_diff(_read_text(path), new, rel) or "(keine Änderung)"
            return f"Neue Datei: {rel}", make_diff("", new, rel)
        if name == "edit_file":
            old_text = _read_text(path)
            new_text = _edit_apply(old_text, args.get("old_text", ""), args.get("new_text", ""),
                                   bool(args.get("replace_all")))
            return f"Datei bearbeiten: {rel}", make_diff(old_text, new_text, rel)
    except Exception as e:  # Vorschau darf nie crashen
        return f"{name} (Vorschau fehlgeschlagen)", f"{e}\n\nArgumente: {args}"
    return name, str(args)


def _rel(ws: Workspace, p: Path) -> str:
    try:
        return str(p.relative_to(ws.cwd))
    except ValueError:
        return str(p)


# ---------------------------------------------------------------- Ausführung

async def execute(ws: Workspace, name: str, args: dict, cfg: dict, *, report: TaskReport | None = None) -> str:
    try:
        if name == "run_shell":
            return await _run_shell(ws, args.get("command", ""), int(args.get("timeout") or cfg["shell_timeout"]))
        if name in ("scan_devices", "control_device"):
            if not ws.trusted:
                return "ERROR: Arbeitsordner nicht vertraut."
            if name == "scan_devices":
                return await asyncio.to_thread(devices.scan, ws, profiles=cfg.get("device_profiles"))
            return await asyncio.to_thread(devices.control, ws, **args)
        if name == "fetch_url":
            return await _fetch_url(args.get("url", ""))
        if name in ("write_file", "edit_file"):
            fn = _write_file if name == "write_file" else _edit_file
            write = asyncio.create_task(asyncio.to_thread(fn, ws, args, cfg, report))
            try:
                return await asyncio.shield(write)
            except asyncio.CancelledError:
                # Der Schreibthread läuft bereits. Der Abschlussbericht muss seinen Ausgang kennen.
                await write
                raise
        fn = {
            "read_file": _read_file, "list_dir": _list_dir, "glob": _glob, "grep": _grep,
        }.get(name)
        if fn is None:
            return f"ERROR: Unbekanntes Tool '{name}'. Verfügbar: {', '.join(sorted(TOOL_NAMES))}"
        return await asyncio.to_thread(fn, ws, args)
    except TypeError as e:
        return f"ERROR: Falsche Argumente für {name}: {e}"
    except Exception as e:
        return f"ERROR: {e.__class__.__name__}: {e}"


def _read_file(ws: Workspace, a: dict) -> str:
    path = ws.resolve(a["path"])
    if path.is_dir():
        return f"ERROR: {path} ist ein Ordner – nutze list_dir."
    lines = _read_text(path).splitlines()
    offset = max(1, int(a.get("offset") or 1))
    limit = max(1, int(a.get("limit") or 400))
    chunk = lines[offset - 1: offset - 1 + limit]
    width = len(str(offset + len(chunk)))
    out = "\n".join(f"{i:>{width}}\t{line}" for i, line in enumerate(chunk, start=offset))  # wie cat -n
    rest = len(lines) - (offset - 1 + len(chunk))
    if rest > 0:
        out += f"\n... ({rest} weitere Zeilen, offset={offset + len(chunk)} zum Weiterlesen)"
    return out or "(leere Datei)"


SYNTAX_MARK = "⚠ SYNTAX"


def check_syntax(path: Path, content: str) -> str | None:
    """Schnelle Syntax-Prüfung nach dem Schreiben. Liefert eine Fehlermeldung oder None.
    Kleine Modelle bauen oft Einrückungs-/Klammerfehler ein – so sehen sie es sofort statt erst beim Testlauf."""
    ext = path.suffix.lower()
    try:
        if ext in (".py", ".pyw"):
            compile(content, str(path), "exec")
        elif ext == ".json":
            import json
            json.loads(content)
        elif ext == ".toml":
            import tomllib
            tomllib.loads(content)
        elif ext in (".yml", ".yaml"):
            try:
                import yaml
            except ImportError:
                return None
            list(yaml.safe_load_all(content))
        elif ext in (".js", ".mjs", ".cjs"):
            import shutil
            import subprocess
            node = shutil.which("node")
            if not node:
                return None
            r = subprocess.run([node, "--check", str(path)], capture_output=True, text=True, timeout=15,
                               encoding="utf-8", errors="replace")
            if r.returncode != 0:
                msg = (r.stderr or r.stdout).strip().splitlines()
                return "\n".join(msg[:8])
    except SyntaxError as e:
        line = (e.text or "").rstrip("\n")
        return f"{e.__class__.__name__}: {e.msg} (line {e.lineno})" + (f"\n    {line}" if line else "")
    except Exception as e:  # json/toml/yaml-Fehler
        return f"{e.__class__.__name__}: {e}"
    return None


def _syntax_note(path: Path, content: str, cfg: dict | None, change=None) -> str:
    import hashlib
    import importlib.util
    import shutil
    ext = path.suffix.lower()
    supported = ext in (".py",".pyw",".json")
    if ext in (".toml",".yaml",".yml"):
        supported = importlib.util.find_spec("tomllib" if ext==".toml" else "yaml") is not None
    if ext in (".js",".mjs",".cjs"):
        supported = bool(shutil.which("node"))
    enabled = cfg is None or cfg.get("auto_check",True)
    err = check_syntax(path,content) if supported and enabled else None
    state = "Fehler" if err else "OK" if supported and enabled else "offen"
    if change is not None:
        change.update(digest=hashlib.sha256(content.encode("utf-8")).hexdigest(),syntax=state,
                      detail=(err or "")[:500])
    note = f"\nRücklesen OK · Syntax {state} · Funktion separat prüfen."
    if err:
        return (f"{note}\n{SYNTAX_MARK} ERROR after this change (the file WAS written, but is now broken):\n{err}\n"
                "Fix this immediately (read the affected lines, then edit_file) before doing anything else.")
    return note


def _changed_snippet(new: str, old: str, ctx: int = 3, max_lines: int = 40) -> str:
    """Den geänderten Bereich mit Zeilennummern zurückgeben, damit das Modell das Ergebnis prüfen kann."""
    a, b = old.splitlines(), new.splitlines()
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    ops = [op for op in sm.get_opcodes() if op[0] != "equal"]
    if not ops:
        return ""
    start = max(0, ops[0][3] - ctx)
    end = min(len(b), ops[-1][4] + ctx)
    if end - start > max_lines:
        end = start + max_lines
    w = len(str(end))
    body = "\n".join(f"{i + 1:>{w}}\t{b[i]}" for i in range(start, end))
    return f"\nResult (lines {start + 1}-{end}):\n{body}"


def _write_file(ws: Workspace, a: dict, cfg: dict | None = None, report: TaskReport | None = None) -> str:
    path = ws.resolve(a["path"])
    content = a.get("content", "")
    existed = path.exists()
    before = ""
    if report is not None and existed:
        try:
            before = _read_text(path)
        except (ValueError, OSError):
            before = None
    path.parent.mkdir(parents=True, exist_ok=True)
    note = ws.history.write(ws.cwd, path, content.encode("utf-8"))
    change = None
    if report is not None and (not existed or before != content):
        label = _rel(ws, path)
        diff = ("Vorheriger Inhalt nicht als Text lesbar." if before is None else make_diff(before, content, label))
        change = {"path": label, "diff": diff or "(leere Datei erstellt)"}
        report.changes.append(change)
    n = content.count("\n") + (1 if content and not content.endswith("\n") else 0)
    return f"{'Überschrieben' if existed else 'Erstellt'}: {_rel(ws, path)} ({n} Zeilen)" + _syntax_note(path, content, cfg, change) + note


def _edit_file(ws: Workspace, a: dict, cfg: dict | None = None, report: TaskReport | None = None) -> str:
    path = ws.resolve(a["path"])
    text = _read_text(path)
    new = _edit_apply(text, a["old_text"], a["new_text"], bool(a.get("replace_all")))
    note = ws.history.write(ws.cwd, path, new.encode("utf-8"))
    diff = make_diff(text, new, _rel(ws, path), context=1)
    change = None
    if diff and report is not None:
        change = {"path": _rel(ws, path), "diff": diff}
        report.changes.append(change)
    added = sum(1 for line in diff.splitlines() if line.startswith("+") and not line.startswith("+++"))
    removed = sum(1 for line in diff.splitlines() if line.startswith("-") and not line.startswith("---"))
    return (f"Bearbeitet: {_rel(ws, path)} (+{added} −{removed})" + _syntax_note(path, new, cfg, change)
            + _changed_snippet(new, text) + note)


def _list_dir(ws: Workspace, a: dict) -> str:
    base = ws.resolve(a.get("path"))
    depth = min(4, max(1, int(a.get("depth") or 1)))
    if not base.is_dir():
        return f"ERROR: {base} ist kein Ordner"
    out: list[str] = []

    def rec(d: Path, level: int):
        try:
            entries = sorted(d.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except PermissionError:
            return
        for e in entries:
            if len(out) >= 500:
                return
            ind = "  " * level
            if e.is_dir():
                skip = e.name in SKIP_DIRS
                out.append(f"{ind}{e.name}/" + ("  (übersprungen)" if skip and level + 1 < depth else ""))
                if level + 1 < depth and not skip:
                    rec(e, level + 1)
            else:
                try:
                    size = e.stat().st_size
                except OSError:
                    size = 0
                out.append(f"{ind}{e.name}  ({_fmt_size(size)})")

    rec(base, 0)
    if len(out) >= 500:
        out.append("... (gekürzt)")
    return f"{base}\n" + ("\n".join(out) or "(leer)")


def _fmt_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}TB"


def _glob(ws: Workspace, a: dict) -> str:
    from .security import inside, is_sensitive
    base = ws.resolve(a.get("path"))
    pattern = a["pattern"].replace("\\", "/")
    if pattern.startswith("/") or re.match(r"^[A-Za-z]:", pattern) or ".." in pattern.split("/"):
        return "ERROR: Das Muster muss relativ sein und darf kein '..' enthalten – nutze den Parameter path."
    hits = []
    for p in base.glob(pattern):
        if not inside(base, p) or is_sensitive(p):
            continue
        if any(part in SKIP_DIRS for part in p.relative_to(base).parts):
            continue
        hits.append(p)
        if len(hits) >= 300:
            break
    hits.sort(key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
    if not hits:
        return "Keine Treffer."
    return "\n".join(_rel(ws, p) for p in hits) + ("\n... (max 300)" if len(hits) >= 300 else "")


def _grep(ws: Workspace, a: dict) -> str:
    flags = re.IGNORECASE if a.get("ignore_case") else 0
    rx = re.compile(a["pattern"], flags)
    base = ws.resolve(a.get("path"))
    fglob = a.get("file_glob")
    files = [base] if base.is_file() else _walk(base)
    out = []
    for f in files:
        if fglob and not fnmatch.fnmatch(f.name, fglob):
            continue
        try:
            if f.stat().st_size > TEXT_LIMIT_BYTES:
                continue
            text = _read_text(f)
        except (OSError, ValueError):
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if rx.search(line):
                out.append(f"{_rel(ws, f)}:{i}: {line.strip()[:240]}")
                if len(out) >= 200:
                    return "\n".join(out) + "\n... (max 200 Treffer)"
    return "\n".join(out) or "Keine Treffer."


async def start_shell(root: Path, command: str, *, background=False):
    if IS_WINDOWS:
        argv = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
                "[Console]::OutputEncoding=[Text.Encoding]::UTF8; $ProgressPreference='SilentlyContinue'; " + command]
    else:
        argv = ["bash", "-lc", command]
    env = {k: v for k, v in os.environ.items() if not k.startswith("DGKN_")}
    env.update(PYTHONIOENCODING="utf-8", NO_COLOR="1")
    if background:
        env["PYTHONUNBUFFERED"] = "1"
    return await asyncio.create_subprocess_exec(
        *argv, cwd=str(root), start_new_session=background and not IS_WINDOWS,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
        env=env,
    )


async def _run_shell(ws: Workspace, command: str, timeout: int) -> str:
    if not command.strip():
        return "ERROR: leerer Befehl"
    proc = await start_shell(ws.cwd, command)
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        _kill(proc)
        return f"ERROR: Timeout nach {timeout}s – Prozess beendet."
    except asyncio.CancelledError:
        _kill(proc)
        raise
    text = out.decode("utf-8", "replace").replace("\r\n", "\n")
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)  # ANSI-Farben entfernen
    return f"[exit code {proc.returncode}]\n{text.strip() or '(keine Ausgabe)'}"


def _kill(proc):
    try:
        if IS_WINDOWS:
            import subprocess
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        else:
            proc.kill()
    except Exception:
        pass


async def _fetch_url(url: str) -> str:
    if not re.match(r"^https?://", url):
        return "ERROR: Nur http(s)-URLs erlaubt"
    async with httpx.AsyncClient(timeout=30, follow_redirects=True, verify=ssl_context(),
                                 headers={"User-Agent": "Mozilla/5.0 (DGKN-Code)"}) as c:
        r = await c.get(url)
    ctype = r.headers.get("content-type", "")
    text = r.text
    if "html" in ctype:
        text = re.sub(r"(?is)<(script|style|noscript|svg|head)[^>]*>.*?</\1>", " ", text)
        text = re.sub(r"(?i)<br\s*/?>|</(p|div|h\d|li|tr)>", "\n", text)
        text = re.sub(r"<[^>]+>", " ", text)
        text = html.unescape(text)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n\s*\n+", "\n\n", text)
    return f"[HTTP {r.status_code}] {url}\n{text.strip()}"


def truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    head = int(limit * 0.7)
    tail = limit - head
    return text[:head] + f"\n\n... [{len(text) - limit} Zeichen gekürzt] ...\n\n" + text[-tail:]
