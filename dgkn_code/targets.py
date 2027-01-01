"""User-selected test targets. No host fallback for project executables."""

from __future__ import annotations

import asyncio
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from xml.sax.saxutils import escape

from . import connectors, preview, workbench


async def apk(root, arg, confirm):
    serial, _, name = arg.partition(" ")
    if not re.fullmatch(r"emulator-[0-9]{4,5}", serial) or not name.lower().endswith(".apk"):
        raise ValueError("/apk emulator-5554 Datei.apk · nur Testemulator")
    exe = connectors.executable("adb", root)
    if not exe:
        raise ValueError("adb fehlt im PATH.")
    data = preview.asset(root, name, 256 * 1024 * 1024)
    if not data.startswith(b"PK"):
        raise ValueError("Kein APK-Archiv.")
    await confirm(
        f"{name} · SHA256 {hashlib.sha256(data).hexdigest()}\nAuf {serial} installieren und Start prüfen. "
        "Nur leeren Testemulator verwenden. Installation bleibt bestehen. Emulator kann Netzwerkzugriff haben."
    )
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        path = work / "app.apk"
        path.write_bytes(data)

        async def adb(*args):
            return (
                await connectors.capture(
                    [exe, "-H", "127.0.0.1", "-P", "5037", "-s", serial, *args],
                    work,
                    "ADB-Test fehlgeschlagen",
                    limit=512000,
                    timeout=90,
                )
            ).strip()

        if await adb("shell", "getprop", "ro.kernel.qemu") != "1":
            raise ValueError("Kein bestätigter Android-Emulator.")

        async def packages():
            return set((await adb("shell", "pm", "list", "packages", "-3")).splitlines())

        before = await packages()
        if "Success" not in await adb("install", "--no-streaming", str(path)):
            raise ValueError("Installation nicht bestätigt.")
        new = (await packages()) - before
        if len(new) != 1:
            return "Installation gemeldet · Zuordnung unklar, Start offen."
        package = new.pop().removeprefix("package:")
        if not re.fullmatch(r"[a-zA-Z][\w.]+", package, re.ASCII):
            return "Installation gemeldet · Paketname unklar."
        result = await adb(
            "shell",
            "am",
            "start",
            "-W",
            "-a",
            "android.intent.action.MAIN",
            "-c",
            "android.intent.category.LAUNCHER",
            "-p",
            package,
        )
        await asyncio.sleep(2)
        running = await adb("shell", "pidof", package) if "Status: ok" in result else ""
        return f"{package} · installiert · Start " + ("bestätigt" if running else "offen")


def sandbox_config(folder):
    return f"""<Configuration>
<Networking>Disable</Networking><ClipboardRedirection>Disable</ClipboardRedirection>
<AudioInput>Disable</AudioInput><VideoInput>Disable</VideoInput><VGpu>Disable</VGpu>
<MappedFolders><MappedFolder><HostFolder>{escape(str(folder))}</HostFolder>
<SandboxFolder>C:\\DGKN</SandboxFolder><ReadOnly>true</ReadOnly></MappedFolder></MappedFolders>
<LogonCommand><Command>C:\\DGKN\\app.exe</Command></LogonCommand>
</Configuration>"""


async def windows(root, name, confirm):
    if sys.platform != "win32" or not name.lower().endswith(".exe"):
        raise ValueError("Windows Sandbox und eine EXE-Datei erforderlich.")
    exe = Path(os.environ["SystemRoot"]) / "System32" / "WindowsSandbox.exe"
    if not exe.is_file():
        raise ValueError("Windows Sandbox fehlt. Kein Hoststart.")
    data = preview.asset(root, name, 256 * 1024 * 1024)
    if not data.startswith(b"MZ"):
        raise ValueError("Keine Windows-Anwendung.")
    await confirm(
        f"Windows Sandbox · {name} · nur diese Datei ohne Netzwerk starten\nSHA256 {hashlib.sha256(data).hexdigest()}"
    )
    folder = Path(tempfile.mkdtemp(dir=workbench.private(root), prefix="win-test-"))
    share = folder / "share"
    share.mkdir()
    (share / "app.exe").write_bytes(data)
    spec = folder / "test.wsb"
    spec.write_text(sandbox_config(share), encoding="utf-8")
    subprocess.Popen([str(exe), str(spec)], cwd=folder)
    return f"Sandbox angefordert. Start und Oberfläche im Gast prüfen. Lokale Testkopie · {folder}"
