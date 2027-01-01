import asyncio
import json
import subprocess
from types import SimpleNamespace
import httpx
import pytest
from dgkn_code import (
    config,
    control,
    fleet,
    language,
    operations,
    optimizer,
    policy,
    terminal,
    updater,
)
from dgkn_code.ollama_client import Ollama, OllamaError


def test_policy_binding():
    data = {
        "roles": {"1001": "viewer"},
        "image": "local:trusted",
        "host": "http://127.0.0.1:11434",
    }
    assert policy.resolve(data, "1001")["role"] == "viewer"
    with pytest.raises(PermissionError):
        policy.resolve(data, "1002")
    with pytest.raises(ValueError):
        policy.resolve(dict(data, host="https://example.org"), "1001")
    with pytest.raises(ValueError):
        policy.resolve(dict(data, roles={"1001": "other"}), "1001")


def test_machine_overrides_env(monkeypatch):
    monkeypatch.setattr(
        policy,
        "machine",
        lambda: dict(role="viewer", image="trusted", host="http://localhost:11434"),
    )
    for name in ("CONFIG_DIR", "CONFIG_FILE"):
        monkeypatch.setattr(config, name, getattr(config, name))
    for k in ("ROLE", "MODEL_PINS", "REPLICAS", "RELEASE_PUBLIC_KEY", "SANDBOX_IMAGE"):
        monkeypatch.setenv("DGKN_" + k, "admin")
    with pytest.raises(SystemExit) as exc:
        terminal.main(["--ops", "test"])
    assert exc.value.code == 1 and control.role() == "viewer"
    with pytest.raises(SystemExit):
        terminal.main(["--ask", "ignored"])


def test_menu_english(monkeypatch):
    from dgkn_code.app import COMMAND_GROUPS

    monkeypatch.setenv("DGKN_LANG", "en")
    translated = language.menu(COMMAND_GROUPS)
    assert sum(len(items) for _, items in translated) == 162
    for (_, items), (_, alt) in zip(COMMAND_GROUPS, translated, strict=True):
        assert [x[0] for x in items] == [x[0] for x in alt]
        assert all(language.ENGLISH[name] == desc for name, _, desc in alt)


def test_optimizer():
    async def running():
        return [{"name": "warm"}]

    async def info(name):
        return {
            "show": {"remote_host": "remote"} if name == "remote" else {},
            "capabilities": ["vision", "completion"]
            if name == "look"
            else ["tools", "completion"],
            "context_length": 4096,
        }

    client = SimpleNamespace(host="http://localhost:1111", ps=running, model_info=info)
    models = [
        dict(name=name, size=size)
        for name, size in [
            ("warm", 20),
            ("code", 8),
            ("remote", 3),
            ("look", 3),
            ("larger-code", 500),
        ]
    ]
    assert asyncio.run(optimizer.choose(client, models, "agent", 10))[0] == "code"
    assert asyncio.run(optimizer.choose(client, models, "vision", 10))[0] == "look"
    assert asyncio.run(optimizer.choose(client, models, "ask", 10))[0] == "warm"
    with pytest.raises(ValueError):
        asyncio.run(optimizer.choose(client, models, "vision", 1))


@pytest.mark.parametrize("match", [True, False])
def test_cold_replica(monkeypatch, match):
    monkeypatch.setenv("DGKN_REPLICAS", "http://localhost:2222")
    monkeypatch.setenv("DGKN_MODEL_PINS", json.dumps({"q": "a" * 64}))

    def response(req):
        if req.url.port == 1111:
            raise httpx.ConnectError("offline")
        if req.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={"models": [dict(name="q", digest=("a" if match else "b") * 64)]},
            )
        if req.url.path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["completion"]})
        return httpx.Response(200, json={"done": True, "message": {"content": "yes"}})

    async def run():
        client = Ollama("http://localhost:1111")
        await client.close()
        async with httpx.AsyncClient(transport=httpx.MockTransport(response)) as c:
            client.client = c
            assert (await client.list_models())[0]["name"] == "q"
            assert (await client.show("q"))["capabilities"] == ["completion"]
            assert [
                row["done"] async for row in client.chat_stream("q", [], None, {}, None)
            ] == [True]

    if match:
        asyncio.run(run())
    else:
        with pytest.raises(OllamaError):
            asyncio.run(run())


def test_gh_verify(monkeypatch):
    monkeypatch.setattr(updater.connectors, "executable", lambda *_: "gh")

    def verify(cmd, **kwargs):
        assert "--deny-self-hosted-runners" in cmd and "refs/tags/v3.0.0" in cmd
        assert "dogenc/dgkn-code-local/.github/workflows/release.yml" in cmd
        assert kwargs["check"]
        raise subprocess.CalledProcessError(1, cmd)

    monkeypatch.setattr(updater.subprocess, "run", verify)
    with pytest.raises(subprocess.CalledProcessError):
        updater.github_verify("dgkn_code-3.0.0-py3-none-any.whl", b"bad")
    with pytest.raises(ValueError):
        updater.github_verify("../outside", b"")


def test_invalid_pins(monkeypatch):
    monkeypatch.setenv("DGKN_MODEL_PINS", '{"model":"invalid"}')
    with pytest.raises(OllamaError):
        fleet.pins()


def test_soak_disconnected(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    async def missing(*a):
        raise OllamaError("offline")

    monkeypatch.setattr(terminal, "run", missing)
    r = asyncio.run(operations.soak(tmp_path, {}, 120, 0, endurance=True))
    assert not r["ok"] and r["unavailable"] == 3 and r["correct"] == 0
