"""Private evidence, manual acceptance criteria and local workspace helpers."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import re
import time
import uuid

from . import config, connectors, drafts, history, maintenance, project, session, terminal, workbench

PACKAGES = {
    "node": "OpenJS.NodeJS.LTS",
    "git": "Git.Git",
    "python": "Python.Python.3.12",
    "cmake": "Kitware.CMake",
    "rustup": "Rustlang.Rustup",
    "soffice": "TheDocumentFoundation.LibreOffice",
    "ffmpeg": "Gyan.FFmpeg",
    "docker": "Docker.DockerDesktop",
    "go": "GoLang.Go",
    "adb": "Google.PlatformTools",
}


def evidence(root, cmd=None, state="", details=""):
    path = workbench.private(root) / "evidence.json"
    if path.is_symlink() or path.exists() and path.stat().st_size > 4_000_000:
        raise ValueError("Ungültiger Prüfspeicher.")
    entries = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    if not isinstance(entries, list):
        raise ValueError("Unbekannter Prüfspeicher.")
    if cmd:
        entries.append(
            dict(
                time=time.strftime("%Y-%m-%d %H:%M:%S"),
                action=cmd,
                state=state,
                details=terminal.plain(details)[-6000:],
            )
        )
        session._atomic(path, entries[-50:])
    return entries


def evidence_text(root, arg):
    events = evidence(root)
    if arg:
        if not arg.isdecimal() or not 1 <= int(arg) <= len(events):
            raise ValueError("Nummer aus /evidence angeben.")
        return json.dumps(events[int(arg) - 1], ensure_ascii=False, indent=2)
    return (
        "\n".join(f"{i} · {r['time']} · {r['action']} · {r['state']}" for i, r in enumerate(events, 1))
        or "Keine Prüfnachweise."
    )


def requirements(root, arg, items=None):
    if (
        not arg
        and not items
        and not (config.CONFIG_DIR / "workbench" / session._key(root) / "requirements.json").exists()
    ):
        return ""
    path = workbench.private(root) / "requirements.json"
    if path.is_symlink() or path.exists() and path.stat().st_size > 256000:
        raise ValueError("Ungültige Anforderungsliste.")
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    if items:
        if len(rows) + len(items) > 100:
            raise ValueError("Maximal 100 Kriterien pro Projekt.")
        rows.extend(dict(text=item, proof="", done=False) for item in items)
        session._atomic(path, rows)
    if arg:
        cmd, _, value = arg.partition(" ")
        if cmd == "add":
            if not value.strip() or len(value) > 600 or len(rows) >= 100:
                raise ValueError("Bis 100 Kriterien mit je 600 Zeichen.")
            rows.append(dict(text=value, proof="", done=False))
        elif cmd in ("accept", "reopen"):
            index, _, proof = value.partition(" ")
            if not index.isdecimal() or not 1 <= int(index) <= len(rows) or len(proof) > 400:
                raise ValueError("Nummer und höchstens 400 Zeichen angeben.")
            if cmd == "accept" and not proof.strip():
                raise ValueError("Prüfbeleg angeben.")
            rows[int(index) - 1].update(done=cmd == "accept", proof=proof)
        else:
            raise ValueError("/requirements add Text | accept ID Beleg | reopen ID")
        session._atomic(path, rows)
    return (
        (
            f"{sum(r['done'] for r in rows)}/{len(rows)} manuell bestätigt\n"
            + "\n".join(
                f"{i} · {'bestätigt' if r['done'] else 'offen'} · {r['text']} · {r['proof']}"
                for i, r in enumerate(rows, 1)
            )
        )
        if rows
        else ""
    )


async def environment(app, arg, consent):
    if not arg:
        names = (*PACKAGES, "cargo", "rustc", "npm", "g++", "cc", "ffprobe", "pyright-langserver", "chromium")
        return "\n".join(f"{n} · {connectors.executable(n, app.ws.cwd) or 'fehlt im PATH'}" for n in names)
    if not arg.startswith("install ") or arg[8:] not in PACKAGES:
        raise ValueError("/environment install " + "|".join(PACKAGES))
    args = {"action": "install", "package": PACKAGES[arg[8:]]}
    title, body, expected = maintenance.preview(app.ws, "windows_package", args)
    await consent(title + "\n" + body)
    return await asyncio.to_thread(maintenance.execute, app.ws, "windows_package", args, expected)


async def workspace(root, arg, consent):
    exe = connectors.executable("git", root)
    if not exe:
        raise ValueError("Git fehlt.")
    base = [exe, "-c", "core.hooksPath=" + str(workbench.private(root) / ("disabled-" + uuid.uuid4().hex))]
    if arg:
        if not re.fullmatch(r"new [A-Za-z0-9][A-Za-z0-9_-]{0,40}", arg):
            raise ValueError("/workspace new Name")
        name = arg[4:]
        target = root.parent / (root.name + "-" + name)
        if target.exists() or target.is_symlink():
            raise ValueError("Ziel bereits vorhanden.")
        await consent(
            f"Git-Worktree und Branch dgkn/{name} aus HEAD erstellen · {target}\nGit-Filter können laufen."
        )
        await connectors.capture(
            [*base, "worktree", "add", "-b", "dgkn/" + name, str(target), "HEAD"],
            root,
            "Worktree konnte nicht erstellt werden.",
        )
    return await connectors.capture([*base, "worktree", "list", "--porcelain"], root, "Kein Git-Repository.")


async def generate(app, cmd, arg, consent):
    root = app.ws.cwd
    if cmd == "/testgen":
        src, _, name = arg.partition(" ")
        if not name.endswith(".py") or not Path(name).name.startswith("test_"):
            raise ValueError("/testgen Modul.py test_modul.py")
        prompt = "Erzeuge pytest-Tests für normale und ungültige Eingaben. Nur Python-Code ohne Markdown."
        context = src + "\n" + project.read_file(root, src)
    else:
        name = arg or "README.md"
        if not name.lower().endswith(".md"):
            raise ValueError("Markdown-Ziel erforderlich.")
        prompt = "Erstelle eine präzise Projektdokumentation mit öffentlicher API, Nutzung und offenen Punkten. Nur Markdown."
        context = project.project_map(root)
        if name.lower().endswith("changelog.md"):
            prompt = "Dokumentiere nur belegte Änderungen als Markdown-Changelog."
            context = project.git_diff(root, False)
    path = root / name
    if Path(name).anchor or ".." in Path(name).parts or not project.allowed(Path(name)):
        raise ValueError("Projektpfad erforderlich.")
    history.check_path(root, path)
    if not path.parent.is_dir():
        raise ValueError("Zielordner fehlt.")
    before = drafts.snapshot(root, name) if path.exists() else None
    if before is not None:
        context += "\nBestehende Datei:\n" + before.decode("utf-8-sig")
        prompt += (
            " Bewahre vorhandene Inhalte und ergänze nur nötige Details. Gib die vollständige Datei aus."
        )
    result = await terminal.run(root, dict(app.cfg), "ask", prompt, stdin=context)
    text = result["answer"].strip()
    if text.startswith(("```python\n", "```markdown\n", "```\n")) and text.endswith("```"):
        text = text.split("\n", 1)[1][:-3].rstrip()
    if not text or len(text.encode()) > project.MAX_BYTES or terminal.plain(text) != text:
        raise ValueError("Ungültiger Entwurf.")
    if cmd == "/testgen":
        compile(text, name, "exec")
    data = (text + "\n").encode()
    from . import tools

    diff = tools.make_diff((before or b"").decode("utf-8-sig"), data.decode(), name)
    if not diff or len(diff) > 20000:
        raise ValueError("Kein überschaubarer Diff.")
    await consent(f"{name} · generierter Inhalt, vor Verwendung prüfen\n{diff}")
    history.check_content(root, path, before)
    if before is None:
        with path.open("xb") as file:
            file.write(data)
        history.readback(path, data)
        import stat

        app.ws.history.future.clear()
        app.ws.history._record(history.Change(path, None, data, stat.S_IMODE(path.stat().st_mode)))
    else:
        app.ws.history.replace_checked(root, path, before, data)
    await app.files_changed([(name, diff)], "Generierter Entwurf übernommen")
    return "Gespeichert und zurückgelesen · /undo möglich · Funktion offen."


async def plan_requirements(app, goal, confirm):
    from .intent import has_secret

    if not goal.strip():
        raise ValueError("/requirements plan Auftrag")
    root = app.ws.cwd
    answer = await terminal.run(
        root,
        dict(app.cfg),
        "ask",
        "Formuliere bis zu zehn messbare Abnahmekriterien für diesen Auftrag. "
        "Nur ein JSON-Array kurzer Strings. Keine Befehle.",
        stdin=goal,
    )
    items = drafts.parse_answer(answer["answer"])
    if (
        not isinstance(items, list)
        or not 1 <= len(items) <= 10
        or any(
            not isinstance(item, str)
            or not item.isprintable()
            or not 1 <= len(item.strip()) <= 600
            or has_secret(item)
            for item in items
        )
    ):
        raise ValueError("Keine gültige Kriterienliste erhalten.")
    await confirm("Kriterien privat zum Projekt hinzufügen?\n" + "\n".join(items))
    return requirements(root, "", items)


async def assess(app):
    root = app.ws.cwd
    criteria = requirements(root, "")
    if not criteria:
        raise ValueError("Zuerst /requirements add oder plan verwenden.")
    report = app.agent.report if app.agent else None
    if not report:
        raise ValueError("Noch kein Aufgabenbericht.")
    report.verify_files(root)
    context = {
        "criteria": criteria,
        "result": report.summary(),
        "changes": [
            {"path": c["path"], "syntax": c.get("syntax"), "current": c.get("current")}
            for c in report.changes[:40]
        ],
        "tests": [(c["state"], c["revision"]) for c in report.commands if c["test"]],
    }
    reply = await terminal.run(
        root,
        dict(app.cfg),
        "ask",
        "Bewerte jedes Kriterium anhand der Daten als belegt, offen oder widersprochen. "
        "Ein allgemeiner Testlauf belegt keine einzelne Anforderung. Nenne fehlende Nachweise.",
        stdin=json.dumps(context, ensure_ascii=False),
    )
    return "Modellbewertung · keine automatische Abnahme\n" + reply["answer"]
