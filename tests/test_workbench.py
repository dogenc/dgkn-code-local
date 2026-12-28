import asyncio
import json
from pathlib import Path

import pytest

from dgkn_code import config, jobs, security, skills, terminal, tools
from dgkn_code.app import DGKNApp
from dgkn_code.job_view import JobScreen


def workspace(root):
    return tools.Workspace(root, trusted=True)


def test_undo_redo_and_branch(tmp_path):
    ws = workspace(tmp_path)
    path = tmp_path / "demo.txt"
    path.write_bytes(b"\xef\xbb\xbfhello\r\n")
    tools._write_file(ws, {"path": "demo.txt", "content": "first"})
    tools._edit_file(ws, {"path": "demo.txt", "old_text": "first", "new_text": "second"})
    h = ws.history
    for content in [b"first", b"\xef\xbb\xbfhello\r\n"]:
        h.apply(tmp_path, False, h.peek(tmp_path, False))
        assert path.read_bytes() == content
    h.apply(tmp_path, True, h.peek(tmp_path, True))
    assert path.read_bytes() == b"first"
    tools._write_file(ws, {"path": "demo.txt", "content": "change"})
    assert not h.future


def test_conflict_after_preview(tmp_path):
    ws = workspace(tmp_path)
    tools._write_file(ws, {"path": "test.txt", "content": "new"})
    h = ws.history
    item = h.peek(tmp_path, False)
    item.path.write_text("changed")
    with pytest.raises(ValueError):
        h.apply(tmp_path, False, item)
    assert item.path.read_text() == "changed"
    assert h.past == [item]


def test_undo_creation(tmp_path, monkeypatch):
    ws = workspace(tmp_path)
    tools._write_file(ws, {"path": "a.txt", "content": "test"})
    h = ws.history
    monkeypatch.setattr("send2trash.send2trash", lambda f: Path(f).rename(tmp_path / "bin"))
    h.apply(tmp_path, False, h.peek(tmp_path, False))
    assert (tmp_path / "bin").read_text() == "test"
    h.apply(tmp_path, True, h.peek(tmp_path, True))
    assert (tmp_path / "a.txt").read_text() == "test"


def test_history_excludes_secrets_and_limits(tmp_path):
    ws = workspace(tmp_path)
    tools._write_file(ws, {"path": ".env", "content": "example"})
    assert not ws.history.past
    for n in range(50):
        tools._write_file(ws, {"path": "a.txt", "content": str(n)})
    assert len(ws.history.past) == 40


def test_parallel_team_and_synthesis(tmp_path, monkeypatch, capsys):
    requests = []

    class Model:
        def __init__(self, host):
            self.all_started = asyncio.Event()

        async def list_models(self):
            return [{"name": "local"}]

        async def model_info(self, name):
            return {"capabilities": ["completion"], "context_length": 8192, "show": {}}

        async def chat_stream(self, name, messages, tools, *args):
            assert tools is None
            requests.append(messages)
            index = len(requests)
            if index == 3:
                self.all_started.set()
            await asyncio.wait_for(self.all_started.wait(), 2)
            yield {"done": True, "message": {"content": f"Report {index}"}, "eval_count": 4}

        async def close(self):
            pass

    monkeypatch.setattr(terminal, "Ollama", Model)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, model="local"))
    (tmp_path / "a.py").write_text("print(123)")
    terminal.main([str(tmp_path), "--team", "test", "-f", "a.py", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert len(requests) == 4 and len(data["agents"]) == 3
    assert len({r[0]["content"] for r in requests[:3]}) == 3
    assert all("print(123)" in r[-1]["content"] for r in requests[:3])
    assert all(f"Report {i}" in requests[3][-1]["content"] for i in range(1, 4))
    assert data["answer"] == "Report 4" and not data["partial"] and data["output_tokens"] == 16


def test_partial_results(monkeypatch):
    async def settings(*args):
        return "demo", 8192, 14000

    async def complete(client, cfg, name, ctx, instruction, prompt, data):
        if instruction != terminal.ROLES["Tests"]:
            raise ValueError("unavailable")
        return {"answer": "test ok", "input_tokens": 3, "output_tokens": 4}

    monkeypatch.setattr(terminal, "model_settings", settings)
    monkeypatch.setattr(terminal, "complete", complete)
    result = asyncio.run(terminal.team_analysis(None, {}, "test", "", None))
    assert result["partial"] and "test ok" in terminal.render(result)


def test_job_limits_and_stop():
    async def run():
        pool = jobs.Jobs()
        for i in range(4):
            pool.start(str(i), lambda job: asyncio.sleep(10))
        with pytest.raises(ValueError):
            pool.start("overflow", lambda job: asyncio.sleep(10))
        job = pool.get("1")
        job.append("x" * 80000 + "\x1b")
        assert job.clipped and len(job.output) == 65536 and "\x1b" not in job.output
        await pool.stop(job)
        assert job.state == "gestoppt"
        await pool.close()
        assert not pool.items

    asyncio.run(run())


def test_background_output_before_exit(tmp_path):
    async def run():
        pool = jobs.Jobs()
        command = "echo ready; " + ("Start-Sleep -Seconds 30" if tools.IS_WINDOWS else "sleep 30")
        job = pool.start("live", lambda job: jobs.shell(job, tmp_path, command))
        try:
            for _ in range(100):
                if "ready" in job.output:
                    break
                await asyncio.sleep(.05)
            assert "ready" in job.output and job in pool.active
        finally:
            await asyncio.wait_for(pool.close(), 5)
        assert job.state == "gestoppt"

    asyncio.run(run())


def test_tui_jobs_and_undo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, auto_approve=True))
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    monkeypatch.setattr(security, "audit", lambda *a, **kw: None)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    app.ws.trusted = True
    file = tmp_path / "myfile.txt"
    file.write_text("old")
    tools._write_file(app.ws, {"path": file.name, "content": "new"})

    async def run():
        async with app.run_test(size=(110, 30)) as pilot:
            await app.handle_command("/bg echo hello")
            await asyncio.wait_for(app.job_pool.get(1).task, 5)
            assert "hello" in app.job_pool.get(1).output
            await pilot.press("f5")
            assert isinstance(app.screen, JobScreen)
            await pilot.press("escape")
            await app.handle_command("/undo")
            await pilot.pause(.3)
            await pilot.press("enter")
            await app.agent_worker.wait()
            assert file.read_text() == "new"
            await app.handle_command("/undo")
            await pilot.pause(.3)
            await pilot.press("j")
            await app.agent_worker.wait()
            assert file.read_text() == "old"
            assert not app.busy

    asyncio.run(run())


def test_team_handoff_needs_confirmation(tmp_path, monkeypatch):
    from dgkn_code.agent import Agent
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, model="demo", auto_approve=True))
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    monkeypatch.setattr(skills, "discover", lambda *a: [])
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    monkeypatch.setattr(app, "save_state", lambda: None)
    app.ws.trusted = True
    prompts = []

    async def simulate(root, cfg, mode, goal, staged, progress):
        assert staged and mode == "team"
        progress("Tests · fertig")
        return {"answer": "Missing coverage"}

    async def main_agent(text, ui):
        prompts.append(text)

    app.agent = Agent(None, app.ws, app.cfg, ["tools"])
    app.agent.reset()
    monkeypatch.setattr(app.agent, "run", main_agent)
    monkeypatch.setattr(terminal, "run", simulate)

    async def run():
        async with app.run_test(size=(110, 30)) as pilot:
            await app.handle_command("/team-review Teste die Änderung")
            await app.job_pool.get(1).task
            assert not app.busy and "Missing coverage" in app.job_pool.get(1).output
            for key, count in (("enter", 0), ("j", 1)):
                await app.handle_command("/handoff 1 Schreibe Tests")
                await pilot.pause(.3)
                await pilot.press(key)
                await app.agent_worker.wait()
                assert len(prompts) == count
            assert "Schreibe Tests" in prompts[0] and "Missing coverage" in prompts[0]

    asyncio.run(run())
