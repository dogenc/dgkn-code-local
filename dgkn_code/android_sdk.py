"""Install Google's pinned Android tools into a new SDK root, never device images."""
from __future__ import annotations

from hashlib import sha256
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
from urllib.request import urlopen
import zipfile

BASE = "https://dl.google.com/android/repository/"
# Android SDK repository channel 0. Check the exact archive before extracting.
PACKAGES = {
    "win32": (
        ("platform-tools_r37.0.3-win.zip", "89d108360a3bf2924d3bea837239edaccc22fd6ff5befd3787c4348a9fe4f09d"),
        ("commandlinetools-win-17093898_latest.zip", "38b020bc7228564ced7ca5657410569f2528e1a64d4987d9a3eb5ca19c2fdf4a")),
    "linux": (
        ("platform-tools_r37.0.3-linux.zip", "214548146cadb2ca3508143d8a1d4be4c59de5bb837253e3ede89ed74cf450d1"),
        ("commandlinetools-linux-17093898_latest.zip", "c71a5ad028f8cd0ed744b0876beb0007f93d082a7ba3e215685bb2b6420da9d3")),
    "darwin": (
        ("platform-tools_r37.0.3-darwin.zip", "df21339b9371fef9b19264404338dc686f59a88a1dce634b963da344909001d6"),
        ("commandlinetools-mac_x86_64-17093898_latest.zip", "68fff08b9029a454da85def3ecba2063853e59ec68895734ab64bee222d83bda")),
}


def status():
    result = {name: shutil.which(name) for name in ("adb", "fastboot", "android", "sdkmanager",
                                                  "avdmanager", "apkanalyzer", "java")}
    result["Installation"] = "dgkn --android-setup NEUER_ORDNER"
    return result


def unpack(destination, name, expected):
    digest = sha256()
    with tempfile.TemporaryFile() as temp:
        with urlopen(BASE + name, timeout=60) as response:
            while data := response.read(1024**2):
                digest.update(data)
                temp.write(data)
                if temp.tell() > 256 * 1024**2:
                    raise ValueError("SDK-Archiv zu groß.")
        if digest.hexdigest() != expected:
            raise ValueError(f"{name}: SHA-256 stimmt nicht. Installation abgebrochen.")
        with zipfile.ZipFile(temp) as archive:
            for entry in archive.infolist():
                path = Path(archive.extract(entry, destination))
                if os.name != "nt" and entry.external_attr >> 16 & stat.S_IXUSR:
                    path.chmod(path.stat().st_mode | 0o755)


def install(directory):
    if sys.platform not in PACKAGES:
        raise ValueError("Nur Windows, macOS und Linux.")
    target = Path(directory).expanduser().absolute()
    if target.exists() or target.is_symlink() or not target.parent.is_dir():
        raise ValueError("Neuen SDK-Ordner in einem bestehenden Verzeichnis angeben.")
    print(f"Google Platform-Tools 37.0.3 und Command-Line Tools 24.0 nach {target}\n"
          "Android SDK-Lizenzbedingungen: https://developer.android.com/studio/terms")
    if not sys.stdin.isatty() or input("Wenn du die Bedingungen akzeptierst, SDK eingeben: ") != "SDK":
        raise ValueError("Keine Installation.")
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".dgkn-sdk-") as work:
        root = Path(work) / "sdk"
        for name, digest in PACKAGES[sys.platform]:
            unpack(root, name, digest)
        commands = root / "cmdline-tools"
        commands.rename(Path(work) / "latest")
        commands.mkdir()
        (Path(work) / "latest").rename(commands / "latest")
        if target.exists() or target.is_symlink():
            raise ValueError("Ziel inzwischen belegt.")
        root.rename(target)
    return {"ANDROID_HOME": str(target), "PATH 1": str(target / "platform-tools"),
            "PATH 2": str(target / "cmdline-tools/latest/bin")}
