import asyncio
import hashlib
import json
from types import SimpleNamespace
import zipfile

import pytest

from dgkn_code import android, config, intent, skills, terminal
from dgkn_code.app import CommandPicker, DGKNApp


@pytest.fixture
def phone(monkeypatch):
    state = SimpleNamespace(serial="PRIVATE123", status="device", tid="9", calls=[], transfers=[],
                            props={"ro.product.device": "demo", "ro.build.date.utc": "100",
                                   "ro.boot.verifiedbootstate": "green", "ro.boot.vbmeta.device_state": "locked",
                                   "ro.build.version.security_patch": "2025-01-01"})

    def run(root, name, args):
        state.calls.append(args)
        assert name == "adb"
        if args == ["devices", "-l"]:
            return f"List of devices attached\n{state.serial} {state.status} transport_id:{state.tid}"
        if args == ["-d", "get-serialno"]:
            return state.serial
        assert args[:3] == ["-t", state.tid, "shell"]
        if args[3] == "getprop":
            return state.props.get(args[4], "")
        if args[3:] == ["getenforce"]:
            return "Enforcing"
        assert args[3:] == ["pm", "list", "packages", "-3"]
        return "package:private.app"

    monkeypatch.setattr(android.wireless, "run", run)
    monkeypatch.setattr(android, "sideload", lambda root, tid, path: state.transfers.append((tid, path.read_bytes())))
    return state


def package(root, extra=""):
    path = root / "ota.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(android.META, "ota-type=AB\npre-device=demo\npost-timestamp=101\n"
                        "post-security-patch-level=2025-02-01\n" + extra)
        archive.writestr("payload.bin", b"fixture")
        archive.writestr("payload_properties.txt", "fixture")
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def test_forensics_cli(phone, capsys):
    terminal.main(["--android-forensics", "--json"])
    raw = capsys.readouterr().out
    assert "private.app" not in raw and phone.serial not in raw
    report = json.loads(raw)
    assert report["ok"] and report["SELinux"] == "Enforcing"
    assert report["Sichtbare Drittanbieterpakete"] == 1
    assert not phone.transfers


@pytest.mark.parametrize("status", ["offline", "unauthorized", "recovery", "device transport_id:2\nextra device"])
def test_not_ready(phone, tmp_path, status):
    phone.status = status
    with pytest.raises(ValueError):
        android.inspect(tmp_path)
    assert phone.calls == [["devices", "-l"]]


@pytest.mark.parametrize("extra", ["ota-wipe=yes", "ota-downgrade=yes", "spl-downgrade=yes",
                                    "pre-build=wrong", "pre-device=other", "serialno=private"])
def test_package_rejected(phone, tmp_path, extra):
    with pytest.raises(ValueError):
        android.ota(tmp_path, *package(tmp_path, extra))
    assert not phone.transfers


def test_preflight(phone, tmp_path):
    path, digest = package(tmp_path)
    with pytest.raises(ValueError, match="SHA-256"):
        android.ota(tmp_path, path, "0"*64)
    assert not phone.calls
    assert android.ota(tmp_path, path, digest)["Gerätecode"] == "demo"
    for key, value in [("ro.product.device", "other"), ("ro.build.date.utc", "101"),
                       ("ro.build.version.security_patch", "2025-04-01"),
                       ("ro.boot.verifiedbootstate", "orange"), ("ro.boot.vbmeta.device_state", "unlocked")]:
        original = phone.props[key]
        phone.props[key] = value
        with pytest.raises(ValueError):
            android.ota(tmp_path, path, digest)
        phone.props[key] = original
    assert not phone.transfers


@pytest.mark.parametrize("case", ["cancel", "different", "not_recovery", "ok"])
def test_interactive_flash(tmp_path, phone, monkeypatch, case):
    path, digest = package(tmp_path)
    original = path.read_bytes()
    tty = SimpleNamespace(isatty=lambda: True, write=lambda text: None, flush=lambda: None)
    monkeypatch.setattr(android, "sys", SimpleNamespace(stdin=tty, stdout=tty))

    def confirm(prompt):
        phone.status = "device" if case == "not_recovery" else "sideload"
        phone.tid = "23"
        if case == "different":
            phone.serial = "other"
        path.write_bytes(b"replaced")
        return "yes" if case == "cancel" else "UPDATE demo " + digest[:8]

    monkeypatch.setattr("builtins.input", confirm)
    if case == "ok":
        android.ota(tmp_path, path, digest, flash=True)
        assert phone.transfers == [("23", original)]
    else:
        with pytest.raises(ValueError):
            android.ota(tmp_path, path, digest, flash=True)
        assert not phone.transfers


def test_no_pipe(tmp_path, phone, monkeypatch):
    monkeypatch.setattr(android, "sys", SimpleNamespace(stdin=SimpleNamespace(isatty=lambda: False)))
    with pytest.raises(ValueError, match="interaktives"):
        android.ota(tmp_path, *package(tmp_path), flash=True)
    assert not phone.calls


def test_chat(phone, monkeypatch, tmp_path):
    assert intent.match("Starte Android Forensik").command == "/android forensic"
    assert intent.match("Android flashen").command == "/android ota"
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

    async def scenario():
        async with app.run_test(size=(110, 36)) as pilot:
            async def wait_for_ui(predicate):
                # Submission mounts the interpretation first. The worker starts later.
                while not predicate():
                    await pilot.pause(0.02)

            await pilot.pause()
            app.prompt.value = "Android flashen"
            await pilot.press("enter")
            await asyncio.wait_for(wait_for_ui(lambda: app.agent_worker is not None), 5)
            await app.agent_worker.wait()
            for key in ("escape", "enter"):
                app.prompt.value = "Starte Android Forensik"
                await pilot.press("enter")
                await asyncio.wait_for(wait_for_ui(lambda: isinstance(app.screen, CommandPicker)), 5)
                assert not phone.calls
                worker = app.agent_worker
                await pilot.press(key)
                await worker.wait()
            assert phone.calls and not phone.transfers

    asyncio.run(scenario())
