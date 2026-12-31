"""Small reproducible local coding exercises. Only executed inside the offline sandbox."""

from __future__ import annotations

import ast
import asyncio
import json
from pathlib import Path
import tempfile
import time

from . import missions, model_center, routing, terminal

TASKS = (
    (
        "stable",
        "Entferne doppelte Zahlen unter Beibehaltung der Reihenfolge.",
        [[], [3, 2, 3, 1, 2], [0, 0, -1, -1, 0]],
        [[], [3, 2, 1], [0, -1]],
    ),
    (
        "runs",
        "Gib die Längen der aufeinanderfolgenden Gruppen identischer Zahlen zurück.",
        [[], [4], [1, 1, 5, 5, 5, 1], [0, 1, 0]],
        [[], [1], [2, 3, 1], [1, 1, 1]],
    ),
    (
        "balance",
        "Gib alle Indizes zurück, bei denen die Summe links gleich der Summe rechts ist. "
        "Der Wert am Index zählt nicht mit.",
        [[], [0], [1, 3, 1], [0, 0, 0], [2, 1, -1]],
        [[], [0], [1], [0, 1, 2], [0]],
    ),
)


def program(answer, inputs):
    text = answer.strip()
    if text.startswith(("```python\n", "```\n")) and text.endswith("```"):
        text = text.split("\n", 1)[1][:-3]
    if len(text) > 8000:
        raise ValueError("Antwort zu lang.")
    tree = ast.parse(text)
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef) or tree.body[0].name != "solve":
        raise ValueError("Eine Funktion solve erwartet.")
    compile(tree, "solution.py", "exec")
    return text + "\nimport json\nprint(json.dumps([solve(v) for v in " + repr(inputs) + "]))\n"


async def run(job, root, client, cfg, image, names):
    models = {r["name"]: r for r in await routing.available(client, cfg)}
    if not all(name in models for name in names):
        raise ValueError("Nur installierte lokale Modelle auswählen.")
    scores = []
    for name in names:
        start = time.monotonic()
        passed = 0
        for label, goal, inputs, expected in TASKS:
            job.append(f"{name} · {label}\n")
            response = await terminal.run(
                root,
                dict(cfg, model=name),
                "ask",
                "Antworte ausschließlich mit einer Python-Funktion solve(values) ohne Markdown. "
                "Eingabe Liste ganzer Zahlen, Ausgabe Liste ganzer Zahlen. " + goal,
            )
            try:
                code = program(response["answer"], inputs)
            except (ValueError, SyntaxError, RecursionError):
                job.append("Format oder Syntax ungültig.\n")
                continue
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder)
                (path / "solution.py").write_text(code, encoding="utf-8")
                try:
                    status, output = await asyncio.wait_for(
                        missions.execute(root, path, image, "python -I solution.py"), 20
                    )
                except asyncio.TimeoutError:
                    job.append("Zeitlimit.\n")
                    continue
            if status in (125, 126, 127):
                raise ValueError("Container mit Python benötigt. Messung abgebrochen.")
            try:
                actual = json.loads(output)
                correct = status == 0 and json.dumps(actual) == json.dumps(expected)
            except (ValueError, RecursionError):
                correct = False
            passed += int(correct)
            job.append("OK\n" if correct else "Abweichung oder Laufzeitfehler\n")
        duration = time.monotonic() - start
        model_center.record(
            model_center.identity(cfg["host"], models[name]), "challenge", passed / len(TASKS), duration
        )
        scores.append((-passed, duration, name))
    for negative, seconds, name in sorted(scores):
        job.append(f"{name} · {-negative}/{len(TASKS)} · {seconds:.1f} s\n")
