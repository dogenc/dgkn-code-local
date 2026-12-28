import asyncio
import json
import socket
import struct
from unittest.mock import Mock

import pytest

from dgkn_code import config, devices, electronics, intent, links, obd, tools
from dgkn_code.agent import Agent


def connect(root, arg):
    return asyncio.run(links.prepare(root, arg))


def call(link, name, **args):
    return asyncio.run(links.invoke(link, name, args))


@pytest.mark.parametrize("text,command", [
    ("Auto auslesen", "/connect obd"), ("Verbinde OBD messung.csv", "/connect obd messung.csv"),
    ("Drehzahl anzeigen", '/call metric {"pid":"0C"}'), ("Fernseher verbinden", "/connect tv"),
    ("Verbinde TV media_player.salon", "/connect tv media_player.salon"),
    ("Fernseher leiser", "/call volume_down"), ("Elektronik verbinden", "/connect electronics"),
])
def test_device_chat(text, command):
    assert intent.match(text).command == command


def test_recording(tmp_path):
    path = tmp_path / "demo.csv"
    path.write_text("""utc,pid,value,unit,ecu
2025-01-01T10:00:00.0000000+00:00,0C,900,rpm,7E8
2025-01-01T10:00:00.5000000+00:00,0C,1200,rpm,7E8
2025-01-01T09:00:00.5000000+00:00,0C,2,rpm,7E8
2025-01-01T10:00:00.5000000+00:00,0C,1500,rpm,7E9
2025-01-01T10:00:00.5000000+00:00,0C,nan,rpm,7E8
2025-01-01T10:00:00.5000000+00:00,05,90,°C,7E8
2025-01-01T10:00:00.5000000+00:00,05,100,°F,7E8
""", encoding="utf-8-sig")
    link = connect(tmp_path, "obd demo.csv")
    assert set(link.catalog) == {"metric", "summary"}
    result = call(link, "summary")
    assert "900.000" in result and "+300.000" in result and "n=2" in result
    assert "90.000 °C" in result and "1500" not in result
    assert "Drehzahl" not in call(link, "metric", pid="05")
    path.write_text("utc,pid,value,unit\n2025-01-01T10:00:00Z,05,90,°C\n", encoding="utf-8")
    with pytest.raises(ValueError):
        call(link, "summary")


@pytest.mark.parametrize("target", ["../a.csv", "/tmp/file.csv", "COM3", "7E8", "airbag", "serial-xyz", "can0 --raw"])
def test_no_arbitrary_source(tmp_path, target):
    with pytest.raises(ValueError):
        connect(tmp_path, "obd " + target)


def test_locked_tools(tmp_path):
    ws = tools.Workspace(tmp_path, trusted=True)
    ws.link = connect(tmp_path, "obd can0")
    agent = Agent(None, ws, dict(config.DEFAULTS, model="demo", auto_approve=True), ["tools"])
    assert agent.tool_names() == {"connector_call"}
    for name in ["run_shell", "write_file", "control_device", "install_skill", "use_skill"]:
        _, ok, stopped = asyncio.run(agent._run_tool({"name": name, "arguments": {}}, None))
        assert not ok and stopped
    for name, args in [("raw", {}), ("clear", {}), ("reset", {}), ("srs", {}),
                       ("metric", {"pid": "04", "ecu": "7E9"}), ("metric", {"pid": "FF"}),
                       ("summary", {"address": "7E0"})]:
        with pytest.raises(ValueError):
            call(ws.link, name, **args)


def test_decline_before_port(tmp_path, monkeypatch):
    ws = tools.Workspace(tmp_path, trusted=True)
    ws.link = connect(tmp_path, "obd serial-0123456789ab")
    monkeypatch.setattr(devices, "_serial", lambda: pytest.fail("port enumeration"))
    class UI:
        async def ask_permission(self, name, args, title, preview, decision):
            assert decision.danger and not decision.allowed
            return "no"
    assert asyncio.run(links.confirmed(ws, UI(), "summary", {})) is None


def test_serial_receive_only(tmp_path, monkeypatch):
    import serial
    key = "serial-0123456789ab"
    monkeypatch.setattr(devices, "_serial", lambda: [(key, "Adapter", "COM5", [], "COM5")])
    class Port:
        def __enter__(self):
            return self
        def __exit__(self, *exc):
            pass
        def open(self):
            assert not self.rts and not self.dtr and self.port == "COM5"
        def read(self, n):
            return next(chunks)
        def write(self, data):
            pytest.fail("serial write")
    chunks = iter([b"7E9 04 41 0C 0F A0\r7E8 04 41 ", b"0C 0C 80 00 00 00\r7E8 03 41 05 82\n"])
    monkeypatch.setattr(serial, "Serial", lambda **kw: Port())
    monkeypatch.setattr(obd, "time", Mock(monotonic=Mock(side_effect=[0, 1, 2, 5])))
    result = call(connect(tmp_path, "obd " + key + ":115200"), "summary")
    assert "800.000 rpm" in result and "90.000 °C" in result and "1000.000" not in result


@pytest.mark.skipif(not hasattr(socket, "AF_CAN"), reason="Linux")
def test_socket_filter(monkeypatch):
    class Bus:
        def __enter__(self):
            return self
        def __exit__(self, *exc):
            pass
        def setsockopt(self, level, option, raw):
            assert struct.unpack("=II", raw) == (0x7E8, 0xFFFFFFFF)
        def bind(self, addr):
            assert addr == ("can0",)
        def settimeout(self, value):
            pass
        def recv(self, n):
            return struct.pack("=IB3x8s", next(ids), 4, bytes.fromhex("03410582"))
    ids = iter([0x7E9, 0x800007E8, 0x7E8])
    monkeypatch.setattr(obd, "time", Mock(monotonic=Mock(side_effect=[0, 1, 2, 3, 5])))
    monkeypatch.setattr(socket, "socket", lambda *a: Bus())
    assert list(obd.can_samples("can0", obd.decode)) == [("05", 90)]


@pytest.mark.parametrize("frame", ["", "034105", "04410582", "03420582", "0341FF12", "1010410582", "06410181000000"])
def test_frame_rejection(frame):
    assert obd.decode(bytes.fromhex(frame)) is None


def test_codes():
    assert "P0300" in obd.diagnostics(bytes.fromhex("0443010300"))
    assert "an" in obd.diagnostics(bytes.fromhex("06410181000000"))
    for data in ["0443018300", "044301C000", "0443020300", "024400", "1043010300"]:
        assert not obd.diagnostics(bytes.fromhex(data))


def test_media_and_sensors(tmp_path, monkeypatch):
    monkeypatch.setenv("DGKN_HA_ENTITIES", "media_player.tv,sensor.power,switch.desk,lock.door")
    api = Mock(return_value={"entity_id": "sensor.power", "state": "9", "attributes": {"unit_of_measurement": "W"}})
    monkeypatch.setattr(devices, "_ha", api)
    link = connect(tmp_path, "tv media_player.tv")
    call(link, "pause")
    api.assert_called_once_with("/api/services/media_player/media_pause", "media_player.tv")
    sensor = connect(tmp_path, "electronics sensor.power")
    assert json.loads(call(sensor, "status"))["unit_of_measurement"] == "W"
    with pytest.raises(ValueError):
        call(sensor, "on")
    with pytest.raises(ValueError):
        connect(tmp_path, "electronics lock.door")
    call(connect(tmp_path, "electronics switch.desk"), "off")
    api.assert_called_with("/api/services/switch/turn_off", "switch.desk")
    monkeypatch.delenv("DGKN_HA_ENTITIES")
    with pytest.raises(ValueError):
        call(link, "off")


def test_tv_transport(tmp_path, monkeypatch):
    key = "adb-0123456789ab"
    monkeypatch.setattr(devices, "_adb", lambda: "adb")
    monkeypatch.setattr(devices, "_targets", lambda exe: [(key, "TV", "device", "3")])
    run = Mock(return_value="tv")
    monkeypatch.setattr(devices, "_run", run)
    link = connect(tmp_path, "tv " + key)
    call(link, "volume_up")
    run.assert_called_with("adb", "-t", "3", "shell", "input", "keyevent", "24")
    run.return_value = "phone"
    with pytest.raises(ValueError):
        call(link, "volume_up")


def test_vehicle_not_a_flash_target(tmp_path, monkeypatch):
    from dgkn_code import services
    from types import SimpleNamespace
    from serial.tools import list_ports
    ports = [SimpleNamespace(device="COM3", hwid="A", description="ELM327 OBD"),
             SimpleNamespace(device="COM4", hwid="B", description="SRS Airbag")]
    monkeypatch.setattr(list_ports, "comports", lambda: ports)
    rows = list(devices._serial())
    assert all(not row[3] for row in rows)
    assert "COM3" in obd.sources() and "COM4" not in obd.sources()
    assert services.hardware(tmp_path, "boards", {}) == "[]"
    with pytest.raises(ValueError):
        services.hardware(tmp_path, "bind", {"device": rows[0][0]})


def test_bundled_recording():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    result = call(connect(root, "obd docs/examples/motor.csv"), "summary")
    assert result.count("n=3") == 4 and "825.000 rpm" in result
