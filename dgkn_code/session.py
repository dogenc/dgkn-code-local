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
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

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
            txt = (m.get("content") or "").strip().splitlines()[0] if m.get("content") else ""
            txt = txt.lstrip("[").strip()
            if txt and not txt.startswith(("Zusammenfassung", "[Zusammenfassung", "Ich habe selbst")):
                return txt[:80]
    return "(ohne Titel)"


def has_content(messages: list[dict]) -> bool:
    return any(m.get("role") in ("user", "assistant") and (m.get("content") or m.get("tool_calls"))
              for m in messages[1:])


def save(cwd: Path, model: str, effort: str, messages: list[dict], stats, num_ctx: int, *,
         report: TaskReport | None = None) -> None:
    """Speichert die aktuelle Sitzung für den Ordner. Fehler werden still verschluckt (nie die App stören)."""
    try:
        if not has_content(messages):
            return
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
        data = {
            "schema": SCHEMA,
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
        tmp = path_for(cwd).with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path_for(cwd))
    except (OSError, TypeError, ValueError):
        pass


def peek(cwd: Path) -> dict | None:
    """Metadaten der gespeicherten Sitzung (ohne die großen messages) oder None."""
    try:
        data = json.loads(path_for(cwd).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if data.get("schema") != SCHEMA or not data.get("messages"):
        return None
    if not has_content(data["messages"]):
        return None
    return data


def load(cwd: Path) -> dict | None:
    return peek(cwd)


def delete(cwd: Path) -> bool:
    try:
        path_for(cwd).unlink()
        return True
    except OSError:
        return False
