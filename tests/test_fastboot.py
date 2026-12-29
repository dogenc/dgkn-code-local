import hashlib
import io
import json
from pathlib import Path
import struct
from types import SimpleNamespace
import zipfile

import pytest

from dgkn_code import android_sdk, fastboot, intent, terminal


@pytest.fixture
def phone(monkeypatch, tmp_path):
    image = tmp_path / "demo.img"
    image.write_bytes(b"fixture")
    state = SimpleNamespace(usb="DEMO123 fastboot", writes=[], image=image,
                            info={"product": "demo", "unlocked": "yes", "partition-size:boot_a": "0x1000"},
                            args=["demo", "boot_a", str(image), hashlib.sha256(image.read_bytes()).hexdigest()])

    def execute(binary, *args, write=False):
        if write:
            state.writes.append(args)
            if args[2] == "flash":
                assert Path(args[-1]).read_bytes() == b"fixture"
            return
        if args == ("devices",):
            return state.usb
        assert args[0] == "-s" and args[2] == "getvar"
        return f"(bootloader) {args[-1]}: {state.info.get(args[-1], '')}\nFinished. Total time: 0.001s"

    monkeypatch.setattr(fastboot, "execute", execute)
    monkeypatch.setattr(fastboot.connectors, "executable", lambda *_: "fastboot")
    tty = SimpleNamespace(isatty=lambda: True)
    monkeypatch.setattr(fastboot, "sys", SimpleNamespace(stdin=tty, stdout=tty))
    return state


def test_read_only(phone, capsys):
    terminal.main(["--fastboot-check", *phone.args, "--json"])
    raw = capsys.readouterr().out
    assert "DEMO123" not in raw and json.loads(raw)["Kapazität"] == 4096
    assert not phone.writes
    assert intent.match("Bootloader entsperren").command == "/android fastboot"
    assert intent.match("SDK Tools installieren").command == "/android tools"


@pytest.mark.parametrize("reason", ["product", "locked", "hash", "size", "slot", "changed",
                                    "cancel", "pipe", "multiple", "option", "sparse"])
def test_flash_rejection(phone, tmp_path, monkeypatch, reason):
    if reason == "product":
        phone.args[0] = "wrong"
    if reason == "locked":
        phone.info["unlocked"] = "no"
    if reason == "hash":
        phone.args[3] = "0"*64
    if reason == "size":
        phone.info["partition-size:boot_a"] = "0x2"
    if reason == "slot":
        phone.info["has-slot:boot"] = "yes"
        phone.args[1] = "boot"
    if reason == "pipe":
        monkeypatch.setattr(fastboot.sys.stdin, "isatty", lambda: False)
    if reason == "multiple":
        phone.usb += "\nOTHER fastboot"
    if reason == "option":
        phone.args[1] = "--force"
    if reason == "sparse":
        phone.image.write_bytes(struct.pack("<I4H4I", 0xed26ff3a, 1, 0, 28, 12, 4096, 8, 1, 0))
        phone.args[3] = hashlib.sha256(phone.image.read_bytes()).hexdigest()

    def confirm(_):
        if reason == "changed":
            phone.usb = "OTHER fastboot"
        return "yes" if reason == "cancel" else "FLASH demo boot_a " + phone.args[3][:8]

    monkeypatch.setattr("builtins.input", confirm)
    with pytest.raises(ValueError):
        fastboot.run(tmp_path, "flash", phone.args)
    assert not phone.writes


def test_flash_copy(phone, monkeypatch, tmp_path):
    def confirm(_):
        phone.image.write_bytes(b"changed")
        return "FLASH demo boot_a " + phone.args[3][:8]
    monkeypatch.setattr("builtins.input", confirm)
    fastboot.run(tmp_path, "flash", phone.args)
    assert len(phone.writes) == 1
    assert phone.writes[0][:4] == ("-s", "DEMO123", "flash", "boot_a")
    assert not Path(phone.writes[0][-1]).exists()


def test_unlock(phone, monkeypatch, tmp_path):
    phone.info["unlocked"] = "no"
    monkeypatch.setattr("builtins.input", lambda _: "yes")
    with pytest.raises(ValueError):
        fastboot.run(tmp_path, "unlock", ["demo"])
    assert not phone.writes
    monkeypatch.setattr("builtins.input", lambda _: "RESET demo")
    fastboot.run(tmp_path, "unlock", ["demo"])
    assert phone.writes == [("-s", "DEMO123", "flashing", "unlock")]


def test_sdk_install(tmp_path, monkeypatch):
    data = {}
    packages = []
    for name in ("platform-tools/adb", "cmdline-tools/bin/sdkmanager"):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr(name, b"example")
        data[android_sdk.BASE + name] = stream.getvalue()
        packages.append((name, hashlib.sha256(stream.getvalue()).hexdigest()))
    monkeypatch.setattr(android_sdk, "PACKAGES", {"linux": packages})
    monkeypatch.setattr(android_sdk, "sys", SimpleNamespace(platform="linux", stdin=SimpleNamespace(isatty=lambda: True)))
    monkeypatch.setattr(android_sdk, "urlopen", lambda url, timeout: io.BytesIO(data[url]))
    monkeypatch.setattr("builtins.input", lambda _: "SDK")
    root = tmp_path / "tools"
    android_sdk.install(root)
    assert (root / "cmdline-tools/latest/bin/sdkmanager").is_file()
    assert (root / "platform-tools/adb").is_file()
    with pytest.raises(ValueError):
        android_sdk.install(root)
    data[android_sdk.BASE + packages[-1][0]] = b"wrong"
    with pytest.raises(ValueError, match="SHA-256"):
        android_sdk.install(tmp_path/"bad")
    assert not (tmp_path/"bad").exists()
