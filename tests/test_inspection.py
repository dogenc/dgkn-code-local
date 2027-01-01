import asyncio
import json

import pytest
from textual.widgets import Button, OptionList, Static

from dgkn_code import config, context_view, security, session, skills, tools
from dgkn_code.agent import Agent
from dgkn_code.app import DGKNApp
from dgkn_code.inspection import ContextScreen, ReportScreen, ResultLine
from dgkn_code.report import TaskReport


LOG = ("[exit code 1]\n" + "setup output\n" * 130 + "ValueError: unexpected input\n"
       + "teardown output\n" * 140 + "1 failed\n")


def test_context_trim_preserves_siblings_and_error():
    msg = context_view.text_results([("run_shell", "pytest", LOG), ("read_file", "a.py", "def target(): pass")])
    agent = Agent(None, None, dict(config.DEFAULTS), [], [msg])
    shell, code, _ = context_view.entries(agent)
    assert context_view.trim_entry(agent.messages, shell)
    short, same_code, _ = context_view.entries(agent)
    assert "ValueError: unexpected input" in short.text and len(short.text) < len(LOG)
    assert code.text == same_code.text and not context_view.trim_entry(agent.messages, same_code)
    assert not context_view.trim_entry(agent.messages, shell)  # veraltete Vorschau


def test_report_requires_observed_tests_after_last_edit():
    report = TaskReport()
    report.shell("echo 1 passed", "[exit code 0]\n1 passed")
    report.shell("pytest --collect-only", "[exit code 0]\ncollected 3 tests")
    assert "Tests offen" in report.summary()
    report.shell("pytest tests/test_calc.py", "[exit code 1]\n1 failed")
    report.changes.append({"path": "calc.py", "diff": "first"})
    assert "Tests nach Änderung offen" in report.summary()
    report.shell("pytest tests/test_calc.py", "[exit code 0]\n1 passed")
    assert "gleicher Aufruf vor Änderung fehlgeschlagen" in report.summary()
    assert "Gesamtsuite offen" in report.summary()
    report.changes.append({"path": "calc.py", "diff": "second"})
    assert "Testlauf bestanden" not in report.summary() and report.summary().startswith("1 Datei ")
    report.shell("pytest -q", "[exit code 0]\n2 passed")
    assert "pytest-Standardlauf geprüft" in report.summary()
    report.shell("python generate.py", "[exit code 0]\n")
    assert "Letzter Test vor weiterem Shell-Befehl" in report.summary()


def test_legacy_log_and_pinned_session_limit(tmp_path, monkeypatch):
    head = {"role": "system", "content": "sys"}
    legacy = {"role": "user", "content": f'<tool_result name="run_shell">\n{LOG}\n</tool_result>'}
    agent = Agent(None, None, dict(config.DEFAULTS), [], [head, legacy])
    entry = next(e for e in context_view.entries(agent) if e.tool)
    assert context_view.trim_entry(agent.messages, entry)
    legacy["_dgkn"] = {"keep": [0]}
    agent.messages.extend({"role": "user", "content": str(i)} for i in range(10))
    monkeypatch.setattr(session, "SESSIONS_DIR", tmp_path / "sessions")
    monkeypatch.setattr(session, "MAX_MESSAGES", 5)
    session.save(tmp_path, "model", "medium", agent.messages, agent.stats, 8192)
    saved = session.load(tmp_path)["messages"]
    assert len(saved) == 5
    kept = context_view.kept_results(saved)
    assert len(kept) == 1 and "ValueError" in kept[0][2]


@pytest.mark.parametrize("native", [True, False])
def test_task_context_and_report_in_terminal(tmp_path, monkeypatch, native):
    class LocalReplies:
        def __init__(self):
            self.step = 0

        async def chat_stream(self, model, messages, *args):
            assert all("_dgkn" not in m for m in messages)
            calls = [
                ("read_file", {"path": "calc.py"}),
                ("run_shell", {"command": "pytest tests/test_calc.py"}),
                ("edit_file", {"path": "calc.py", "old_text": "return 1", "new_text": "return 2"}),
                ("run_shell", {"command": "pytest tests/test_calc.py"}),
            ]
            if self.step < len(calls):
                name, arguments = calls[self.step]
                call = {"name": name, "arguments": arguments}
                if native:
                    message = {"tool_calls": [{"function": call}]}
                else:
                    message = {"content": f"<tool_call>{json.dumps(call)}</tool_call>"}
            else:
                message = {"content": "Erledigt."}
            self.step += 1
            yield {"done": True, "message": message}

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, auto_approve=True))
    monkeypatch.setattr(config, "save", lambda cfg: None)
    monkeypatch.setattr(session, "SESSIONS_DIR", tmp_path / "sessions")
    monkeypatch.setattr(skills, "discover", lambda *a: [])
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    monkeypatch.setattr(security, "audit", lambda *a, **kw: None)
    source = tmp_path / "calc.py"
    source.write_text("def calc():\n    return 1\n", encoding="utf-8")
    (tmp_path / "DGKN.md").write_text("Project rules", encoding="utf-8")

    async def shell(ws, command, timeout):
        return LOG if "return 1" in source.read_text() else "[exit code 0]\n1 passed"

    monkeypatch.setattr(tools, "_run_shell", shell)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    app.ws.trusted = True
    app.agent = Agent(LocalReplies(), app.ws, app.cfg, ["tools"])  # Beide Antwortformate setzen Tool-Unterstützung voraus.
    app.agent.reset()

    async def run():
        async with app.run_test(size=(96, 35)) as pilot:
            async def until(predicate):
                while not predicate():
                    await pilot.pause(0.02)

            async def click_ready(button):
                def available():
                    region = button.region
                    return (not button.disabled and region.width and region.height
                            and app.get_widget_at(region.x + region.width // 2, region.y + region.height // 2)[0] is button)
                await asyncio.wait_for(until(available), 5)
                assert await pilot.click(button, offset=(button.region.width // 2, button.region.height // 2))

            await app.run_agent("Repariere calc").wait()
            await pilot.press("f4")
            assert isinstance(app.screen, ReportScreen)
            assert "-    return 1" in str(app.screen.query_one("#detail", Static).content)
            app.screen.query_one(OptionList).highlighted = 1
            await pilot.pause()
            assert LOG in str(app.screen.query_one("#detail", Static).content)
            await pilot.press("escape")
            await pilot.click("HeaderInfo", offset=(1, 2))
            assert isinstance(app.screen, ContextScreen)
            screen = app.screen
            await pilot.pause()
            assert any(e.group == "Projektregeln" and "Project rules" in e.text for e in screen.entries)
            selected = next(i for i, e in enumerate(screen.entries) if e.text == LOG)
            screen.query_one(OptionList).highlighted = selected
            trim = screen.query_one("#trim", Button)
            await asyncio.wait_for(until(lambda: not trim.disabled), 4)
            await click_ready(trim)
            await asyncio.wait_for(until(lambda: screen.preview), 4)
            screen.on_option_list_option_highlighted(None)  # Delayed notification for the same entry.
            assert "Übernehmen" in str(screen.query_one("#trim", Button).label)
            await asyncio.wait_for(until(lambda: not trim.has_class("-active")), 4)
            await click_ready(trim)
            await asyncio.wait_for(until(lambda: screen.entries[selected].text != LOG), 4)
            await click_ready(screen.query_one("#keep", Button))
            await asyncio.wait_for(until(lambda: screen.entries[selected].kept), 4)
            await pilot.press("escape")
            entry = next(e for e in context_view.entries(app.agent) if e.kept)
            assert "ValueError" in entry.text and len(entry.text) < len(LOG)
            await app.run_compact().wait()
            pinned = [e for e in context_view.entries(app.agent) if e.kept]
            assert len(pinned) == 1 and pinned[0].text == entry.text
            assert app.agent.report.commands[0]["output"] == LOG
            saved = session.load(tmp_path)
            await app.do_resume(saved)
            assert len(app.log_view.query(ResultLine)) == 1
            assert app.agent.report.commands[0]["output"] == LOG

    asyncio.run(run())


@pytest.mark.parametrize("requested,expected", [(None, "saved"), ("override", "override")])
def test_model_startup(tmp_path, monkeypatch, requested, expected):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, model="saved"))
    app = DGKNApp(tmp_path, model=requested, no_intro=True)
    try:
        assert app.cfg["model"] == expected
    finally:
        asyncio.run(app.client.close())
