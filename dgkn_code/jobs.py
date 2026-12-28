"""Bounded session-local jobs. Only explicit user commands can start processes."""
from __future__ import annotations

import asyncio
import codecs
from dataclasses import dataclass, field
import os
import signal
import tempfile
import time
from pathlib import Path

from . import drafts, terminal, tools
from .report import TaskReport


@dataclass
class Run:
    number: int
    result: str
    seconds: float
    output: str
    evidence: str

    @property
    def label(self):
        return f"#{self.number}" if self.number else "Original"

    def summary(self):
        return f"{self.label:9} {self.result:12} {self.seconds:6.2f}s · {self.evidence}"


@dataclass
class Job:
    number: int
    title: str
    started: float
    state: str = "läuft"
    output: str = ""
    task: asyncio.Task | None = None
    finished: float | None = None
    clipped: bool = False
    draft: drafts.Draft | drafts.Bundle | None = None
    runs: list[Run] = field(default_factory=list)
    variants: dict[int, drafts.Draft] = field(default_factory=dict)
    forward: Job | None = field(default=None, repr=False)

    def score(self):
        if not self.runs:
            raise ValueError("Noch keine Vergleichsläufe für diesen Job.")
        lines = [f"Vergleich #{self.number} · {self.state}", *(run.summary() for run in self.runs)]
        if self.state == "ausgewertet":
            original = self.runs[0]
            for run in self.runs[1:]:
                if "Zeitlimit" in (original.result, run.result):
                    lines.append(f"{run.label} · Zeitlimit im Vergleich, Ergebnis offen.")
                elif original.result == "Exit 0" and run.result != "Exit 0":
                    lines.append(f"{run.label} · Befehl scheitert, Original lief durch.")
                elif original.result != "Exit 0" and run.result == "Exit 0":
                    lines.append(f"{run.label} · Exitcode verbessert. Diff und Testumfang prüfen.")
            lines.append(f"/diagnose {self.number}:0 für das Original oder :ID für einen Entwurf.")
            failed = next((r for r in self.runs if r.result != "Exit 0" and r.output.strip()), None)
            if failed:
                lines.append(f"/repair {self.number}:{failed.number} für einen neuen Vorschlag.")
        return "\n".join(lines)

    def append(self, text):
        if self.forward:
            self.forward.append(text)
        text = self.output + terminal.plain(text)
        if len(text) > 65536:
            self.clipped = True
        self.output = text[-65536:]

    def summary(self):
        elapsed = int((self.finished or time.monotonic()) - self.started)
        return f"#{self.number} · {self.state} · {elapsed}s · {self.title[:90]}"


class Jobs:
    def __init__(self):
        self.items: dict[int, Job] = {}
        self.sequence = 0

    @property
    def active(self):
        return [j for j in self.items.values() if j.task and not j.task.done()]

    def start(self, title, action, *, preserve=()):
        if len(self.active) >= 4:
            raise ValueError("Vier Jobs aktiv. Erst einen mit /stop ID beenden.")
        if len(self.items) >= 20:
            oldest = next(k for k, j in self.items.items() if j.task.done() and k not in preserve)
            del self.items[oldest]
        self.sequence += 1
        job = Job(self.sequence, title, time.monotonic())
        self.items[job.number] = job
        job.task = asyncio.create_task(self._run(job, action))
        return job

    async def _run(self, job, action):
        try:
            job.state = await action(job) or "fertig"
        except asyncio.CancelledError:
            job.state = "gestoppt"
            raise
        except Exception as exc:
            job.state = "Fehler"
            job.append(f"\n{type(exc).__name__} · {exc}")
        finally:
            job.finished = time.monotonic()

    def get(self, number):
        try:
            return self.items[int(number)]
        except (KeyError, ValueError):
            raise ValueError("Unbekannte Job-ID. Siehe /jobs.") from None

    def proposal(self, number, *, allow_bundle=False):
        job = self.get(number)
        if isinstance(job.draft, drafts.Bundle) and job.state == "Paket":
            if allow_bundle:
                return job.draft
            raise ValueError("Für Pakete stehen /audit, /try und /apply bereit.")
        if job.draft is None or job.state != "Entwurf":
            raise ValueError("Keine offene Entwurfs-ID. Siehe /jobs.")
        return job.draft

    def variants(self, keys):
        parts = keys.split(",")
        if not 1 <= len(parts) <= 3 or any(not p.isascii() or not p.isdigit() for p in parts):
            raise ValueError("Eine bis drei Entwurfs-IDs mit Komma trennen, z.B. 1,2,3.")
        selected = {int(key): self.proposal(key) for key in parts}
        if len(selected) != len(parts):
            raise ValueError("Jede ID nur einmal angeben.")
        first = next(iter(selected.values()))
        if any(d.name != first.name or d.original != first.original for d in selected.values()):
            raise ValueError("Alle Varianten müssen dieselbe Datei und denselben Ausgangsstand haben.")
        return selected

    def repair_source(self, key):
        number, _, variant = key.partition(":")
        job = self.get(number)
        if job.state != "ausgewertet":
            raise ValueError("Erst den Vergleich abschließen. Siehe /jobs.")
        run = next((r for r in job.runs if str(r.number) == variant), None)
        if not run or run.result == "Exit 0" or not run.output.strip():
            raise ValueError("Fehlgeschlagenen Lauf mit Ausgabe wählen, z.B. /repair 4:0.")
        first = next(iter(job.variants.values()))
        excerpt = run.summary() + "\n" + terminal.focus_log(run.output, 6000)
        return first, job.variants.get(run.number), excerpt

    def diagnostic(self, key):
        number, separator, variant = key.partition(":")
        job = self.get(number)
        if not separator:
            return job.output
        for run in job.runs:
            if str(run.number) == variant:
                return run.summary() + "\n" + run.output
        raise ValueError("Lauf nicht gefunden. Siehe /score ID.")

    def race(self, root, cfg, name, goal):
        if len(self.active) + len(drafts.STRATEGIES) > 4:
            raise ValueError("Für /race müssen drei Jobplätze frei sein.")
        original = drafts.snapshot(root, name)
        return [self.start(f"{role} · {name} · {goal}", lambda j, hint=hint: drafts.generate(
            j, root, cfg, name, goal + "\n" + hint, original=original))
                for role, hint in drafts.STRATEGIES.items()]

    async def stop(self, job):
        if not job.task.done():
            job.task.cancel()
            await asyncio.gather(job.task, return_exceptions=True)
            if job.finished is None:  # cancelled before first scheduling
                job.finished = time.monotonic()
                job.state = "gestoppt"

    async def close(self):
        await asyncio.gather(*(self.stop(job) for job in self.active))
        self.items.clear()


async def shell(job, root, command):
    proc = await tools.start_shell(root, command, background=True)
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    try:
        while chunk := await proc.stdout.read(4096):
            job.append(decoder.decode(chunk))
        job.append(decoder.decode(b"", final=True))
        code = await proc.wait()
        return f"Exit {code}"
    finally:
        if tools.IS_WINDOWS:
            if proc.returncode is None:
                await asyncio.to_thread(tools._kill, proc)
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if proc.returncode is None:
            await proc.communicate()


async def team(job, root, cfg, goal, staged=False, *, diff=""):
    def progress(label):
        job.append(label + "\n")

    extra = {"stdin": diff} if diff else {}
    result = await terminal.run(root, cfg, "team", goal, staged=staged, progress=progress, **extra)
    job.append("\n" + terminal.render(result))
    return "Teilresultat" if result.get("partial") else "fertig"


async def prepare_copies(root, draft, copies):
    draft.verify(root)
    copying = asyncio.create_task(asyncio.to_thread(
        drafts.copy_projects, root, copies, {Path(d.name): d.original for d in draft.files}))
    try:
        await asyncio.shield(copying)
    except asyncio.CancelledError:
        await asyncio.gather(copying, return_exceptions=True)
        raise
    draft.verify(root)


async def trial(job, root, draft, command):
    with tempfile.TemporaryDirectory(prefix="dgkn-") as directory:
        dest = Path(directory)
        await prepare_copies(root, draft, [(dest, {Path(d.name): d.candidate for d in draft.files})])
        return await shell(job, dest, command)


async def benchmark(job, root, variants, command, timeout=300):
    job.variants = variants
    first = next(iter(variants.values()))
    contents = {0: first.original, **{n: draft.candidate for n, draft in variants.items()}}
    with tempfile.TemporaryDirectory(prefix="dgkn-bench-") as directory:
        folders = {n: Path(directory) / str(n) for n in contents}
        job.append(f"Erstelle {len(contents)} Kopien · {first.name}\n")
        await prepare_copies(root, first, [(folders[n], {Path(first.name): data}) for n, data in contents.items()])
        for n, folder in folders.items():
            first.verify(root)
            label = f"#{n}" if n else "Original"
            job.append(f"\n── {label} ──\n")
            started = time.monotonic()
            capture = Job(n, label, started, forward=job)
            try:
                result = await asyncio.wait_for(shell(capture, folder, command), timeout)
            except asyncio.TimeoutError:
                result = "Zeitlimit"
            report = TaskReport()
            if result.startswith("Exit "):
                report.shell(command, f"[exit code {result[5:]}]\n{capture.output}")
            evidence = "kein Testbeleg"
            if report.commands and report.commands[0]["test"]:
                evidence = "Test " + report.commands[0]["state"]
            if capture.clipped:
                evidence = "Log gekürzt · Teststatus offen"
            run = Run(n, result, time.monotonic() - started, capture.output, evidence)
            job.runs.append(run)
            job.append("\n" + run.summary() + "\n")
        first.verify(root)
    job.state = "ausgewertet"
    job.append("\n" + job.score())
    return job.state
