"""User-directed radio operations. Keep pairing codes and network keys out of tool calls."""
from __future__ import annotations

import asyncio
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from . import connectors, devices

BLE = {"status": "{}", "battery": "{}", "temperature": "{}", "humidity": "{}"}
CHARACTERISTICS = {"battery": "2a19", "temperature": "2a6e", "humidity": "2a6f"}
USAGE = {
    "/wifi": "/wifi list | /wifi status | /wifi connect PROFIL",
    "/adb": "/adb list | /adb pair IP:PORT | /adb connect IP:PORT | /adb disconnect IP:PORT",
    "/bluetooth": "/bluetooth scan | /connect ble AA:BB:CC:DD:EE:FF",
    "/radios": "/radios",
}


def safe(text):
    return re.sub(r"[\x00-\x09\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]", "", text)[:6000]


def validate_ble(target):
    if not re.fullmatch(r"(?:[a-fA-F0-9]{2}:){5}[a-fA-F0-9]{2}", target):
        raise ValueError(USAGE["/bluetooth"])


def validate(cmd, argument):
    op, _, target = argument.strip().partition(" ")
    op = op.lower()
    if cmd == "/radios" and not argument:
        return "check", ""
    if cmd in ("/wifi", "/adb") and op in ("", "list") and not target:
        return "list", ""
    if cmd == "/wifi" and op == "status" and not target:
        return "status", ""
    if cmd == "/bluetooth" and op in ("", "scan") and not target:
        return "scan", ""
    if cmd == "/wifi" and op == "connect" and re.fullmatch(r"[^\x00-\x1f\x7f\"*?]{1,128}", target):
        if target.startswith("-") or safe(target) != target:
            raise ValueError(USAGE[cmd])
        return op, target
    if cmd == "/adb" and op in ("pair", "connect", "disconnect"):
        match = re.fullmatch(r"([0-9.]+):([0-9]{1,5})", target)
        if match and 1 <= int(match[2]) <= 65535:
            ip = ipaddress.IPv4Address(match[1])
            if any(ip in ipaddress.ip_network(net) for net in
                   ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16")):
                return op, f"{ip}:{int(match[2])}"
        raise ValueError("Nur private IPv4-Adresse und Port des eigenen Android-Geräts angeben.")
    raise ValueError(USAGE[cmd])


def executable(root, name):
    if name == "netsh" and sys.platform == "win32":
        binary = Path(os.environ["SystemRoot"]) / "System32/netsh.exe"
        if binary.is_file():
            return str(binary)
        raise ValueError("Windows netsh fehlt.")
    path = connectors.executable(name, root)
    if not path:
        hint = "Android SDK Platform-Tools" if name == "adb" else "NetworkManager"
        raise ValueError(f"{name} fehlt im PATH. {hint} installieren oder PATH prüfen.")
    return path


def run(root, name, args, pin=None):
    binary = executable(root, name)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DGKN_", "ADB_", "ANDROID_ADB_"))}
    env["LC_ALL"] = "C.UTF-8"
    encoding = "oem" if sys.platform == "win32" and name == "netsh" else "utf-8"
    with tempfile.TemporaryDirectory(prefix="dgkn-radio-") as cwd:
        try:
            result = subprocess.run([binary, *args], cwd=cwd, env=env, timeout=35,
                                    input=((pin or "") + "\n").encode() if pin else b"", capture_output=True)
        except subprocess.TimeoutExpired:
            raise ValueError("Zeitlimit. Zustand am Gerät prüfen, bevor du den Vorgang wiederholst.") from None
    if result.returncode:
        raise ValueError(f"{name}: Aktion fehlgeschlagen. Berechtigung, Funk und Ziel prüfen. /radios")
    return result.stdout.decode(encoding, "replace").strip()


def adb(root, op, target, pin=None):
    if op == "list":
        data = run(root, "adb", ["devices", "-l"])
        rows = [r for r in data.splitlines() if not r.startswith(("List of devices", "*")) and r.strip()]
        if not rows:
            return "Kein ADB-Gerät sichtbar. USB-Datenkabel, Treiber und USB- oder WLAN-Debugging prüfen."
        hints = []
        if "unauthorized" in data:
            hints.append("Debugging auf dem eigenen Gerät bestätigen.")
        if "offline" in data:
            hints.append("Gerät offline. Verbindung und aktuellen Debugging-Port prüfen.")
        choices = [f"/connect adb {key} · {model}" for key, model, _, tid in devices.parse_targets(data) if tid]
        return safe("\n".join(rows + hints + choices))
    validate("/adb", f"{op} {target}")
    if op == "pair":
        if not re.fullmatch(r"[0-9]{6}", pin or ""):
            raise ValueError("Sechsstelligen Kopplungscode im geschützten Dialog eingeben.")
        response = run(root, "adb", ["pair", target], pin)
        if "successfully paired to" not in response.lower():
            raise ValueError("Kopplung fehlgeschlagen. Neuen Code und Kopplungsport prüfen.")
        return "ADB gekoppelt. Jetzt /adb connect IP:PORT mit dem Debugging-Port ausführen."
    reply = run(root, "adb", [op, target])
    if not reply.lower().startswith(("connected to ", "already connected to ") if op == "connect"
                                    else ("disconnected ", "disconnected from ")):
        raise ValueError("ADB meldet keine erfolgreiche Verbindung oder Trennung. Port und Kopplung prüfen.")
    if op == "connect":
        listing = run(root, "adb", ["devices", "-l"])
        if not any(row.split()[:2] == [target, "device"] for row in listing.splitlines()):
            raise ValueError("ADB-Verbindung nicht als autorisiert bestätigt. /adb list prüfen.")
        return "ADB verbunden · " + target + " · /adb list zeigt die Geräte-ID."
    return "ADB getrennt · " + target + ". Kopplung bleibt auf dem Gerät gespeichert."


def android_action(root, target, action):
    rows = devices.parse_targets(run(root, "adb", ["devices", "-l"]))
    matches = [tid for key, _, _, tid in rows if key == target and tid]
    if len(matches) != 1 or action not in devices.ACTIONS:
        raise ValueError("Android-Gerät fehlt, ist nicht autorisiert oder hat sich geändert. /adb list prüfen.")
    return safe(run(root, "adb", ["-t", matches[0], "shell", *devices.ACTIONS[action][1:]])) or "Taste gesendet."


def wifi(root, op, target):
    if sys.platform == "win32":
        if op == "status":
            return safe(run(root, "netsh", ["wlan", "show", "interfaces"]))
        if op == "list":
            return safe(run(root, "netsh", ["wlan", "show", "profiles"]))
        run(root, "netsh", ["wlan", "connect", "name=" + target])
        return "WLAN-Wechsel angefordert. Aktuellen Status in Windows prüfen."
    if sys.platform != "linux":
        raise ValueError("WLAN-Profilwechsel wird auf Windows und Linux unterstützt.")
    if op == "status":
        report = run(root, "nmcli", ["-t", "-f", "TYPE,DEVICE,STATE,CONNECTION", "device", "status"])
        return safe("\n".join(line for line in report.splitlines() if line.startswith("wifi:"))) or "Kein WLAN-Adapter sichtbar."
    profiles = run(root, "nmcli", ["-t", "--escape", "no", "-f", "NAME,TYPE,UUID", "connection", "show"])
    available = {}
    for line in profiles.splitlines():
        fields = line.rsplit(":", 2)
        if len(fields) == 3 and fields[1] in ("802-11-wireless", "wifi"):
            available.setdefault(fields[0], []).append(fields[2])
    if op == "list":
        return "Gespeicherte WLAN-Profile\n" + (safe("\n".join(available)) or "Keine Profile gefunden.")
    if len(available.get(target, [])) != 1:
        raise ValueError("WLAN-Profil fehlt oder ist nicht eindeutig. /wifi list prüfen.")
    run(root, "nmcli", ["--wait", "25", "connection", "up", "uuid", available[target][0]])
    return "WLAN-Profil aktiviert · " + target


def check(root, board="", profiles=None):
    lines = ["Lokale Hardwareprüfung · keine Funk- oder Netzwerksuche"]
    if sys.platform == "win32":
        queries = {
            "WLAN": "Get-NetAdapter -Physical | Where-Object { $_.NdisPhysicalMedium -in 1,9 } | Select-Object Name,Status",
            "Bluetooth": "Get-PnpDevice -PresentOnly -Class Bluetooth | Select-Object FriendlyName,Status",
            "Treiber/Hardware mit Fehler": "Get-PnpDevice -PresentOnly | Where-Object { $_.Status -eq 'Error' } | Select-Object -First 12 FriendlyName,Status",
        }
        for kind, script in queries.items():
            try:
                rows = devices._rows(script)
                lines.append(kind + " · " + (json.dumps(rows[:12], ensure_ascii=False) if rows else "keine erkannt"))
            except (OSError, RuntimeError, ValueError):
                lines.append(kind + " · Prüfung nicht möglich. Geräte-Manager und Rechte prüfen.")
    elif sys.platform == "linux":
        for kind, pattern in [("WLAN", "net/*/wireless"), ("Bluetooth", "bluetooth/hci*")]:
            found = [p.parent.name if kind == "WLAN" else p.name for p in Path("/sys/class").glob(pattern)]
            lines.append(kind + " · " + (", ".join(found) or "nicht sichtbar. Adapter, Treiber oder VM-Freigabe prüfen."))
        for radio in Path("/sys/class/rfkill").glob("rfkill*"):
            try:
                if any((radio / f).read_text().strip() == "1" for f in ("soft", "hard")):
                    lines.append("Funk gesperrt · " + (radio / "type").read_text().strip())
            except OSError:
                continue
    for name in ("adb", "netsh" if sys.platform == "win32" else "nmcli", "pio", "ssh"):
        present = connectors.executable(name, root)
        lines.append(name + (" · verfügbar" if present else " · fehlt im PATH"))
    if not importlib.util.find_spec("bleak"):
        lines.append('Bluetooth LE · Bleak fehlt. python -m pip install -e .')
    try:
        ports = list(devices._serial())
        keys = {row[0] for row in ports}
        if board:
            lines.append("Projektboard · " + ("angeschlossen" if board in keys else "fehlt oder Port geändert"))
        for key, entry in (profiles or {}).items():
            if key.startswith("serial-") and key not in keys:
                lines.append(f"Gespeichertes Gerät nicht sichtbar · {entry.get('name') or key}")
        lines.append(f"Serielle Ports · {len(ports)}" + ("" if ports else " · USB-Kabel und Treiber prüfen."))
    except (OSError, ImportError):
        lines.append("Serielle Ports nicht lesbar. pyserial und Zugriffsrechte prüfen.")
    return safe("\n".join(lines))


async def bluetooth(target="", action="scan"):
    try:
        from bleak import BleakClient, BleakScanner
    except ImportError:
        raise ValueError("Bleak fehlt. Installation mit python -m pip install -e . aktualisieren.") from None
    if action != "scan":
        validate_ble(target)
        if action not in BLE:
            raise ValueError("Keine freigegebene Bluetooth-Lesefunktion.")
    try:
        if action == "scan":
            found = await BleakScanner.discover(timeout=5)
            return "\n".join(safe(f"{d.address} · {json.dumps(d.name or 'unbenannt', ensure_ascii=False)}")
                              for d in found[:50]) or "Keine BLE-Geräte sichtbar. Funksichtbarkeit und Rechte prüfen."
        async with BleakClient(target, timeout=12) as client:
            supported = {}
            for name, short in CHARACTERISTICS.items():
                uuid = f"0000{short}-0000-1000-8000-00805f9b34fb"
                char = client.services.get_characteristic(uuid)
                if char and "read" in char.properties:
                    supported[name] = char
            if action == "status":
                return "BLE erreichbar · lesbar: " + (", ".join(supported) or "keine unterstützten Standardwerte")
            if action not in supported:
                raise ValueError("Dieser BLE-Standardwert ist nicht lesbar. /call status prüfen.")
            value = await client.read_gatt_char(supported[action])
            if action == "battery" and len(value) == 1 and value[0] <= 100:
                return f"Akku · {value[0]} %"
            if action == "temperature" and len(value) == 2:
                temp = int.from_bytes(value, "little", signed=True)
                if -27315 <= temp <= 32767:
                    return f"Temperatur · {temp / 100:.2f} °C"
            if action == "humidity" and len(value) == 2 and int.from_bytes(value, "little") <= 10000:
                return f"Luftfeuchte · {int.from_bytes(value, 'little') / 100:.2f} %"
            raise ValueError("Ungültiger BLE-Messwert.")
    except ValueError:
        raise
    except Exception:
        raise ValueError("BLE nicht erreichbar. Bluetooth-Adapter, Systemrechte, Kopplung und Reichweite prüfen.") from None
