"""Interactive, single-target Fastboot operations. No agent or shell hooks."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

from . import connectors

GUIDE = """Fastboot · eigenes Gerät per USB im Bootloader
dgkn --android-tools
dgkn --fastboot-info
dgkn --fastboot-check PRODUKT PARTITION DATEI SHA256
dgkn --fastboot-flash PRODUKT PARTITION DATEI SHA256
dgkn --fastboot-unlock PRODUKT
Entsperren löscht persönliche Daten. Schreiben nur im separaten Terminal nach Backup."""


@dataclass(frozen=True)
class Device:
    serial: str
    product: str
    unlocked: str

    def summary(self):
        return {"Produkt": self.product, "Entsperrt": self.unlocked,
                "Gerätekennung (SHA-256, kurz)": sha256(self.serial.encode()).hexdigest()[:12]}


def execute(binary, *args, write=False):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("DGKN_", "FASTBOOT_", "ANDROID_"))}
    with tempfile.TemporaryDirectory(prefix="dgkn-fb-") as cwd:
        try:
            proc = subprocess.run([binary, *args], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                  capture_output=not write, timeout=None if write else 12)
        except subprocess.TimeoutExpired:
            raise ValueError("Fastboot-Zeitlimit. USB und Treiber prüfen.") from None
    if proc.returncode:
        raise ValueError("Fastboot fehlgeschlagen. Gerätestatus und Herstellerhinweise prüfen.")
    if not write:
        return (proc.stdout + b"\n" + proc.stderr).decode("utf-8", "replace")


def getvar(binary, serial, name):
    output = execute(binary, "-s", serial, "getvar", name)
    values = re.findall(r"(?m)^[ \t]*(?:\(bootloader\) )?" + re.escape(name) +
                        r":[ \t]*([A-Za-z0-9._-]+)[ \t\r]*$", output)
    if len(values) != 1:
        raise ValueError(f"Fastboot-Angabe fehlt oder ist uneindeutig: {name}")
    return values[0]


def detect(binary):
    rows = [line.split() for line in execute(binary, "devices").splitlines() if line.strip()]
    if len(rows) != 1 or len(rows[0]) != 2 or rows[0][1] != "fastboot":
        raise ValueError("Genau ein Fastboot-Gerät per USB verbinden. Treiber und Bootloader-Modus prüfen.")
    serial = rows[0][0]
    if (not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{3,127}", serial)
            or serial.lower() in {"unknown", "none", "null", "0123456789abcdef"} or len(set(serial)) == 1):
        raise ValueError("Keine eindeutige Fastboot-Kennung.")
    product = getvar(binary, serial, "product")
    state = getvar(binary, serial, "unlocked")
    if state not in ("yes", "no"):
        raise ValueError("Unbekannter Sperrstatus.")
    return Device(serial, product, state)


def confirm(phrase):
    if input(f"Exakt {phrase} eingeben, sonst Abbruch: ") != phrase:
        raise ValueError("Abgebrochen. Kein Schreibbefehl gesendet.")


def partition_size(binary, device, part):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}", part):
        raise ValueError("Einzelnen Partitionsnamen angeben.")
    if not part.endswith(("_a", "_b")):
        slot = getvar(binary, device.serial, "has-slot:" + part)
        if slot != "no":
            raise ValueError("Bei A/B-Partitionen den exakten Namen mit _a oder _b angeben.")
    size = getvar(binary, device.serial, "partition-size:" + part)
    if not re.fullmatch(r"0[xX][a-fA-F0-9]{1,16}|[0-9]{1,20}", size):
        raise ValueError("Partitionsgröße unklar.")
    return int(size, 16 if size.lower().startswith("0x") else 10)


def stage(path, staged, expected, capacity):
    if (path.is_symlink() or not path.is_file() or path.suffix.lower() not in (".img", ".bin")
            or not re.fullmatch("[0-9a-fA-F]{64}", expected)):
        raise ValueError("Lokales .img oder .bin und 64-stelligen SHA-256-Referenzwert angeben.")
    size = path.stat().st_size
    if not size or size > shutil.disk_usage(staged.parent).free:
        raise ValueError("Leere Datei oder zu wenig Platz für die Prüfkopie.")
    digest = sha256()
    with path.open("rb") as source, staged.open("xb") as dest:
        head = source.read(28)
        if head.startswith(b"PK\x03\x04"):
            raise ValueError("Kein ZIP als Partitionsimage verwenden.")
        expanded = size
        if head.startswith(b"\x3a\xff\x26\xed"):
            if len(head) != 28:
                raise ValueError("Unvollständiges Sparse-Image.")
            _, major, _, header, chunk, block, blocks, chunks, _ = struct.unpack("<I4H4I", head)
            if major != 1 or header < 28 or chunk < 12 or not chunks or block % 4:
                raise ValueError("Unbekanntes Sparse-Format.")
            expanded = block * blocks
        if not 0 < expanded <= capacity:
            raise ValueError("Image passt nicht in die Partition.")
        source.seek(0)
        while data := source.read(1024**2):
            digest.update(data)
            dest.write(data)
    if digest.hexdigest() != expected.lower() or staged.stat().st_size != size:
        raise ValueError("Prüfsumme oder Dateigröße stimmt nicht.")
    return expanded


def run(root, mode, args):
    if mode not in ("info", "check", "flash", "unlock"):
        raise ValueError("Unbekannter Fastboot-Modus.")
    if mode in ("unlock", "flash") and not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise ValueError("Nur interaktiv in einem eigenen Terminal möglich.")
    binary = connectors.executable("fastboot", root)
    if not binary:
        raise ValueError("Fastboot fehlt im PATH oder liegt im Projekt. dgkn --android-tools")
    device = detect(binary)
    result = device.summary()
    if mode == "info":
        return result
    if args[0] != device.product:
        raise ValueError("Produktcode stimmt nicht mit dem verbundenen Gerät überein.")
    if mode == "unlock":
        if device.unlocked != "no":
            raise ValueError("Bootloader bereits entsperrt.")
        print(f"ACHTUNG · {device.product} · Werksreset! Alle persönlichen Daten gehen verloren. "
              "Nur mit Backup und aktivierter OEM-Entsperrung. Am Gerät zusätzlich bestätigen.")
        confirm(f"RESET {device.product}")
        if detect(binary) != device:
            raise ValueError("Gerät oder Status geändert.")
        execute(binary, "-s", device.serial, "flashing", "unlock", write=True)
        return {"Produkt": device.product, "Aktion": "Entsperrung angefordert. Neuen Status am Gerät prüfen."}
    _, part, filename, expected = args
    capacity = partition_size(binary, device, part)
    with tempfile.TemporaryDirectory(prefix="dgkn-image-") as folder:
        staged = Path(folder) / "image.img"
        expanded = stage(Path(filename).expanduser(), staged, expected, capacity)
        result.update(Partition=part, Bytes=expanded, Kapazität=capacity, SHA256=expected.lower())
        if mode == "check":
            return result
        if device.unlocked != "yes":
            raise ValueError("Bootloader gesperrt. Kein automatisches Entsperren.")
        print(f"{device.product} · {part} · {expanded} Bytes · SHA-256 {expected.lower()}\n"
              "Falsches Image kann das Gerät unbrauchbar machen. Kompatibilität selbst prüfen. "
              "Nur mit Backup. Während der Übertragung USB nicht trennen.")
        confirm(f"FLASH {device.product} {part} {expected[:8].lower()}")
        digest = sha256()
        with staged.open("rb") as source:
            while data := source.read(1024**2):
                digest.update(data)
        if digest.hexdigest() != expected.lower():
            raise ValueError("Prüfkopie verändert. Abbruch.")
        if detect(binary) != device or partition_size(binary, device, part) != capacity:
            raise ValueError("Gerät, Status oder Partition geändert.")
        execute(binary, "-s", device.serial, "flash", part, str(staged), write=True)
        return {**result, "Aktion": "Fastboot meldet Erfolg. Kein automatischer Neustart."}
