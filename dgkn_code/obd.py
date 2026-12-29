"""Receive-only engine telemetry. No request encoder or vehicle transmit API."""
from __future__ import annotations

from array import array
import csv
from datetime import datetime
import io
import json
import math
from pathlib import Path
import re
import socket
import struct
import time

from . import devices, security

# PID -> label, unit, bytes, scale, offset. Only Mode 01 engine responses.
METRICS = {
    "04": ("Motorlast", "%", 1, 100 / 255, 0),
    "05": ("Kühlmittel", "°C", 1, 1, -40),
    "0B": ("Saugrohr", "kPa", 1, 1, 0),
    "0C": ("Drehzahl", "rpm", 2, .25, 0),
    "0D": ("Geschwindigkeit", "km/h", 1, 1, 0),
    "0F": ("Ansaugluft", "°C", 1, 1, -40),
    "10": ("Luftmasse", "g/s", 2, .01, 0),
    "42": ("ECU-Spannung", "V", 2, .001, 0),
    "46": ("Umgebung", "°C", 1, 1, -40),
    "5C": ("Motoröl", "°C", 1, 1, -40),
}
SERIAL = re.compile(r"(serial-[a-f0-9]{12})(?::(9600|38400|57600|115200))?")
CAN = re.compile(r"(?:v?can|slcan)[0-9]{1,3}")
SAFETY = ("Nur empfangen · Motorantworten 7E8 · keine Fahrzeugbefehle. "
          "Nur geprüfte Motorquelle und passiven Adapter im Stand verwenden. "
          "Keine SRS-, Airbag- oder Gurtstrafferdaten. Keine Fahrfreigabe.")


def csv_file(root, name):
    path = root / name
    if (not name.lower().endswith(".csv") or Path(name).is_absolute() or ".." in Path(name).parts
            or path.resolve() != path or not path.is_file() or security.is_sensitive(path)):
        raise ValueError("DGKN-CSV im Projekt ohne Verknüpfungen angeben.")
    return path


def catalog(root, target):
    if not target:
        return {"sources": "{}"}
    if not (SERIAL.fullmatch(target) or CAN.fullmatch(target)):
        csv_file(root, target)
        return {"summary": "{}", "metric": "pid"}
    return {"summary": "{}", "metric": "pid", "codes": "{}"}


def ports():
    for row in devices._serial():
        if not re.search("SRS|Airbag|Gurtstraffer|restraint", row[1], re.I):
            yield row


def sources():
    rows = [(key, label, port) for key, label, port, _, _ in ports()]
    can = []
    if hasattr(socket, "AF_CAN"):
        try:
            can = [name for _, name in socket.if_nameindex() if CAN.fullmatch(name)]
        except OSError:
            can = ["Schnittstellenliste nicht verfügbar"]
    return ("Mögliche Quellen, keine ECU-Erkennung · kein Port geöffnet\n" +
            json.dumps({"seriell": rows, "SocketCAN": can}, ensure_ascii=False) +
            "\n/connect obd serial-ID:38400 | /connect obd can0 | /connect obd messung.csv")


def decode(frame):
    # Classic CAN single frame, response service 0x41. Ignore padding outside ISO-TP length.
    if not 4 <= len(frame) <= 8 or frame[1] != 0x41:
        return
    pid = f"{frame[2]:02X}"
    if pid not in METRICS:
        return
    _, _, width, scale, offset = METRICS[pid]
    if frame[0] != width + 2 or len(frame) < width + 3:
        return
    return pid, int.from_bytes(frame[3:3+width], "big") * scale + offset


def diagnostics(frame):
    """Only complete standard emission-related single frames, never arbitrary modules."""
    if not 3 <= len(frame) <= 8 or not 2 <= frame[0] < len(frame):
        return
    payload = frame[1:1+frame[0]]
    if payload[:2] == b"\x41\x01" and len(payload) == 6:
        return f"Motorkontrollleuchte: {'an' if payload[2] & 128 else 'aus'} · gemeldete Codes: {payload[2] & 127}"
    states = {0x43: "gespeichert", 0x47: "ausstehend", 0x4A: "permanent"}
    count = payload[1]
    if payload[0] not in states or not 1 <= count <= 2 or len(payload) != 2 + 2 * count:
        return
    codes = [payload[n:n+2].hex().upper() for n in range(2, len(payload), 2)]
    if all(code != "0000" and code.startswith(("0", "2")) for code in codes):
        return states[payload[0]] + " · " + ", ".join("P" + code for code in codes)


def serial_samples(match, parser):
    import serial
    rows = [r for r in ports() if r[0] == match[1]]
    if len(rows) != 1:
        raise ValueError("Adapter fehlt oder ist nicht eindeutig. Quellen erneut prüfen.")
    with serial.Serial(port=None, baudrate=int(match[2] or 38400), timeout=.25) as stream:
        stream.dtr = stream.rts = False
        stream.port = rows[0][-1]
        stream.open()
        end = time.monotonic() + 4
        pending = b""
        while time.monotonic() < end:
            data = stream.read(512)
            lines = (pending + data).replace(b"\r", b"\n").split(b"\n")
            pending = lines.pop()
            if len(pending) > 100:
                pending = b"!"
            for line in lines:
                if re.fullmatch(rb"7[Ee]8(?: [a-fA-F0-9]{2}){4,8}", line):
                    yield parser(bytes.fromhex(line[4:].decode("ascii")))


def can_samples(name, parser):
    if not hasattr(socket, "AF_CAN"):
        raise ValueError("SocketCAN braucht Linux.")
    with socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW) as bus:
        # Exact standard ID including format, error and RTR flags.
        bus.setsockopt(socket.SOL_CAN_RAW, socket.CAN_RAW_FILTER, struct.pack("=II", 0x7E8, 0xFFFFFFFF))
        bus.bind((name,))
        bus.settimeout(.25)
        end = time.monotonic() + 4
        while time.monotonic() < end:
            try:
                raw = bus.recv(16)
            except socket.timeout:
                continue
            if len(raw) == 16:
                ident, size, data = struct.unpack("=IB3x8s", raw)
                if ident == 0x7E8 and size <= 8:
                    yield parser(data[:size])


def recording(path):
    for _, pid, value in timed_recording(path):
        yield pid, value


def timed_recording(path, quality=None):
    try:
        yield from parse_csv(path, quality)
    except (csv.Error, UnicodeError):
        raise ValueError("Keine gültige UTF-8-Messdatei.") from None


def parse_csv(path, quality):
    with path.open("rb") as f:
        data = f.read(24_000_001)
    if len(data) > 24_000_000:
        raise ValueError("CSV größer als 24 MB.")
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig")), strict=True)
    header = next(reader, [])
    if header != ["utc", "pid", "value", "unit", "ecu"]:
        raise ValueError("DGKN-Export utc,pid,value,unit,ecu mit eindeutiger Motorquelle erforderlich.")
    last = {}
    for i, row in enumerate(reader):
        if i >= 500000:
            raise ValueError("Zu viele Messungen.")
        if quality is not None:
            quality["rows"] += 1
        if len(row) != 5:
            if quality is not None:
                quality["invalid"] += 1
            continue
        if row[4].upper() != "7E8" or row[1] not in METRICS:
            if quality is not None:
                quality["excluded"] += 1
            continue
        stamp, pid, raw, unit, _ = row
        _, expected, width, scale, offset = METRICS[pid]
        try:
            when = datetime.fromisoformat(re.sub(r"(\.\d{6})\d", r"\1", stamp).replace("Z", "+00:00"))
            value = float(raw)
        except ValueError:
            if quality is not None:
                quality["invalid"] += 1
            continue
        if (unit != expected or when.tzinfo is None
                or not math.isfinite(value) or not offset <= value <= offset + scale * (256**width - 1)):
            if quality is not None:
                quality["invalid"] += 1
            continue
        if when < last.get(pid, when):
            if quality is not None:
                quality["backwards"] += 1
            continue
        last[pid] = when
        yield when, pid, value


def read(root, target, action, args):
    if action not in catalog(root, target) or set(args) != ({"pid"} if action == "metric" else set()):
        raise ValueError("OBD-Aktion gesperrt.")
    if action == "sources":
        return sources()
    selected = args.get("pid", "").upper()
    if action == "metric" and selected not in METRICS:
        raise ValueError("Freigegebene PIDs: " + ", ".join(METRICS))
    parser = diagnostics if action == "codes" else decode
    match = SERIAL.fullmatch(target)
    if match:
        samples = serial_samples(match, parser)
    elif CAN.fullmatch(target):
        samples = can_samples(target, parser)
    else:
        samples = recording(csv_file(root, target))
    if action == "codes":
        results = sorted({row for row in samples if row})
        return ("Passive Momentaufnahme · unvollständig, keine Diagnose\n" +
                ("\n".join(results[:40]) or "Keine passenden Daten empfangen. Fehlerstatus unbekannt."))
    stats = {}
    for sample in samples:
        if not sample or (selected and selected != sample[0]):
            continue
        pid, value = sample
        first, low, high, _, count = stats.get(pid, (value, value, value, value, 0))
        stats[pid] = (first, min(low, value), max(high, value), value, count + 1)
    if not stats:
        raise ValueError("Keine passenden Motorwerte. Quelle und Datenformat prüfen. Keine aktive Abfrage.")
    lines = ["Motor · " + ("CSV" if target.lower().endswith(".csv") else "4 s passiv") + " · 7E8"]
    for pid, (first, low, high, value, count) in sorted(stats.items()):
        label, unit = METRICS[pid][:2]
        lines.append(f"{pid} {label} · {value:.3f} {unit} · Min {low:.3f} · Max {high:.3f} "
                     f"· Δ {value-first:+.3f} · n={count}")
    return "\n".join(lines)


def limits(entries):
    """User-supplied comparison ranges in the native unit of each PID."""
    ranges = {}
    for entry in entries:
        pid, _, bounds = entry.upper().partition("=")
        low, colon, high = bounds.partition(":")
        if pid not in METRICS or pid in ranges or not colon or not (low or high):
            raise ValueError("Je PID ein Bereich, z. B. 0C=750:950 oder 05=:100")
        _, unit, width, scale, offset = METRICS[pid]
        maximum = offset + scale * (256**width - 1)
        try:
            lo = float(low) if low else offset
            hi = float(high) if high else maximum
        except ValueError:
            raise ValueError("Grenzen als Zahlen mit Dezimalpunkt angeben.") from None
        if not offset <= lo <= hi <= maximum:
            raise ValueError(f"{pid}: Bereich muss zwischen {offset} und {maximum:g} {unit} liegen.")
        ranges[pid] = (lo, hi)
    return ranges


def buckets(points, duration):
    """Preserve both extrema in each time bin. Never interpolate gaps."""
    count = min(40, len(points) // 2) if duration else 1
    bins = [None] * count
    for i in range(0, len(points), 2):
        elapsed, value = points[i], points[i+1]
        k = min(count - 1, int(elapsed / duration * count)) if duration else 0
        pair = bins[k]
        bins[k] = [value, value] if pair is None else [min(pair[0], value), max(pair[1], value)]
    return bins


def report(root, name, ranges, quality):
    channels = {}
    points = {}
    for when, pid, value in timed_recording(csv_file(root, name), quality):
        if pid not in channels:
            label, unit = METRICS[pid][:2]
            points[pid] = array("d")
            channels[pid] = dict(label=label, unit=unit, count=0, start=when, first=value,
                                 minimum=value, maximum=value, mean=0.0, seconds=0.0,
                                 max_gap=None, duplicate_times=0)
            if pid in ranges:
                lo, hi = ranges[pid]
                channels[pid]["check"] = dict(low=lo, high=hi, below=0, above=0, first_hit=None)
        row = channels[pid]
        elapsed = (when - row["start"]).total_seconds()
        points[pid].extend((elapsed, value))
        if row["count"]:
            gap = elapsed - row["seconds"]
            row["max_gap"] = max(row["max_gap"] or 0, gap)
            row["duplicate_times"] += int(gap == 0)
        row["count"] += 1
        row["mean"] += (value - row["mean"]) / row["count"]
        row["minimum"] = min(row["minimum"], value)
        row["maximum"] = max(row["maximum"], value)
        row["last"] = value
        row["seconds"] = elapsed
        if "check" in row:
            check = row["check"]
            if not check["low"] <= value <= check["high"]:
                check["below" if value < check["low"] else "above"] += 1
                if check["first_hit"] is None:
                    check["first_hit"] = dict(seconds=elapsed, value=value)
    if not channels:
        raise ValueError("Keine gültigen Motorwerte aus 7E8 in der CSV.")
    for pid, row in channels.items():
        del row["start"]
        row["hz"] = (row["count"] - 1) / row["seconds"] if row["seconds"] else None
        row["bins"] = buckets(points[pid], row["seconds"])
    quality["missing_pids"] = sorted(ranges.keys() - channels.keys())
    return channels


def reports(root, *names, thresholds=()):
    if len(names) not in (1, 2):
        raise ValueError("Eine oder zwei Messdateien angeben.")
    ranges = limits(thresholds)
    result = {"ecu": "7E8", "quality": {}}
    for side, name in zip("AB", names):
        quality = dict(rows=0, excluded=0, invalid=0, backwards=0)
        result[side] = report(root, name, ranges, quality)
        result["quality"][side] = quality
    if "B" in result:
        a, b = result["A"], result["B"]
        result["mean_delta"] = {pid: b[pid]["mean"] - a[pid]["mean"]
                                for pid in sorted(a.keys() & b.keys())}
    return result


def chart(result, pid, row):
    peers = [result[s][pid] for s in ("A", "B") if pid in result.get(s, {})]
    low = min(r["minimum"] for r in peers)
    high = max(r["maximum"] for r in peers)
    def line(index):
        return "".join("·" if pair is None else "▄" if high == low else
                       "▁▂▃▄▅▆▇█"[round((pair[index]-low)/(high-low)*7)] for pair in row["bins"])
    top, bottom = line(1), line(0)
    scale = f"{low:g}…{high:g} {row['unit']}"
    return ([f"  {top}  {scale}"] if top == bottom else
            [f"  {top}  Max · {scale}", f"  {bottom}  Min"])


def render_reports(result):
    lines = ["Motor · CSV · 7E8 · nur gültige Messpunkte · keine Diagnose"]
    for side in ("A", "B"):
        if side not in result:
            continue
        q = result["quality"][side]
        lines.append(f"Messung {side} · {q['rows']} Zeilen · {q['excluded']} außerhalb der Auswahl · "
                     f"{q['invalid']} ungültig · {q['backwards']} rückläufig")
        if q["missing_pids"]:
            lines.append("Nicht prüfbar · keine Werte für " + ", ".join(q["missing_pids"]))
        for pid, row in sorted(result[side].items()):
            rate = "–" if row["hz"] is None else f"{row['hz']:.3f} Hz"
            lines.append(f"{pid} {row['label']} · Ø {row['mean']:.3f} {row['unit']} · "
                         f"Min {row['minimum']:.3f} · Max {row['maximum']:.3f} · "
                         f"Start {row['first']:.3f} · Ende {row['last']:.3f} · "
                         f"n={row['count']} · {row['seconds']:.3f} s · {rate}")
            lines.extend(chart(result, pid, row))
            if row["max_gap"] is not None:
                lines.append(f"  Größter Abstand {row['max_gap']:.3f} s · gleiche Zeit {row['duplicate_times']}×")
            if "check" in row:
                check = row["check"]
                lines.append("  Eigener Bereich {low:g}…{high:g} · darunter {below} · darüber {above}".format(**check))
                if check["first_hit"]:
                    lines.append("  Erste Abweichung bei +{seconds:.3f} s · {value:g} ".format(**check["first_hit"]) + row["unit"])
    if "B" in result:
        lines.append("Mittelwert B minus A · nur gemeinsame Kanäle")
        if not result["mean_delta"]:
            lines.append("Keine gemeinsamen Kanäle.")
        for pid, delta in result["mean_delta"].items():
            label, unit = METRICS[pid][:2]
            lines.append(f"{pid} {label} · {delta:+.3f} {unit}")
    return "\n".join(lines)
