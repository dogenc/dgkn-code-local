import asyncio
import base64
import hashlib
import json
from types import SimpleNamespace
import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from dgkn_code import (
    config,
    control,
    drafts,
    fleet,
    operations,
    plugin_sdk,
    terminal,
    updater,
)


@pytest.fixture(autouse=True)
def private(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path / "config")
    for value in ("ROLE", "AUDIT_KEY", "MEMORY_KEY", "REPLICAS"):
        monkeypatch.delenv("DGKN_" + value, raising=False)


def test_role(monkeypatch):
    monkeypatch.setenv("DGKN_ROLE", "viewer")
    assert operations.main(["status"]) == 0
    assert operations.main(["repair", "a", "b"]) == 1
    with pytest.raises(SystemExit):
        terminal.main(["--ask", "hello"])
    with pytest.raises(PermissionError):
        updater.install(False, lambda _: True)
    assert control.verify()["events"] == 0


def test_audit():
    control.record("test", "start")
    control.record("test", "ok", 1)
    anchor = control.record("test", "error", 3)
    assert control.metrics()["test"]["mean_ms"] == 2000
    assert control.verify(anchor)["events"] == 3
    with control.database() as db:
        db.execute("delete from events where id=3")
    with pytest.raises(ValueError):
        control.verify(anchor)
    with control.database() as db:
        db.execute("update events set entry='{}' where id=1")
    assert operations.main(["remember", "hi"]) == 1
    with control.database() as db:
        assert db.execute("select count(*) from events").fetchone() == (2,)


def test_memory(monkeypatch):
    with pytest.raises(ValueError):
        control.memory("remember", "x" * 4097)
    control.memory("remember", "My private example")
    assert (
        b"My private example" not in (control.directory() / "state.sqlite").read_bytes()
    )
    assert control.memory("recall", "PRIVATE")[0][2] == "My private example"
    with monkeypatch.context() as m:
        m.setenv("DGKN_MEMORY_KEY", Fernet.generate_key().decode())
        with pytest.raises(InvalidToken):
            control.memory("recall", "")
    assert control.memory("forget", "1") == {"deleted": 1}
    assert control.memory("recall", "") == []


def test_plugin():
    p = control.directory() / "plugins" / "demo.json"
    p.parent.mkdir()
    data = plugin_sdk.manifest("demo", ["compile", "metrics"])
    p.write_text(json.dumps(data))
    assert plugin_sdk.load("demo") == data
    data["permissions"] = []
    p.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        plugin_sdk.load("demo")
    with pytest.raises(ValueError):
        plugin_sdk.manifest("demo", ["shell"])


def test_signed(tmp_path, monkeypatch):
    secret = Ed25519PrivateKey.generate()
    key = secret.public_key().public_bytes_raw()
    monkeypatch.setenv("DGKN_RELEASE_PUBLIC_KEY", base64.b64encode(key).decode())
    monkeypatch.setenv("DGKN_ROLE", "admin")
    monkeypatch.setattr(updater.sys, "prefix", str(tmp_path))
    calls = []
    monkeypatch.setattr(updater.subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    for version in ["90.0.0", "91.0.0"]:
        p = tmp_path / f"dgkn_code-{version}-py3-none-any.whl"
        p.write_bytes(b"wheel")
        signature = secret.sign(
            p.name.encode() + b"\n" + hashlib.sha256(p.read_bytes()).digest()
        )
        p.with_suffix(".whl.sig").write_bytes(signature)
        with pytest.raises(InvalidSignature):
            updater.verify(p.name, b"other", signature, key)
        assert updater.install(False, lambda _: True, p)["installed"] == version
        monkeypatch.setattr(config, "VERSION", version)
    assert updater.install(True, lambda _: True)["installed"] == "90.0.0"
    assert len(calls) == 3 and "--no-index" in calls[0]


@pytest.mark.parametrize(
    "partial,mismatch", [(True, False), (False, False), (False, True)]
)
def test_dispatch(monkeypatch, partial, mismatch):
    first = "http://localhost:1111"
    second = "http://localhost:2222"
    monkeypatch.setenv("DGKN_REPLICAS", second)
    calls = []
    fleet.cooldown.clear()
    fleet.served.clear()

    async def inventory(client, url):
        return {"a": url if mismatch else "abc"}

    monkeypatch.setattr(fleet, "inventory", inventory)

    async def chat(url, model):
        calls.append(url)
        if url == first:
            if partial:
                yield {"done": False}
                return
            raise fleet.OllamaError("offline")
        yield {"done": True}

    async def collect():
        owner = SimpleNamespace(host=first, _digests={}, client=None, _chat=chat)
        return [r async for r in fleet.dispatch(owner, "a", ())]

    if partial or mismatch:
        with pytest.raises(fleet.OllamaError):
            asyncio.run(collect())
        assert calls == [first]
    else:
        assert asyncio.run(collect()) == [{"done": True}]
        assert calls == [first, second]
    assert not any(fleet.loads.values())


@pytest.mark.parametrize("post", [True, False])
def test_repair(tmp_path, monkeypatch, post):
    p = tmp_path / "demo.py"
    p.write_bytes(b"x=0")

    async def run(job, *args, **kw):
        if kw.get("attempts"):
            job.draft = drafts.Draft(p.name, b"x=0", b"x=1", "diff", "pytest")
            return "Entwurf"
        return "bestanden" if post else "failed"

    monkeypatch.setattr(operations.missions, "run", run)
    task = operations.repair(tmp_path, {}, p.name, "fix", lambda text: "diff" in text)
    if post:
        assert asyncio.run(task)["applied"]
        assert p.read_bytes() == b"x=1"
        operations.restore(tmp_path, lambda _: True)
    else:
        with pytest.raises(ValueError, match="Post-check"):
            asyncio.run(task)
    assert p.read_bytes() == b"x=0"


def test_soak(monkeypatch, tmp_path):
    async def bad(*a):
        return {"answer": "wrong"}

    monkeypatch.setattr(terminal, "run", bad)
    assert asyncio.run(operations.soak(tmp_path, {}, 60, 0))["failed"] == 3
    assert control.metrics()["probe"]["errors"] == 3


def test_bilingual(monkeypatch, capsys):
    lines = iter(["lang en", "help", "quit"])
    monkeypatch.setenv("DGKN_LANG", "de")
    monkeypatch.setattr("builtins.input", lambda _: next(lines))
    assert operations.main(["console"]) == 0
    output = capsys.readouterr().out
    assert "Lokaler Betrieb" in output and "Verify audit chain" in output


def test_coding_probe(monkeypatch, tmp_path):
    async def bench(*a):
        return {"ok": False}

    async def bad(*a):
        return {"answer": "wrong"}

    monkeypatch.setattr(terminal, "run", bad)
    monkeypatch.setattr(operations, "benchmark", bench)
    result = asyncio.run(operations.soak(tmp_path, {}, 60, 0, True))
    assert result["coding_runs"] == 1 and result["failed"] == 3


def test_no_repair_if_green(monkeypatch, tmp_path):
    (tmp_path / "a.py").write_text("x=1")

    async def check(*a):
        return 0, "passed"

    monkeypatch.setattr(operations.missions, "execute", check)
    result = asyncio.run(
        operations.repair(tmp_path, {}, "a.py", "fix", lambda _: False)
    )
    assert result["ok"] and not operations.backup(tmp_path).exists()
