from pathlib import Path
from types import SimpleNamespace

import pytest

from dgkn_code import devices, maintenance, security, tools


@pytest.fixture
def ws(tmp_path):
    return tools.Workspace(tmp_path, trusted=True)


@pytest.mark.parametrize("name", sorted(maintenance.NAMES))
def test_no_auto_approval(ws, name):
    decision = security.Policy().assess(ws, name, {}, {"auto_approve": True})
    assert decision.danger and not decision.allowed and not decision.always_key


@pytest.mark.parametrize("path", [".", "../file", "*.log", ".git", ".env"])
def test_trash_scope(ws, path):
    (ws.cwd / ".git").mkdir()
    (ws.cwd / ".env").touch()
    with pytest.raises(ValueError):
        maintenance.preview(ws, "trash_path", {"path": path})


def test_trash_changed_target(ws, monkeypatch):
    file = ws.cwd / "bericht.txt"
    file.write_text("before")
    args = {"path": file.name}
    expected = maintenance.preview(ws, "trash_path", args)[2]
    file.write_text("after")
    with pytest.raises(ValueError):
        maintenance.execute(ws, "trash_path", args, expected)
    assert file.read_text() == "after"


def test_recycle_folder(ws, monkeypatch):
    folder = ws.cwd / "demo"
    folder.mkdir()
    (folder / "test.txt").write_text("ok")
    args = {"path": folder.name}
    expected = maintenance.preview(ws, "trash_path", args)[2]
    bin_path = ws.cwd / "recycled"
    monkeypatch.setattr("send2trash.send2trash", lambda path: Path(path).rename(bin_path))
    result = maintenance.execute(ws, "trash_path", args, expected)
    assert "Papierkorb" in result and (bin_path / "test.txt").read_text() == "ok"


@pytest.mark.parametrize("action,initial,final", [
    ("install", maintenance.NO_MATCH, 0), ("uninstall", 0, maintenance.NO_MATCH)])
def test_verify_winget(ws, monkeypatch, action, initial, final):
    commands = []
    results = iter([initial, 0, final])
    monkeypatch.setattr(maintenance, "winget", lambda: "winget.exe")

    def run(argv, **kwargs):
        commands.append(argv)
        assert not kwargs.get("shell")
        return SimpleNamespace(returncode=next(results), stdout="ok", stderr="")

    monkeypatch.setattr(maintenance.subprocess, "run", run)
    args = {"action": action, "package": "Vendor.App"}
    result = maintenance.execute(ws, "windows_package", args, "winget.exe")
    assert result.startswith("Geprüft")
    assert [cmd[1] for cmd in commands] == ["list", action, "list"]
    assert all(cmd[2:5] == ["--id", "Vendor.App", "--exact"] for cmd in commands)


def test_failed_verification(ws, monkeypatch):
    monkeypatch.setattr(maintenance, "winget", lambda: "winget.exe")
    results = iter([maintenance.NO_MATCH, 0, maintenance.NO_MATCH])
    monkeypatch.setattr(maintenance, "_run", lambda *a: (next(results), ""))
    args = {"action": "install", "package": "Vendor.App"}
    assert "unbestätigt" in maintenance.execute(ws, "windows_package", args, "winget.exe")
    with pytest.raises(ValueError):
        maintenance.preview(ws, "windows_package", dict(args, package="--force"))


def test_passive_hotplug(monkeypatch):
    from serial.tools import list_ports
    ports = []
    monkeypatch.setattr(list_ports, "comports", lambda: ports)
    monkeypatch.setattr(devices, "_usb_present", lambda: [])
    previous, notices = devices.hotplug({})
    assert not notices
    ports.append(SimpleNamespace(vid=0x303A, pid=0x1001, device="COM8", description="USB", hwid="123"))
    current, notices = devices.hotplug(previous)
    assert len(notices) == 1 and "Espressif" in notices[0] and "COM8" in notices[0]
    assert not devices.hotplug(current)[1]
    ports.clear()
    assert "Getrennt" in devices.hotplug(current)[1][0]


def test_bridge_is_not_proof():
    port = SimpleNamespace(vid=0x1A86, pid=0x7523, description="UART")
    assert "Board unbekannt" in devices.serial_label(port)


def test_trash_rejects_mounted_parent(ws, monkeypatch):
    folder = ws.cwd / "mounted"
    folder.mkdir()
    (folder / "data.txt").write_text("protected")
    monkeypatch.setattr(maintenance.os.path, "ismount", lambda path: path == folder)
    with pytest.raises(ValueError, match="Laufwerke"):
        maintenance.preview(ws, "trash_path", {"path": "mounted/data.txt"})
