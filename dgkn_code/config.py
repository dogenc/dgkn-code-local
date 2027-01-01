"""Persistente Einstellungen unter ~/.dgkn/"""
from __future__ import annotations

import json
from pathlib import Path

VERSION = "3.0.0"
APP_NAME = "dgkn Code"

CONFIG_DIR = Path.home() / ".dgkn"
CONFIG_FILE = CONFIG_DIR / "config.json"
HISTORY_FILE = CONFIG_DIR / "history.txt"
SESSIONS_DIR = CONFIG_DIR / "sessions"

DEFAULTS: dict = {
    "host": "http://localhost:11434",
    "model": "",
    # Qwen3.x-Empfehlung für Coding mit Thinking (temp 0.6 / top_p 0.95 / top_k 20, KEIN repeat_penalty:
    # der bestraft wiederkehrende Tokens wie Einrückung, Klammern, Variablennamen -> Code-Fehler)
    "temperature": 0.6,
    "top_p": 0.95,
    "top_k": 20,
    "num_ctx": 16384,
    "ctx_start": 16384,           # Kontext bei jedem Start (8 GB VRAM: klein = alles auf der GPU = schnell)
    "repeat_penalty": 1.0,
    "think": True,
    "auto_approve": False,
    "continuous": True,
    "max_steps": 40,
    "shell_timeout": 120,
    "max_tool_output": 12000,
    "keep_alive": "30m",
    "auto_ctx": False,            # Auto-Kontext nur auf Klick „Auto“, nie automatisch hochsetzen
    "dashboard": True,
    "effort": "medium",
    "think_budget": 6000,
    "loop_guard": True,
    "skill_discovery": True,
    "skills_default_off": True,   # beim Start sind alle Skills aus; Einschalten gilt nur für die Sitzung
    "nl_commands": True,
    "intro": True,                # Matrix-Regen-Intro beim Start (Taste/Klick überspringt)
    "think_view": "offen",        # offen = Gedanken bleiben aufgeklappt · auto = nach dem Denken zuklappen
    "auto_check": True,           # Syntax-Prüfung nach write_file/edit_file (.py .json .toml .yaml .js)
    "read_before_edit": True,     # Dateien erst lesen, dann ändern (verhindert Raten/Überschreiben)
}

THINK_VIEWS = ("offen", "auto")

# /effort – wie gründlich der Agent arbeitet.
# think:        Thinking an/aus (Modelle mit nur an/aus, z.B. Qwen3, DeepSeek-R1)
# think_level:  für Modelle mit Stufen (gpt-oss: low/medium/high)
# think_budget: max. Denk-Tokens pro Schritt, danach wird das Modell zum Handeln angestoßen (0 = aus)
# max_steps:    max. Tool-Runden pro Aufgabe
EFFORTS: dict[str, dict] = {
    "low": {"think": False, "think_level": "low", "think_budget": 1500, "max_steps": 20,
            "desc": "schnell & direkt, kein/kurzes Denken, wenig Prüfen"},
    "medium": {"think": True, "think_level": "medium", "think_budget": 6000, "max_steps": 40,
               "desc": "Standard: denkt kurz nach, prüft wenn sinnvoll"},
    "high": {"think": True, "think_level": "high", "think_budget": 10000, "max_steps": 80,
             "desc": "plant zuerst, liest gründlich, testet jede Änderung"},
    "max": {"think": True, "think_level": "high", "think_budget": 20000, "max_steps": 150,
            "desc": "maximal gründlich: Plan, Ursachenanalyse, Selbst-Review am Ende"},
}

EFFORT_PROMPTS: dict[str, str] = {
    "low": """
# Effort: LOW
Work fast and direct. Explore only what you need, skip optional verification, keep answers short.
Think briefly, then act.""",
    "medium": "",
    "high": """
# Effort: HIGH
- Before changing code, state a short plan (2-5 bullet points).
- Read the relevant files completely before editing them. Check how the code is used (grep for callers).
- After every change, verify it: run the tests/build or at least re-read the edited part.
- If something fails twice, stop retrying. Re-read the error, find the root cause, then try a different approach.""",
    "max": """
# Effort: MAX
- Start with an explicit numbered plan. Investigate before acting: read all relevant files and callers.
- For bugs: reproduce first, form a hypothesis, prove the root cause, then fix. Never guess-and-retry.
- Verify every change with tests/build. Add or update tests when it makes sense.
- Before your final answer, review all your changes once more for mistakes and edge cases, then summarize
  what you changed and how you verified it.""",
}

# Parameter, die per /set geändert werden dürfen, mit Typ
SETTABLE: dict[str, type] = {
    "temperature": float,
    "top_p": float,
    "top_k": int,
    "num_ctx": int,
    "ctx_start": int,
    "repeat_penalty": float,
    "max_steps": int,
    "shell_timeout": int,
    "max_tool_output": int,
    "keep_alive": str,
    "host": str,
    "think_budget": int,
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    try:
        cfg.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return cfg


def save(cfg: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def load_history() -> list[str]:
    try:
        return HISTORY_FILE.read_text(encoding="utf-8").splitlines()[-500:]
    except OSError:
        return []


def append_history(line: str) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with HISTORY_FILE.open("a", encoding="utf-8") as f:
        f.write(line.replace("\n", " ") + "\n")
