import asyncio
import json
from pathlib import Path
import time

import pytest

from dgkn_code import config, drafts, jobs, security, skills, terminal
from dgkn_code.app import DGKNApp


def variant(name="calc.py", original=b"x = 1", new="2"):
    return drafts.propose(name, original, original, json.dumps({"edits": [{"old": "1", "new": new}]}))


def test_variant_checks():
    pool = jobs.Jobs()
    for number, draft in enumerate((variant(), variant("other.py"), variant(original=b"x = 10")), 1):
        pool.items[number] = jobs.Job(number, "", time.monotonic(), state="Entwurf", draft=draft)
    for keys in ("", "1,1", "1,2", "1,3", "1,01", "1,2,3,4", "1,9", "1,a"):
        with pytest.raises(ValueError):
            pool.variants(keys)
    assert list(pool.variants("1")) == [1]
    pool.get(1).state = "übernommen"
    with pytest.raises(ValueError):
        pool.variants("1")


def test_race_capacity_and_partial_failure(tmp_path, monkeypatch):
    (tmp_path / "calc.py").write_text("x = 1")
    pool = jobs.Jobs()
    goals = []

    async def simulate(root, cfg, mode, goal, stdin):
        assert stdin == "calc.py\nx = 1"
        goals.append(goal)
        if "Grenzfälle" in goal:
            raise ValueError("simulierter Fehler")
        return {"model": "demo", "answer": '{"edits":[{"old":"1","new":"2"}]}'}

    monkeypatch.setattr(terminal, "run", simulate)

    async def run():
        group = pool.race(tmp_path, {}, "calc.py", "fix")
        with pytest.raises(ValueError):
            pool.race(tmp_path, {}, "calc.py", "again")
        assert len(pool.items) == 3
        await asyncio.gather(*(j.task for j in group))
        assert len(set(goals)) == 3
        assert [j.state for j in group] == ["Entwurf", "Fehler", "Entwurf"]
        assert pool.proposal(1).candidate == pool.proposal(3).candidate

    asyncio.run(run())


def test_single_snapshot_timeout_and_cleanup(tmp_path, monkeypatch):
    (tmp_path / "calc.py").write_bytes(b"x = 1")
    other = tmp_path / "other"
    other.write_text("before")
    folders = []

    async def simulate(job, folder, command):
        folders.append(folder)
        assert (folder / "other").read_text() == "before"
        other.write_text("after")
        if job.number == 0:
            await asyncio.sleep(10)
        job.append("1 passed")
        return "Exit 0"

    monkeypatch.setattr(jobs, "shell", simulate)
    job = jobs.Job(9, "", time.monotonic())
    asyncio.run(jobs.benchmark(job, tmp_path, {2: variant()}, "pytest", timeout=.2))
    assert len(folders) == 2 and not any(p.exists() for p in folders)
    assert job.runs[0].result == "Zeitlimit"
    assert job.runs[1].evidence == "Test bestanden"


def test_cancel_prevents_remaining_runs(tmp_path, monkeypatch):
    (tmp_path / "calc.py").write_bytes(b"x = 1")
    pool = jobs.Jobs()
    folders = []

    async def run():
        started = asyncio.Event()

        async def simulate(job, folder, command):
            folders.append(folder)
            started.set()
            await asyncio.sleep(10)

        monkeypatch.setattr(jobs, "shell", simulate)
        job = pool.start("bench", lambda j: jobs.benchmark(j, tmp_path, {1: variant()}, "pytest"))
        await asyncio.wait_for(started.wait(), 3)
        await pool.stop(job)
        assert job.state == "gestoppt"
        assert len(folders) == 1 and not folders[0].exists()

    asyncio.run(run())


def test_terminal_compare_and_bench(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, auto_approve=True))
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    monkeypatch.setattr(security, "audit", lambda *a, **kw: None)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    app.ws.trusted = True
    file = tmp_path / "calc.py"
    file.write_bytes(b"x = 1")
    (tmp_path / "check.py").write_text(
        "from pathlib import Path\nfrom calc import x\n"
        "assert not Path('ran').exists()\nPath('ran').touch()\n"
        "print('value', x)\nassert x == 3\n")
    logs = []

    async def info(text):
        logs.append(text)

    async def simulate(root, cfg, mode, goal, stdin):
        if "Testausgabe" in goal:
            assert "x = 2" in stdin and "value 2" in stdin and "value 4" not in stdin
            assert "beachte Randfälle" in goal
            return {"model": "demo", "answer": json.dumps({"edits": [{"old": "2", "new": "3"}]})}
        new = "2" if "kleinste" in goal else "3" if "Grenzfälle" in goal else "4"
        return {"model": "demo", "answer": json.dumps({"edits": [{"old": "1", "new": new}]})}

    monkeypatch.setattr(app, "info", info)
    monkeypatch.setattr(terminal, "run", simulate)

    async def run():
        pool = app.job_pool
        async with app.run_test(size=(110, 36)) as pilot:
            await app.handle_command("/race calc.py fix")
            await asyncio.gather(*(j.task for j in pool.items.values()))
            await app.handle_command("/compare 1,2")
            assert "-x = 2" in logs[-1] and "+x = 3" in logs[-1]
            for key, count in (("enter", 3), ("j", 4)):
                await app.handle_command("/bench 1,2,3 python check.py")
                await pilot.pause(.3)
                await pilot.press(key)
                await app.agent_worker.wait()
                assert len(pool.items) == count
            bench = pool.get(4)
            await asyncio.wait_for(bench.task, 15)
            assert bench.state == "ausgewertet", bench.output
            assert [r.result for r in bench.runs] == ["Exit 1", "Exit 1", "Exit 0", "Exit 1"]
            assert "value 1" in pool.diagnostic("4:0") and "value 3" not in pool.diagnostic("4:0")
            assert "value 3" in pool.diagnostic("4:2")
            with pytest.raises(ValueError):
                pool.diagnostic("4:8")
            await app.handle_command("/score 4")
            assert "#2 · Exitcode verbessert" in logs[-1] and "kein Testbeleg" in logs[-1]
            assert pool.repair_source("4:0")[1] is None
            with pytest.raises(ValueError):
                pool.repair_source("4:2")
            for key, count in (("enter", 4), ("j", 5)):
                await app.handle_command("/repair 4:1 beachte Randfälle")
                await pilot.pause(.3)
                await pilot.press(key)
                await app.agent_worker.wait()
                assert len(pool.items) == count
            await pool.get(5).task
            assert pool.proposal(5).candidate == b"x = 3"
            assert pool.proposal(5).original == b"x = 1"
            assert file.read_bytes() == b"x = 1" and not Path("ran").exists()

    asyncio.run(run())


def test_changed_target_stops_comparison(tmp_path, monkeypatch):
    file = tmp_path / "calc.py"
    file.write_bytes(b"x = 1")
    pool = jobs.Jobs()
    calls = []

    async def simulate(job, folder, command):
        calls.append(job.number)
        file.write_bytes(b"x = 42")
        return "Exit 0"

    monkeypatch.setattr(jobs, "shell", simulate)

    async def run():
        job = pool.start("bench", lambda j: jobs.benchmark(j, tmp_path, {1: variant()}, "pytest"))
        await job.task
        assert calls == [0] and job.state == "Fehler" and "geändert" in job.output
        assert file.read_bytes() == b"x = 42"

    asyncio.run(run())
