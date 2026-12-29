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

    def track(*args, **kwargs):
        reports.append(args)
        return original(*args, **kwargs)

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
            app.prompt.value = "OBD-Grenzwerte prüfen"
            await pilot.press("enter")
            for value in ("0C=900:1000", "a.csv"):
                assert isinstance(app.screen, ProfileInput)
                app.focused.value = value
                await pilot.press("enter")
            assert isinstance(app.screen, CommandPicker)
            assert len(reports) == 1
            await pilot.press("enter")
            await app.agent_worker.wait()
            assert len(reports) == 2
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


def test_curve_quality_and_thresholds(tmp_path, capsys):
    assert intent.match("OBD-Grenzwerte prüfen").command == "/obd check"
    assert intent.match("OBD Messkurven anzeigen").command == "/obd report"
    (tmp_path / "demo.csv").write_text(CSV + """2025-01-01T10:00:00.5000000Z,0C,500,rpm,7E8
2025-01-01T10:00:00Z,0C,100,rpm,7E8
2025-01-01T10:00:01Z,0C,NaN,rpm,7E8
2025-01-01T10:00:10Z,0C,950,rpm,7E8
""", encoding="utf-8")
    terminal.main([str(tmp_path), "--obd-report", "demo.csv", "--json",
                   "--obd-limit", "0c=900:950", "--obd-limit", "42=12:"])
    result = json.loads(capsys.readouterr().out)
    assert result["quality"]["A"] == dict(rows=10, excluded=3, invalid=1, backwards=1, missing_pids=["42"])
    row = result["A"]["0C"]
    assert row["bins"] == [[500, 1100], None, None, [950, 950]]
    assert row["max_gap"] == 9.5 and row["duplicate_times"] == 1
    assert row["check"] == dict(low=900, high=950, below=1, above=1,
                                first_hit=dict(seconds=0.5, value=1100))
    assert "█··" in obd.render_reports(result)
    assert "▁··" in obd.render_reports(result)


@pytest.mark.parametrize("spec", ["05=:", "05=99:80", "FF=0:1", "05=nan:12", "05=:inf",
                                  "05=-41:100", "0C=0:20000", "05=12", "05=:a"])
def test_invalid_ranges(spec):
    with pytest.raises(ValueError):
        obd.limits([spec])
    with pytest.raises(ValueError):
        obd.limits(["0C=1:2", "0c=1:2"])


def test_comparison_curve_scales_and_short_spike(tmp_path):
    header = "utc,pid,value,unit,ecu\n"
    for name, value in [("a", 900), ("b", 1000)]:
        (tmp_path / f"{name}.csv").write_text(header + f"2025-01-01T10:00:00Z,0C,{value},rpm,7E8\n")
    result = obd.reports(tmp_path, "a.csv", "b.csv", thresholds=["0c=:900"])
    assert result["A"]["0C"]["check"]["first_hit"] is None
    assert result["B"]["0C"]["check"]["first_hit"]["seconds"] == 0
    assert result["A"]["0C"]["max_gap"] is None
    text = obd.render_reports(result)
    assert "▁  900…1000" in text and "█  900…1000" in text
    points = [v for i in range(5000) for v in (i, 900 if i != 5 else 3200)]
    bins = obd.buckets(points, 4999)
    assert len(bins) == 40 and bins[0] == [900, 3200]
