"""Lokale Geräteübersicht, Adapter und bestätigte Aktionen."""
from importlib.metadata import entry_points
from . import config
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ACTIONS = {
    "battery": ("Akku auslesen", "dumpsys", "battery"),
    "version": ("Android-Version lesen", "getprop", "ro.build.version.release"),
    "home": ("Startbildschirm öffnen", "input", "keyevent", "3"),
    "back": ("Zurück drücken", "input", "keyevent", "4"),
    "volume_up": ("Lauter", "input", "keyevent", "24"),
    "volume_down": ("Leiser", "input", "keyevent", "25"),
}


def _run(*command):
    try:
        proc = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=12, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        raise RuntimeError("Zeitlimit erreicht. Gerätezustand vor Wiederholung prüfen.") from None
    if proc.returncode:
        raise RuntimeError(f"{Path(command[0]).name} fehlgeschlagen (Code {proc.returncode})")
    return proc.stdout.strip()


def _adb():
    # Windows sucht sonst auch im aktuellen Projekt nach ausführbaren Dateien.
    for directory in os.get_exec_path():
        path = Path(directory) / ("adb.exe" if sys.platform == "win32" else "adb")
        if path.is_absolute() and path.is_file() and os.access(path, os.X_OK):
            return str(path)
    raise RuntimeError("adb fehlt. Android SDK Platform-Tools zum PATH hinzufügen.")


def _targets(exe):
    yield from parse_targets(_run(exe, "devices", "-l"))


def parse_targets(output):
    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 2 or line.startswith(("List of devices", "*")):
            continue
        serial, state = parts[:2]
        fields = dict(p.split(":", 1) for p in parts[2:] if ":" in p)
        transport = fields.get("transport_id", "")
        model = fields.get("model", "Android")
        digest = hashlib.sha256(f"{serial}|{transport}|{model}".encode()).hexdigest()[:12]
        ready = state == "device" and bool(re.fullmatch("[0-9]+", transport))
        yield f"adb-{digest}", model, state, transport if ready else None


LABELS = {name: spec[0] for name, spec in ACTIONS.items()}
LABELS.update(status="Status lesen", turn_on="Einschalten", turn_off="Ausschalten",
              brightness_30="Helligkeit 30 %", brightness_70="Helligkeit 70 %",
              signals="Serielle Signale lesen (Öffnen kann Controller zurücksetzen)")


def _key(source, identity):
    return source + "-" + hashlib.sha256(identity.encode()).hexdigest()[:12]


def _powershell(script):
    exe = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    prefix = "$ErrorActionPreference='Stop';[Console]::OutputEncoding=[Text.UTF8Encoding]::new();"
    return _run(str(exe), "-NoProfile", "-NonInteractive", "-Command", prefix + script)


def _rows(script):
    data = json.loads(_powershell(script + " | ConvertTo-Json -Compress") or "[]")
    return data if isinstance(data, list) else [data]


def _windows():
    script = r"""Get-PnpDevice -PresentOnly | Where-Object {
        $_.InstanceId -match '^(USB|USBSTOR|BTHENUM|BTHLEDEVICE|HID)\\' -or
        $_.Class -in 'Ports','Monitor','Camera','Printer','PrintQueue','Image','Media',
        'AudioEndpoint','Bluetooth','DiskDrive','Net','Sensor','WPD','Display','Battery'
    } | Select-Object Class,FriendlyName,Status,InstanceId"""
    for item in _rows(script):
        name = f"{item['Class']} · {item['FriendlyName'] or '?'}"
        yield _key("pnp", item["InstanceId"]), name, item["Status"], [], None


def _displays():
    for item in _rows(r"Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightness "
                      "| Where-Object Active | Select-Object InstanceName,CurrentBrightness"):
        instance = item["InstanceName"]
        yield (_key("display", instance), "Monitor " + instance.split(chr(92))[1],
               str(item["CurrentBrightness"]) + "%", ["status", "brightness_30", "brightness_70"], instance)


def vehicle_adapter(label):
    return bool(re.search(r"OBD|ELM[- ]?327|STN(?:11|21|22)\d{2}|CANable|CANtact|SRS|Airbag|Gurtstraffer",
                          str(label), re.I))


def _serial():
    from serial.tools.list_ports import comports
    for port in comports():
        label = serial_label(port)
        vehicle = vehicle_adapter(label)
        if vehicle:
            label += " · Fahrzeugadapter möglich · /connect obd"
        yield (_key("serial", port.device + "|" + port.hwid), label,
               port.device, [] if vehicle else ["signals"], port.device)


def _android():
    for key, model, state, tid in _targets(_adb()):
        yield key, model, state, list(ACTIONS) if tid else [], tid


def _ha(path, entity=None):
    import httpx
    url = os.environ["DGKN_HA_URL"].rstrip("/")
    token = os.environ.get("DGKN_HA_TOKEN")
    if not token:
        raise RuntimeError("DGKN_HA_TOKEN fehlt")
    try:
        with httpx.Client(base_url=url, trust_env=False, timeout=5,
                          headers={"Authorization": "Bearer " + token}) as client:
            response = (client.post(path, json={"entity_id": entity}) if entity
                        else client.get(path))
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError):
        raise RuntimeError("Home Assistant nicht erreichbar oder Zugriff verweigert.") from None


def _home():
    allowed = {x.strip() for x in os.environ.get("DGKN_HA_ENTITIES", "").split(",")}
    if not any(allowed):
        raise RuntimeError("DGKN_HA_ENTITIES fehlt")
    for item in _ha("/api/states"):
        entity = item["entity_id"]
        if entity not in allowed or not re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", entity):
            continue
        actions = ["status"]
        if entity.split(".")[0] in {"light", "switch", "fan", "input_boolean"} and item["state"] in ("on", "off"):
            actions += ["turn_on", "turn_off"]
        yield _key("ha", entity), entity, item["state"], actions, entity


def _linux():
    for path in sorted(Path("/sys/bus/usb/devices").glob("*/product")):
        name = path.read_text(errors="replace").strip()
        yield _key("usb", str(path) + name), name, path.parent.name, [], None


def _plugins():
    enabled = set(os.environ.get("DGKN_DEVICE_PLUGINS", "").split(","))
    if not any(enabled):
        return {}
    return {"ext" + ep.name: ep for ep in entry_points(group="dgkn.devices")
            if ep.name in enabled and re.fullmatch("[a-z0-9_]+", ep.name)}


def _plugin_rows(source, ep):
    adapter = ep.load()
    for uid, name, state, actions in adapter.discover():
        allowed = [a for a in ("status", "turn_on", "turn_off") if a in actions]
        yield _key(source, str(uid)), str(name), str(state), allowed, (adapter, uid)


def _sources():
    sources = {"adb": _android, "serial": _serial}
    if os.environ.get("DGKN_HA_URL"):
        sources["ha"] = _home
    if sys.platform == "win32":
        sources.update(display=_displays, pnp=_windows)
    elif sys.platform == "linux":
        sources["usb"] = _linux
    for source, ep in _plugins().items():
        sources[source] = lambda s=source, e=ep: _plugin_rows(s, e)
    return sources


def profile(ws, cfg, cmd, args):
    profiles = cfg.setdefault("device_profiles", {})
    if not args:
        return json.dumps(profiles, ensure_ascii=False, indent=2)
    key = args[0]
    entry = ws.device_snapshot.get(key.partition("-")[0], {}).get(key)
    value = args[1].strip() if len(args) > 1 else ""
    if value == "-":
        if cmd == "/device":
            profiles.pop(key, None)
        elif key in profiles:
            profiles[key].pop("rule", None)
    elif not entry:
        return "Gerät unbekannt. Erst scannen, dann die vollständige ID verwenden."
    elif cmd == "/device":
        if not value or len(value) > 60:
            return "/device ID Name (1–60 Zeichen)"
        profiles.setdefault(key, {})["name"] = value
    else:
        event, _, action = value.partition(" ")
        if event not in ("added", "removed", "changed") or (
                action and (event == "removed" or action not in entry[2])):
            return "/watch ID added|removed|changed [Aktion aus dem Scan]"
        profiles.setdefault(key, {})["rule"] = [event, action]
    config.save(cfg)
    return "Geräteprofile gespeichert."


def scan(ws, *, profiles=None):
    ws.device_events = []
    lines = ["Gerätedaten (unvertrauenswürdig) · Änderungen seit letztem Scan"]
    for source, discover in _sources().items():
        baseline = source in ws.device_snapshot
        previous = ws.device_snapshot.pop(source, {})
        try:
            current = {key: [model, state, actions] for key, model, state, actions, _ in discover()}
        except ModuleNotFoundError as exc:
            if exc.name != "serial":
                lines.append(f"{source}: {exc}")
                continue
            lines.append(f"{source}: pyserial fehlt")
            continue
        except Exception as exc:  # Defekter Adapter darf andere Quellen nicht blockieren.
            lines.append(f"{source}: {exc}")
            continue
        for key in sorted(current.keys() | previous.keys()):
            marker = "-" if key not in current else "+" if key not in previous else (
                "~" if current[key] != previous[key] else "=")
            info = (profiles or {}).get(key, {})
            alias = " " + json.dumps(info["name"]) if info.get("name") else ""
            lines.append(f"{marker} {key}{alias} {json.dumps(current.get(key, previous.get(key)))}")
            event = {"+": "added", "-": "removed", "~": "changed"}.get(marker)
            rule = info.get("rule")
            if baseline and event and rule and rule[0] == event:
                ws.device_events.append((key, event, rule[1]))
        if not current:
            lines.append(f"{source}: Keine Geräte")
        ws.device_snapshot[source] = current
    return "\n".join(lines)


def describe(ws, device_id="", action=""):
    if not isinstance(device_id, str):
        raise ValueError("Ungültige Geräte-ID")
    entry = ws.device_snapshot.get(device_id.partition("-")[0], {}).get(device_id)
    if not entry or action not in entry[2]:
        raise ValueError("Erst scan_devices ausführen und eine angebotene Aktion wählen.")
    return f"{device_id} · {json.dumps(entry[:2])} · {LABELS[action]}"


def control(ws, device_id, action):
    label = describe(ws, device_id, action)
    source = device_id.partition("-")[0]
    matches = [(state, target) for key, _, state, actions, target in _sources()[source]()
               if key == device_id and action in actions]
    if len(matches) != 1:
        raise ValueError("Gerät nicht mehr eindeutig verfügbar. Erneut scannen.")
    state, target = matches[0]
    if action == "status":
        return label + "\nAktuell: " + json.dumps(state)
    if source == "adb":
        output = _run(_adb(), "-t", target, "shell", *ACTIONS[action][1:])
    elif source == "ha":
        domain = target.split(".")[0]
        _ha(f"/api/services/{domain}/{action}", target)
        output = _ha("/api/states/" + target)["state"]
    elif source == "display":
        instance = base64.b64encode(target.encode()).decode("ascii")
        level = int(action.split("_")[1])
        _powershell(r"$m = Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightnessMethods "
                    f"| Where-Object InstanceName -EQ ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{instance}'))); "
                    "$r = Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness "
                    f"-Arguments @{{Timeout=[uint32]0;Brightness=[byte]{level}}}; "
                    "if ($r.ReturnValue -ne 0) {throw 'Helligkeit'}")
        output = next((row[2] for row in _displays() if row[0] == device_id), "Status unbekannt")
    elif source.startswith("ext"):
        adapter, uid = target
        output = str(adapter.control(uid, action))
    elif source == "serial":
        import serial
        with serial.Serial(target, timeout=1) as port:
            output = f"CTS={port.cts} DSR={port.dsr} RI={port.ri} CD={port.cd}"
    else:
        raise ValueError("Nicht unterstützt")
    return label + "\n" + (json.dumps(output[:2000]) if output else "Befehl gesendet.")


def serial_label(port):
    vid, pid = getattr(port, "vid", None), getattr(port, "pid", None)
    if vid is None or pid is None:
        return port.description
    label = f"{port.description} · USB {vid:04X}:{pid:04X}"
    if vid == 0x303A:
        return label + " · Espressif (ESP-Familie)"
    bridge = {(0x10C4, 0xEA60): "CP210x", (0x1A86, 0x7523): "CH340",
              (0x1A86, 0x55D4): "CH9102", (0x0403, 0x6001): "FT232"}.get((vid, pid))
    if bridge:
        return label + f" · {bridge} USB-UART (ESP möglich, Board unbekannt)"
    return label


def _usb_present():
    if sys.platform == "linux":
        for key, label, port, _, _ in _linux():
            yield key, f"{label} · USB {port}"
    elif sys.platform == "win32":
        import ctypes
        # CONFIGRET, CM_GETIDLIST_FILTER_ENUMERATOR | CM_GETIDLIST_FILTER_PRESENT
        api = ctypes.WinDLL("cfgmgr32")
        size = ctypes.c_ulong()
        if api.CM_Get_Device_ID_List_SizeW(ctypes.byref(size), "USB", 0x101):
            raise OSError("USB-Liste nicht verfügbar")
        buf = ctypes.create_unicode_buffer(size.value)
        if api.CM_Get_Device_ID_ListW("USB", buf, size.value, 0x101):
            raise OSError("USB-Liste geändert")
        for instance in buf[:].split("\0"):
            if instance:
                product = instance.split(chr(92))[1]
                if not re.search(r"&MI_[0-9A-F]+", product, re.I):
                    yield _key("pnp", instance), product.replace("VID_303A", "Espressif VID_303A")


def hotplug(previous):
    """Passive enumeration only. Keep the last good state on transient errors."""
    current, notices = {}, []
    for source, read in (("serial", lambda: ((key, f"{port} · {label}")
                          for key, label, port, _, _ in _serial())), ("usb", _usb_present)):
        try:
            rows = dict(read())
        except (ImportError, OSError, ValueError):
            if source in previous:
                current[source] = previous[source]
            continue
        current[source] = rows
        if source not in previous:
            continue
        old = previous[source]
        for key in sorted(old.keys() ^ rows.keys()):
            status = "Verbunden" if key in rows else "Getrennt"
            label = rows.get(key, old.get(key))
            notices.append(f"{status} · {json.dumps(label, ensure_ascii=False)}")
    return current, notices
