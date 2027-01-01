"""Managed local jobs, distinct from unrestricted interactive terminal commands."""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import os
from pathlib import Path
import shlex
import sys
import tempfile
import time

from cryptography.fernet import Fernet
import httpx
import psutil

from . import (
    challenge,
    config,
    control,
    drafts,
    fleet,
    history,
    jobs,
    missions,
    plugin_sdk,
    project,
    terminal,
    updater,
    workbench,
)


def backup(root):
    return control.directory() / (control.project_key(root) + ".undo")


def restore(root, confirm):
    path = backup(root)
    data = json.loads(Fernet(control.key("memory")).decrypt(path.read_bytes()))
    name = data["name"]
    current = drafts.snapshot(root, name)
    if hashlib.sha256(current).hexdigest() != data["digest"]:
        raise ValueError("File changed since the repair")
    if not confirm("Restore · " + name):
        raise ValueError("Cancelled")
    history.History().replace_checked(
        root, root / name, current, base64.b64decode(data["old"])
    )
    path.unlink()
    return {"restored": name}


async def repair(root, cfg, name, goal, confirm):
    check = plugin_sdk.CHECKS["pytest"]
    image = missions.image_name()
    job = jobs.Job(1, "repair", time.monotonic())
    state = await missions.run(job, root, cfg, image, check, name, goal, attempts=3)
    if not job.draft:
        return {"ok": state == "bestanden", "state": state, "log": job.output}
    candidate = job.draft
    if not confirm(
        terminal.plain(job.output + "\n" + candidate.diff) + "\nApply · " + name
    ):
        return {"applied": False}
    candidate.verify(root)
    record = {
        "name": name,
        "old": base64.b64encode(candidate.original).decode(),
        "digest": hashlib.sha256(candidate.candidate).hexdigest(),
    }
    workbench.save(
        backup(root), Fernet(control.key("memory")).encrypt(json.dumps(record).encode())
    )
    h = history.History()
    h.replace_checked(root, root / name, candidate.original, candidate.candidate)
    try:
        verify = await missions.run(job, root, cfg, image, check)
        if verify != "bestanden":
            raise ValueError("Post-check failed")
        history.check_content(root, root / name, candidate.candidate)
    except BaseException:
        h.replace_checked(root, root / name, candidate.candidate, candidate.original)
        backup(root).unlink(missing_ok=True)
        raise
    return {"applied": True, "tests": verify, "undo": name}


def tasks():
    return [
        {"id": name, "prompt": goal, "inputs": inputs}
        for name, goal, inputs, _ in challenge.TASKS
    ]


async def benchmark(root, cfg, source):
    from_model = source == "local"
    if from_model:
        answers = {}
    else:
        p = Path(source)
        if p.stat().st_size > 100000:
            raise ValueError("Oversized submission")
        answers = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(answers, dict) or not all(
            isinstance(x, str) for x in answers.values()
        ):
            raise ValueError("Expected a mapping of task IDs to functions")
    results = {}
    image = missions.image_name()
    for name, goal, inputs, expected in challenge.TASKS:
        started = time.monotonic()
        answer = answers.get(name, "")
        if from_model:
            result = await terminal.run(
                root,
                cfg,
                "ask",
                "Only output a Python function solve(values) returning a list of integers. "
                + goal,
            )
            answer = result["answer"]
        ok = False
        try:
            code = challenge.program(answer, inputs)
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp)
                (path / "solution.py").write_text(code, encoding="utf-8")
                status, output = await asyncio.wait_for(
                    missions.execute(root, path, image, "python -I solution.py"), 30
                )
            if status in (125, 126, 127):
                raise RuntimeError("Sandbox unavailable")
            ok = status == 0 and json.dumps(json.loads(output)) == json.dumps(expected)
        except (ValueError, SyntaxError, RecursionError, asyncio.TimeoutError):
            pass
        results[name] = {"passed": ok, "seconds": round(time.monotonic() - started, 3)}
    score = sum(r["passed"] for r in results.values())
    return {
        "ok": score == len(results),
        "passed": score,
        "suite": "solve-v1",
        "image": image,
        "model": result["model"] if from_model else "external",
        "results": results,
    }


async def soak(root, cfg, minutes, interval=30, coding=False, endurance=False):
    if not 1 <= minutes <= 1440:
        raise ValueError("1–1440 minutes")
    start = time.monotonic()
    end = start + minutes * 60
    total = failed = unavailable = 0
    samples = []
    coding_runs = 0
    process = psutil.Process()
    while time.monotonic() < end:
        ts = time.monotonic()
        if endurance and end - ts < 15:
            await asyncio.sleep(max(0, end - ts))
            break
        total += 1
        passed = False
        tokens = 0
        try:
            use_code = coding and total % 10 == 1 and (not endurance or end - ts > 180)
            if use_code:
                coding_runs += 1
                check = await asyncio.wait_for(
                    benchmark(root, cfg, "local"), min(600, end - ts)
                )
                passed = check["ok"]
            else:
                answer = await asyncio.wait_for(
                    terminal.run(
                        root,
                        cfg,
                        "ask",
                        f"Reply only with the integer result of {total}+7.",
                    ),
                    min(120, end - ts),
                )
                tokens = answer.get("output_tokens") or 0
                passed = answer["answer"].strip() == str(total + 7)
        except terminal.ERRORS:
            unavailable += 1
        elapsed = time.monotonic() - ts
        failed += int(not passed)
        samples.append(elapsed)
        control.record(
            "coding_probe" if use_code else "probe",
            "ok" if passed else "error",
            elapsed,
            tokens=tokens,
            rss=process.memory_info().rss,
        )
        if endurance:
            print(
                json.dumps(
                    dict(
                        probe=total,
                        elapsed=round(time.monotonic() - start),
                        correct=passed,
                        unavailable=unavailable,
                        rss=process.memory_info().rss,
                    )
                ),
                file=sys.stderr,
                flush=True,
            )
        if (unavailable if endurance else failed) == total == 3:
            break
        await asyncio.sleep(max(0, min(interval, end - time.monotonic())))
    return {
        "ok": (unavailable == 0 and time.monotonic() - start >= minutes * 60)
        if endurance
        else failed == 0,
        "unavailable": unavailable,
        "correct": total - failed,
        "probes": total,
        "coding_runs": coding_runs,
        "failed": failed,
        "elapsed": round(time.monotonic() - start, 2),
        "p95_s": sorted(samples)[int(0.95 * (len(samples) - 1))],
    }


async def execute(args, root, cfg, confirm):
    action = args.action
    control.authorize(action)
    if action in ("ask", "plan", "review"):
        prompt = " ".join(args.value)
        if os.getenv("DGKN_LANG") == "en":
            prompt += "\nRespond in English."
        return await terminal.run(root, cfg, action, prompt)
    if action == "status":
        return {
            "version": config.VERSION,
            "role": control.role(),
            "commands": sorted(control.ROLES[control.role()]),
            "image": missions.image_name(),
        }
    if action == "audit":
        return control.verify(args.anchor)
    if action == "metrics":
        return control.metrics()
    if action == "tasks":
        return tasks()
    if action == "nodes":
        nodes = fleet.hosts(cfg["host"])
        if not all(fleet.local(n) for n in nodes):
            raise ValueError("Local Ollama endpoints required")
        async with httpx.AsyncClient(trust_env=False) as client:
            results = await asyncio.gather(
                *(fleet.inventory(client, n) for n in nodes), return_exceptions=True
            )
        return {
            n: r if isinstance(r, dict) else "offline" for n, r in zip(nodes, results)
        }
    if action in ("remember", "forget", "recall"):
        return control.memory(action, " ".join(args.value))
    if action in ("update", "rollback"):
        if cfg.get("_managed") and getattr(args, "wheel", None):
            raise PermissionError("System policy requires a GitHub release")
        return updater.install(
            action == "rollback", confirm, getattr(args, "wheel", None)
        )
    if action == "undo":
        return restore(root, confirm)
    if action == "soak":
        return await soak(
            root, cfg, args.minutes, coding=args.coding, endurance=args.endurance
        )
    if action == "bench":
        return await benchmark(root, cfg, args.source)
    if action == "repair":
        return await repair(root, cfg, args.file, " ".join(args.goal), confirm)
    if action == "test":
        steps = [args.check]
    elif action == "plugin":
        spec = plugin_sdk.load(args.name)
        if not confirm(json.dumps(spec)):
            raise ValueError("Cancelled")
        steps = spec["steps"]
    else:
        raise ValueError("Unknown job")
    out = []
    for step in steps:
        if step == "map":
            out.append(project.project_map(root, ""))
        elif step == "metrics":
            out.append(control.metrics())
        else:
            job = jobs.Job(1, step, time.monotonic())
            result = await missions.run(
                job, root, cfg, missions.image_name(), plugin_sdk.CHECKS[step]
            )
            out.append({"step": step, "state": result, "log": job.output})
            if result != "bestanden":
                return {"ok": False, "steps": out}
    return {"ok": True, "steps": out}


def console(machine=None):
    while True:
        en = os.getenv("DGKN_LANG") == "en"
        print(
            "Local operations · lang de · quit"
            if en
            else "Lokaler Betrieb · lang en · quit"
        )
        print(" · ".join(sorted(control.ROLES.get(control.role(), ()))))
        try:
            words = shlex.split(input("dgkn > "))
            if not words:
                continue
            if words in (["quit"], ["exit"]):
                return 0
            if words in (["lang", "de"], ["lang", "en"]):
                os.environ["DGKN_LANG"] = words[1]
                continue
            if words[0] == "help":
                main(["--help"])
            elif words[0] in control.ROLES.get(control.role(), ()):
                main(words, machine=machine)
            else:
                print("Unavailable command" if en else "Befehl nicht verfügbar")
        except SystemExit:
            continue
        except ValueError as exc:
            print(str(exc))
        except (KeyboardInterrupt, EOFError):
            return 0


def main(argv, machine=None):
    language = os.getenv("DGKN_LANG", "de")
    parser = argparse.ArgumentParser(
        prog="dgkn --ops",
        description="Managed local operations"
        if language == "en"
        else "Lokale Betriebsfunktionen",
    )
    descriptions = {
        "console": ("Interaktive Konsole", "Interactive console"),
        "status": ("Rolle und Befehle", "Role and commands"),
        "metrics": ("Laufzeiten, Fehler und Speicher", "Latency, errors and memory"),
        "nodes": ("Ollama-Instanzen prüfen", "Inspect Ollama nodes"),
        "tasks": ("Benchmark-Aufgaben anzeigen", "List benchmark tasks"),
        "audit": ("Protokoll prüfen", "Verify audit chain"),
        "undo": ("Letzte Reparatur zurücknehmen", "Undo latest repair"),
        "update": ("Signiertes Paket installieren", "Install signed wheel"),
        "rollback": ("Zur vorigen Version wechseln", "Restore previous version"),
        "ask": ("Modell fragen", "Ask a local model"),
        "plan": ("Projektaufgabe planen", "Plan a project change"),
        "review": ("Git-Diff prüfen", "Review Git diff"),
        "remember": ("Notiz verschlüsseln", "Encrypt a note"),
        "recall": ("Notizen suchen", "Search notes"),
        "forget": ("Notiz per ID löschen", "Delete a note by ID"),
        "test": ("Im Container testen", "Run checks inside Docker"),
        "bench": ("Lokales Modell oder JSON prüfen", "Score local model or JSON"),
        "plugin": ("Plugin prüfen und bestätigen", "Inspect and approve plugin"),
        "soak": ("Dauertest in Minuten", "Stability test in minutes"),
        "repair": ("Datei mit Tests reparieren", "Repair one file with tests"),
    }
    parser.add_argument("--model")
    sub = parser.add_subparsers(dest="action", required=True)

    def command(name):
        return sub.add_parser(name, help=descriptions[name][language == "en"])

    for name in ("status", "metrics", "nodes", "tasks", "undo", "rollback"):
        command(name)
    command("audit").add_argument("--anchor", default="")
    command("console")
    for action in ("ask", "plan", "review"):
        command(action).add_argument("value", nargs="*" if action == "review" else "+")
    update = command("update")
    update.add_argument("wheel", nargs="?")
    update.add_argument("--auto", action="store_true")
    for name in ("remember", "forget", "recall"):
        command(name).add_argument("value", nargs="*" if name == "recall" else "+")
    command("test").add_argument(
        "check", choices=plugin_sdk.CHECKS, default="pytest", nargs="?"
    )
    command("bench").add_argument("source", default="local", nargs="?")
    command("plugin").add_argument("name")
    soak_parser = command("soak")
    soak_parser.add_argument("minutes", type=int)
    soak_parser.add_argument("--coding", action="store_true")
    soak_parser.add_argument("--endurance", action="store_true")
    task = command("repair")
    task.add_argument("file")
    task.add_argument("goal", nargs="+")
    args = parser.parse_args(argv)
    if args.action == "console":
        return console(machine)
    cfg = config.load()
    if machine:
        cfg["host"] = machine["host"]
        cfg["_managed"] = True
    if args.model:
        cfg["model"] = args.model

    def confirm(text):
        if args.action == "update" and args.auto:
            return True
        prompt = "Confirm [yes/N]" if language == "en" else "Bestätigen [ja/N]"
        return input(terminal.plain(text) + "\n" + prompt + " ").strip().lower() in {
            "ja",
            "yes",
        }

    start = time.monotonic()
    ok = False
    started = False
    result = {}
    try:
        control.authorize(args.action)
        if args.action not in control.READ:
            control.verify()
            control.record(args.action, "start")
            started = True
        result = asyncio.run(execute(args, Path.cwd().resolve(), cfg, confirm))
        ok = not isinstance(result, dict) or result.get("ok", True)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc) or type(exc).__name__}))
    finally:
        if started:
            tokens = result.get("output_tokens") if isinstance(result, dict) else 0
            control.record(
                args.action,
                "ok" if ok else "error",
                time.monotonic() - start,
                tokens=tokens or 0,
                rss=psutil.Process().memory_info().rss,
            )
    return 0 if ok else 1
