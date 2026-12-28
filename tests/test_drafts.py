import asyncio
import codecs
import json

import pytest

from dgkn_code import config, drafts, security, skills, terminal, tools
from dgkn_code.app import DGKNApp


def edits(*pairs):
    return json.dumps({"edits": [{"old": a, "new": b} for a, b in pairs]})


def test_draft_preserves_encoding_and_line_breaks(tmp_path):
    path = tmp_path / "demo.py"
    source = codecs.BOM_UTF8 + b"x = 1\r\ny = 2\r\n"
    path.write_bytes(source)
    proposal = drafts.propose(path.name, source, source, edits(("1\n", "3\n"), ("2", "4")))
    assert proposal.candidate == codecs.BOM_UTF8 + b"x = 3\r\ny = 4\r\n"
    assert "Python-Syntax OK" in proposal.check
    ws = tools.Workspace(tmp_path, trusted=True)
    proposal.apply(ws)
    assert path.read_bytes() == proposal.candidate
    ws.history.apply(tmp_path, False, ws.history.peek(tmp_path, False))
    assert path.read_bytes() == source


@pytest.mark.parametrize("answer", [
    "kein JSON", "{}", edits(("a", "x")), edits(("aba", "x"), ("ba", "y")),
    edits(("aba", "")), edits(("aba", "ab\x1b")), edits(("aba", "aba")),
    json.dumps({"edits": [{"old": "aba", "new": "x", "path": "other"}]}),
])
def test_bad_proposals(answer):
    with pytest.raises(ValueError):
        drafts.propose("a.txt", b"aba", b"aba", answer)


@pytest.mark.parametrize("name, error", [("a.py", SyntaxError), ("a.json", ValueError)])
def test_bad_syntax(name, error):
    with pytest.raises(error):
        drafts.propose(name, b"1", b"1", edits(("1", "{")))


def test_blocked_inputs_and_conflicts(tmp_path):
    path = tmp_path / "file.txt"
    path.write_bytes(b"before")
    proposal = drafts.propose(path.name, b"before", b"before", edits(("before", "after")))
    ws = tools.Workspace(tmp_path, trusted=True)
    path.write_bytes(b"intervening")
    with pytest.raises(ValueError):
        proposal.apply(ws)
    assert path.read_bytes() == b"intervening" and not ws.history.past
    secret = tmp_path / ".env"
    secret.write_bytes(b"before")
    path.unlink()
    path.symlink_to(secret)
    for name in (path.name, ".env", "../outside"):
        with pytest.raises(ValueError):
            drafts.snapshot(tmp_path, name)
    with pytest.raises(ValueError):
        proposal.apply(ws)
    assert secret.read_bytes() == b"before"


def test_team_uses_only_supplied_diff(tmp_path):
    assert terminal.prepare(tmp_path, "team", "Check", (), "my diff", False) == "my diff"


def test_draft_workflow(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, auto_approve=True))
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    monkeypatch.setattr(security, "audit", lambda *a, **kw: None)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    app.ws.trusted = True
    file = tmp_path / "my file.py"
    file.write_bytes(b"x = 1")
    (tmp_path / ".env").write_text("private")
    (tmp_path / "link").symlink_to(file)
    (tmp_path / "check.py").write_text(
        "from pathlib import Path\n"
        "assert not Path('.env').exists() and not Path('link').exists()\n"
        "assert Path('my file.py').read_bytes() == b'x = 3'\n"
        "Path('my file.py').write_text('only copy')\nprint('tested')\n")

    async def simulate(root, cfg, mode, goal, stdin, **kwargs):
        if mode == "team":
            assert "+x = 3" in stdin and "-x = 1" in stdin
            return {"answer": "reviewed"}
        assert mode == "draft"
        value = int(stdin[-1])
        return {"model": "demo", "answer": edits((str(value), str(value + 1)))}

    monkeypatch.setattr(terminal, "run", simulate)

    async def run():
        pool = app.job_pool
        async with app.run_test(size=(110, 30)) as pilot:
            async def confirm(command, key, change=False):
                await app.handle_command(command)
                await pilot.pause(.3)
                if change:
                    file.write_bytes(b"x = 9")
                await pilot.press(key)
                await app.agent_worker.wait()

            for number, line in enumerate(('/draft "my file.py" add one', '/refine 1 again', '/audit 2'), 1):
                await app.handle_command(line)
                await pool.get(number).task
            assert "reviewed" in pool.get(3).output
            assert pool.proposal(1).candidate == b"x = 2"
            await confirm("/try 2 python check.py", "enter")
            assert len(pool.items) == 3
            await confirm("/try 2 python check.py", "j")
            await asyncio.wait_for(pool.get(4).task, 10)
            assert pool.get(4).state == "Exit 0", pool.get(4).output
            assert "tested" in pool.get(4).output
            await confirm("/apply 2", "enter")
            assert file.read_bytes() == b"x = 1"
            await confirm("/apply 1", "j", change=True)
            assert file.read_bytes() == b"x = 9"
            file.write_bytes(b"x = 1")
            await confirm("/apply 2", "j")
            assert file.read_bytes() == b"x = 3"
            assert pool.get(2).state == "übernommen"
            await confirm("/undo", "j")
            assert file.read_bytes() == b"x = 1"

    asyncio.run(run())


def test_failed_replace_leaves_no_checkpoint_or_temp(tmp_path, monkeypatch):
    file = tmp_path / "demo.py"
    file.write_bytes(b"x = 1")
    proposal = drafts.propose(file.name, b"x = 1", b"x = 1", edits(("1", "2")))
    ws = tools.Workspace(tmp_path, trusted=True)

    def fail(*args):
        raise PermissionError("locked")

    monkeypatch.setattr("os.replace", fail)
    with pytest.raises(PermissionError):
        proposal.apply(ws)
    assert file.read_bytes() == b"x = 1"
    assert list(tmp_path.iterdir()) == [file] and not ws.history.past
