"""Confirmed WinGet operations and reversible project cleanup."""
import os
from pathlib import Path
import re
import stat
import subprocess

from . import security

NAMES = {"windows_package", "trash_path"}
NO_MATCH = 0x8A150014  # APPINSTALLER_CLI_ERROR_NO_APPLICATIONS_FOUND


def winget():
    base = os.environ.get("LOCALAPPDATA")
    if os.name == "nt" and base and Path(base).is_absolute():
        path = Path(base) / "Microsoft/WindowsApps/winget.exe"
        if path.exists():
            return path
    return None


def _target(ws, path):
    if not isinstance(path, str) or not path.strip() or any(ord(c) < 32 for c in path):
        raise ValueError("Ein konkreter Projektpfad ist erforderlich.")
    raw = Path(path)
    if raw.anchor or ".." in raw.parts or any(c in path for c in "*?:"):
        raise ValueError("Nur relative Projektpfade ohne Platzhalter.")
    target = ws.cwd
    for part in raw.parts:
        if part.rstrip(" .") != part:
            raise ValueError("Mehrdeutiger Windows-Pfad.")
        target /= part
        attr = getattr(target.lstat(), "st_file_attributes", 0)
        if (target.is_symlink() or attr & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or os.path.ismount(target) or part.lower() == ".git" or security.is_sensitive(target)):
            raise ValueError("Links, Laufwerke, Git-Daten und sensible Pfade sind geschützt.")
    if target == ws.cwd or not target.resolve(strict=True).is_relative_to(ws.cwd):
        raise ValueError("Projektwurzel oder externer Pfad.")
    info = target.stat()
    if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
        raise ValueError("Nur Dateien oder Ordner.")
    return target, (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def preview(ws, name, args):
    if name == "trash_path":
        path, signature = _target(ws, **args)
        detail = "Ordner mit gesamtem Inhalt" if path.is_dir() else f"Datei · {signature[2]} Bytes"
        return "In den Papierkorb verschieben", f"{path}\n{detail}", signature
    exe = winget()
    if not exe:
        raise ValueError("WinGet fehlt. Windows App Installer prüfen.")
    action, package = args.get("action"), args.get("package")
    labels = {"search": "Suchen", "install": "Installieren", "uninstall": "Deinstallieren", "list": "Prüfen"}
    if action not in labels or not isinstance(package, str) or not re.fullmatch(
            r"[\w][\w .+\-]{0,119}" if action == "search" else r"[A-Za-z0-9][A-Za-z0-9._+\-]{0,119}", package):
        raise ValueError("Suchbegriff oder exakte WinGet-ID erforderlich.")
    detail = f"{exe}\nQuelle winget · {package}"
    if action in ("install", "uninstall"):
        detail += "\nDas Paket kann Programme ausführen und Administratorrechte anfordern."
    return "WinGet · " + labels[action], detail, exe


def _run(exe, action, package):
    selector = ["--query", package] if action == "search" else ["--id", package, "--exact"]
    proc = subprocess.run([str(exe), action, *selector, "--source", "winget", "--disable-interactivity"],
                          stdin=subprocess.DEVNULL, capture_output=True, timeout=600,
                          encoding="utf-8", errors="replace",
                          env={k: v for k, v in os.environ.items() if k != "DGKN_HA_TOKEN"})
    return proc.returncode & 0xFFFFFFFF, (proc.stdout + proc.stderr).strip()[-5000:]


def execute(ws, name, args, expected):
    if not ws.trusted or preview(ws, name, args)[2] != expected:
        raise ValueError("Ziel hat sich seit der Vorschau geändert.")
    if name == "trash_path":
        from send2trash import send2trash
        path = ws.cwd / args["path"]
        send2trash(str(path))
        if os.path.lexists(path):
            raise RuntimeError("Pfad weiterhin vorhanden.")
        return f"In Papierkorb verschoben · {path}"
    action, package = args["action"], args["package"]
    if action == "search":
        code, output = _run(expected, action, package)
        return output if not code else f"ERROR: Suche 0x{code:08X} · {output}"
    code, output = _run(expected, "list", package)
    if code not in (0, NO_MATCH):
        return f"ERROR: WinGet-Prüfung 0x{code:08X} · {output}"
    present = code == 0
    if action == "list" or present == (action == "install"):
        return f"{package} · {'installiert' if present else 'nicht installiert'}\n{output}"
    code, output = _run(expected, action, package)
    if code:
        return f"ERROR: WinGet {action} 0x{code:08X} · {output}"
    code, state = _run(expected, "list", package)
    if code != (0 if action == "install" else NO_MATCH):
        return f"ERROR: Endzustand unbestätigt · {package} · {state}"
    return f"Geprüft · {package} · {'installiert' if action == 'install' else 'deinstalliert'}"
