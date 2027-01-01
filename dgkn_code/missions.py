"""User-selected checks in disposable, offline Linux containers."""
from __future__ import annotations

import asyncio
import os
from pathlib import Path
import re
import tarfile
import tempfile
import time
import uuid

from . import connectors, drafts, jobs, terminal


def image_name():
    name = os.getenv("DGKN_SANDBOX_IMAGE", "python:3.12-slim")
    if not re.fullmatch(r"[a-z0-9][a-zA-Z0-9_./:@-]{0,200}", name):
        raise ValueError("Ungültiges Docker-Image.")
    return name


def command(root, image, ident, check):
    docker = connectors.executable("docker", root)
    if not docker:
        raise ValueError("Docker fehlt. Kein Test auf dem Host.")
    endpoint = "npipe:////./pipe/docker_engine" if os.name == "nt" else "unix:///var/run/docker.sock"
    return [docker, "--host", endpoint, "run", "--rm", "--name", ident, "--pull=never",
            "--network=none", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--read-only", "--pids-limit=128", "--memory=1g", "--cpus=2",
            "--tmpfs=/tmp:rw,exec,size=512m", "--env=HOME=/tmp",
            "-i", "--user=65534:65534",
            "--entrypoint=/bin/sh", image, "-ec",
            'mkdir /tmp/work && cd /tmp/work && tar -xf - && exec /bin/sh -c "$1"',
            "dgkn", check]


async def execute(root, source, image, check):
    ident = "dgkn-" + uuid.uuid4().hex
    argv = command(root, image, ident, check)
    env = {k: v for k,v in os.environ.items() if not k.startswith(("DOCKER_", "DGKN_"))}
    def archive():
        with tarfile.open(fileobj=stream, mode="w") as tar:
            tar.add(source, arcname=".")
        stream.seek(0)

    with tempfile.TemporaryFile() as stream:
        packing = asyncio.create_task(asyncio.to_thread(archive))
        try:
            await asyncio.shield(packing)
        finally:
            await packing
        proc = await asyncio.create_subprocess_exec(*argv, cwd=source.parent, env=env,
            stdin=stream, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)

    async def read():
        tail = b""
        while data := await proc.stdout.read(8192):
            tail = (tail + data)[-16000:]
        code = await proc.wait()
        return code, terminal.plain(tail.decode(errors="replace"))

    try:
        return await asyncio.wait_for(read(), 180)
    except BaseException:
        if proc.returncode is None:
            proc.kill()
        cleanup = await asyncio.create_subprocess_exec(*argv[:3], "rm", "-f", ident,
            env=env, cwd=source.parent, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        try:
            await asyncio.wait_for(cleanup.wait(), 12)
        except asyncio.TimeoutError:
            cleanup.kill()
        await proc.communicate()
        raise


async def run(job, root, cfg, image, check, name="", goal="", attempts=0, *, report=None):
    if not check.strip() or len(check) > 2000:
        raise ValueError("Testbefehl mit 1–2000 Zeichen angeben.")
    original = drafts.snapshot(root, name) if name else None
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "source"
        source.mkdir()
        originals = {Path(name): original} if name else {}
        copying = asyncio.create_task(asyncio.to_thread(drafts.copy_projects, root, [(source, {})], originals))
        try:
            await asyncio.shield(copying)
        finally:
            await copying
        previous = None
        failure = ""
        for n in range(attempts + 1):
            if n:
                job.append(f"\nEntwurf {n}/{attempts}\n")
                candidate = jobs.Job(job.number, name, time.monotonic())
                try:
                    await drafts.generate(candidate, root, cfg, name, goal, previous,
                                          original=original, failure=failure[-3500:])
                except (ValueError, SyntaxError) as exc:
                    failure = f"Entwurf abgelehnt: {exc}"
                    job.append(failure + "\n")
                    continue
                previous = candidate.draft
                previous.verify(root)
                (source / name).write_bytes(previous.candidate)
            job.append(f"Test {n} · {image}\n")
            code, output = await execute(root, source, image, check)
            if report is not None:
                report.shell(check,f"[exit code {code}]\n{output}")
            job.append(f"Exit {code}\n{output[-4000:]}\n")
            if code in (125, 126, 127):
                raise ValueError("Container oder Testbefehl nicht startbar.")
            if not attempts or (not n and not code):
                return "fehlgeschlagen" if code else "bestanden"
            if code:
                failure = output
            elif n:
                review = await terminal.run(root, cfg, "ask",
                    "Prüfe den Diff auf Regressionen und Manipulation der Tests. Nenne offene Risiken.",
                    stdin=previous.diff)
                previous.verify(root)
                job.append(f"Review · {review['answer']}\n{previous.diff}\n/apply {job.number}")
                job.draft = previous
                return "Entwurf"
        return "kein bestandener Entwurf"
