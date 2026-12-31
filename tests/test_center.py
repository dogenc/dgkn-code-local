import asyncio
import json
import time
from types import SimpleNamespace as NS

import httpx
import pytest

from dgkn_code import config, drafts, jobs, missions, model_center as mc
from dgkn_code import quality, routing, session, terminal
from dgkn_code.ollama_client import Ollama
from dgkn_code.report import TaskReport

HOST = "http://localhost:11434"


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path / "private")
    monkeypatch.setattr(session, "SESSIONS_DIR", tmp_path / "private" / "sessions")
    root = tmp_path / "work"
    root.mkdir()
    return root


def test_history_and_ranking(local, monkeypatch):
    models = [dict(name=name, digest="rev", context=8192, caps={"tools"}) for name in ("coder", "general")]

    async def available(*args):
        return models

    monkeypatch.setattr(routing, "available", available)
    app = NS(client=None, cfg={"host": HOST, "model": "coder"}, ws=NS(link=None), hw_live=None)

    def ranked():
        return asyncio.run(mc.rank(app, "code"))[0]

    assert ranked()[0] == "coder"
    for _ in range(2):
        mc.record(mc.identity(HOST, models[0]), "code", 0, 3)
    assert ranked()[0] == "general"
    mc.record(mc.identity(HOST, models[1]), "tools", 0, 1)
    assert ranked() == ["coder"]
    models[1]["digest"] = "new"
    assert ranked()[0] == "general"
    assert "0.00/2" in mc.metrics(HOST)
    assert mc.evidence("http://127.0.0.1:1234") == {}
    assert not asyncio.run(mc.rank(app, "vision"))[0]
    assert not asyncio.run(mc.rank(app, "code", 9000))[0]


def test_fallback(local):
    messages = []

    async def info(text):
        messages.append(text)

    class Client:
        async def list_models(self):
            return [{"name": "other"}]

        async def model_info(self, name):
            return dict(show={}, capabilities=["tools"], context_length=8192)

    app = NS(
        client=Client(),
        cfg={"host": HOST},
        agent=NS(report=None, estimate_tokens=lambda: 1),
        ws=NS(link=None),
        hw_live=None,
        info=info,
    )
    for _ in range(2):
        asyncio.run(mc.observe(app, (HOST, "bad", "rev"), "code", time.monotonic(), True))
    assert len(messages) == 1 and "/model other" in messages[0]


def test_api_responses(local):
    seen = []

    def api(req):
        data = json.loads(req.content)
        seen.append((req.method, req.url.path, data))
        if req.url.path.endswith("pull"):
            return httpx.Response(
                200, content=b'{"status":"downloading","completed":5,"total":10}\n{"status":"success"}\n'
            )
        return httpx.Response(200, json={"done": True})

    async def run():
        client = Ollama(HOST)
        await client.close()
        client.client = httpx.AsyncClient(transport=httpx.MockTransport(api))
        output = []
        try:
            for action in ("pull", "update", "load", "unload", "delete"):
                await mc.lifecycle(client, action, "demo:1", 4096, output.append)
        finally:
            await client.close()
        assert "50 %" in output[0]

    asyncio.run(run())
    assert seen[-1][:2] == ("DELETE", "/api/delete")
    assert seen[2][2]["options"]["num_ctx"] == 4096 and seen[3][2]["keep_alive"] == 0


@pytest.mark.parametrize(
    "host", ["http://example.org", "http://localhost/v1", "http://user@localhost", "http://localhost/other"]
)
def test_management_is_local(host):
    with pytest.raises(ValueError):
        mc.local_api(NS(host=host, compat=host.endswith("v1")))


def test_hub_guards(local):
    class Client:
        host = HOST
        compat = False

        async def list_models(self):
            return [{"name": "demo:1"}]

        async def ps(self):
            return []

    app = NS(client=Client(), ws=NS(link=None), job_pool=NS(active=[]), cfg={"model": "demo:1"})

    async def reject(text):
        raise ValueError("abgebrochen")

    for cmd in [
        "delete demo:1",
        "pull x:cloud",
        "pull ../x:a",
        "pull demo:1",
        "update absent:1",
        "delete other:1",
    ]:
        with pytest.raises(ValueError) as err:
            asyncio.run(mc.hub(app, cmd, reject))
        assert "abgebrochen" not in str(err.value)
    with pytest.raises(ValueError, match="abgebrochen"):
        asyncio.run(mc.hub(app, "pull new:1", reject))


def test_memory_and_advisor():
    app = NS(
        client=NS(compat=False, host=HOST),
        smart_memory=True,
        job_pool=NS(active=[]),
        ws=NS(link=None),
        hw_live=NS(vram_total=8 * mc.GIB, vram_used=8 * mc.GIB, ram_avail=6 * mc.GIB, ram_total=8 * mc.GIB),
        usable_vram=lambda: 8 * mc.GIB,
        ram_for_models=lambda: 6 * mc.GIB,
    )
    assert mc.retention(app) == 0
    assert "coder:7b" in mc.advise(app, "code")
    app.hw_live.vram_used = 0
    assert mc.retention(app) == "5m"
    app.job_pool.active = [1]
    assert mc.retention(app) is None


def test_handover(local):
    app = NS(
        ws=NS(cwd=local),
        agent=NS(report=TaskReport(changes=[{"path": "demo.py"}])),
        last_goal="repair",
        cfg={"model": "test"},
        session_status="running",
        next_step="review",
    )
    session.handover(app)
    assert "demo.py" in session.handover_text(local) and "review" in session.handover_text(local)
    session.delete(local)
    assert not session.handover_path(local).exists()


def test_quality_checks(local):
    (local / "a.py").write_text("def f(x): return x")
    (local / "test_a.py").write_text("from a import f")
    before = (local / "a.py").read_bytes()
    draft = drafts.apply_edits("a.py", before, before, [{"old": "f(x)", "new": "f(x,y)"}])
    assert "Signatur" in quality.review(draft)
    assert "test_a.py" in quality.preflight(local, "a.py")
    assert quality.prepare(local, draft) == "python -m pytest -q -- ./test_a.py"
    assert "'./test_$(example).py'" in quality.test_command(["test_$(example).py"])


@pytest.mark.parametrize("proof", [True, False])
def test_pipeline(local, monkeypatch, proof):
    for name in ["a.py", "b.py"]:
        (local / name).write_text("x=0")

    async def generate(root, cfg, mode, goal, stdin):
        if mode == "ask":
            return {"answer": "review"}
        return {
            "answer": json.dumps({"files": [{"id": i, "edits": [{"old": "0", "new": "1"}]} for i in [1, 2]]})
        }

    async def execute(root, source, image, cmd):
        assert cmd == "python -m pytest -q"
        if (source / "a.py").read_text() == "x=0":
            return 1, "1 failed"
        return 0, "1 passed" if proof else "OK"

    monkeypatch.setattr(terminal, "run", generate)
    monkeypatch.setattr(missions, "execute", execute)
    job = jobs.Job(1, "pipeline", time.monotonic())
    result = asyncio.run(
        quality.pipeline(job, local, {}, *quality.pipeline_inputs(local, "a.py b.py -- Fix"), "demo")
    )
    assert (result == "Paket") == proof
    assert bool(job.draft) == proof
    assert (local / "a.py").read_text() == "x=0"
    with pytest.raises(ValueError):
        quality.pipeline_inputs(local, "a.py test_demo.py -- fix")


def test_challenge(local, monkeypatch):
    from dgkn_code import challenge

    (local / ".env").write_text("private")

    async def available(*args):
        return [dict(name="model", digest="id")]

    async def generate(*args):
        return {"answer": "def solve(values): return values"}

    results = iter(challenge.TASKS)

    async def execute(root, source, image, cmd):
        assert [p.name for p in source.iterdir()] == ["solution.py"]
        assert cmd == "python -I solution.py"
        return 0, json.dumps(next(results)[3])

    monkeypatch.setattr(terminal, "run", generate)
    monkeypatch.setattr(missions, "execute", execute)
    monkeypatch.setattr(routing, "available", available)
    task = jobs.Job(1, "challenge", time.monotonic())
    asyncio.run(challenge.run(task, local, None, {"host": HOST}, "demo", ["model"]))
    assert "3/3" in task.output and "challenge" in mc.metrics(HOST)
    with pytest.raises(ValueError):
        challenge.program("print(1)", [])


def test_hub_stale_inventory_and_incomplete_pull(local):
    class Client:
        host = HOST
        compat = False
        installed = []

        async def list_models(self):
            return self.installed

    client = Client()
    app = NS(client=client, ws=NS(link=None), job_pool=NS(active=[]), cfg={})

    async def change(text):
        client.installed = [{"name": "new:1"}]

    with pytest.raises(ValueError, match="geändert"):
        asyncio.run(mc.hub(app, "pull new:1", change))

    async def incomplete():
        client.client = httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, content=b'{"status":"downloading"}\n')
            )
        )
        async with client.client:
            with pytest.raises(ValueError, match="nicht bestätigt"):
                await mc.lifecycle(client, "pull", "new:1", 4096, lambda _: None)

    asyncio.run(incomplete())


def test_api_secret_not_in_metrics():
    with pytest.raises(ValueError):
        mc.identity("http://user:pass@localhost:11434", {"name": "m"})
