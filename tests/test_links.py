import asyncio
import json
from pathlib import Path
import sqlite3
import sys

import pytest

from dgkn_code import config, connectors, links, security, skills, terminal
from dgkn_code.app import DGKNApp


def database(root):
    path = root / "local.db"
    db = sqlite3.connect(path)
    db.executescript("create table tasks(id integer primary key, title text);"
                     "insert into tasks(title) values ('Check'); create view shadow as select * from tasks;")
    db.close()
    return path


def test_sqlite_real_stdio(tmp_path):
    path = database(tmp_path)
    before = path.read_bytes()

    async def run():
        link = await links.activate(await links.prepare(tmp_path, "sqlite local.db"))
        assert set(link.catalog) == {"tables", "columns", "sample"}
        assert "table:string" in link.catalog["columns"]
        assert json.loads(await links.invoke(link, "tables", {}))["tables"] == ["tasks"]
        sample = json.loads(await links.invoke(link, "sample", {"table": "tasks", "limit": 1}))
        assert sample["rows"] == [[1, "Check"]]
        with pytest.raises(ValueError):
            await links.invoke(link, "columns", {"table": "tasks; DROP TABLE tasks"})
        with pytest.raises(ValueError):
            await links.invoke(link, "sql", {"text": "select 1"})
        assert path.read_bytes() == before

    asyncio.run(run())


def test_custom_stdio_allowlist_and_env(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setenv("DGKN_TEST_PRIVATE", "omitted")
    monkeypatch.setenv("DGKN_TEST_SHARED", "included")
    script = tmp_path / "example.py"
    script.write_text(
        "from mcp.server.fastmcp import FastMCP\nimport os\n"
        "m=FastMCP('test')\n@m.tool()\ndef echo(text:str)->str:\n"
        "    return text + os.environ['DGKN_TEST_SHARED'] + str('DGKN_TEST_PRIVATE' in os.environ)\n"
        "@m.tool()\ndef hidden()->str: return 'never'\nm.run(transport='stdio')\n")
    spec = {"command": sys.executable, "args": ["-I", str(script)], "envNames": ["DGKN_TEST_SHARED"],
            "tools": ["echo"]}
    (tmp_path / "mcp.json").write_text(json.dumps({"mcpServers": {"example": spec}}))

    async def run():
        link = await links.prepare(tmp_path, "mcp example")
        assert "included" not in link.preview()
        await links.activate(link)
        assert list(link.catalog) == ["echo"]
        assert await links.invoke(link, "echo", {"text": "test-"}) == "test-includedFalse"
        with pytest.raises(ValueError):
            await links.invoke(link, "hidden", {})

    asyncio.run(run())


def test_reject_project_config_and_bad_db(tmp_path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path / "profile")
    (root / "mcp.json").write_text('{"mcpServers":{"x":{"command":"bad"}}}')
    assert not links.settings()
    with pytest.raises(ValueError):
        links.custom(root, "x")
    database(tmp_path)
    with pytest.raises(ValueError):
        asyncio.run(links.prepare(root, "sqlite ../local.db"))
    (root / "link.db").symlink_to(tmp_path / "local.db")
    with pytest.raises(ValueError):
        asyncio.run(links.prepare(root, "sqlite link.db"))


def test_provider_pinning(tmp_path, monkeypatch):
    repo = "dogenc/dgkn-code-local"
    requests = []

    async def origin(root):
        return connectors.GITHUB, repo

    async def capture(argv, cwd, error):
        requests.append(argv[-1])
        return "[]"

    monkeypatch.setattr(connectors, "origin", origin)
    monkeypatch.setattr(connectors, "capture", capture)
    monkeypatch.setattr(connectors, "executable", lambda *a: "gh")

    async def run():
        nonlocal repo
        link = await links.activate(await links.prepare(tmp_path, "github"))
        await links.invoke(link, "prs", {})
        with pytest.raises(ValueError):
            await links.invoke(link, "pr", {"number": "5 --method POST"})
        repo = "different/other"
        with pytest.raises(ValueError, match="origin"):
            await links.invoke(link, "prs", {})
        assert requests == ["repos/dogenc/dgkn-code-local/issues?state=open&per_page=30",
                            "repos/dogenc/dgkn-code-local/pulls?state=open&per_page=15"]
    asyncio.run(run())


def test_login_uses_official_cli(tmp_path, monkeypatch):
    requests = []
    monkeypatch.setattr(connectors, "executable", lambda name, root: name)

    def simulate(argv, cwd):
        assert Path(cwd) != tmp_path
        requests.append(argv)
        return connectors.subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(connectors.subprocess, "run", simulate)
    terminal.main([str(tmp_path), "--login", "github"])
    terminal.main([str(tmp_path), "--login", "gitlab"])
    assert requests == [["gh", "auth", "login", "--hostname", "github.com", "--web"],
                        ["glab", "auth", "login", "--hostname", "gitlab.com"]]


def test_tui_connect_and_call_no_model(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, auto_approve=True))
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    monkeypatch.setattr(security, "audit", lambda *a, **kw: None)
    database(tmp_path)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    app.ws.trusted = True
    seen = []

    async def info(text):
        seen.append(text)

    monkeypatch.setattr(app, "info", info)

    async def run():
        async with app.run_test(size=(110, 36)) as pilot:
            async def submit(command, key):
                await app.handle_command(command)
                await pilot.pause(.3)
                await pilot.press(key)
                await app.agent_worker.wait()

            await submit("/connect sqlite local.db", "enter")
            assert app.ws.link is None
            await submit("/connect sqlite local.db", "j")
            assert app.ws.link.database == tmp_path / "local.db"
            await submit("/call tables", "enter")
            assert "Abgebrochen" in seen[-1]
            await submit('/call columns {"table":"tasks"}', "j")
            assert "title" in seen[-1]
            await app.handle_command("/connect off")
            await app.agent_worker.wait()
            assert app.ws.link is None

    asyncio.run(run())
