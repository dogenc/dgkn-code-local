import asyncio
import io
import json
import time
from types import SimpleNamespace

import httpx
import pytest
from PIL import Image

from dgkn_code import (computer, config, intelligence, jobs, lab, missions, security,
                       skills, terminal, workbench)
from dgkn_code.app import DGKNApp
from dgkn_code.ollama_client import Ollama, OllamaError


def job():
    return jobs.Job(1, "demo", time.monotonic())


def test_docker_limits(tmp_path, monkeypatch):
    monkeypatch.setattr(missions.connectors, "executable", lambda *_: "/bin/docker")
    arg = missions.command(tmp_path, "image", "id", "echo demo")
    assert set(("--pull=never", "--network=none", "--read-only", "--cap-drop=ALL", "--user=65534:65534")) <= set(arg)
    assert arg[-1] == "echo demo" and "--mount" not in arg and str(tmp_path) not in arg
    monkeypatch.setenv("DGKN_SANDBOX_IMAGE", "--privileged")
    with pytest.raises(ValueError):
        missions.image_name()
    with pytest.raises(ValueError):
        lab.test_plan("/overnight", "foo.py fix")
    assert lab.test_plan("/overnight", "foo.py fix -- check")[-1] == 8


@pytest.mark.parametrize("passing", [True, False])
def test_autopilot(tmp_path, monkeypatch, passing):
    file = tmp_path / "demo.py"
    file.write_bytes(b"x = 1")
    (tmp_path / ".env").write_text("private")
    runs = []
    async def execute(root, source, image, check):
        assert not (source / ".env").exists() and check == "check"
        runs.append((source / file.name).read_text())
        return (0, "OK") if passing and len(runs) == 3 else (1, "broken")

    async def generate(root, cfg, mode, prompt, stdin):
        if mode == "ask":
            return {"answer":"review"}
        assert "broken" in stdin
        n = len(runs)
        return {"answer":json.dumps({"edits":[{"old":str(n), "new":str(n+1)}]}), "model":"demo"}

    monkeypatch.setattr(missions, "execute", execute)
    monkeypatch.setattr(terminal, "run", generate)
    task = job()
    state = asyncio.run(missions.run(task, tmp_path, {}, "image",
                                    *lab.test_plan("/autopilot", "demo.py fix -- check")))
    assert file.read_bytes() == b"x = 1"
    if passing:
        assert task.draft.candidate == b"x = 3" and state == "Entwurf" and "review" in task.output
        file.write_bytes(b"x = 9")
        with pytest.raises(ValueError):
            task.draft.verify(tmp_path)
    else:
        assert len(runs) == 4 and task.draft is None


def test_private_snapshot_and_replay(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path / "private")
    root = tmp_path / "work"
    root.mkdir()
    file = root / "test.py"
    file.write_bytes(b"x=1")
    workbench.snapshot(root, file.name)
    file.write_bytes(b"x=2")
    task = job()
    asyncio.run(workbench.restore(task, root, file.name))
    assert task.draft.candidate == b"x=1" and file.read_bytes() == b"x=2"
    workbench.journal(root, "/restore", "start")
    assert "/restore" in workbench.journal(root)
    path = root / ".dgkn/session/missions.json"
    assert "test.py" not in path.read_text()
    path.unlink()
    path.symlink_to(file)
    with pytest.raises(ValueError):
        workbench.journal(root, "/restore", "stop")
    assert file.read_bytes() == b"x=2"


def test_symbol_boundaries(tmp_path, monkeypatch):
    file = tmp_path / "demo.py"
    file.write_bytes(b"import math\ndef f():\n    return math.sqrt(4)\nother=7\n")
    assert "math.sqrt" in intelligence.outline(tmp_path, file.name)
    async def response(*args, **kwargs):
        return {"answer": text}
    monkeypatch.setattr(terminal, "run", response)
    task = job()
    text = "def f(): return 42\nother=0"
    with pytest.raises(ValueError):
        asyncio.run(intelligence.edit_symbol(task, tmp_path, {}, file.name, "f", "goal"))
    text = "def f(): return 42"
    asyncio.run(intelligence.edit_symbol(task, tmp_path, {}, file.name, "f", "goal"))
    assert task.draft.candidate.endswith(b"return 42\nother=7\n")


def test_pixel_diff(tmp_path):
    path = tmp_path / "demo.png"
    def png(color):
        data = io.BytesIO()
        Image.new("RGB", (20, 20), color).save(data, "PNG")
        return data.getvalue()
    assert "Erste" in workbench.compare(path, png("white"))
    assert "0.00 %" in workbench.compare(path, png("white"))
    assert "100.00 %" in workbench.compare(path, png("blue"))


def test_compatible_text_only():
    async def run():
        client = Ollama("http://127.0.0.1:1234/v1")
        await client.close()
        def fake(request):
            if request.method == "GET":
                return httpx.Response(200, json={"data":[{"id":"demo"}]})
            return httpx.Response(200, json={"choices":[{"message":{"content":"yes"}}]})
        client.client = httpx.AsyncClient(transport=httpx.MockTransport(fake))
        try:
            assert (await client.list_models())[0]["name"] == "demo"
            assert (await client.model_info("demo"))["capabilities"] == ["completion"]
            chunks = [c async for c in client.chat_stream("demo", [], None, {}, None)]
            assert chunks[0]["message"]["content"] == "yes"
            with pytest.raises(OllamaError):
                await anext(client.chat_stream("demo", [], [{}], {}, None))
            client.host = "https://example.org/v1"
            with pytest.raises(OllamaError):
                await client.list_models()
        finally:
            await client.close()
    asyncio.run(run())


def test_navigation_guards(monkeypatch):
    monkeypatch.delenv("DGKN_ALL_SCREENS", raising=False)
    user = SimpleNamespace(GetForegroundWindow=lambda: 1, GetAsyncKeyState=lambda key: 0)
    computer.check_focus(user, (1, False))
    with pytest.raises(ValueError):
        computer.check_focus(user, (2, False))
    user.GetAsyncKeyState = lambda key: 32768
    with pytest.raises(ValueError):
        computer.check_focus(user, (1, False))
    with pytest.raises(ValueError):
        computer.preview("desktop_key", {"key":"alt+f4"})


def test_mission_control(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, auto_approve=True))
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    monkeypatch.setattr(security, "audit", lambda *a, **kw: None)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    app.detect_hardware = app._poll_tick = lambda: None
    app.ws.trusted = True
    async def run():
        async with app.run_test(size=(110, 30)) as pilot:
            for cmd, key in [("/verify", "enter"), ("/mission", "escape")]:
                await app.handle_command(cmd)
                await pilot.pause(.2)
                assert type(app.screen).__name__ == ("PermissionScreen" if cmd == "/verify" else "MissionScreen")
                await pilot.press(key)
                await asyncio.wait_for(app.agent_worker.wait(), 3)
                assert not app.job_pool.items
    asyncio.run(run())


def test_dgknuse_limits_and_no_shell():
    from dgkn_code import dgknuse
    async def stream(model, messages, schemas, *args):
        if schemas:
            assert {s["function"]["name"] for s in schemas} == computer.INPUTS
        yield {"done":True, "message":{"tool_calls":[{"function":call}]}}
    client = SimpleNamespace(chat_stream=stream)
    def step(final=False):
        return asyncio.run(dgknuse.decide(client, {"model":"x", "num_ctx":4096}, "goal", "png", [], final=final))
    call = {"name":"run_shell", "arguments":{}}
    with pytest.raises(ValueError):
        step()
    call = {"name":"desktop_key", "arguments":{"key":"tab"}}
    assert step() == ("desktop_key", {"key":"tab"})
    with pytest.raises(ValueError):
        step(final=True)


def test_mesh_uses_stdin_only(tmp_path, monkeypatch):
    commands = []
    async def capture(argv, cwd, error, **kwargs):
        assert kwargs["stdin"].read() == b"private input"
        assert "private input" not in str(argv)
        assert "-oStrictHostKeyChecking=yes" in argv and "-oBatchMode=yes" in argv
        commands.append(argv[-1])
        return "fine"
    monkeypatch.setattr(lab.connectors, "executable", lambda *_:"ssh")
    monkeypatch.setattr(lab.connectors, "capture", capture)
    asyncio.run(lab.mesh(job(), tmp_path, ["host1", "host2"], b"private input"))
    assert len(set(commands)) == 2


def test_semantic_index(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path / "private")
    root = tmp_path / "work"
    root.mkdir()
    (root / "maths.py").write_text("def add(x,y): return x+y")
    (root / ".env").write_text("private")
    async def info(name):
        return {"capabilities":["embedding"],"show":{}}
    async def post(url, json, **kwargs):
        assert "private" not in str(json)
        return httpx.Response(200, request=httpx.Request("POST",url),
                              json={"embeddings":[[1.,2.] for _ in json["input"]]})
    cfg = {"host":"http://localhost:11434"}
    client = SimpleNamespace(model_info=info, client=SimpleNamespace(post=post), compat=False, host=cfg["host"])
    result = asyncio.run(intelligence.semantic(root, client, cfg, "test", "sum"))
    assert "maths.py" in result and "1.000" in result


def test_reverse_imports(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path / "private")
    root = tmp_path / "work"
    folder = root / "src/pkg"
    folder.mkdir(parents=True)
    (folder / "maths.py").write_text("import pkg.api")
    (folder / "api.py").write_text("from . import maths")
    (root / "test_api.py").write_text("import pkg.api")
    result = intelligence.impact(root, "src/pkg/maths.py")
    assert "Test · test_api.py" in result and "2 mögliche" in result


def test_dgknuse_loop(monkeypatch):
    from dgkn_code import dgknuse
    async def info(name):
        return {"show":{}, "capabilities":["vision","tools"]}
    approved = []
    async def approve(name, *args):
        approved.append(name)
        return "yes"
    async def pause(*args):
        pass
    async def decide(*args, final):
        return (None, "no change") if final else ("desktop_key", {"key":"tab"})
    monkeypatch.setattr(computer, "limits", lambda *args: {"desktop_click":""})
    monkeypatch.setattr(computer, "capture", lambda *_: ("image", (0, Image.new("RGB", (4,4)))))
    monkeypatch.setattr(computer, "keypress", lambda *a, **k: None)
    monkeypatch.setattr(dgknuse, "decide", decide)
    monkeypatch.setattr(asyncio, "sleep", pause)
    app = SimpleNamespace(client=SimpleNamespace(model_info=info), ws=SimpleNamespace(link=None,trusted=True),
                          info=pause, ask_permission=approve, cfg={"model":"demo"},
                          agent=SimpleNamespace(capabilities=["tools","vision"]))
    asyncio.run(dgknuse.run(app, "tab"))
    assert approved == ["screen_view", "desktop_key"]
