import pytest

from dgkn_code import devices, security, tools


@pytest.fixture
def ws(tmp_path):
    return tools.Workspace(tmp_path, trusted=True)


@pytest.mark.parametrize("name", ["scan_devices", "control_device"])
def test_permissions(ws, name):
    policy = security.Policy()
    decision = policy.assess(ws, name, {}, {"auto_approve": True})
    assert not decision.allowed and not decision.always_key
    ws.trusted = False
    assert policy.assess(ws, name, {}, {}).blocked


def test_android_reconnect(ws, monkeypatch):
    commands = []
    rows = ["secret device model:Pixel transport_id:5", "other unauthorized transport_id:6"]

    def run(*cmd):
        commands.append(cmd)
        return "\n".join(rows) if "devices" in cmd else ""

    monkeypatch.setattr(devices, "_sources", lambda: {"adb": devices._android})
    monkeypatch.setattr(devices, "_adb", lambda: "adb")
    monkeypatch.setattr(devices, "_run", run)
    assert "secret" not in devices.scan(ws)
    key, blocked = ws.device_snapshot["adb"]
    for target, action in [(blocked, "home"), (key, "shell"), (key, "turn_on")]:
        with pytest.raises(ValueError):
            devices.control(ws, target, action)
    devices.control(ws, key, "home")
    assert commands[-1] == ("adb", "-t", "5", "shell", "input", "keyevent", "3")
    rows[0] = rows[0].replace(":5", ":7")
    with pytest.raises(ValueError):
        devices.control(ws, key, "home")
    assert "- " + key in devices.scan(ws)
    assert sum("shell" in cmd for cmd in commands) == 1


def test_home_allowlist(ws, monkeypatch):
    calls = []

    def request(path, entity=None):
        calls.append((path, entity))
        if path == "/api/states":
            return [{"entity_id": name, "state": "off"} for name in
                    ("light.desk", "switch.other", "lock.front")]
        return {"state": "on"}

    monkeypatch.setattr(devices, "_ha", request)
    monkeypatch.setattr(devices, "_sources", lambda: {"ha": devices._home})
    monkeypatch.setenv("DGKN_HA_ENTITIES", "light.desk,lock.front")
    assert "switch.other" not in devices.scan(ws)
    lamp, lock = ws.device_snapshot["ha"]
    with pytest.raises(ValueError):
        devices.control(ws, lock, "turn_on")
    assert '"on"' in devices.control(ws, lamp, "turn_on")
    assert calls[-2] == ("/api/services/light/turn_on", "light.desk")
    monkeypatch.setenv("DGKN_HA_ENTITIES", "lock.front")
    with pytest.raises(ValueError):
        devices.control(ws, lamp, "turn_on")


def test_windows_inventory(ws, monkeypatch):
    monkeypatch.setattr(devices, "_sources", lambda: {"pnp": devices._windows})
    monkeypatch.setattr(devices, "_powershell", lambda script:
                        '{"InstanceId":"secret","FriendlyName":"Office","Class":"Printer","Status":"OK"}')
    result = devices.scan(ws)
    assert "Printer" in result and "secret" not in result
    with pytest.raises(ValueError):
        devices.control(ws, next(iter(ws.device_snapshot["pnp"])), "turn_off")


def test_display(ws, monkeypatch):
    calls = []
    monkeypatch.setattr(devices, "_sources", lambda: {"display": devices._displays})
    monkeypatch.setattr(devices, "_powershell", calls.append)
    monkeypatch.setattr(devices, "_rows", lambda script: [
        {"InstanceName": r"DISPLAY\Panel\123", "CurrentBrightness": 70 if calls else 30}])
    devices.scan(ws)
    key = next(iter(ws.device_snapshot["display"]))
    assert "70%" in devices.control(ws, key, "brightness_70")
    assert "Brightness=[byte]70" in calls[0]


def test_serial_signals(ws, monkeypatch):
    import serial
    from serial.tools import list_ports
    from types import SimpleNamespace
    from contextlib import nullcontext

    monkeypatch.setattr(devices, "_sources", lambda: {"serial": devices._serial})
    port = SimpleNamespace(device="COM4", hwid="USB123", description="Board")
    monkeypatch.setattr(list_ports, "comports", lambda: [port])
    monkeypatch.setattr(serial, "Serial", lambda device, timeout:
                        nullcontext(SimpleNamespace(cts=True, dsr=False, ri=False, cd=True)))
    assert "COM4" in devices.scan(ws)
    key = next(iter(ws.device_snapshot["serial"]))
    assert "CTS=True" in devices.control(ws, key, "signals")


def test_plugin_and_profile(ws, monkeypatch):
    from types import SimpleNamespace
    actions = []
    adapter = SimpleNamespace(discover=lambda: [("1", "Lamp", "off", ["turn_on", "shell"])],
                              control=lambda uid, action: actions.append((uid, action)))
    ep = SimpleNamespace(name="demo", load=lambda: adapter)
    monkeypatch.setattr(devices, "entry_points", lambda **kw: [ep])
    monkeypatch.setenv("DGKN_DEVICE_PLUGINS", "demo")
    monkeypatch.setattr(devices, "_adb", lambda: "adb")
    monkeypatch.setattr(devices, "_targets", lambda exe: [])
    monkeypatch.setattr(devices, "_serial", lambda: [])
    monkeypatch.setattr(devices, "_linux", lambda: [])
    monkeypatch.setattr(devices, "_windows", lambda: [])
    monkeypatch.setattr(devices, "_displays", lambda: [])
    monkeypatch.delenv("DGKN_HA_URL", raising=False)
    monkeypatch.setattr(devices.config, "save", lambda cfg: None)
    devices.scan(ws)
    key = next(iter(ws.device_snapshot["extdemo"]))
    cfg = {}
    devices.profile(ws, cfg, "/device", [key, "Desk"])
    devices.profile(ws, cfg, "/watch", [key, "added turn_on"])
    assert "Desk" in devices.scan(ws, profiles=cfg["device_profiles"])
    assert not ws.device_events
    with pytest.raises(ValueError):
        devices.control(ws, key, "shell")
    devices.control(ws, key, "turn_on")
    assert actions == [("1", "turn_on")]
