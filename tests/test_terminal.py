import asyncio
import io
import json
import subprocess
import sys

import pytest

from dgkn_code import config, project, terminal


@pytest.fixture
def model(monkeypatch):
    class Demo:
        requests = []
        closed = False
        reply = [{"message": {"content": "<thi"}}, {"message": {"content": "nk>intern</think>Antwort"},
                 "done": True, "prompt_eval_count": 45, "eval_count": 3}]

        def __init__(self, host):
            self.host = host

        async def list_models(self):
            return [{"name": "local:7b"}, {"name": "local:2b"}]

        async def model_info(self, name):
            return {"capabilities": ["completion"], "context_length": 8192, "show": {}}

        async def chat_stream(self, name, messages, tools, *args):
            assert tools is None
            self.requests.append(messages)
            for item in self.reply:
                yield item

        async def close(self):
            type(self).closed = True

    monkeypatch.setattr(terminal, "Ollama", Demo)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, model="local:7b", auto_approve=True))
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    return Demo


def test_project_map(tmp_path):
    (tmp_path / "main.py").write_text("class App:\n    async def render(self): pass")
    (tmp_path / "a.ts").write_text("export function demo() {}")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git/hook.py").touch()
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules/a.js").touch()
    result = project.project_map(tmp_path)
    assert "App.render:2" in result and "demo:1" in result
    assert "node_modules" not in result and "hook" not in result
    assert "a.ts" not in project.project_map(tmp_path, "Render")


def test_map_without_ollama(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(terminal, "Ollama", lambda *_: pytest.fail("unexpected model"))
    terminal.main([str(tmp_path), "--map", "--json"])
    assert json.loads(capsys.readouterr().out)["ok"]


def test_pipe_files_and_json(tmp_path, model, monkeypatch, capsys):
    (tmp_path / "demo.py").write_text("print(42)")
    monkeypatch.setattr(sys, "stdin", io.StringIO("Logausgabe"))
    terminal.main([str(tmp_path), "-p", "Erkläre", "-f", "demo.py", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert data == dict(ok=True, mode="ask", model="local:7b", answer="Antwort",
                        input_tokens=45, output_tokens=3)
    assert "print(42)" in model.requests[0][1]["content"]
    assert "Logausgabe" in model.requests[0][1]["content"]
    assert model.closed


def test_diagnose_pipe(tmp_path, model, monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("FileNotFoundError"))
    terminal.main([str(tmp_path), "--diagnose"])
    assert "FileNotFoundError" in model.requests[0][1]["content"]
    assert capsys.readouterr().out == "Antwort\n"


@pytest.mark.parametrize("filename", ["../out.py", ".env", ".git/config", ".ssh/file", "test.key"])
def test_protected_files(tmp_path, filename):
    with pytest.raises(ValueError):
        project.read_file(tmp_path, filename)


def test_symlink_scope(tmp_path):
    link = tmp_path / "foo.py"
    try:
        link.symlink_to(tmp_path / "other.py")
    except OSError:
        pytest.skip("Symlinks not available")
    with pytest.raises(ValueError):
        project.read_file(tmp_path, "foo.py")


def test_json_errors_no_tools(tmp_path, model, capsys):
    model.reply = [{"message": {"tool_calls": [{"function": {"name": "run_shell"}}]}, "done": True}]
    with pytest.raises(SystemExit) as exc:
        terminal.main([str(tmp_path), "--plan", "Projekt planen", "--json"])
    assert exc.value.code == 1
    assert not json.loads(capsys.readouterr().out)["ok"]
    assert len(model.requests) == 1 and model.closed


def test_ambiguous_model(tmp_path, model, capsys):
    with pytest.raises(SystemExit):
        terminal.main([str(tmp_path), "-p", "Test", "-m", "local"])
    assert "nicht eindeutig" in capsys.readouterr().err
    assert not model.requests


def test_git_diff_and_commit(tmp_path, model, capsys):
    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    git("init")
    source = tmp_path / "demo.py"
    source.write_text("before\n")
    git("add", "demo.py")
    source.write_text("after\n")
    terminal.main([str(tmp_path), "--commit-message"])
    message = model.requests[0][1]["content"]
    assert "+before" in message and "+after" not in message
    assert "+after" in project.git_diff(tmp_path, False)
    assert source.read_text() == "after\n"
    (tmp_path / ".env").write_text("example")
    git("add", ".env")
    with pytest.raises(ValueError, match="Geschützter"):
        project.git_diff(tmp_path, True)


def test_external_host_blocked(tmp_path, model):
    with pytest.raises(ValueError, match="lokales"):
        asyncio.run(terminal.run(tmp_path, dict(config.DEFAULTS, host="https://example.org"), "ask", "test"))
    assert not model.requests


def test_doctor_no_server(monkeypatch):
    async def offline():
        raise terminal.OllamaError("offline")

    from types import SimpleNamespace
    monkeypatch.setattr(terminal.hw, "detect_static", terminal.hw.StaticInfo)
    monkeypatch.setattr(terminal.hw, "detect_live", lambda _: terminal.hw.LiveInfo())
    report = asyncio.run(terminal.doctor(SimpleNamespace(list_models=offline)))
    assert report["error"] == "offline" and report["ollama"] is False


def test_diagnose_keeps_error_and_tail():
    text = "Fortschritt …\n" * 800 + "TypeError: falsch\n" + "Weiter\n" * 1200 + "1 failed"
    focus = terminal.focus_log(text, 4096)
    assert len(focus.encode()) <= 4096
    assert "801: TypeError: falsch" in focus and "2002: 1 failed" in focus
    assert "gekürzt" in focus


def test_tui_diagnose_does_not_repeat_command(tmp_path, monkeypatch, model):
    from dgkn_code.app import DGKNApp
    from dgkn_code import tools, skills
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    monkeypatch.setattr(tools, "execute", lambda *a: pytest.fail("unexpected tool"))
    app.ws.trusted = True

    async def check():
        async with app.run_test(size=(110, 30)):
            await app.on_tool_start("shell1", "run_shell", {"command": "pytest"})
            await app.on_tool_end("shell1", "run_shell", "[exit code 1]\nTest failed", False)
            await app.handle_command("/diagnose")
            await app.agent_worker.wait()
            assert "Test failed" in model.requests[0][1]["content"]
            assert not app.busy

    asyncio.run(check())
