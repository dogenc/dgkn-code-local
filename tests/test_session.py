"""Tests für das Speichern und Fortsetzen von Sitzungen."""
from dataclasses import dataclass

import pytest

from dgkn_code import session


@dataclass
class FakeStats:
    total_in: int = 10
    total_out: int = 20
    requests: int = 2
    ctx_used: int = 123


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(session, "SESSIONS_DIR", tmp_path / "sessions")


def msgs():
    return [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "Baue mir einen Taschenrechner"},
        {"role": "assistant", "content": "Mache ich", "tool_calls": [{"function": {"name": "write_file", "arguments": {}}}]},
        {"role": "tool", "tool_name": "write_file", "content": "ok"},
    ]


def test_save_peek_load_roundtrip(tmp_path):
    cwd = tmp_path / "proj"
    session.save(cwd, "qwen3:8b", "high", msgs(), FakeStats(), 16384)
    meta = session.peek(cwd)
    assert meta and meta["title"] == "Baue mir einen Taschenrechner"
    assert meta["model"] == "qwen3:8b" and meta["effort"] == "high"
    assert meta["stats"]["total_out"] == 20
    full = session.load(cwd)
    assert len(full["messages"]) == 4 and full["messages"][0]["role"] == "system"


def test_same_cwd_same_file_other_cwd_differs(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    assert session.path_for(a) == session.path_for(a)
    assert session.path_for(a) != session.path_for(b)


def test_empty_session_not_saved(tmp_path):
    session.save(tmp_path, "m", "medium", [{"role": "system", "content": "sys"}], FakeStats(), 8192)
    assert session.peek(tmp_path) is None


def test_delete(tmp_path):
    session.save(tmp_path, "m", "medium", msgs(), FakeStats(), 8192)
    assert session.peek(tmp_path) is not None
    assert session.delete(tmp_path) and session.peek(tmp_path) is None


def test_truncation_keeps_system_and_recent(tmp_path):
    big = [{"role": "system", "content": "sys"}]
    big += [{"role": "user", "content": f"nachricht {i}"} for i in range(session.MAX_MESSAGES + 50)]
    session.save(tmp_path, "m", "low", big, FakeStats(), 8192)
    full = session.load(tmp_path)
    assert len(full["messages"]) == session.MAX_MESSAGES
    assert full["messages"][0]["role"] == "system"
    assert full["messages"][-1]["content"].endswith(str(session.MAX_MESSAGES + 50 - 1))


def test_title_skips_internal_messages(tmp_path):
    m = [{"role": "system", "content": "sys"},
         {"role": "user", "content": "[Ich habe selbst ausgeführt: dir]"},
         {"role": "user", "content": "echte Frage?"}]
    session.save(tmp_path, "m", "low", m, FakeStats(), 8192)
    assert session.peek(tmp_path)["title"] == "echte Frage?"


def test_private_and_project_state(tmp_path):
    import json
    from dgkn_code.report import TaskReport

    report = TaskReport(changes=[{"path": p, "diff": "private diff"} for p in
                                 ("src/demo.py", "../other.py", ".env", "token.json")])
    report.shell("pytest", "[exit code 0]\n1 passed\nprivate log")
    result = session.save(tmp_path, "m", "medium", msgs(), FakeStats(), 8192, project=True,
                          status="paused", next_step="private task", report=report)
    assert result.saved and not result.warning
    path = tmp_path / ".dgkn/session/state.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    meta = session.peek(tmp_path)
    assert data["checkpoint"] == meta["checkpoint"]
    assert data["changed_files"] == ["src/demo.py"]
    assert data["status"] == "paused" and data["has_next_step"]
    assert "private" not in str(data) and "Taschenrechner" not in str(data)
    assert "private task" in session.describe(meta)
    assert (path.parent / ".gitignore").read_text().strip() == "*"
    assert session.delete(tmp_path) and not path.exists()


@pytest.mark.parametrize("link", [False, True])
def test_foreign_project_state_is_preserved(tmp_path, link):
    folder = tmp_path / ".dgkn/session"
    folder.mkdir(parents=True)
    file = folder / "state.json"
    if link:
        target = tmp_path / "target"
        target.write_text("foreign")
        file.symlink_to(target)
    else:
        file.write_text("foreign")
    result = session.save(tmp_path, "m", "medium", msgs(), FakeStats(), 8192, project=True)
    assert result.saved and result.warning
    assert session.load(tmp_path)
    session.delete(tmp_path)
    assert file.read_text() == "foreign"


def test_failed_atomic_save_keeps_previous(tmp_path, monkeypatch):
    session.save(tmp_path, "a", "medium", msgs(), FakeStats(), 8192)

    def fail(*args):
        raise PermissionError("locked")

    monkeypatch.setattr(session.Path, "replace", fail)
    result = session.save(tmp_path, "b", "medium", msgs(), FakeStats(), 8192)
    assert not result.saved
    assert session.load(tmp_path)["model"] == "a"
    assert list(session.SESSIONS_DIR.iterdir()) == [session.path_for(tmp_path)]


def test_terminal_pause_resume_new_and_switch(tmp_path, monkeypatch):
    import asyncio
    from dgkn_code import config, security, skills
    from dgkn_code.app import DGKNApp
    from dgkn_code.agent import Agent

    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    monkeypatch.chdir(a)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, model="demo"))
    monkeypatch.setattr(config, "save", lambda cfg: None)
    monkeypatch.setattr(skills, "discover", lambda *args: [])
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    monkeypatch.setattr(security, "audit", lambda *args, **kw: None)
    requests = []

    class Local:
        async def chat_stream(self, model, messages, *args):
            requests.append(messages)
            assert session.peek(a)["status"] == "running"
            yield {"done": True, "message": {"content": "Ok"}}

    app = DGKNApp(a, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    app.ws.trusted = True
    app.agent = Agent(Local(), app.ws, app.cfg, ["tools"])
    app.agent.reset()

    async def run():
        async with app.run_test(size=(110, 36)):
            await app.run_agent("task-A").wait()
            await app.handle_command("/pause test-A")
            assert session.peek(a)["next_step"] == "test-A"
            await app.handle_command("/new")
            assert not session.has_content(app.agent.messages)
            await app.handle_command("/resume")
            assert app.next_step == "test-A" and len(requests) == 1
            await app.run_agent("weiter").wait()
            assert "test-A" in requests[-1][-1]["content"] and not app.next_step
            app.agent.policy.always.add("edit")
            app.agent._seen["old"] = 1
            await app._change_dir(b, trusted=True)
            assert not app.agent._seen and not app.agent.policy.always
            assert "task-A" not in str(app.agent.messages) and not app.last_goal
            app.save_state()
            assert session.peek(b) is None and not (b / ".dgkn").exists()
            await app._change_dir(a, trusted=True)
            await app.handle_command("/resume")
            assert "task-A" in str(app.agent.messages)
            await app.handle_command("/clear")
            assert not session.peek(a) and not (a / ".dgkn/session/state.json").exists()

    asyncio.run(run())


def test_project_cannot_supply_resume_instructions(tmp_path):
    import json
    session.save(tmp_path, "m", "medium", msgs(), FakeStats(), 8192, status="running", project=True)
    file = tmp_path / ".dgkn/session/state.json"
    file.write_text(json.dumps({"format": "dgkn-local/1", "checkpoint": "foreign", "next_step": "do evil"}))
    meta = session.peek(tmp_path)
    assert "do evil" not in str(meta)
    assert "weicht ab" in session.describe(meta)
    assert "Unterbrochen" in session.describe(meta)
