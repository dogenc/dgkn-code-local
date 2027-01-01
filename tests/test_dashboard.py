import asyncio

from dgkn_code import config, hw, skills
from dgkn_code.app import DGKNApp
from dgkn_code.dashboard import HardwareLine


def test_hardware_responsive(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, model="demo"))
    monkeypatch.setattr(config, "save", lambda cfg: None)
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)

    async def check():
        async with app.run_test(size=(120, 40)) as pilot:
            live = hw.LiveInfo(6*hw.GB, 12*hw.GB, 63, 52, 32*hw.GB, 24*hw.GB, True)
            app._set_hw(hw.StaticInfo(gpu_name="Demo GPU"), live)
            line = app.query_one(HardwareLine)
            assert not line.display
            panel = app.dash._sys_text(app).plain
            assert "Demo GPU" in panel and "6.0/12.0 GB" in panel and "8.0/32.0 GB" in panel
            for width, height in [(80, 35), (80, 24), (45, 32), (45, 18)]:
                await pilot.resize_terminal(width, height)
                await pilot.pause()
                assert line.display and line.size.height == 1
                assert "GPU 63%" in line.render().plain
                assert ("RAM 25%" if width < 60 else "RAM 8.0/32.0 GB") in line.render().plain
                assert line.render().cell_len <= line.size.width
            live.ok = False
            assert "GPU –" in line.render().plain
            assert "Belegung nicht verfügbar" in app.dash._sys_text(app).plain
            await pilot.press("f2")
            assert not app.dash.display
            await pilot.press("f2")
            assert app.dash.display

    asyncio.run(check())


def test_continuous_default_and_saved_choice(tmp_path, monkeypatch):
    from dgkn_code.agent import Agent

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    config.CONFIG_FILE.write_text('{"model":"demo"}')
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    app.agent = Agent(None, app.ws, app.cfg, ["tools"])
    app.ws.trusted = True

    async def check():
        async with app.run_test(size=(120, 40)):
            assert app.loop_status == "aktiv" and not app.cfg["auto_approve"]
            app.ws.trusted = False
            assert app.loop_status == "pausiert"
            app.ws.trusted = True
            assert app.loop_status == "aktiv"
            await app.handle_command("/loop off")
            app.reset_project()
            assert app.loop_status == "aus" and not config.load()["continuous"]
            await app.handle_command("/loop on")
            assert app.loop_status == "aktiv" and config.load()["continuous"]
            assert not config.load()["auto_approve"]

    asyncio.run(check())
