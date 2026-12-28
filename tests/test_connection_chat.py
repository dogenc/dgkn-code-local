import asyncio
import os

import pytest
from textual.widgets import Input

from dgkn_code import config, connectors, intent, links, routing, security, skills, vault
from dgkn_code.app import DGKNApp, ProfileInput


@pytest.mark.parametrize("text,command", [
    ("Ich will GitHub verbinden!", "/connect github"),
    ("Bitte verbinde mich mit GitHub", "/connect github"),
    ("Ich möchte mich bei GitHub anmelden", "/login github"),
    ("verbinde mich per SSH mit Mein-Pi", "/connect ssh Mein-Pi"),
    ("SSH verbinden", "/connect ssh"),
    ("Welche Modelle können GitHub verbinden?", "/connect models"),
    ("Teste mein Modell", "/connect test"),
    ("Sichere die Verbindung als Arbeit", "/vault save arbeit"),
    ("Öffne Profil arbeit", "/vault open arbeit"),
    ("Zeige meine Profile", "/vault list"),
    ("Zeig mir GitHub Issue 42", "/github issue 42"),
    ("verbinde Docker", "/connect docker"),
    ("Verbindung trennen", "/connect off"),
])
def test_chat(text, command):
    assert intent.match(text).command == command


@pytest.mark.parametrize("text", ["verbinde GitHub nicht", "SSH nicht verbinden", "Implementiere GitHub verbinden",
                                  "SSH -oProxyCommand=x verbinden", "Öffne Profil ../a"])
def test_unrelated(text):
    assert not intent.match(text)


@pytest.mark.parametrize("text", ["ghp_abcdefghij", "github_pat_0123456789", "Passwort ist hallo",
                                  "ssh://pi:secret@me", "-----BEGIN OPENSSH PRIVATE KEY-----"])
def test_secret(text):
    assert intent.has_secret(text)


def test_authenticated_profile(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path / ".dgkn")
    link = asyncio.run(links.prepare(tmp_path, "ssh private-host"))
    phrase = "a rather long test phrase"
    vault.save(link, "pi", phrase)
    path = vault.path_for(tmp_path, "pi")
    raw = path.read_bytes()
    assert b"private-host" not in raw and phrase.encode() not in raw
    assert security.is_sensitive(path)
    if os.name == "posix":
        assert path.stat().st_mode & 0o077 == 0
    assert asyncio.run(vault.restore(tmp_path, vault.read(tmp_path, "pi", phrase))) == link
    with pytest.raises(ValueError):
        vault.save(link, "pi", phrase)
    with pytest.raises(ValueError):
        vault.read(tmp_path, "pi", phrase + "x")
    for root, name in [(tmp_path / "other", "pi"), (tmp_path, "pi2"), (tmp_path, "pi")]:
        copy = vault.path_for(root, name)
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(raw if copy != path else raw[:-1] + bytes([raw[-1] ^ 1]))
        with pytest.raises(ValueError):
            vault.read(root, name, phrase)
    with pytest.raises(ValueError):
        vault.path_for(tmp_path, "../bad")


def test_changed_origin(tmp_path, monkeypatch):
    repo = "dogenc/dgkn-code-local"

    async def origin(root):
        return connectors.GITHUB, repo

    monkeypatch.setattr(connectors, "origin", origin)
    entry = vault.recipe(asyncio.run(links.prepare(tmp_path, "github")))
    repo = "some/other"
    with pytest.raises(ValueError, match="geändert"):
        asyncio.run(vault.restore(tmp_path, entry))


class Local:
    async def list_models(self):
        return [{"name": m} for m in ("good", "chat", "remote", "bad:cloud", "offline")]

    async def model_info(self, name):
        assert name != "bad:cloud"
        if name == "offline":
            raise ValueError()
        return dict(capabilities=["tools"] if name != "chat" else [], show={"remote_host": name == "remote"})

    async def chat_stream(self, name, messages, tools, options, think):
        assert name == "good" and len(messages) == 1
        assert tools[0]["function"]["name"] == "connector_probe"
        yield {"message": {"tool_calls": [{"function": {"name": "connector_probe", "arguments": {"value": 42}}}]}}
        yield {"done": True}


def test_models():
    client = Local()
    cfg = dict(host="http://localhost:11434", model="good")
    rows = asyncio.run(routing.connector_models(client, cfg))
    assert [m["name"] for m, reason in rows if not reason] == ["good"]
    assert asyncio.run(routing.probe(client, cfg))
    for model in ["chat", "remote", "bad:cloud", "offline"]:
        with pytest.raises(ValueError):
            asyncio.run(routing.probe(client, dict(cfg, model=model)))
    with pytest.raises(ValueError):
        asyncio.run(routing.probe(client, dict(cfg, host="https://example.org")))


def test_chat_without_model(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path / ".dgkn")
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, nl_commands=True))
    monkeypatch.setattr(config, "append_history", lambda line: pytest.fail("history"))
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    app.ws.trusted = True

    async def run():
        async with app.run_test(size=(110, 36)) as pilot:
            async def submit(value):
                app.focused.value = value
                await pilot.press("enter")
                await pilot.pause(.15)

            await submit("ghp_0123456789")
            assert not app.prompt.value
            await submit("SSH verbinden")
            assert isinstance(app.screen, ProfileInput)
            await submit("local-pi")
            await pilot.press("j")
            await app.agent_worker.wait()
            assert app.ws.link.target == "local-pi"
            await submit("Speichere Verbindung als heim")
            for _ in range(2):
                assert isinstance(app.focused, Input) and app.focused.password
                await submit("my private test phrase")
            await app.agent_worker.wait()
            assert vault.names(tmp_path) == ["heim"]
            await submit("Verbindung trennen")
            await app.agent_worker.wait()
            await submit("Öffne Profil heim")
            await submit("my private test phrase")
            await pilot.pause(.8)
            await pilot.press("enter")
            await app.agent_worker.wait()
            assert app.ws.link is None

    asyncio.run(run())


@pytest.mark.parametrize("text,command", [
    ("Zeig mir den SSH-Status", "/call status"),
    ("SSH Speicher", "/call disk"),
    ("Erstelle einen GitHub-Branch feature/Foo", "/github branch feature/Foo"),
    ("GitHub Commit Änderung testen", "/github commit Änderung testen"),
    ("Pushe den Branch auf GitHub", "/github push"),
    ("GitHub PR nach main Bessere Tests", "/github pr-create main Bessere Tests"),
])
def test_direct_actions(text, command):
    m = intent.match(text)
    assert m.command == command
    if command.startswith("/call"):
        assert m.service == "ssh"


def test_text_is_not_a_tool_call():
    class Fake(Local):
        async def chat_stream(self, *args):
            yield {"done": True, "message": {"content": "connector_probe(value=42)"}}

    assert not asyncio.run(routing.probe(Fake(), dict(host="http://localhost", model="good")))
