"""Read-only project context for terminal commands."""
from __future__ import annotations

import ast
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import warnings

from . import security, tools

MAX_BYTES = 256 * 1024
MAX_FILES = 4000
MAX_ROWS = 150
SYMBOLS = re.compile(
    r"^\s*(?:(?:export|default|public|private|static|abstract|async|pub)\s+)*"
    r"(?:function|class|interface|enum|type|struct|trait|fn|func|def)\s+([\w$]+)", re.M)
SOURCE = {".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java", ".cs", ".rb", ".php", ".cpp",
          ".c", ".h", ".swift", ".kt", ".ino", ".vue", ".sh", ".py", ".ps1", ".css", ".html"}
MANIFESTS = {"package.json", "pyproject.toml", "requirements.txt", "Cargo.toml", "go.mod", "Makefile",
             "platformio.ini", "README.md", "CMakeLists.txt", "Dockerfile", "pom.xml", "build.gradle"}


def allowed(path: Path) -> bool:
    return all(part.lower() != ".git" and not security.is_sensitive(Path(part))
               and ":" not in part and not any(ord(ch) < 32 for ch in part) for part in path.parts)


def read_file(root: Path, name: str) -> str:
    return read_bytes(root, name).decode("utf-8-sig")


def read_bytes(root: Path, name: str) -> bytes:
    relative = Path(name)
    if not relative.parts or relative.anchor or ".." in relative.parts or not allowed(relative):
        raise ValueError(f"Nur ungeschützte, relative Projektpfade erlaubt · {name!r}")
    path = root
    for part in relative.parts:
        path /= part
        attr = getattr(path.lstat(), "st_file_attributes", 0)
        if path.is_symlink() or attr & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"Verlinkter Pfad · {name!r}")
    if not path.is_file() or not path.resolve().is_relative_to(root):
        raise ValueError(f"Keine Projektdatei · {name!r}")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or b"\0" in data:
        raise ValueError(f"Binärdatei oder mehr als 256 KiB · {name!r}")
    return data


def symbols(text: str, suffix: str):
    if suffix == ".py":
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                module = ast.parse(text)
        except (SyntaxError, RecursionError):
            return
        for node in module.body:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                yield f"{node.name}:{node.lineno}"
                if isinstance(node, ast.ClassDef):
                    for child in node.body:
                        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            yield f"{node.name}.{child.name}:{child.lineno}"
    else:
        for i, line in enumerate(text.splitlines(), 1):
            match = SYMBOLS.match(line)
            if match:
                yield f"{match[1]}:{i}"


def project_map(root: Path, query: str = "") -> str:
    rows = []
    count = 0
    budget = 16 * 1024 * 1024
    partial = False
    needle = query.casefold()
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in tools.SKIP_DIRS
                         and d not in ("vendor", "coverage", "out") and allowed(Path(d)))
        for file in sorted(files):
            path = Path(folder) / file
            rel = path.relative_to(root)
            if not allowed(rel) or (file not in MANIFESTS and path.suffix not in SOURCE):
                continue
            count += 1
            if count > MAX_FILES or len(rows) >= MAX_ROWS:
                partial = True
                break
            name = rel.as_posix()
            found = []
            if file not in MANIFESTS:
                if budget <= 0:
                    partial = True
                else:
                    try:
                        body = read_file(root, str(rel))
                        budget -= len(body.encode())
                        found = list(symbols(body, path.suffix))
                    except (OSError, ValueError):
                        partial = True
                        continue
            if needle not in name.casefold():
                found = [s for s in found if needle in s.casefold()]
                if not found:
                    continue
            detail = ", ".join(s[:120] for s in found[:14])
            if len(found) > 14:
                detail += f" (+{len(found)-14})"
            rows.append(name + ("  ·  " + detail if detail else ""))
            if len(rows) == MAX_ROWS:
                partial = True
                break
        if count > MAX_FILES or len(rows) >= MAX_ROWS:
            break
    header = f"Projektübersicht · {len(rows)} {'Datei' if len(rows) == 1 else 'Dateien'}" + (" · unvollständig" if partial else "")
    return "\n".join([header, *rows])


def git_diff(root: Path, staged: bool) -> str:
    git = shutil.which("git")
    if not git:
        raise ValueError("Git fehlt im PATH.")
    base = [git, "--no-pager", "--literal-pathspecs", "diff", "--relative", "--no-renames",
            "--no-ext-diff", "--no-textconv", "--no-color", "--ignore-submodules=all"]
    if staged:
        base.append("--cached")

    def run(*args):
        p = subprocess.run([*base, *args], cwd=root, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=20)
        if p.returncode:
            raise ValueError("Git-Diff fehlgeschlagen. Prüfe den Projektordner mit git status.")
        return p.stdout

    paths = [os.fsdecode(p) for p in run("--name-only", "-z", "--", ".").split(b"\0") if p]
    if not paths:
        raise ValueError("Keine vorgemerkten Änderungen." if staged else "Keine Änderungen an verfolgten Dateien.")
    if any(not allowed(Path(p)) for p in paths):
        raise ValueError("Geschützter Pfad im Diff. Analyse vor der Modellanfrage gestoppt.")
    if sum(len(p) + 3 for p in paths) > 20000:
        raise ValueError("Zu viele Pfade. Nur einen Teil der Änderungen vormerken.")
    patch = run("--unified=3", "--", *paths)
    if not patch or len(patch) > MAX_BYTES:
        raise ValueError("Diff leer oder größer als 256 KiB. Auswahl verkleinern.")
    return patch.decode("utf-8", "replace")
