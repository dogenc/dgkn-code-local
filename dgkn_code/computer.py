"""Model gates and single-use visual observations. No background capture."""
import base64
import ctypes
import io
import os
import re
import sys
import time
from importlib.util import find_spec
from urllib.parse import urlsplit

from PIL import Image, ImageGrab

VISUAL = {"screen_view", "camera_view", "desktop_click"}
HARDWARE = VISUAL | {"scan_devices", "control_device"}


def limits(caps, cfg):
    """Empty reason means available. Missing or unknown capabilities fail closed."""
    tools = "" if "tools" in caps else "Ollama meldet kein natives Tool-Calling"
    vision = tools or ("" if "vision" in caps else "Vision fehlt")
    host = urlsplit(cfg.get("host", ""))
    model = cfg.get("model") or ""
    if host.hostname not in ("localhost", "127.0.0.1", "::1") or cfg.get("_remote") or model.lower().endswith(("-cloud", ":cloud")):
        vision = vision or "Bildübertragung nur an lokales Ollama"
    windows = vision or ("" if sys.platform == "win32" else "Windows erforderlich")
    enabled = model in os.environ.get("DGKN_COMPUTER_MODELS", "").split(",") and bool(model)
    return {
        "scan_devices": tools, "control_device": tools,
        "screen_view": windows,
        "camera_view": vision or ("" if find_spec("cv2") else "OpenCV fehlt"),
        "desktop_click": windows or ("" if enabled else "keine Computer-Use-Freigabe für dieses Modell"),
    }


def summary(caps, cfg):
    reasons = limits(caps, cfg)
    rows = [f"{cfg.get('model')} · Ollama meldet {', '.join(caps) or 'keine Fähigkeiten'}",
            "Native Werkzeuge aktiv" if "tools" in caps else "Nur Chat · keine Werkzeugaufrufe"]
    for key, label in (("scan_devices", "Geräte"), ("screen_view", "Bildschirm"),
                       ("camera_view", "Kamerabild"), ("desktop_click", "Desktop-Klick")):
        rows.append(f"{label} · " + (f"gesperrt ({reasons[key]})" if reasons[key] else "mit Bestätigung"))
    return "\n".join(rows)


def preflight(text, reasons):
    # Only direct requests. Questions about building camera software must still work.
    patterns = {
        "desktop_click": r"(?:klick[e]?|click)\s+(?:auf |on |am |im |den |die |das )",
        "screen_view": r"(?:(?:mach[e]?|erstell[e]?) (?:mir )?(?:einen )?screenshot|(?:zeige?|analysiere?|prüfe?|lies) (?:mir )?(?:meinen |den )?(?:bildschirm|desktop)|was siehst du auf (?:meinem |dem )?(?:bildschirm|desktop))",
        "camera_view": r"(?:öffne|nutze|aktiviere|analysiere|prüfe|zeige?|was (?:sieht|zeigt)) (?:mir )?(?:meine? |die |das )?(?:webcam|kamera|kamerabild)\b",
        "scan_devices": r"(?:welche geräte sind (?:gerade )?(?:angeschlossen|verbunden)|(?:scanne|suche) (?:nach )?(?:angeschlossenen? )?geräten?\b)",
    }
    for key, pattern in patterns.items():
        if reasons[key] and re.match(r"(?:(?:kannst du|bitte) )*" + pattern, text.strip(), re.I):
            return f"Nicht verfügbar · {reasons[key]}. Details mit /caps."
    return ""


def preview(name, args):
    if name == "camera_view":
        return "Kamera 0", "Ein Einzelbild an das lokale Modell senden."
    if name == "screen_view":
        return "Hauptbildschirm", "Nach 3 Sekunden ein Bildschirmfoto an das lokale Modell senden. Zum Ziel wechseln."
    x, y = args.get("x"), args.get("y")
    if any(type(n) is not int or not 0 <= n <= 999 for n in (x, y)):
        raise ValueError("Koordinaten müssen ganzzahlig zwischen 0 und 999 liegen.")
    return "Ein linker Mausklick", (f"X {x}/999 · Y {y}/999 vom oberen linken Rand. "
                                    "Nach Freigabe innerhalb von 3 Sekunden zum Ziel wechseln.")


def _screen():
    return ImageGrab.grab(all_screens=False).convert("RGB")


def capture(name):
    if name == "camera_view":
        import cv2
        camera = cv2.VideoCapture(0)
        try:
            ok, frame = camera.read()
            if not ok:
                raise RuntimeError("Kein Kamerabild verfügbar")
            image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        finally:
            camera.release()
        reference = None
    else:
        image = _screen()
        reference = (time.monotonic(), image.copy())
    image.thumbnail((1600, 1200))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii"), reference


def click(reference, x, y):
    preview("desktop_click", dict(x=x, y=y))
    stamp, before = reference
    after = _screen()
    if time.monotonic() - stamp > 90 or before.size != after.size:
        raise ValueError("Bild abgelaufen oder Auflösung geändert.")
    px, py = round(x * (after.width - 1) / 999), round(y * (after.height - 1) / 999)
    box = (px - 60, py - 40, px + 61, py + 41)
    if before.crop(box).tobytes() != after.crop(box).tobytes():
        raise ValueError("Klickziel hat sich geändert.")
    user = ctypes.windll.user32
    if after.size != (user.GetSystemMetrics(0), user.GetSystemMetrics(1)):
        raise ValueError("Windows-Skalierung passt nicht zum Bildschirmfoto.")
    if not user.SetCursorPos(px, py):
        raise RuntimeError("Cursor nicht erreichbar")
    user.mouse_event(2, 0, 0, 0, 0)
    user.mouse_event(4, 0, 0, 0, 0)
