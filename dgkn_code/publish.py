"""Explicit, separately approved Git operations for the current GitHub origin."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
import re
import subprocess
import tempfile

from . import connectors, project, security

ACTIONS = ("branch", "commit", "push", "pr-create")


@dataclass(frozen=True)
class Plan:
    command: tuple[str, ...]
    title: str
    preview: str
    head: str
    remote: str


def branch_name(text):
    if (not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._/-]{0,150}", text)
            or ".." in text or "//" in text or text.endswith(("/", ".", ".lock"))):
        raise ValueError("Ungültiger Branchname.")
    return text


def execute(root, argv, timeout=30):
    try:
        proc = subprocess.run(argv, cwd=root, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ValueError("Git-Zeitlimit. Aktuellen Stand vor Wiederholung prüfen.") from None
    if proc.returncode:
        raise ValueError("Git-Aktion fehlgeschlagen. Prüfe Status, Berechtigungen und Branch im Terminal.")
    return proc.stdout.decode("utf-8", "replace").strip()


def plan(root, argument):
    action, _, value = argument.strip().partition(" ")
    if len(value) > 500 or any(ord(c) < 32 for c in value):
        raise ValueError("Kurzen, einzeiligen Text verwenden.")
    git = connectors.executable("git", root)
    if not git:
        raise ValueError("Git fehlt.")

    def read(*args):
        return execute(root, [git, "--no-pager", *args])

    if read("rev-parse", "--show-prefix"):
        raise ValueError("Git-Schreibaktionen im Projektstamm starten.")
    url = read("remote", "get-url", "--push", "--all", "origin")
    provider, repo = connectors.parse_origin(url)
    if (provider != connectors.GITHUB or read("config", "--local", "--get-all", "remote.origin.url") != url
            or read("remote", "get-url", "--all", "origin") != url):
        raise ValueError("GitHub-origin und Push-Ziel müssen übereinstimmen.")
    head = read("rev-parse", "--verify", "HEAD")
    current = branch_name(read("branch", "--show-current"))
    target = f"github.com/{repo} · {current} · {head[:12]}"
    if action == "branch":
        command = (git, "switch", "-c", branch_name(value))
        detail = "Neuen lokalen Branch erstellen und wechseln."
    elif action == "commit" and value:
        command = (git, "commit", "-m", value)
        detail = project.git_diff(root, True)
        if len(detail) > 16000:
            raise ValueError("Diff zu groß. Bitte weniger Änderungen vormerken.")
    elif action == "push" and not value:
        command = (git, "push", "--no-follow-tags", url, f"{head}:refs/heads/{current}")
        remote = read("ls-remote", "--heads", url, f"refs/heads/{current}")
        base = remote.split()[0] if remote else ""
        if base:
            read("merge-base", "--is-ancestor", base, head)
            if base == head:
                raise ValueError("Branch ist bereits aktuell.")
        detail = ("Remote-Stand: " + (base or "neuer Branch") + "\n" +
                  read("log", "--oneline", "-20", f"{base}..{head}" if base else head))
    elif action == "pr-create":
        base, _, title = value.partition(" ")
        gh = connectors.executable("gh", root)
        if not gh or not title or branch_name(base) == current:
            raise ValueError("gh und /github pr-create BASIS Titel erforderlich.")
        remote = read("ls-remote", "--heads", url, f"refs/heads/{current}")
        if not remote or remote.split()[0] != head:
            raise ValueError("Branch zuerst mit /github push veröffentlichen.")
        command = (gh, "pr", "create", "--repo", f"github.com/{repo}", "--base", base,
                   "--head", current, "--title", title, "--body", title)
        detail = f"{current} → {base}\nTitel und Beschreibung: {title}"
    else:
        raise ValueError("/github branch NAME | commit TEXT | push | pr-create BASIS TITEL")
    return Plan(command, f"{action} · {target}", detail, head, url)


async def approve(ws, ui, argument):
    root = ws.cwd
    if not ws.trusted:
        raise ValueError("Projekt nicht vertraut.")
    expected = await asyncio.to_thread(plan, root, argument)
    preview = subprocess.list2cmdline(expected.command) + "\n\n" + expected.preview
    decision = security.Decision(allowed=False, danger=True, reasons=[
        "Git-Schreibaktion. Git-Hooks können ausgeführt werden. Push und PR veröffentlichen Daten."])
    if await ui.ask_permission("publish", {}, expected.title, preview, decision) != "yes":
        return "Abgebrochen."
    if not ws.trusted or root != ws.cwd or await asyncio.to_thread(plan, root, argument) != expected:
        raise ValueError("Stand oder Ziel seit der Vorschau geändert.")
    security.audit("github_write", action=argument.split()[0], cwd=str(root), head=expected.head)
    with tempfile.TemporaryDirectory(prefix="dgkn-publish-") as directory:
        cwd = directory if argument.startswith("pr-create ") else root
        result = await asyncio.to_thread(execute, cwd, expected.command, 120)
    return expected.title + " · erfolgreich\n" + connectors.clean(result, 1500)
