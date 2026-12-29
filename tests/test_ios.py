import asyncio
import plistlib
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from dgkn_code import config, intent, ios, ios_inventory, routing, skills, terminal
from dgkn_code.app import DGKNApp, IOSPicker, ModelPicker, ProfileInput


@pytest.mark.parametrize("text", ["iOS Forensik", "Ich möchte iOS-Forensik starten",
                                  "Lies mein iPhone aus!", "iPad forensisch untersuchen"])
def test_intent(text):
    assert intent.match(text).command == "/ios"
    assert not intent.match("Schreibe Tests für iOS Forensik")
    assert not intent.match("Starte keine iOS Forensik")
    assert intent.match("Starte iOS Forensik ohne KI").command == "/ios"


def test_backup(tmp_path):
    (tmp_path / "Info.plist").write_bytes(plistlib.dumps({
        "Product Type": "iPhone15,2", "Serial Number": "SECRET", "Device Name": "PRIVATE",
        "Product Version": "17.3\nSECRET"}, fmt=plistlib.FMT_BINARY))
    (tmp_path / "Manifest.plist").write_bytes(plistlib.dumps({"IsEncrypted": True}))
    result = ios.backup(tmp_path)
    assert "iPhone15,2" in result and "Verschlüsselung: ja" in result
    assert "SECRET" not in result and "PRIVATE" not in result
    (tmp_path / "Status.plist").write_bytes(b"bad")
    with pytest.raises(ValueError):
        ios.backup(tmp_path)


def test_usb(monkeypatch):
    device = SimpleNamespace(paired=True, close=AsyncMock(), get_value=AsyncMock(
        side_effect=["iPad8,1", "17.1", "21B74", False, 8*2**30, 2*2**30]))
    connect = AsyncMock(return_value=device)
    devices = [SimpleNamespace(is_usb=False, serial="wifi"), SimpleNamespace(is_usb=True, serial="SECRET")]
    monkeypatch.setitem(sys.modules, "pymobiledevice3.usbmux", SimpleNamespace(list_devices=AsyncMock(return_value=devices)))
    monkeypatch.setitem(sys.modules, "pymobiledevice3.lockdown", SimpleNamespace(create_using_usbmux=connect))
    result = asyncio.run(ios.usb())
    assert "6.0 GiB belegt" in result and "iPad8,1" in result and "SECRET" not in result
    connect.assert_awaited_once_with(serial="SECRET", connection_type="USB", autopair=False)
    device.close.assert_awaited_once()
    device.paired = False
    with pytest.raises(ValueError, match="vertrauen"):
        asyncio.run(ios.usb())
    assert device.close.await_count == 2 and device.get_value.await_count == 6
    devices.append(devices[-1])
    with pytest.raises(ValueError, match="Genau ein"):
        asyncio.run(ios.usb())
    assert connect.await_count == 2


def test_ios_chat(tmp_path, monkeypatch):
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
    usb = AsyncMock(return_value="Testbefund")
    models = AsyncMock(return_value=[{"name": "local"}])
    run = AsyncMock(return_value={"answer": "Test"})
    monkeypatch.setattr(ios, "usb", usb)
    monkeypatch.setattr(routing, "available", models)
    monkeypatch.setattr(terminal, "run", run)

    async def scenario():
        async with app.run_test(size=(100, 34)) as pilot:
            async def start():
                app.prompt.value = "Starte iOS Forensik"
                await pilot.press("enter")
                await pilot.pause()
                assert isinstance(app.screen, IOSPicker)

            await start()
            await pilot.press("escape")
            await app.agent_worker.wait()
            usb.assert_not_called()
            await start()
            await pilot.press("enter")
            await app.agent_worker.wait()
            usb.assert_awaited_once()
            models.assert_not_called()
            await start()
            await pilot.press("down", "enter", "enter")
            assert isinstance(app.screen, IOSPicker)
            await pilot.press("escape")
            await app.agent_worker.wait()
            run.assert_not_called()
            await start()
            await pilot.press("down", "down", "enter")
            for _ in range(3):
                assert isinstance(app.screen, ModelPicker)
                await pilot.press("enter")
            run.assert_not_called()
            await pilot.press("enter")
            await app.agent_worker.wait()
            assert run.await_count == 3
            assert all(c.kwargs == {"stdin": "Testbefund"} for c in run.await_args_list)
            scans = []
            def compare(*folders):
                scans.append(folders)
                return {"A": {"metadata": "Test", "inventory": None, "warning": "Test", "sha256": {}}}
            monkeypatch.setattr(ios_inventory, "inspect", compare)
            for key in ("escape", "enter"):
                app.prompt.value = "Zwei iPhone-Backups vergleichen"
                await pilot.press("enter")
                for folder in ("Backup A", "Backup B"):
                    assert isinstance(app.screen, ProfileInput)
                    app.focused.value = folder
                    await pilot.press("enter")
                assert isinstance(app.screen, IOSPicker)
                assert not scans
                await pilot.press(key)
                await app.agent_worker.wait()
            assert scans == [(tmp_path / "Backup A", tmp_path / "Backup B")]
            assert run.await_count == 3
    asyncio.run(scenario())
