import asyncio
import json
from types import SimpleNamespace as NS

import pytest
from PIL import Image

from dgkn_code import checks, config, delivery, desktop, history, missions, preview, report
from dgkn_code import security, skills, targets, tools, verification
from dgkn_code.app import DGKNApp
from dgkn_code.preview_screen import Gallery


@pytest.fixture
def root(tmp_path, monkeypatch):
    folder = tmp_path / "work"
    folder.mkdir()
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path / "private")
    return folder


def test_read_back_and_later_edit(root):
    ws = tools.Workspace(root, trusted=True)
    evidence = report.TaskReport()
    result = tools._write_file(ws, {"path": "sample.py", "content": "x = 4\n"}, report=evidence)
    assert "Rücklesen OK" in result and "Syntax OK" in result
    evidence.shell("pytest -q", "[exit code 0]\n2 passed")
    evidence.verify_files(root)
    assert "Testlauf bestanden" in evidence.summary()
    (root / "sample.py").write_text("x = 7\n")
    evidence.verify_files(root)
    assert "Tests offen" in evidence.summary()
    with pytest.raises(OSError):
        history.readback(root / "sample.py", b"x = 4\n")


def test_syntax_and_unknown(root):
    ws = tools.Workspace(root, trusted=True)
    evidence = report.TaskReport()
    tools._write_file(ws, {"path": "broken.json", "content": "{"}, report=evidence)
    assert "Syntaxfehler" in evidence.summary()
    tools._write_file(ws, {"path": "broken.json", "content": "{}"}, report=evidence)
    tools._write_file(ws, {"path": "page.html", "content": "<p>"}, report=evidence)
    assert "Syntax teilweise offen" in evidence.summary()


def test_preview(root):
    Image.new("RGBA", (50, 40), (1, 2, 3, 155)).save(root / "demo.png")
    notes, paths = asyncio.run(preview.generate(root, "demo.png"))
    assert "155" in notes[0] and paths[0].is_file() and not paths[0].is_relative_to(root)
    again, _ = asyncio.run(preview.generate(root, "demo.png"))
    assert "0.00 %" in again[-1]
    (root / "link.png").symlink_to(root / "demo.png")
    for path in ["link.png", "../demo.png", ".env", "sub/../../private", "/etc/passwd"]:
        with pytest.raises(ValueError):
            preview.asset(root, path)


def test_requirements(root):
    assert not delivery.requirements(root, "")
    delivery.requirements(root, "add Start zeigt Menü")
    with pytest.raises(ValueError):
        delivery.requirements(root, "accept 1")
    assert "1/1" in delivery.requirements(root, "accept 1 Manuell geprüft")
    assert "0/1" in delivery.requirements(root, "reopen 1")
    delivery.evidence(root, "/build", "Exit 0", "ok")
    assert json.loads(delivery.evidence_text(root, "1"))["details"] == "ok"


@pytest.mark.parametrize(
    "name,args",
    [
        ("window_action", {"action": "kill"}),
        ("desktop_drag", {"x": 0, "y": 0, "to_x": 1000, "to_y": 50}),
        ("desktop_scroll", {"ticks": True}),
        ("field_text", {"text": "text\nEnter"}),
        ("field_text", {"text": "a" * 501}),
    ],
)
def test_desktop_validation(name, args):
    with pytest.raises(ValueError):
        desktop.validate(name, args)


def test_windows_targets(root, monkeypatch):
    app = root / "example.exe"
    app.write_bytes(b"MZ")
    monkeypatch.delenv("DGKN_USE_APPS", raising=False)
    with pytest.raises(ValueError):
        desktop.allowed(app)
    monkeypatch.setenv("DGKN_USE_APPS", str(app))
    assert desktop.allowed(app) == app
    spec = targets.sandbox_config(root / "a&b")
    assert "&amp;" in spec and "<Networking>Disable" in spec and "<ReadOnly>true" in spec
    with pytest.raises(ValueError):
        asyncio.run(targets.apk(root, "real-phone a.apk", None))


def test_recipes(root):
    (root / "app.py").write_text("value=42\nprint(value)")
    assert "settrace" in checks.command(root, "/debug", "app.py:2")
    with pytest.raises(ValueError):
        checks.command(root, "/debug", "app.py:3")
    (root / "Cargo.toml").write_text("")
    assert "cargo clippy" in checks.command(root, "/build", "")
    (root / "package.json").write_text('{"scripts":{"dev":"vite"}}')
    assert "4173" in checks.webtest(root)
    assert "coverage" in checks.command(root, "/coverage", "")


def test_auto_permission(root, monkeypatch):
    app = NS(
        ws=NS(cwd=root, trusted=True, link=None),
        cfg={"host": "http://localhost:11434"},
        report=report.TaskReport(changes=[{"path": "app.py"}]),
    )
    ran = []

    async def execute(*args, **kwargs):
        ran.append(args[-1])
        kwargs["report"].shell("python -m pytest -q", "[exit code 0]\n1 passed")
        return "bestanden"

    monkeypatch.setattr(missions, "run", execute)

    async def info(*args):
        pass

    async def ask(*args):
        assert args[-1].danger
        return approval

    ui = NS(ask_permission=ask, on_info=info)
    for approval in ("no", "yes", "yes"):
        asyncio.run(verification.automatic(app, ui))
    assert ran == ["python -m pytest -q"]


def test_gallery_ui(root, monkeypatch):
    monkeypatch.chdir(root)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, auto_approve=True))
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    monkeypatch.setattr(security, "audit", lambda *a, **kw: None)
    Image.new("RGB", (80, 60), "red").save(root / "demo.png")
    app = DGKNApp(root, no_intro=True)
    app._after_intro = lambda _: None
    app.detect_hardware = app._poll_tick = lambda: None
    app.ws.trusted = True
    errors = []

    async def error(message):
        errors.append(message)

    app.error = error

    async def run():
        async with app.run_test(size=(110, 35)) as pilot:
            await app.handle_command("/preview demo.png")
            await pilot.pause(0.2)
            await pilot.press("j")
            await pilot.pause(0.5)
            assert isinstance(app.screen, Gallery), errors
            await pilot.press("right", "escape")
            await asyncio.wait_for(app.agent_worker.wait(), 5)

    asyncio.run(run())


def test_apk_non_emulator_stops_before_install(root, monkeypatch):
    (root / "app.apk").write_bytes(b"PKdemo")
    monkeypatch.setattr(targets.connectors, "executable", lambda *_: "adb")
    commands = []

    async def capture(args, *a, **kw):
        commands.append(args)
        return "0"

    monkeypatch.setattr(targets.connectors, "capture", capture)

    async def yes(*args):
        pass

    with pytest.raises(ValueError, match="Emulator"):
        asyncio.run(targets.apk(root, "emulator-5554 app.apk", yes))
    assert len(commands) == 1 and "install" not in commands[0]


def test_testgen_and_confirmation(root, monkeypatch):
    (root / "demo.py").write_text("value=42")

    async def generate(*args, **kw):
        return {"answer": "from demo import value\ndef test_value(): assert value==42"}

    async def confirmed(*args):
        pass

    async def decline(*args):
        raise ValueError("abgebrochen")

    monkeypatch.setattr(delivery.terminal, "run", generate)
    app = NS(ws=tools.Workspace(root, trusted=True), cfg={}, files_changed=confirmed)
    with pytest.raises(ValueError, match="abgebrochen"):
        asyncio.run(delivery.generate(app, "/testgen", "demo.py test_demo.py", decline))
    assert not (root / "test_demo.py").exists()
    asyncio.run(delivery.generate(app, "/testgen", "demo.py test_demo.py", confirmed))
    assert "test_value" in (root / "test_demo.py").read_text()
    assert app.ws.history.peek(root, False).path == root / "test_demo.py"


def test_criteria_plan(root, monkeypatch):
    async def generate(*a, **kw):
        return {"answer": '["Menü sichtbar","Escape beendet"]'}

    async def yes(text):
        assert "Menü" in text

    monkeypatch.setattr(delivery.terminal, "run", generate)
    app = NS(ws=NS(cwd=root), cfg={})
    result = asyncio.run(delivery.plan_requirements(app, "Menü bauen", yes))
    assert "0/2" in result


def test_preview_is_not_a_click_reference(root):
    Image.new("RGB", (80, 60), "red").save(root / "demo.png")

    async def yes(*a):
        return "yes"

    ui = NS(ask_permission=yes, on_tool_start=yes, on_tool_end=yes)
    agent = NS(
        ws=NS(cwd=root, trusted=True, link=None),
        cfg={"host": "http://127.0.0.1:11434"},
        capabilities=["vision", "tools"],
        _image=None,
        _reference="stale",
    )
    result, ok, _ = asyncio.run(
        verification.agent_preview(agent, ui, {"id": "test", "arguments": {"path": "demo.png"}})
    )
    assert ok and "PNG" in result and agent._image and agent._reference is None


def test_real_worktree_in_temporary_repo(root):
    import subprocess
    import shutil

    if not shutil.which("git"):
        pytest.skip("Git fehlt")

    def git(*args):
        subprocess.run(
            ["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.org", *args], cwd=root, check=True
        )

    git("init", "-q")
    git("commit", "--allow-empty", "-qm", "demo")

    async def yes(text):
        assert "dgkn/demo" in text

    result = asyncio.run(delivery.workspace(root, "new demo", yes))
    assert "dgkn/demo" in result and (root.parent / "work-demo/.git").is_file()


def test_manual_window_action_target(monkeypatch):
    from dgkn_code import computer

    app = NS(ws=NS(link=None))
    target = (1, 3, "C:/demo.exe")
    image = Image.new("RGB", (40, 30), "red")
    monkeypatch.setattr(desktop, "enabled", lambda: True)
    monkeypatch.setattr(desktop, "foreground", lambda: target)
    monkeypatch.setattr(computer, "capture", lambda *_: ("", (0, image, 1, False)))
    monkeypatch.setattr(computer, "_screen", lambda: image)
    actions = []
    monkeypatch.setattr(desktop, "perform", lambda *a: actions.append(a))
    approvals = []

    async def confirm(text):
        approvals.append(text)

    async def pause(*args):
        pass

    monkeypatch.setattr(asyncio, "sleep", pause)
    asyncio.run(desktop.manual(app, "scroll 2", confirm))
    assert len(approvals) == 2 and actions[0][1:] == ("desktop_scroll", {"ticks": 2}, target)
    with pytest.raises(ValueError):
        asyncio.run(desktop.manual(app, "drag 1 2 3 4000", confirm))
    assert len(actions) == 1
