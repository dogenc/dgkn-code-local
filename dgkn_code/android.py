"""Model-free Android metadata and interactive stock recovery OTA workflow."""
from __future__ import annotations

from datetime import date
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from . import wireless

PROPS = {
    "Hersteller": "ro.product.manufacturer",
    "Modell": "ro.product.model",
    "Gerätecode": "ro.product.device",
    "Android": "ro.build.version.release",
    "API": "ro.build.version.sdk",
    "Build": "ro.build.id",
    "Sicherheitspatch": "ro.build.version.security_patch",
    "Verified Boot": "ro.boot.verifiedbootstate",
    "Bootloader": "ro.boot.vbmeta.device_state",
    "Verschlüsselung": "ro.crypto.state",
    "Build-Typ": "ro.build.type",
}
META = "META-INF/com/android/metadata"
GUIDE = ("Android-Update über die Original-Recovery · nur offizielle A/B-OTA-ZIPs. "
         "Zuerst Daten sichern. Ein Update verändert das Gerät und kann Datenverlust verursachen. "
         "Keine Updates während einer Beweissicherung. In einem separaten Terminal starten:\n"
         'dgkn --android-ota "update.zip" HERSTELLER_SHA256\n'
         'dgkn --android-flash "update.zip" HERSTELLER_SHA256')


def target(root, state="device", usb=False):
    listing = wireless.run(root, "adb", ["devices", "-l"])
    rows = [line.split() for line in listing.splitlines()
            if line.strip() and not line.startswith(("List of devices", "*"))]
    if len(rows) != 1 or len(rows[0]) < 2 or rows[0][1] != state:
        hint = "Original-Recovery · Apply update from ADB" if state == "sideload" else "Debugging autorisieren"
        raise ValueError(f"Genau ein Gerät erforderlich · {hint}. Mit adb devices -l prüfen.")
    serial, _, *details = rows[0]
    tids = [x[13:] for x in details if x.startswith("transport_id:")]
    if len(tids) != 1 or not re.fullmatch("[0-9]+", tids[0]):
        raise ValueError("Keine eindeutige Transport-ID. Aktuelle Android SDK Platform-Tools verwenden.")
    if usb and (serial.lower() in {"unknown", "null", "none", "0123456789abcdef"}
                or len(set(serial)) < 2 or not re.fullmatch(r"[a-zA-Z0-9_.-]{4,128}", serial)
                or wireless.run(root, "adb", ["-d", "get-serialno"]) != serial):
        raise ValueError("Update erfordert ein eindeutig erkennbares USB-Gerät.")
    return serial, tids[0]


def prop(root, tid, name):
    return wireless.run(root, "adb", ["-t", tid, "shell", "getprop", name])


def inspect(root):
    device = target(root)
    tid = device[1]
    result = {}
    for label, key in PROPS.items():
        value = prop(root, tid, key)
        result[label] = value if re.fullmatch(r"[\w .,+()-]{1,80}", value) else None
    try:
        mode = wireless.run(root, "adb", ["-t", tid, "shell", "getenforce"])
        result["SELinux"] = mode if mode in ("Enforcing", "Permissive", "Disabled") else None
    except ValueError:
        result["SELinux"] = None
    try:
        apps = wireless.run(root, "adb", ["-t", tid, "shell", "pm", "list", "packages", "-3"])
        lines = apps.splitlines()
        count = len(lines) if lines and all(line.startswith("package:") for line in lines) else None
    except ValueError:
        count = None
    result["Sichtbare Drittanbieterpakete"] = count
    if device != target(root):
        raise ValueError("ADB-Gerät gewechselt. Befund verworfen.")
    return result


def metadata(path):
    try:
        with zipfile.ZipFile(path) as archive:
            for name in (META, "payload.bin", "payload_properties.txt"):
                if archive.namelist().count(name) != 1 or not archive.getinfo(name).file_size:
                    raise ValueError("Kein eindeutiges A/B-OTA-Paket.")
            with archive.open(META) as stream:
                raw = stream.read(65537)
            if len(raw) > 65536:
                raise ValueError("OTA-Metadaten zu groß.")
    except (zipfile.BadZipFile, RuntimeError, EOFError, UnicodeError):
        raise ValueError("OTA-ZIP nicht lesbar.") from None
    fields = {}
    for line in raw.decode("utf-8").splitlines():
        key, sep, value = line.partition("=")
        if not sep or key in fields:
            raise ValueError("Uneindeutige OTA-Metadaten.")
        fields[key] = value
    if fields.get("ota-type") != "AB" or any(
            flag in fields for flag in ("ota-wipe", "ota-downgrade", "spl-downgrade", "serialno")):
        raise ValueError("Nur A/B-Updates ohne Lösch-, Downgrade- oder Seriennummernvorgabe.")
    return fields


def preflight(root, path):
    fields = metadata(path)
    serial, tid = target(root, usb=True)
    code = prop(root, tid, "ro.product.device")
    if not re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", code) or code not in fields.get("pre-device", "").split("|"):
        raise ValueError("Gerätecode passt nicht zum OTA-Paket.")
    for key, name in (("pre-build", "ro.build.fingerprint"),
                      ("pre-build-incremental", "ro.build.version.incremental")):
        if key in fields:
            current = prop(root, tid, name)
            if not current or current not in fields[key].split("|"):
                raise ValueError("Ausgangsbuild passt nicht zum OTA-Paket.")
    if (prop(root, tid, "ro.boot.verifiedbootstate") != "green"
            or prop(root, tid, "ro.boot.vbmeta.device_state") != "locked"):
        raise ValueError("Verified Boot green und gesperrter Bootloader erforderlich.")
    try:
        patch = date.fromisoformat(prop(root, tid, "ro.build.version.security_patch"))
        target_patch = date.fromisoformat(fields.get("post-security-patch-level", ""))
    except ValueError:
        raise ValueError("Sicherheitspatchstand nicht eindeutig prüfbar.") from None
    if target_patch < patch:
        raise ValueError("Älterer Sicherheitspatchstand. Abbruch.")
    old = prop(root, tid, "ro.build.date.utc")
    new = fields.get("post-timestamp", "")
    if not (re.fullmatch("[0-9]{1,12}", old) and re.fullmatch("[0-9]{1,12}", new) and int(new) > int(old)):
        raise ValueError("Kein neuerer Build nachweisbar.")
    return serial, code


def sideload(root, tid, package):
    # Do not impose the short timeout used by the metadata queries on an update.
    binary = wireless.executable(root, "adb")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DGKN_", "ADB_", "ANDROID_ADB_"))}
    proc = subprocess.run([binary, "-t", tid, "sideload", str(package)], cwd=package.parent,
                          env=env, stdin=subprocess.DEVNULL)
    if proc.returncode:
        raise ValueError("ADB meldet einen Fehler. Zustand in der Recovery prüfen, nicht automatisch wiederholen.")


def ota(root, filename, expected, flash=False):
    if flash and not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise ValueError("Flashen erfordert ein interaktives Terminal.")
    path = Path(filename).expanduser()
    if not re.fullmatch("[a-fA-F0-9]{64}", expected):
        raise ValueError("SHA-256 vom Hersteller als 64 Hexzeichen angeben.")
    if path.suffix.lower() != ".zip" or path.is_symlink() or not path.is_file():
        raise ValueError("Lokale OTA-ZIP ohne Dateilink angeben.")
    with tempfile.TemporaryDirectory(prefix="dgkn-ota-") as directory:
        package = Path(directory) / "update.zip"
        if path.stat().st_size >= shutil.disk_usage(directory).free:
            raise ValueError("Zu wenig Speicherplatz für die temporäre OTA-Kopie.")
        digest = sha256()
        with path.open("rb") as source, package.open("xb") as dest:
            while block := source.read(1024**2):
                digest.update(block)
                dest.write(block)
        if digest.hexdigest() != expected.lower():
            raise ValueError("SHA-256 stimmt nicht überein. Abbruch.")
        serial, code = preflight(root, package)
        result = {"Gerätecode": code, "SHA-256": digest.hexdigest(),
                  "Vorprüfung": "passend · Signaturprüfung erst durch Original-Recovery"}
        if not flash:
            return result
        print(f"Gerät {code} · SHA-256 {digest.hexdigest()}\n"
              "Update verändert Systemdaten. Datenverlust oder Startprobleme möglich. "
              "Backup und Akkustand prüfen. Nur die Original-Recovery verwenden.\n"
              "Gerät manuell in die Recovery starten und „Apply update from ADB“ wählen.")
        phrase = f"UPDATE {code} {digest.hexdigest()[:8]}"
        if input(f"Zum Übertragen exakt {phrase} eingeben, sonst Abbruch: ") != phrase:
            raise ValueError("Abgebrochen. Keine Übertragung.")
        with package.open("rb") as source:
            check = sha256()
            while block := source.read(1024**2):
                check.update(block)
        if check.digest() != digest.digest():
            raise ValueError("Temporäres Paket geändert. Abbruch.")
        current, tid = target(root, "sideload", usb=True)
        if current != serial:
            raise ValueError("Gerätekennung geändert. Abbruch.")
        sideload(root, tid, package)
        result["Übertragung"] = "ADB beendet · Installation und Signaturstatus am Gerät prüfen."
        return result
