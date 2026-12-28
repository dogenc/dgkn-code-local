"""One explicitly selected Android TV or allowlisted Home Assistant entity."""
from __future__ import annotations

import json
import os
import re

from . import devices

MEDIA = {
    "play": ("media_play", "126"), "pause": ("media_pause", "127"),
    "stop": ("media_stop", "86"), "next": ("media_next_track", "87"),
    "previous": ("media_previous_track", "88"), "volume_up": ("volume_up", "24"),
    "volume_down": ("volume_down", "25"), "on": ("turn_on", "224"), "off": ("turn_off", "223"),
}
REMOTE = {"up": "19", "down": "20", "left": "21", "right": "22", "ok": "23",
          "back": "4", "home": "3", "mute": "164"}
DOMAINS = {"light", "switch", "fan", "input_boolean", "sensor", "binary_sensor"}


def allowed():
    return {item.strip() for item in os.getenv("DGKN_HA_ENTITIES", "").split(",")
            if re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", item.strip())}


def catalog(kind, target):
    if not target:
        return {"list": "{}"}
    if kind == "tv" and re.fullmatch("adb-[0-9a-f]{12}", target):
        return dict.fromkeys(["status", *MEDIA, *REMOTE], "{}")
    domain = target.partition(".")[0]
    if target not in allowed() or domain not in ({"media_player"} if kind == "tv" else DOMAINS):
        raise ValueError("Keine freigegebene Entität. DGKN_HA_ENTITIES und Gerätetyp prüfen.")
    actions = ["status"]
    if kind == "tv":
        actions.extend(MEDIA)
    elif domain not in ("sensor", "binary_sensor"):
        actions.extend(["on", "off"])
    return dict.fromkeys(actions, "{}")


def android():
    exe = devices._adb()
    for key, model, _, transport in devices._targets(exe):
        if transport:
            flags = devices._run(exe, "-t", transport, "shell", "getprop", "ro.build.characteristics")
            if "tv" in flags.split(",") or "television" in flags.split(","):
                yield key, model, exe, transport


def invoke(kind, target, action, args):
    if action not in catalog(kind, target) or args:
        raise ValueError("Aktion für dieses Gerät nicht freigegeben.")
    if action == "list":
        targets = {name: "Home Assistant" for name in sorted(allowed())
                   if name.split(".")[0] in ({"media_player"} if kind == "tv" else DOMAINS)}
        if kind == "tv":
            try:
                targets.update({key: model for key, model, *_ in android()})
            except (RuntimeError, OSError):
                targets["ADB"] = "Nicht verfügbar. Android-TV vorab autorisieren."
        return json.dumps(targets, ensure_ascii=False) if targets else "Keine passenden Geräte konfiguriert."
    if target.startswith("adb-"):
        matches = [row for row in android() if row[0] == target]
        if len(matches) != 1:
            raise ValueError("Android-TV fehlt oder Transport geändert. Liste aktualisieren.")
        _, model, exe, transport = matches[0]
        if action == "status":
            return f"{model} · Android TV · autorisiert"
        key = REMOTE[action] if action in REMOTE else MEDIA[action][1]
        devices._run(exe, "-t", transport, "shell", "input", "keyevent", key)
        return "Fernbedienung · Taste gesendet."
    domain = target.split(".")[0]
    if action != "status":
        devices._ha(f"/api/services/{domain}/{MEDIA[action][0]}", target)
        return "Home Assistant hat die Anfrage angenommen. Zustand mit status prüfen."
    data = devices._ha("/api/states/" + target)
    if data.get("entity_id") != target:
        raise ValueError("Geräteziel stimmt nicht überein.")
    attrs = data.get("attributes") or {}
    return json.dumps({"state": data.get("state"), **{k: attrs[k] for k in (
        "unit_of_measurement", "volume_level", "is_volume_muted", "source", "brightness",
        "percentage", "device_class") if k in attrs}}, ensure_ascii=False)
