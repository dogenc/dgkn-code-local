import asyncio
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock, AsyncMock

import pytest

from dgkn_code import config, devices, intent, links, skills, wireless
from dgkn_code.app import DGKNApp, ProfileInput

ADDRESS = "AB:CD:EF:99:88:11"
TARGET = "192.168.1.10:35551"


@pytest.mark.parametrize("text,command", [
    ("Welche Hardware fehlt?", "/radios"), ("WLAN-Status", "/wifi status"),
    ("Verbinde mich mit dem WLAN Mein Netz", "/wifi connect Mein Netz"),
    ("Bluetooth-Geräte suchen", "/bluetooth scan"),
    ("Verbinde Bluetooth " + ADDRESS, "/connect ble " + ADDRESS),
    ("ADB-Geräte anzeigen", "/adb list"),
    ("Kopple ADB " + TARGET, "/adb pair " + TARGET),
    ("Verbinde mich per ADB mit " + TARGET, "/adb connect " + TARGET),
    ("Trenne ADB " + TARGET, "/adb disconnect " + TARGET),
])
def test_intent(text, command):
    assert intent.match(text).command == command


@pytest.mark.parametrize("value", ["pair localhost:22", "connect 8.8.8.8:5555", "connect 192.168.0.1:0",
                                   "pair 10.1.1.1:65536", "pair 10.1.1.1:22 012345", "shell ls", "disconnect"])
def test_adb_scope(value):
    with pytest.raises(ValueError):
        wireless.validate("/adb", value)


def test_code_private(monkeypatch, tmp_path):
    monkeypatch.setattr(wireless, "executable", lambda *a: "adb")
    monkeypatch.setenv("DGKN_HA_TOKEN", "topsecret")
    def pair(argv, **kwargs):
        assert argv == ["adb", "pair", TARGET]
        assert kwargs["input"] == b"012345\n"
        assert not kwargs["env"].get("DGKN_HA_TOKEN")
        assert Path(kwargs["cwd"]) != tmp_path
        return subprocess.CompletedProcess(argv, 0, stdout=b"Enter pairing code: Successfully paired to device 012345")
    monkeypatch.setattr(subprocess, "run", pair)
    assert "012345" not in wireless.adb(tmp_path, "pair", TARGET, "012345")
    assert intent.has_secret(f"/adb pair {TARGET} 012345")
    with pytest.raises(ValueError):
        wireless.adb(tmp_path, "pair", TARGET, "1234")


def test_adb_transport(monkeypatch, tmp_path):
    output = "List of devices attached\n" + TARGET + " device model:Phone transport_id:5\n"
    commands = Mock(side_effect=["connected to " + TARGET, output, output, output, "level: 75",
                                 output.replace("id:5", "id:6"), "failed to connect"])
    monkeypatch.setattr(wireless, "run", commands)
    assert "verbunden" in wireless.adb(tmp_path, "connect", TARGET)
    key = next(devices.parse_targets(output))[0]
    assert key in wireless.adb(tmp_path, "list", "")
    link = asyncio.run(links.prepare(tmp_path, "adb " + key))
    assert "75" in asyncio.run(links.invoke(link, "battery", {}))
    commands.assert_called_with(tmp_path, "adb", ["-t", "5", "shell", "dumpsys", "battery"])
    with pytest.raises(ValueError):
        asyncio.run(links.invoke(link, "battery", {}))
    with pytest.raises(ValueError):
        wireless.adb(tmp_path, "connect", TARGET)
    with pytest.raises(ValueError):
        asyncio.run(links.invoke(link, "shell", {}))


def test_profiles_only(tmp_path, monkeypatch):
    monkeypatch.setattr(wireless, "sys", SimpleNamespace(platform="linux"))
    result = "Mein:Netz:802-11-wireless:id1\nKabel:ethernet:id2"
    runner = Mock(side_effect=[result, result, "", result])
    monkeypatch.setattr(wireless, "run", runner)
    assert "Kabel" not in wireless.wifi(tmp_path, "list", "")
    wireless.wifi(tmp_path, "connect", "Mein:Netz")
    runner.assert_called_with(tmp_path, "nmcli", ["--wait", "25", "connection", "up", "uuid", "id1"])
    with pytest.raises(ValueError):
        wireless.wifi(tmp_path, "connect", "Kabel")
    monkeypatch.setattr(wireless, "sys", SimpleNamespace(platform="win32"))
    runner.side_effect = ["ok"]
    wireless.wifi(tmp_path, "connect", "Mein Netz")
    runner.assert_called_with(tmp_path, "netsh", ["wlan", "connect", "name=Mein Netz"])
    with pytest.raises(ValueError):
        wireless.validate("/wifi", "connect *")


def test_ble(monkeypatch, tmp_path):
    char = SimpleNamespace(properties=["read"])
    client = SimpleNamespace(services=SimpleNamespace(get_characteristic=Mock(return_value=char)),
                             read_gatt_char=AsyncMock(side_effect=[b"\x51", b"\x9c\xff", b"\x10\x27", b"\xff"]))
    class Device:
        def __init__(self, address, timeout):
            assert address == ADDRESS
        async def __aenter__(self):
            return client
        async def __aexit__(self, *exc):
            pass
    scanner = SimpleNamespace(discover=AsyncMock(return_value=[SimpleNamespace(address=ADDRESS, name="Test")]))
    monkeypatch.setitem(sys.modules, "bleak", SimpleNamespace(BleakClient=Device, BleakScanner=scanner))
    assert ADDRESS in asyncio.run(wireless.bluetooth())
    link = asyncio.run(links.prepare(tmp_path, "ble " + ADDRESS))
    for op, value in [("status", "battery"), ("battery", "81 %"), ("temperature", "-1.00"), ("humidity", "100.00")]:
        assert value in asyncio.run(links.invoke(link, op, {}))
    for op in ("battery", "write", "scan"):
        with pytest.raises(ValueError):
            asyncio.run(links.invoke(link, op, {}))
    with pytest.raises(ValueError):
        asyncio.run(links.prepare(tmp_path, "ble wrong"))
    assert client.read_gatt_char.await_count == 4


def test_missing_board(tmp_path, monkeypatch):
    monkeypatch.setattr(devices, "_serial", lambda: [])
    monkeypatch.setattr(wireless, "sys", SimpleNamespace(platform="linux"))
    monkeypatch.setattr(wireless.connectors, "executable", lambda *a: None)
    data = wireless.check(tmp_path, "serial-one", {"serial-one": {"name": "ESP32"}})
    assert "Projektboard · fehlt" in data and "ESP32" in data and "adb · fehlt" in data


def test_pair_dialog(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, auto_approve=True))
    monkeypatch.setattr(config, "append_history", lambda *a: pytest.fail("history"))
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    monkeypatch.setattr(wireless, "executable", lambda *a: "adb")
    fake = Mock(return_value="OK")
    monkeypatch.setattr(wireless, "adb", fake)
    app.ws.trusted = True

    async def run():
        async with app.run_test(size=(110, 36)) as pilot:
            for answer in ["enter", "j"]:
                app.prompt.value = "Kopple ADB " + TARGET
                await pilot.press("enter")
                await pilot.pause(.2)
                await pilot.press(answer)
                if answer == "j":
                    await pilot.pause(.2)
                    assert isinstance(app.screen, ProfileInput) and app.focused.password
                    app.focused.value = "123456"
                    await pilot.press("enter")
                await app.agent_worker.wait()
            fake.assert_called_once_with(tmp_path, "pair", TARGET, "123456")
            app.ws.link = await links.prepare(tmp_path, "obd can0")
            await app.handle_command("/adb connect " + TARGET)
            assert fake.call_count == 1
    asyncio.run(run())
