import asyncio
import json
from pathlib import Path
import subprocess

import pytest

from dgkn_code import config, connectors, jobs, knowledge, links, publish, routing, security, services, skills, terminal, tools
from dgkn_code.app import DGKNApp, ModelPicker
from dgkn_code.report import TaskReport


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path / ".private")
    monkeypatch.setattr(security, "audit", lambda *a, **k: None)


def test_git_branch_commit_and_confirmation(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init", "-q")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "test")
    git("remote", "add", "origin", "https://github.com/example/project.git")
    git("commit", "--allow-empty", "-m", "root")
    ws = tools.Workspace(tmp_path, trusted=True)

    class UI:
        answer = "no"
        edit = False

        async def ask_permission(self, action, args, title, preview, decision):
            assert action == "publish" and decision.danger and not decision.allowed
            if self.edit:
                (tmp_path / "demo.py").write_text("x=3")
                git("add", "demo.py")
            return self.answer

    ui = UI()
    asyncio.run(publish.approve(ws, ui, "branch feature/demo"))
    assert git("branch", "--show-current") != "feature/demo"
    ui.answer = "yes"
    asyncio.run(publish.approve(ws, ui, "branch feature/demo"))
    assert git("branch", "--show-current") == "feature/demo"
    (tmp_path / "demo.py").write_text("x=1")
    git("add", "demo.py")
    ui.edit = True
    with pytest.raises(ValueError, match="geändert"):
        asyncio.run(publish.approve(ws, ui, "commit example"))
    ui.edit = False
    asyncio.run(publish.approve(ws, ui, "commit example"))
    assert git("log", "-1", "--format=%s") == "example"
    git("remote", "set-url", "--push", "origin", "https://github.com/example/other.git")
    with pytest.raises(ValueError):
        publish.plan(tmp_path, "push")


def test_push_and_pr_pinned(tmp_path, monkeypatch):
    url = "https://github.com/example/demo.git"
    head = "b" * 40
    remote = "a" * 40

    def execute(root, argv):
        cmd = argv[2]
        return {"rev-parse": "" if argv[-1] == "--show-prefix" else head,
                "remote": url, "config": url, "branch": "work", "ls-remote": remote + " refs/heads/work",
                "log": "change", "merge-base": ""}[cmd]

    monkeypatch.setattr(publish, "execute", execute)
    monkeypatch.setattr(connectors, "executable", lambda n, root: n)
    plan = publish.plan(tmp_path, "push")
    assert plan.command == ("git", "push", "--no-follow-tags", url, head + ":refs/heads/work")
    with pytest.raises(ValueError):
        publish.plan(tmp_path, "pr-create main my title")
    remote = head
    plan = publish.plan(tmp_path, "pr-create main my title")
    assert plan.command[4] == "github.com/example/demo" and plan.command[-1] == "my title"


def test_local_knowledge(tmp_path):
    p = tmp_path / "demo.py"
    p.write_text("def calculate_sum(): pass")
    (tmp_path / ".private.py").write_text("calculate_sum secret")
    (tmp_path / "linked.py").symlink_to(p)
    assert "1 aktualisiert" in knowledge.index(tmp_path)
    assert "0 aktualisiert" in knowledge.index(tmp_path)
    hits = knowledge.find(tmp_path, "calculate_sum")
    assert "demo.py:1" in hits and "secret" not in hits and "linked" not in hits
    p.write_text("changed")
    assert not knowledge.find(tmp_path, "calculate_sum")
    knowledge.learn(tmp_path, "ImportError", "Paket prüfen")
    assert "Paket" in knowledge.recall(tmp_path, "ImportError")
    report = TaskReport()
    report.shell("pytest", "[exit code 1]\nFAILED test_calculate ValueError private log")
    report.changes.append({"path": "demo.py", "diff": "secret"})
    report.shell("pytest", "[exit code 0]\n1 passed")
    knowledge.remember_report(tmp_path, report)
    remembered = knowledge.recall(tmp_path, "ValueError")
    assert "demo.py" in remembered and "private log" not in remembered and "secret" not in remembered
    knowledge.clear(tmp_path)
    assert not knowledge.recall(tmp_path, "")


def test_routing():
    models = [{"name": "coder", "caps": {"tools"}, "context": 8192},
              {"name": "image", "caps": {"vision", "tools"}, "context": 8192},
              {"name": "think", "caps": {"thinking", "completion"}, "context": 16000}]
    for query, want in (("Plan erstellen", "think"), ("Kamera prüfen", "image"), ("Fix bug", "coder")):
        assert routing.choose(models, routing.task_kind(query), "image") == want
    with pytest.raises(ValueError):
        routing.choose(models[:1], "vision", "coder")


def test_manual_agent_menu(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, auto_approve=True))
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    app.ws.trusted = True
    Path("demo.py").write_bytes(b"x = 1")
    calls = []

    async def available(client, cfg):
        return [{"name": name} for name in ("local-a", "local-b")]

    async def run(root, cfg, mode, goal, stdin):
        calls.append((cfg["model"], mode))
        return {"answer": '{"edits":[{"old":"1","new":"2"}]}' if mode == "draft" else "ok"}

    monkeypatch.setattr(routing, "available", available)
    monkeypatch.setattr(terminal, "run", run)

    async def main():
        async with app.run_test(size=(110, 36)) as pilot:
            await app._menu_picked("/agents")
            assert app.prompt.value == "/agents "
            await app.handle_command("/agents demo.py change")
            await pilot.pause(.3)
            await pilot.press("escape")
            await app.agent_worker.wait()
            assert not app.job_pool.items
            await app.handle_command("/agents demo.py change")
            for n in range(3):
                await pilot.pause(.3)
                assert isinstance(app.screen, ModelPicker)
                if n == 1:
                    await pilot.press("down")
                await pilot.press("enter")
            await app.agent_worker.wait()
            job = app.job_pool.get(1)
            await job.task
            assert job.state == "Entwurf", job.output
            assert job.draft.candidate == b"x = 2" and Path("demo.py").read_bytes() == b"x = 1"
            assert calls == [("local-a", "ask"), ("local-b", "draft"), ("local-a", "ask")]

    asyncio.run(main())


@pytest.mark.parametrize("kind,action,args", [
    ("ssh", "restart", {"unit": "x;whoami"}), ("docker", "logs", {"container": "--all"}),
    ("mysql", "columns", {"table": "x;drop"}), ("postgres", "sample", {"table": "x", "limit": 999}),
    ("browser", "inspect", {"script":"alert(1)"}), ("discord", "channels", {"guild":"a/b"}),
    ("hardware", "upload", {"port": "custom"})])
def test_bad_calls(kind, action, args):
    with pytest.raises(ValueError):
        services.validate_args(kind, action, args)


def test_browser_project_constraint():
    for target in ("https://example.com", "http://127.0.0.1.evil", "http://a:b@localhost"):
        with pytest.raises(ValueError):
            services.validate_target("browser", target)
    services.validate_target("browser", "http://localhost:3000/dashboard")


def test_docker_ssh_and_hardware(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(services, "process", lambda root, name, args, *rest: calls.append((name,args)) or "ok")
    monkeypatch.setattr(services.devices, "_serial", lambda: [("serial-abc","ESP32","COM8",[], "COM8")])
    services.docker(tmp_path, "logs", {"container": "demo"})
    assert calls[-1] == ("docker", ["logs","--tail","100","demo"])
    services.ssh(tmp_path, "pi", "restart", {"unit": "demo.service"})
    assert "-oStrictHostKeyChecking=yes" in calls[-1][1]
    assert {"-oControlPath=none", "-oPermitLocalCommand=no", "-oPreferredAuthentications=publickey"} <= set(calls[-1][1])
    services.hardware(tmp_path, "bind", {"device": "serial-abc"})
    services.hardware(tmp_path, "upload", {})
    assert calls[-1][1][-2:] == ["--upload-port", "COM8"]
    with pytest.raises(ValueError):
        services.hardware(tmp_path/"other", "upload", {})


@pytest.mark.parametrize("kind,target,action,args", [
    ("slack", "", "messages", {"channel":"C1"}), ("discord", "", "messages", {"channel":"123"}),
    ("jira","demo.atlassian.net","issue",{"key":"ABC-1"})])
def test_collaboration(tmp_path, monkeypatch, kind, target, action, args):
    for key in services.SECRETS[kind]:
        monkeypatch.setenv(key, "private")
    responses = {"slack":{"ok":True,"messages":[{"text":"example"}]},
                 "discord":[{"content":"example"}], "jira":{"fields":{"summary":"example"}}}

    async def get(self, url, **kwargs):
        assert "private" not in url
        return services.httpx.Response(200, json=responses[kind])

    monkeypatch.setattr(services.httpx.AsyncClient, "get", get)
    link = asyncio.run(links.prepare(tmp_path, (kind+" "+target).strip()))
    assert "private" not in link.preview()
    assert "example" in asyncio.run(links.invoke(link, action, args))


@pytest.mark.parametrize("kind", ["postgres", "mysql"])
def test_database_read_only_and_limit(kind, monkeypatch):
    import sys
    from types import SimpleNamespace
    statements = []

    class DB:
        description = [("name",)]

        def cursor(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def execute(self, sql, args=()):
            statements.append((sql, args))

        def fetchall(self):
            return [("tasks",)]

        def close(self):
            pass

    driver = SimpleNamespace(connect=lambda *a, **kw: DB())
    monkeypatch.setitem(sys.modules, "psycopg" if kind == "postgres" else "pymysql", driver)
    monkeypatch.setenv("DGKN_POSTGRES_DSN", "example")
    monkeypatch.setenv("DGKN_MYSQL_JSON", "{}")
    result = services.database(kind, "sample", {"table": "tasks", "limit": 2})
    assert "READ ONLY" in statements[0][0]
    assert statements[-1][1] == (2,) and "tasks" in result
    with pytest.raises(ValueError):
        services.database(kind, "sample", {"table": "other"})


def test_no_connector_for_cloud_model(tmp_path, monkeypatch):
    from dgkn_code.agent import Agent
    monkeypatch.setattr(skills, "discover", lambda *a: [])
    ws = tools.Workspace(tmp_path, trusted=True)
    ws.link = links.Link(tmp_path, "demo", {"echo": "text"})
    agent = Agent(None, ws, dict(config.DEFAULTS, model="demo:cloud"), ["tools"])
    assert "connector_call" not in agent.tool_names()
    agent.cfg.update(model="demo", host="http://remote:11434")
    assert "connector_call" not in agent.tool_names()


def test_local_image_model(tmp_path, monkeypatch):
    logo = Path(__file__).parents[1] / "dgkn_code" / "horse.png"
    (tmp_path / "example.png").write_bytes(logo.read_bytes())

    class Client:
        async def list_models(self):
            return [{"name": "text"}, {"name": "vision"}, {"name": "remote:cloud"}]

        async def model_info(self, name):
            return {"capabilities": ["completion", name], "show": {}, "context_length": 8192}

        async def chat_stream(self, name, messages, tools, *args):
            assert name == "vision" and tools is None
            assert messages[-1]["images"][0].startswith("iVBOR")
            yield {"done": True, "message": {"content": "ok"}}

    cfg = dict(config.DEFAULTS, model="text")
    with pytest.raises(ValueError):
        asyncio.run(routing.image_analysis(Client(), cfg, tmp_path, "example.png", "Was?", False))
    result = asyncio.run(routing.image_analysis(Client(), cfg, tmp_path, "example.png", "Was?", True))
    assert result["model"] == "vision"
