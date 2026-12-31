"""Sicherheitsregeln: Ordner-Vertrauen, Projektgrenze, Geheimnisse, riskante Befehle, Audit-Log.

Grundsätze
- Ohne Vertrauen in den Arbeitsordner führt der Agent KEIN Tool aus und lädt keine Projektdateien.
- Lesen innerhalb des vertrauten Ordners ist frei; alles außerhalb braucht eine Bestätigung.
- Schreiben, Shell und Web brauchen eine Bestätigung (außer im YOLO-Modus).
- Manche Aktionen werden IMMER abgefragt, auch im YOLO-Modus und trotz "Immer erlauben":
  Geheimnis-Dateien, Schreiben außerhalb des Ordners, riskante Shell-Befehle, lokale Netzadressen.
"""
from __future__ import annotations

import fnmatch
import ipaddress
import json
import os
import re
import socket
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from .config import CONFIG_DIR
from .skills import SKILLS_DIR

TRUST_FILE = CONFIG_DIR / "trusted.json"
LOG_DIR = CONFIG_DIR / "logs"

READ_TOOLS = {"read_file", "list_dir", "glob", "grep"}
WRITE_TOOLS = {"write_file", "edit_file"}


# ====================================================================== Ordner-Vertrauen

def _norm(p: Path | str) -> str:
    return os.path.normcase(os.path.abspath(str(p))).rstrip("\\/")


def _load_trusted() -> list[str]:
    try:
        data = json.loads(TRUST_FILE.read_text(encoding="utf-8"))
        return [str(x) for x in data if isinstance(x, str)]
    except (OSError, ValueError):
        return []


def is_trusted(path: Path) -> bool:
    """True, wenn der Ordner selbst oder ein übergeordneter Ordner dauerhaft vertraut ist."""
    target = _norm(path)
    for t in _load_trusted():
        nt = _norm(t)
        if target == nt or target.startswith(nt + os.sep):
            return True
    return False


def trusted_list() -> list[str]:
    return _load_trusted()


def add_trusted(path: Path) -> None:
    items = _load_trusted()
    if _norm(path) not in {_norm(x) for x in items}:
        items.append(str(path))
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    TRUST_FILE.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")


def remove_trusted(path: Path) -> bool:
    items = _load_trusted()
    keep = [x for x in items if _norm(x) != _norm(path)]
    if len(keep) == len(items):
        return False
    TRUST_FILE.write_text(json.dumps(keep, indent=2, ensure_ascii=False), encoding="utf-8")
    return True


def folder_warnings(path: Path) -> list[str]:
    """Warnungen für besonders heikle Arbeitsordner."""
    p = _norm(path)
    home = _norm(Path.home())
    warn = []
    if p == home:
        warn.append("Das ist dein kompletter Benutzerordner: Der Agent könnte Dokumente, Downloads, "
                    "Browser-Daten usw. lesen. Besser einen konkreten Projektordner öffnen.")
    elif home.startswith(p + os.sep) or p == _norm(Path(path).anchor):
        warn.append("Das ist ein Laufwerks- oder Oberordner deines Benutzerordners – sehr weitreichender Zugriff.")
    sysdirs = [os.environ.get(k, "") for k in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData")]
    for s in filter(None, sysdirs):
        if p == _norm(s) or p.startswith(_norm(s) + os.sep):
            warn.append(f"Systemordner ({s}) – Änderungen hier können Windows oder Programme beschädigen.")
    for part in Path(path).parts:
        if part.lower() in (".ssh", ".gnupg", ".aws"):
            warn.append("Dieser Ordner enthält typischerweise Zugangsschlüssel.")
            break
    return warn


# ====================================================================== Geheimnisse

SENSITIVE_DIRS = {".ssh", ".gnupg", ".aws", ".azure", ".kube", ".docker", ".config/gcloud", "gcloud"}
SENSITIVE_PATTERNS = [
    ".env", ".env.*", "*.env", "*.pem", "*.key", "*.pfx", "*.p12", "*.jks", "*.keystore", "*.kdbx",
    "id_rsa*", "id_dsa*", "id_ecdsa*", "id_ed25519*", ".netrc", "_netrc", ".npmrc", ".pypirc",
    ".git-credentials", "credentials", "credentials.json", "*credentials*.json", "secrets.*",
    "*secret*.json", "service-account*.json", "wallet.dat", "login data", "cookies", "*.ovpn",
    "*.dgknvault", "token.json", "auth.json", ".htpasswd",
]
NOT_SENSITIVE = [".env.example", ".env.sample", ".env.template", ".env.dist", "*.pub"]


def is_sensitive(path: Path) -> bool:
    name = path.name.lower()
    if any(fnmatch.fnmatch(name, pat) for pat in NOT_SENSITIVE):
        return False
    if any(fnmatch.fnmatch(name, pat) for pat in SENSITIVE_PATTERNS):
        return True
    parts = {p.lower() for p in path.parts}
    return bool(parts & SENSITIVE_DIRS)


def inside(root: Path, path: Path) -> bool:
    r, p = _norm(root), _norm(path)
    return p == r or p.startswith(r + os.sep)


# ====================================================================== Riskante Shell-Befehle

RISKY_COMMANDS: list[tuple[str, str]] = [
    (r"\brm\s+(-\w*r\w*f|-\w*f\w*r|-r\s+-f|-f\s+-r|--recursive)", "rekursives Löschen (rm -rf)"),
    (r"\b(Remove-Item|ri|rm|del|erase|rd|rmdir)\b[^\n|;]*-(Recurse|r)\b", "rekursives Löschen (Remove-Item -Recurse)"),
    (r"\b(rd|rmdir)\b[^\n]*\s/s\b", "rekursives Löschen (rd /s)"),
    (r"\b(del|erase)\b[^\n]*\s/[sqf]\b", "Massenlöschen (del /s /q)"),
    (r"\b(format|Format-Volume|Clear-Disk|Initialize-Disk|diskpart|mkfs\w*)\b", "Datenträger formatieren/partitionieren"),
    (r"\bdd\s+if=", "Rohdaten auf Datenträger schreiben (dd)"),
    (r"\bcipher\s+/w", "freien Speicher überschreiben (cipher /w)"),
    (r"\b(shutdown|Restart-Computer|Stop-Computer|reboot|poweroff)\b", "Rechner herunterfahren/neu starten"),
    (r"\breg(\.exe)?\s+(delete|add|import)\b|\b(Remove|Set|New)-ItemProperty\b|HKLM:|HKCU:", "Registry ändern"),
    (r"\bbcdedit\b|\bvssadmin\b|\bwbadmin\b", "Boot-/Sicherungskonfiguration ändern"),
    (r"\bSet-ExecutionPolicy\b|\bSet-MpPreference\b|\bAdd-MpPreference\b|\bnetsh\s+advfirewall\b",
     "Sicherheitseinstellungen ändern"),
    (r"\b(takeown|icacls|cacls)\b", "Dateiberechtigungen ändern"),
    (r"\bnet\s+(user|localgroup)\b|\b(New|Remove|Set)-LocalUser\b", "Benutzerkonten ändern"),
    (r"\b(sc(\.exe)?\s+(delete|config|stop)|Stop-Service|Set-Service|Remove-Service)\b", "Windows-Dienste ändern"),
    (r"\b(Stop-Process|taskkill|kill\s+-9|pkill|killall)\b", "Prozesse beenden"),
    (r"\bgit\s+push\b[^\n]*(--force|-f\b|--mirror|--delete)", "Git Force-Push / Remote-Löschung"),
    (r"\bgit\s+(reset\s+--hard|clean\s+-\w*[fdx]|checkout\s+--\s|branch\s+-D|stash\s+(drop|clear))",
     "lokale Git-Änderungen verwerfen"),
    (r"(iwr|irm|curl|wget|Invoke-WebRequest|Invoke-RestMethod|DownloadString)[^\n]*\|\s*(iex|Invoke-Expression|sh|bash|python|pwsh|powershell)\b",
     "Code aus dem Internet direkt ausführen"),
    (r"\b(Invoke-Expression|iex)\b|-EncodedCommand\b|\s-enc\s|FromBase64String", "verschleierte/dynamische Ausführung"),
    (r"\b(npm|pnpm|yarn)\s+publish\b|\btwine\s+upload\b|\bdocker\s+push\b|\bgh\s+(release|repo\s+delete)",
     "etwas veröffentlichen"),
    (r"\bsetx\b|\[Environment\]::SetEnvironmentVariable", "dauerhafte Umgebungsvariablen ändern"),
    (r"\bschtasks\b|\bRegister-ScheduledTask\b|\bcrontab\b", "geplante Aufgaben anlegen"),
    (r">\s*[A-Za-z]:\\(Windows|Program)", "in Systemordner schreiben"),
    (r"(\.ssh|\.aws|\.gnupg|id_rsa|id_ed25519|\.env\b|credentials)", "greift auf Zugangsdaten zu"),
]


def risky_command(cmd: str) -> list[str]:
    reasons = []
    for rx, why in RISKY_COMMANDS:
        if re.search(rx, cmd, re.IGNORECASE) and why not in reasons:
            reasons.append(why)
    return reasons


# ====================================================================== Web

def url_risks(url: str) -> tuple[str, list[str]]:
    """(Domain, Risiken)"""
    try:
        u = urlparse(url)
    except ValueError:
        return "", ["ungültige URL"]
    host = (u.hostname or "").lower()
    risks = []
    if u.scheme not in ("http", "https"):
        risks.append("nur http/https erlaubt")
    if u.scheme == "http":
        risks.append("unverschlüsselt (http)")
    if host in ("localhost",) or host.endswith(".local") or host.endswith(".localhost"):
        risks.append("lokale Adresse (Router, Server, Dienste in deinem Netz)")
    else:
        try:
            ips = {ai[4][0] for ai in socket.getaddrinfo(host, None)} if host else set()
        except OSError:
            ips = set()
        for ip in ips:
            try:
                a = ipaddress.ip_address(ip.split("%")[0])
            except ValueError:
                continue
            if a.is_private or a.is_loopback or a.is_link_local or a.is_reserved:
                risks.append(f"zeigt auf eine private/lokale IP ({ip})")
                break
    if u.username or u.password:
        risks.append("URL enthält Zugangsdaten")
    return host, risks


# ====================================================================== Entscheidung

@dataclass
class Decision:
    allowed: bool = True            # ohne Nachfrage erlaubt
    blocked: str = ""               # hart verboten (Grund)
    danger: bool = False            # rote Warnung, immer nachfragen
    reasons: list[str] = field(default_factory=list)
    always_key: str | None = None   # Schlüssel für "Immer erlauben"; None = nicht anbieten


@dataclass
class Policy:
    """Sitzungsbezogene Freigaben."""
    always: set[str] = field(default_factory=set)

    def assess(self, ws, name: str, args: dict, cfg: dict) -> Decision:
        yolo = bool(cfg.get("auto_approve"))
        d = Decision()

        if not getattr(ws, "trusted", False):
            return Decision(allowed=False, blocked="Der Arbeitsordner ist nicht vertraut.")

        if name in ("windows_package", "trash_path"):
            return Decision(allowed=False, danger=True)

        if name in ("scan_devices", "control_device", "screen_view", "camera_view", "desktop_click", "desktop_key"):
            return Decision(allowed=False, danger=name != "scan_devices")

        if name in READ_TOOLS or name in WRITE_TOOLS:
            raw = args.get("path") or ""
            try:
                path = ws.resolve(raw)
            except Exception:
                return Decision(allowed=False, blocked=f"Ungültiger Pfad: {raw}")
            is_in = inside(ws.cwd, path)
            # Installierte Skills dürfen gelesen (nicht geschrieben) werden – sie verweisen auf eigene Dateien
            if name in READ_TOOLS and not is_in and inside(SKILLS_DIR, path):
                is_in = True
            secret = is_sensitive(path)
            if not is_in:
                d.reasons.append(f"außerhalb des Projektordners: {path}")
            if secret:
                d.reasons.append("Datei/Ordner kann Zugangsdaten oder Schlüssel enthalten")
            if name in READ_TOOLS:
                if secret:
                    d.allowed, d.danger = False, True
                elif not is_in:
                    key = f"read-outside:{_norm(path if path.is_dir() else path.parent)}"
                    d.allowed = key in self.always
                    d.always_key = key
                return d
            # Schreiben
            if secret or not is_in:
                d.allowed, d.danger = False, True
                return d
            d.always_key = name
            d.allowed = yolo or name in self.always
            return d

        if name == "run_shell":
            cmd = args.get("command", "")
            risky = risky_command(cmd)
            d.reasons.append("Shell-Befehle können auch außerhalb des Projektordners wirken")
            if risky:
                d.reasons = [f"riskant: {r}" for r in risky] + d.reasons
                d.allowed, d.danger = False, True
                return d
            d.always_key = "run_shell"
            d.allowed = yolo or "run_shell" in self.always
            return d

        if name == "fetch_url":
            host, risks = url_risks(args.get("url", ""))
            if "nur http/https erlaubt" in risks or "ungültige URL" in risks:
                return Decision(allowed=False, blocked="; ".join(risks))
            d.reasons = [f"Webzugriff auf {host}"] + risks
            if any("lokal" in r or "privat" in r or "Zugangsdaten" in r for r in risks):
                d.allowed, d.danger = False, True
                return d
            d.always_key = f"fetch:{host}"
            d.allowed = yolo or d.always_key in self.always
            return d

        return Decision(allowed=False, blocked=f"Unbekanntes Tool {name}")


# ====================================================================== Audit-Log

def audit(event: str, **data) -> None:
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        rec = {"time": datetime.now().isoformat(timespec="seconds"), "event": event}
        for k, v in data.items():
            if isinstance(v, str) and len(v) > 2000:
                v = v[:2000] + "…"
            rec[k] = v
        with (LOG_DIR / f"audit-{datetime.now():%Y-%m-%d}.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
    except Exception:
        pass
