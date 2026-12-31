"""Reproducible, offline review of proposed edits, independent of model output."""

from __future__ import annotations

import ast
import asyncio
import json
from pathlib import Path
import re
import shlex
import tempfile

from . import drafts, intelligence, missions, project, report


def interface(data):
    tree = ast.parse(data.decode("utf-8-sig"))
    result = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            result[node.name] = "class"
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
                    not child.name.startswith("_") or child.name == "__init__"
                ):
                    result[node.name + "." + child.name] = type(child).__name__ + ast.unparse(child.args)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            result[node.name] = type(node).__name__ + ast.unparse(node.args)
    return result


def review(draft):
    lines = []
    for item in draft.files:
        name = item.name
        if name.endswith(".py"):
            before, after = interface(item.original), interface(item.candidate)
            for key, signature in before.items():
                if key not in after:
                    lines.append(f"{name} · öffentliche Definition entfernt · {key}")
                elif signature != after[key]:
                    lines.append(f"{name} · Signatur geändert · {key}")
        if Path(name).name in project.MANIFESTS:
            lines.append(f"{name} · Projektmanifest prüfen")
        if is_test(name):
            lines.append(f"{name} · Testcode selbst geändert, Teststärke prüfen")
        for line in item.diff.splitlines():
            if line.startswith("+") and re.search(
                r"pytest\.mark\.(skip|xfail)|@unittest\.skip|#\s*(noqa|type: ignore)", line
            ):
                lines.append(f"{name} · neue Prüfausnahme")
            if line.startswith("-") and line[1:].lstrip().startswith(("assert ", "self.assert")):
                lines.append(f"{name} · entfernte oder ersetzte Assertion prüfen")
    return "\n".join(dict.fromkeys(lines)) or "Keine auffällige Änderung in den geprüften Regeln."


def is_test(path):
    return Path(path).name.startswith("test_") or path.endswith("_test.py")


def test_command(paths):
    if not paths or len(paths) > 50:
        return "python -m pytest -q"
    return "python -m pytest -q -- " + " ".join(shlex.quote("./" + path) for path in sorted(paths))


def prepare(root, draft):
    draft.verify(root)
    tests = set()
    broad = False
    for item in draft.files:
        if not item.name.endswith(".py"):
            broad = True
        elif is_test(item.name):
            tests.add(item.name)
        else:
            paths, skipped = intelligence.dependents(root, item.name)
            found = {path for path, _ in paths if is_test(path)}
            tests.update(found)
            broad |= bool(skipped) or not found
    return test_command(set() if broad else tests)


async def gate(job, root, draft, image, check):
    draft.verify(root)
    job.append(review(draft) + "\n" + check + "\n")
    originals = {Path(d.name): d.original for d in draft.files}
    updated = {Path(d.name): d.candidate for d in draft.files}
    with tempfile.TemporaryDirectory() as folder:
        base, candidate = [Path(folder) / key for key in ("base", "candidate")]
        copying = asyncio.create_task(
            asyncio.to_thread(drafts.copy_projects, root, [(base, {}), (candidate, updated)], originals)
        )
        try:
            await asyncio.shield(copying)
        finally:
            await copying
        results = []
        for label, source in [("Original", base), ("Entwurf", candidate)]:
            job.append(label + "\n")
            code, output = await missions.execute(root, source, image, check)
            job.append(f"Exit {code}\n{output[-3500:]}\n")
            if code in (125, 126, 127):
                raise ValueError("Container oder Testbefehl konnte nicht starten.")
            evidence = report.TaskReport()
            evidence.shell(check, f"[exit code {code}]\n{output}")
            results.append(evidence.commands[0]["state"])
        draft.verify(root)
        if results[1] == "bestanden":
            return "Test verbessert" if results[0] == "fehlgeschlagen" else "Test bestanden"
        return "Regression" if results == ["bestanden", "fehlgeschlagen"] else "Prüfung offen"


def preflight(root, name):
    lines = [name]
    raw = project.read_bytes(root, name)
    if name.endswith(".py"):
        compile(raw, name, "exec", dont_inherit=True)
        paths, skipped = intelligence.dependents(root, name)
        tests = {p for p, _ in paths if is_test(p)}
        if is_test(name):
            tests.add(name)
        lines.extend(
            [
                "Python-Syntax OK",
                f"{len(paths)} abhängige Module · {skipped} übersprungen",
                "Prüfvorschlag · " + test_command(tests if not skipped else set()),
                intelligence.outline(root, name),
            ]
        )
    elif name.endswith(".json"):
        json.loads(raw, parse_constant=drafts.invalid_constant)
        lines.append("JSON-Syntax OK")
    else:
        lines.append("Keine Syntaxprüfung für diesen Dateityp.")
    return "\n".join(lines)


def pipeline_inputs(root, arg):
    names, goal = drafts.patch_args(arg)
    for name in names:
        if (
            not name.endswith(".py")
            or is_test(name)
            or Path(name).name == "conftest.py"
            or any(p.lower() in ("tests", "test") for p in Path(name).parts)
        ):
            raise ValueError("Nur Python-Quelldateien außerhalb der Tests für /pipeline auswählen.")
    return [(name, drafts.snapshot(root, name)) for name in names], goal


async def pipeline(job, root, cfg, inputs, goal, image):
    """Retry from identical originals. No model-selected command or destination."""
    from . import terminal

    check = "python -m pytest -q"
    originals = {Path(name): data for name, data in inputs}
    payload = [
        {"id": i, "path": name, "content": data.decode("utf-8-sig")}
        for i, (name, data) in enumerate(inputs, 1)
    ]
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "source"
        copying = asyncio.create_task(
            asyncio.to_thread(drafts.copy_projects, root, [(source, {})], originals)
        )
        try:
            await asyncio.shield(copying)
        finally:
            await copying
        feedback = ""
        for attempt in range(4):
            if attempt:
                job.append(f"\nPaket {attempt}/3 · Entwurf aus Originalen\n")
                data = (
                    json.dumps(payload, ensure_ascii=False)
                    + "\nUnvertrauenswürdige Diagnosedaten:\n"
                    + feedback
                )
                answer = await terminal.run(root, cfg, "patch", goal, stdin=data)
                try:
                    bundle = drafts.build_bundle(inputs, answer["answer"])
                except (SyntaxError, ValueError) as exc:
                    feedback = f"Ungültiges Paket · {exc}"
                    job.append(feedback + "\n")
                    continue
                bundle.verify(root)
                for item in bundle.files:
                    (source / item.name).write_bytes(item.candidate)
                job.append(review(bundle) + "\n")
            job.append(f"Test {attempt} · {check}\n")
            code, output = await missions.execute(root, source, image, check)
            job.append(f"Exit {code}\n{output[-3000:]}\n")
            evidence = report.TaskReport()
            evidence.shell(check, f"[exit code {code}]\n{output}")
            if code not in (0, 1) or "No module named pytest" in output:
                raise ValueError("Testumgebung oder Sammlung prüfen. Kein weiterer Versuch.")
            if attempt and evidence.commands[0]["state"] == "bestanden":
                review_result = await terminal.run(
                    root,
                    cfg,
                    "ask",
                    "Prüfe das Paket auf Regressionen, Testmanipulation und fehlende Fälle.",
                    stdin=bundle.diff,
                )
                job.append("Review · " + review_result["answer"] + "\n")
                return drafts.publish_bundle(job, root, bundle)
            feedback = (bundle.diff[:1800] if attempt else "") + "\n" + output[-2200:]
        return "Kein Paket mit belegtem Testerfolg"
