import asyncio
import subprocess

import pytest

from dgkn_code import config, connectors, intent, links, skills, ssh_client, vault
from dgkn_code.app import DGKNApp


@pytest.mark.parametrize("text,command", [
    ("Verbinde mich per SSH mit 192.168.1.12 als pi auf Port 2222", "/connect ssh pi@192.168.1.12:2222"),
    ("Verbinde mich mit pi@server:22 per SSH", "/connect ssh pi@server:22"),
    ("Ich will SSH pi@192.168.1.20 verbinden", "/connect ssh pi@192.168.1.20"),
    ("Öffne SSH-Terminal", "/ssh"),
    ("Öffne SSH Terminal für pi@[::1]:2200", "/ssh pi@[::1]:2200"),
])
def test_intent(text, command):
    assert intent.match(text).command == command


@pytest.mark.parametrize("target", ["--help", "x:0", "x:65536", "me@host:abc", "pi:pw@host", "a@b@c",
                                    "user@-host", "host command", "host;id", "999.0.1.2", "[:::]", "a@host\n"])
def test_invalid(target):
    with pytest.raises(ValueError):
        ssh_client.arguments(target)


def test_modes(tmp_path):
    assert intent.has_secret("Verbinde mich per SSH mit pi:pw@host")
    target = "pi@[fd00::1]:2222"
    args = ssh_client.arguments(target)
    assert args[-1] == "fd00::1" and args[args.index("-p")+1] == "2222"
    assert args[args.index("-l")+1] == "pi" and "-F" in args
    assert "-oBatchMode=yes" in args and "-oStrictHostKeyChecking=yes" in args
    assert "-F" not in ssh_client.arguments("my-alias")
    test = ssh_client.arguments(target, check=True)
    assert test[-1] == "true" and "-oStrictHostKeyChecking=ask" in test
    assert "-oPreferredAuthentications=publickey" in test
    interactive = ssh_client.arguments(target, interactive=True)
    assert "-t" in interactive and "-oEscapeChar=none" in interactive
    link = asyncio.run(links.prepare(tmp_path, "ssh " + target))
    assert asyncio.run(vault.restore(tmp_path, vault.recipe(link))) == link


def test_foreground(tmp_path, monkeypatch):
    monkeypatch.setattr(connectors, "executable", lambda *a: "ssh")
    monkeypatch.setenv("DGKN_TEST_SECRET", "private")
    def run(argv, cwd, env):
        assert argv[-1] == "host"
        assert "DGKN_TEST_SECRET" not in env
        assert env["SSH_ASKPASS_REQUIRE"] == "never"
        return subprocess.CompletedProcess(argv, 0)
    monkeypatch.setattr(subprocess, "run", run)
    ssh_client.foreground(tmp_path, "pi@host")


def test_tui_choice(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, auto_approve=True))
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    app.ws.trusted = True
    calls = []

    def foreground(root, target, check=False):
        calls.append((target, check))
        if target == "pi@other":
            raise ValueError("failed")

    monkeypatch.setattr(app, "ssh_foreground", foreground)

    async def run():
        async with app.run_test(size=(110, 36)) as pilot:
            async def submit(command, key):
                await app.handle_command(command)
                await pilot.pause(.2)
                await pilot.press(key)
                await app.agent_worker.wait()
            await submit("/connect ssh pi@host:2222", "enter")
            assert not calls and not app.ws.link
            await submit("/connect ssh pi@host:2222", "j")
            assert app.ws.link.target == "pi@host:2222"
            await submit("/connect ssh pi@other", "j")
            assert app.ws.link.target == "pi@host:2222"
            await submit("/ssh", "enter")
            await submit("/ssh", "j")
            assert calls == [("pi@host:2222", True), ("pi@other", True), ("pi@host:2222", False)]
    asyncio.run(run())
