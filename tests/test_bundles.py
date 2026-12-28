import asyncio
import json
from pathlib import Path

import pytest

from dgkn_code import config, drafts, history, security, session, skills, terminal, tools
from dgkn_code.agent import Agent
from dgkn_code.app import DGKNApp
from dgkn_code.inspection import ReportScreen


def entry(number, old="1", new="2"):
    return {"id": number, "edits": [{"old": old, "new": new}]}


def setup_bundle(root):
    paths = [root / "calc.py", root / "test calc.py"]
    for path in paths:
        path.write_bytes(b"x = 1")
    inputs = [(p.name, p.read_bytes()) for p in paths]
    bundle = drafts.build_bundle(inputs, json.dumps({"files": [entry(2), entry(1)]}))
    return tools.Workspace(root, trusted=True), bundle, paths


@pytest.mark.parametrize("entries", [
    [], [entry(1)], [entry(2), entry(2)], [entry(True), entry(2)],
    [entry(1), entry(3)], [entry(1), dict(entry(2), path="../elsewhere")],
    [entry(1), entry(2, "absent")], [entry(1), entry(2, new="(")],
])
def test_bad_answer_rejected(entries):
    with pytest.raises((ValueError, SyntaxError)):
        drafts.build_bundle([("a.py", b"x=1"), ("b.py", b"x=1")], json.dumps({"files": entries}))


def test_paths():
    assert drafts.patch_args(r'"src\my file.py" other.py -- do this') == (
        [r"src\my file.py", "other.py"], "do this")
    for args in ("one -- goal", "a ./a -- goal", "a b", "a b c d e f -- goal"):
        with pytest.raises(ValueError):
            drafts.patch_args(args)


def test_group_conflict_does_not_touch_other_file(tmp_path):
    ws, bundle, (a, b) = setup_bundle(tmp_path)
    b.write_bytes(b"x = 3")
    with pytest.raises(ValueError):
        bundle.apply(ws)
    assert a.read_bytes() == b"x = 1" and not ws.history.past
    b.write_bytes(b"x = 1")
    bundle.apply(ws)
    item = ws.history.peek(tmp_path, False)
    b.write_bytes(b"x = 3")
    with pytest.raises(ValueError):
        ws.history.apply(tmp_path, False, item)
    assert a.read_bytes() == b"x = 2" and ws.history.past == [item]


@pytest.mark.parametrize("action", ["apply", "undo", "redo"])
def test_failed_second_write_rolls_back(tmp_path, monkeypatch, action):
    ws, bundle, paths = setup_bundle(tmp_path)
    h = ws.history
    if action != "apply":
        bundle.apply(ws)
    if action == "redo":
        h.apply(tmp_path, False, h.peek(tmp_path, False))
    expected = [p.read_bytes() for p in paths]
    past, future = list(h.past), list(h.future)
    replace = history.os.replace

    def locked(src, dst):
        if dst == paths[1]:
            raise PermissionError("locked")
        replace(src, dst)

    monkeypatch.setattr(history.os, "replace", locked)
    with pytest.raises(PermissionError):
        if action == "apply":
            bundle.apply(ws)
        else:
            redo = action == "redo"
            h.apply(tmp_path, redo, h.peek(tmp_path, redo))
    assert [p.read_bytes() for p in paths] == expected
    assert h.past == past and h.future == future
    assert set(tmp_path.iterdir()) == set(paths)


def test_concurrent_edit_not_overwritten_during_rollback(tmp_path, monkeypatch):
    ws, bundle, (a, b) = setup_bundle(tmp_path)
    replace = history.os.replace

    def changed(src, dst):
        if dst == b:
            a.write_bytes(b"external")
            raise PermissionError("locked")
        replace(src, dst)

    monkeypatch.setattr(history.os, "replace", changed)
    with pytest.raises(OSError, match="unvollständig.*calc.py"):
        bundle.apply(ws)
    assert a.read_bytes() == b"external" and b.read_bytes() == b"x = 1"


def test_terminal_bundle(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, auto_approve=True))
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    monkeypatch.setattr(security, "audit", lambda *a, **kw: None)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    app.ws.trusted = True
    monkeypatch.setattr(session, "SESSIONS_DIR", tmp_path / "private")
    monkeypatch.setattr(skills, "discover", lambda *args: [])
    app.agent = Agent(None, app.ws, app.cfg, ["tools"])
    app.agent.reset()
    a, b = Path("calc.py"), Path("test calc.py")
    a.write_bytes(b"x = 1")
    b.write_bytes(b"from calc import x\nassert x == 1\nprint(x)")
    original = (a.read_bytes(), b.read_bytes())
    calls = []

    async def simulate(root, cfg, mode, goal, stdin, **kwargs):
        calls.append(mode)
        if mode == "team":
            assert "+x = 2" in stdin and "+assert x == 2" in stdin
            return {"answer": "reviewed"}
        if mode == "patch":
            assert [f["path"] for f in json.loads(stdin)] == [a.name, b.name]
            return {"answer": json.dumps({"files": [entry(2), entry(1)]})}
        return {"answer": json.dumps({"edits": entry(1)["edits"]}), "model": "demo"}

    monkeypatch.setattr(terminal, "run", simulate)

    async def run():
        pool = app.job_pool
        async with app.run_test(size=(110, 36)) as pilot:
            async def confirm(command, key):
                await app.handle_command(command)
                await pilot.pause(.3)
                await pilot.press(key)
                await app.agent_worker.wait()

            for n, command in enumerate(('/patch calc.py "test calc.py" -- increase', '/audit 1',
                                         '/draft calc.py increase', '/draft "test calc.py" increase',
                                         '/bundle 3,4'), 1):
                await app.handle_command(command)
                await pool.get(n).task
            assert calls == ["patch", "team", "draft", "draft"]
            assert "reviewed" in pool.get(2).output
            assert pool.get(1).state == pool.get(5).state == "Paket"
            assert pool.get(1).draft == pool.get(5).draft
            await confirm('/try 1 python "test calc.py"', "j")
            await asyncio.wait_for(pool.get(6).task, 10)
            assert pool.get(6).state == "Exit 0" and pool.get(6).output.strip() == "2"
            await confirm("/apply 1", "enter")
            assert (a.read_bytes(), b.read_bytes()) == original
            await confirm("/apply 5", "j")
            assert len(app.ws.history.past) == 1
            index = json.loads((tmp_path / ".dgkn/session/state.json").read_text(encoding="utf-8"))
            assert index["changed_files"] == [a.name, b.name]
            await pilot.press("f4")
            assert isinstance(app.screen, ReportScreen)
            assert len(app.screen.items) == 2
            await pilot.press("escape")
            changed = tuple(data.replace(b"1", b"2") for data in original)
            assert (a.read_bytes(), b.read_bytes()) == changed
            await app.handle_command("/checkpoints")
            await confirm("/undo", "j")
            assert (a.read_bytes(), b.read_bytes()) == original
            await confirm("/redo", "j")
            assert (a.read_bytes(), b.read_bytes()) == changed

    asyncio.run(run())
