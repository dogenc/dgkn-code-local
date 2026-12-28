"""Bounded session-local jobs. Only explicit user commands can start processes."""
from __future__ import annotations

import asyncio
import codecs
from dataclasses import dataclass
import os
import signal
import tempfile
import time
from pathlib import Path

from . import drafts, terminal, tools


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
    draft: drafts.Draft | None = None

    def append(self, text):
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

    def start(self, title, action):
        if len(self.active) >= 4:
            raise ValueError("Vier Jobs aktiv. Erst einen mit /stop ID beenden.")
        if len(self.items) >= 20:
            oldest = next(k for k, j in self.items.items() if j.task.done())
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

    def proposal(self, number):
        job = self.get(number)
        if job.draft is None or job.state != "Entwurf":
            raise ValueError("Keine offene Entwurfs-ID. Siehe /jobs.")
        return job.draft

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


async def trial(job, root, draft, command):
    draft.verify(root)
    with tempfile.TemporaryDirectory(prefix="dgkn-") as directory:
        dest = Path(directory)
        copying = asyncio.create_task(asyncio.to_thread(drafts.copy_project, root, dest, draft))
        try:
            await asyncio.shield(copying)
        except asyncio.CancelledError:
            await asyncio.gather(copying, return_exceptions=True)
            raise
        draft.verify(root)
        return await shell(job, dest, command)
