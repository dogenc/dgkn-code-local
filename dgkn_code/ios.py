"""Read-only iOS triage. Only fixed fields can enter a model preview."""
from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import plistlib
import re
import subprocess

FIELDS = {
    "ProductType": ("Gerätetyp", r"(?:iPhone|iPad|iPod)\d{1,3},\d{1,3}"),
    "ProductVersion": ("Systemversion", r"\d{1,3}(?:\.\d{1,3}){1,3}"),
    "BuildVersion": ("Build", r"\d{1,3}[A-Z]\d{1,6}[a-z]?"),
}
ROLES = {
    "Befund": "Erkläre die vorliegenden iOS-Metadaten und ihre Grenzen.",
    "Prüfung": "Prüfe die iOS-Metadaten auf Widersprüche und fehlende Belege.",
    "Nächste Schritte": "Empfiehl schonende, rein lesende Prüfungen am eigenen iOS-Gerät.",
}
TASK = " Trenne Fakten von Annahmen. Keine Kompromittierung aus Metadaten ableiten."


def summary(values):
    rows = []
    for key, (label, pattern) in FIELDS.items():
        value = values.get(key)
        if isinstance(value, str) and re.fullmatch(pattern, value):
            rows.append(f"{label}: {value}")
    if not rows:
        raise ValueError("Keine verwertbaren iOS-Gerätedaten.")
    encrypted = values.get("IsEncrypted")
    rows.append("Backup-Verschlüsselung: " + ("ja" if encrypted is True else
                                              "nein" if encrypted is False else "unbekannt"))
    return "\n".join(rows)


def backup(folder):
    return backup_metadata(folder)[0]


def backup_metadata(folder):
    def read(name, optional=False):
        path = folder / name
        if optional and not path.exists():
            return {}
        if path.is_symlink() or not path.is_file():
            raise ValueError
        with path.open("rb") as stream:
            raw = stream.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise ValueError
        result = plistlib.loads(raw)
        if not isinstance(result, dict):
            raise ValueError
        return result

    try:
        info = read("Info.plist")
        manifest = read("Manifest.plist")
        status = read("Status.plist", optional=True)
        lockdown = manifest.get("Lockdown")
        values = {key: info.get(label) or (lockdown.get(key) if isinstance(lockdown, dict) else None)
                  for key, label in zip(FIELDS, ("Product Type", "Product Version", "Build Version"))}
        values["IsEncrypted"] = manifest.get("IsEncrypted")
        result = "Apple-Backup\n" + summary(values)
        date = status.get("Date") or info.get("Last Backup Date")
        if isinstance(date, datetime):
            result += "\nBackup-Datum: " + date.date().isoformat()
        state = status.get("SnapshotState")
        result += "\nSnapshot: " + ("abgeschlossen" if state == "finished" else
                                          "möglicherweise unvollständig" if state else "unbekannt")
        return result, values["IsEncrypted"]
    except Exception:
        raise ValueError("Backup nicht lesbar. Ordner mit Info.plist und Manifest.plist wählen "
                         "(max. 8 MiB je Plist, keine Dateilinks).") from None


async def usb():
    try:
        from pymobiledevice3.usbmux import list_devices
        from pymobiledevice3.lockdown import create_using_usbmux
    except ImportError:
        raise ValueError('iOS-Treiber fehlt. Im Installationsordner: python -m pip install ".[ios]"') from None
    try:
        devices = [d for d in await list_devices() if d.is_usb and d.serial]
    except Exception:
        raise ValueError("USB-Dienst nicht erreichbar. Apple Mobile Device Service oder usbmuxd prüfen.") from None
    if len(devices) != 1:
        raise ValueError("Genau ein eigenes iPhone oder iPad per USB verbinden. Datenkabel und Vertrauen prüfen.")
    try:
        device = await create_using_usbmux(serial=devices[0].serial, connection_type="USB", autopair=False)
        try:
            if not device.paired:
                raise PermissionError
            values = {key: await device.get_value(key=key) for key in FIELDS}
            try:
                values["IsEncrypted"] = await device.get_value(domain="com.apple.mobile.backup", key="WillEncrypt")
            except Exception:
                pass  # Some devices do not expose this optional setting.
            storage = ""
            try:
                total, free = [await device.get_value(domain="com.apple.disk_usage", key=key)
                               for key in ("TotalDataCapacity", "AmountDataAvailable")]
                if type(total) is int and type(free) is int and 0 <= free <= total < 2**60:
                    storage = f"\nDatenbereich: {(total-free)/2**30:.1f} GiB belegt · {free/2**30:.1f} GiB frei"
            except Exception:
                pass  # Optional storage telemetry.

        finally:
            await device.close()
    except Exception:
        raise ValueError("Kein Zugriff. Gerät entsperren und diesem Computer manuell vertrauen.") from None
    return "USB · Einstellung für das nächste Backup\n" + summary(values) + storage


def studio_path():
    path = Path(os.environ.get("DGKN_IOS_STUDIO", ""))
    if (os.name != "nt" or not path.is_absolute() or path.name.lower() != "dgkn-ios-forensik.exe"
            or str(path).startswith("\\\\") or not path.is_file()):
        raise ValueError("Windows: DGKN_IOS_STUDIO auf den vollständigen lokalen Pfad der "
                         "vertrauenswürdigen DGKN-iOS-Forensik.exe setzen und dgkn neu starten.")
    return path


def launch(path):
    subprocess.Popen([str(path)], cwd=path.parent, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
