"""Sitzungen speichern und fortsetzen.

Nach jeder Runde wird der komplette Gesprächsverlauf (inkl. Tool-Aufrufen und, falls der Kontext voll war,
der Zusammenfassung aus agent.compact) pro Arbeitsordner gespeichert. Beim nächsten Start bietet DGKN an,
genau dort weiterzumachen – wie `claude --continue`.

Eine Datei pro Arbeitsordner unter ~/.dgkn/sessions/<hash>.json. Der Hash kommt aus dem normierten Pfad,
sodass derselbe Ordner dieselbe Sitzung findet.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from . import security
from .config import SESSIONS_DIR, VERSION
from .context_view import kept_results, retained_message
from .report import TaskReport

SCHEMA = 2            # Format-Version der Sitzungsdatei
MAX_MESSAGES = 400    # mehr wird nicht gespeichert (Älteres nach dem System-Prompt wird abgeschnitten)


def _key(cwd: Path) -> str:
    norm = os.path.normcase(os.path.abspath(str(cwd))).rstrip("\\/")
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()[:16]


def path_for(cwd: Path) -> Path:
    return SESSIONS_DIR / f"{_key(cwd)}.json"


def _title(messages: list[dict]) -> str:
    for m in messages:
        if m.get("role") == "user":
            txt = (m.get("content") or "").strip().partition("\n")[0]
            txt = txt.lstrip("[").strip()
            if txt and not txt.startswith(("Zusammenfassung", "[Zusammenfassung", "Ich habe selbst")):
                return txt[:80]
    return "(ohne Titel)"


def has_content(messages: list[dict]) -> bool:
    return any(m.get("role") in ("user", "assistant") and (m.get("content") or m.get("tool_calls"))
              for m in messages[1:])


def _atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def _project_path(cwd, create=False):
    folder = cwd.resolve()
    for part in (".dgkn", "session"):
        folder /= part
        if folder.is_symlink() or folder.resolve() != folder:
            raise ValueError("Verlinkter Sitzungsordner")
        if create:
            folder.mkdir(mode=0o700, exist_ok=True)
    path = folder / "state.json"
    if path.is_symlink() or path.resolve() != path:
        raise ValueError("Verlinkte Sitzungsdatei")
    if path.exists():
        if not path.is_file() or path.stat().st_size > 65536:
            raise ValueError("Unbekannte Sitzungsdatei")
        old = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(old, dict) or old.get("format") != "dgkn-local/1":
            raise ValueError("Fremde Sitzungsdatei")
    if create:
        ignore = folder / ".gitignore"
        if ignore.is_symlink() or ignore.resolve() != ignore:
            raise ValueError("Verlinkte .gitignore")
        if ignore.exists():
            if not ignore.is_file() or ignore.stat().st_size > 512 or ignore.read_bytes().strip() != b"*":
                raise ValueError("Abweichende .gitignore im Sitzungsordner")
        else:
            with ignore.open("x", encoding="utf-8") as stream:
                stream.write("*\n")
    return path


def project_state(cwd, data, report):
    paths = []
    for change in (report.changes if report else []):
        path = Path(change["path"])
        if (not path.anchor and ".." not in path.parts and len(str(path)) <= 240
                and not any(p.startswith(".") or security.is_sensitive(Path(p)) for p in path.parts)):
            paths.append(path.as_posix())
    state = {k: data[k] for k in ("checkpoint", "saved", "status", "turns", "num_ctx")}
    state.update(format="dgkn-local/1", context_used=data["stats"].get("ctx_used", 0),
                 changed_files=list(dict.fromkeys(paths))[:40],
                 verification=report.summary() if report else None,
                 has_next_step=bool(data["next_step"]), resume="/resume")
    _atomic(_project_path(cwd, create=True), state)


def describe(meta):
    state = {"running": "Unterbrochen oder noch aktiv", "paused": "Pausiert",
             "error": "Fehler", "stopped": "Angehalten", "ready": "Bereit"}.get(meta.get("status"), "Gespeichert")
    used = meta.get("stats", {}).get("ctx_used", 0)
    lines = [f"{state} · Kontext {used} / {meta.get('num_ctx', '?')}"]
    if meta.get("goal"):
        lines.append("Letzter Auftrag: " + meta["goal"])
    if meta.get("report"):
        report = TaskReport(**meta["report"])
        lines.append(report.summary())
        if report.changes:
            lines.append("Zuletzt bearbeitet: " + ", ".join(
                str(c["path"])[:100] for c in report.changes[-3:]))
    if meta.get("project_warning"):
        lines.append(meta["project_warning"])
    if meta.get("next_step"):
        lines.append("Weiter mit: " + meta["next_step"])
    elif meta.get("status") in ("running", "stopped", "error"):
        lines.append("Dateien und laufende Prozesse vor erneutem Ausführen prüfen.")
    return "\n".join(lines)


@dataclass(frozen=True)
class SaveResult:
    saved: bool = True
    warning: str = ""


def save(cwd: Path, model: str, effort: str, messages: list[dict], stats, num_ctx: int, *,
         report: TaskReport | None = None, status="ready", goal="", next_step="",
         project=False) -> SaveResult:
    """Private Sitzung zuerst sichern. Der Projektindex ist rein informativ."""
    try:
        if not has_content(messages):
            return SaveResult()
        msgs = messages
        if len(msgs) > MAX_MESSAGES:
            start = len(msgs) - MAX_MESSAGES + 1
            kept = kept_results(msgs[1:start])
            if kept:
                kept.extend(kept_results(msgs[start:start + 1]))
                retained = retained_message("[Beibehaltene Werkzeugauszüge]", kept)
                msgs = [msgs[0], retained] + msgs[start + 1:]
            else:
                msgs = [msgs[0]] + msgs[start:]
        # Never resume in the middle of a tool exchange after trimming.
        while len(msgs) > 1 and msgs[1]["role"] == "tool":
            msgs = [msgs[0]] + msgs[2:]
        data = {
            "schema": SCHEMA,
            "checkpoint": uuid.uuid4().hex,
            "status": status, "goal": goal, "next_step": next_step,
            "app_version": VERSION,
            "cwd": str(cwd),
            "model": model,
            "effort": effort,
            "num_ctx": num_ctx,
            "saved": datetime.now().isoformat(timespec="seconds"),
            "title": _title(messages),
            "turns": sum(1 for m in messages if m.get("role") == "user"),
            "stats": asdict(stats) if hasattr(stats, "__dataclass_fields__") else {},
            "messages": msgs,
            "report": asdict(report) if report else None,
        }
        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
        _atomic(path_for(cwd), data)
    except (OSError, TypeError, ValueError) as exc:
        return SaveResult(False, f"Sitzung konnte nicht gespeichert werden: {exc}")
    if project:
        try:
            project_state(cwd, data, report)
        except (OSError, ValueError, RuntimeError) as exc:
            return SaveResult(True, f"Privat gesichert. Projekt-JSON nicht aktualisiert: {exc}")
    return SaveResult()


def peek(cwd: Path) -> dict | None:
    """Private Sitzung laden. Der Projektindex darf nur den Stand bestätigen."""
    try:
        data = json.loads(path_for(cwd).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (not isinstance(data, dict) or data.get("schema") != SCHEMA or data.get("cwd") != str(cwd)
            or not isinstance(data.get("messages"), list) or not data["messages"]
            or not isinstance(data.get("stats", {}), dict)
            or not all(isinstance(m, dict) and m.get("role") in ("system", "user", "assistant", "tool")
                       and isinstance(m.get("content") or "", str) for m in data["messages"])):
        return None
    if not has_content(data["messages"]):
        return None
    if data.get("checkpoint"):
        try:
            path = _project_path(cwd)
            if path.exists():
                index = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(index, dict) or index.get("checkpoint") != data["checkpoint"]:
                    data["project_warning"] = "Projekt-JSON weicht ab. Prüfe den aktuellen Dateistand."
        except (OSError, ValueError, RuntimeError):
            data["project_warning"] = "Projekt-JSON nicht lesbar. Verwende den privaten Stand."
    return data


def load(cwd: Path) -> dict | None:
    return peek(cwd)


def delete(cwd: Path) -> bool:
    try:
        _project_path(cwd).unlink(missing_ok=True)
    except (OSError, ValueError, RuntimeError):
        pass
    try:
        handover_path(cwd).unlink(missing_ok=True)
        path_for(cwd).unlink()
        return True
    except OSError:
        return False


def handover_path(cwd):
    return SESSIONS_DIR / (_key(cwd) + ".handover.json")


def handover(app):
    """Preserve the previous goal even if compaction or the next request fails."""
    root = app.ws.cwd
    report = app.agent.report
    summary = report.summary() if report else "Tests offen"
    files = list(dict.fromkeys(c["path"] for c in report.changes))[:40] if report else []
    data = {"format":"dgkn-handover/1", "saved":datetime.now().isoformat(timespec="seconds"),
            "goal":app.last_goal, "model":app.cfg.get("model"), "files":files,
            "verification":summary, "status":app.session_status,
            "next":app.next_step or ("Diff und Testergebnis prüfen." if "Testlauf bestanden" in summary
                                      else "Dateistand prüfen und ausstehende Tests klären.")}
    SESSIONS_DIR.mkdir(parents=True, mode=0o700, exist_ok=True)
    _atomic(handover_path(root), data)
    return data


def handover_text(root):
    path = handover_path(root)
    if not path.exists():
        return "Noch keine Kontextübergabe."
    if path.is_symlink() or path.stat().st_size > 65536:
        raise ValueError("Ungültige Übergabedatei.")
    data = json.loads(path.read_text(encoding="utf-8"))
    return (f"{data['saved']} · {data['model']} · {data['status']}\nZiel · {data['goal']}\n"
            f"Dateien · {', '.join(data['files']) or '–'}\n{data['verification']}\nWeiter · {data['next']}")
