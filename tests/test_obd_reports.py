import asyncio
import json

import pytest

from dgkn_code import config, intent, obd, skills, terminal
from dgkn_code.app import CommandPicker, DGKNApp, PermissionScreen, ProfileInput

CSV = """utc,pid,value,unit,ecu
2025-01-01T10:00:00Z,0C,900,rpm,7E8
2025-01-01T10:00:00.5000000Z,0C,1100,rpm,7E8
2025-01-01T10:00:01Z,0C,3100,rpm,7E9
2025-01-01T10:00:01Z,0C,2200,rpm,SRS
2025-01-01T10:00:01Z,FF,100,%,7E8
2025-01-01T10:00:01Z,05,90,°C,7E8
"""


def test_report_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(terminal.config, "load", lambda: pytest.fail("model config"))
    (tmp_path / "a.csv").write_text(CSV, encoding="utf-8")
    (tmp_path / "b.csv").write_text(CSV.replace("900,rpm", "1000,rpm").replace("05,90", "05,nan"), encoding="utf-8")
    terminal.main(["--obd-compare", "a.csv", "b.csv", "--json"])
    raw = capsys.readouterr().out
    assert "7E9" not in raw and "SRS" not in raw and "2025" not in raw
    report = json.loads(raw)
    rpm = report["A"]["0C"]
    assert rpm["hz"] == 2 and rpm["mean"] == 1000 and rpm["count"] == 2
    assert report["A"]["05"]["hz"] is None
    assert report["mean_delta"] == {"0C": 50}
    assert "+50.000 rpm" in obd.render_reports(report)
    terminal.main(["--obd-report", "a.csv"])
    assert "2.000 Hz" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["can0", "../a.csv", "serial-0123456789ab", "empty.csv", "bad.csv"])
def test_no_fallback_to_live(tmp_path, name, capsys):
    (tmp_path / "empty.csv").write_text(CSV.replace("7E8", "7E9"), encoding="utf-8")
    (tmp_path / "bad.csv").write_bytes(b'"unfinished')
    with pytest.raises(SystemExit) as exc:
        terminal.main([str(tmp_path), "--obd-report", name, "--json"])
    assert exc.value.code == 1 and not json.loads(capsys.readouterr().out)["ok"]


def test_obd_chat(tmp_path, monkeypatch):
    assert intent.match("Starte OBD Commander").command == "/obd"
    assert intent.match("OBD-Bericht erstellen").command == "/obd report"
    assert intent.match("Zwei OBD-Messungen vergleichen").command == "/obd compare"
    assert not intent.match("Implementiere OBD Commander in Python")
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
    reports = []
    original = obd.reports

    def track(*args):
        reports.append(args)
        return original(*args)

    monkeypatch.setattr(obd, "reports", track)
    (tmp_path / "a.csv").write_text(CSV, encoding="utf-8")

    async def scenario():
        async with app.run_test(size=(110, 36)) as pilot:
            for key in ("escape", "enter"):
                app.prompt.value = "Starte OBD Commander"
                await pilot.press("enter")
                assert isinstance(app.screen, CommandPicker)
                await pilot.press("enter")
                assert isinstance(app.screen, ProfileInput)
                app.focused.value = "a.csv"
                await pilot.press("enter")
                assert not reports
                await pilot.press(key)
                await app.agent_worker.wait()
            assert reports == [(tmp_path, "a.csv")]
            assert app.ws.link is None
            monkeypatch.setattr(obd, "can_samples", lambda *_: pytest.fail("unapproved read"))
            app.prompt.value = "/obd live"
            await pilot.press("enter")
            assert isinstance(app.screen, ProfileInput)
            app.focused.value = "can0"
            await pilot.press("enter")
            assert isinstance(app.screen, PermissionScreen)
            await pilot.press("j")
            await app.agent_worker.wait()
            assert app.ws.link.target == "can0"
            app.prompt.value = "/obd"
            await pilot.press("enter", "enter")
            assert isinstance(app.screen, PermissionScreen)
            await pilot.press("escape")
            await app.agent_worker.wait()

    asyncio.run(scenario())
