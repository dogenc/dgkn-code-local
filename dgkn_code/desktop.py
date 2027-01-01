"""DGKNuse 2.0. Explicitly selected desktop apps, no arbitrary command line."""

from __future__ import annotations

import asyncio
import ctypes
import os
from pathlib import Path
import subprocess
import sys
import time

from . import computer, intent, tools

EXTRA = {"window_action", "desktop_scroll", "desktop_drag", "field_text"}
SCHEMAS = [
    tools._fn(
        "window_action",
        "Maximize, restore, close or move the active window. For move provide x,y in screen pixels.",
        {
            "action": {"type": "string", "enum": ["maximize", "restore", "move", "close"]},
            "x": {"type": "integer"},
            "y": {"type": "integer"},
        },
        ["action"],
    ),
    tools._fn(
        "desktop_scroll",
        "Scroll the active window by -5 to 5 wheel ticks.",
        {"ticks": {"type": "integer", "minimum": -5, "maximum": 5}},
        ["ticks"],
    ),
    tools._fn(
        "desktop_drag",
        "Drag inside the active window. Screen coordinates normalized 0..999.",
        {key: {"type": "integer", "minimum": 0, "maximum": 999} for key in ("x", "y", "to_x", "to_y")},
        ["x", "y", "to_x", "to_y"],
    ),
    tools._fn(
        "field_text",
        "Replace text of the focused non-password UI Automation edit field. No keys.",
        {"text": {"type": "string", "maxLength": 500}},
        ["text"],
    ),
]


def enabled():
    return sys.platform == "win32" and bool(os.getenv("DGKN_USE_APPS", "").strip())


def allowed(path):
    item = Path(path)
    if not item.is_absolute() or item.suffix.lower() != ".exe" or not item.is_file():
        raise ValueError("Absoluten Pfad einer installierten EXE angeben.")
    paths = {
        Path(p).resolve() for p in os.getenv("DGKN_USE_APPS", "").split(";") if p and Path(p).is_absolute()
    }
    if item.resolve() not in paths:
        raise ValueError("Anwendung fehlt in DGKN_USE_APPS.")
    return item.resolve()


def foreground():
    import psutil
    import win32gui
    import win32process

    handle = win32gui.GetForegroundWindow()
    _, pid = win32process.GetWindowThreadProcessId(handle)
    path = allowed(psutil.Process(pid).exe())
    return handle, pid, str(path)


def inspect_window():
    from pywinauto import Desktop

    hwnd, pid, path = foreground()
    window = Desktop(backend="uia").window(handle=hwnd).wrapper_object()
    rows = [f"{path} · PID {pid}"]
    for child in window.descendants()[:150]:
        item = child.element_info
        if not child.is_visible() or item.element.CurrentIsPassword:
            continue
        name = "" if item.control_type in ("Edit", "Document") else item.name[:80]
        rows.append(f"{item.control_type} · {item.automation_id[:50]} · {name}")
    return "\n".join(rows)


def validate(name, args):
    if name not in EXTRA:
        return computer.preview(name, args)
    valid = False
    if name == "desktop_scroll":
        valid = set(args) == {"ticks"} and type(args["ticks"]) is int and 1 <= abs(args["ticks"]) <= 5
    elif name == "desktop_drag":
        valid = set(args) == {"x", "y", "to_x", "to_y"} and all(
            type(v) is int and 0 <= v <= 999 for v in args.values()
        )
    elif name == "field_text":
        value = args.get("text")
        valid = (
            set(args) == {"text"}
            and isinstance(value, str)
            and 0 < len(value) <= 500
            and value.isprintable()
            and not intent.has_secret(value)
        )
    elif name == "window_action":
        valid = (set(args) == {"action"} and args["action"] in ("close", "maximize", "restore")) or (
            set(args) == {"action", "x", "y"}
            and args["action"] == "move"
            and all(type(args[k]) is int and abs(args[k]) < 65536 for k in ("x", "y"))
        )
    if not valid:
        raise ValueError("DGKNuse · unzulässige Eingabe.")
    return (
        "DGKNuse · " + name,
        f"{args!r}\nNach drei Sekunden am Zielfenster ausführen und neues Bild senden.",
    )


def perform(reference, name, args, target):
    import win32gui
    import win32con

    validate(name, args)
    if not enabled() or foreground() != target or reference[2] != target[0]:
        raise ValueError("DGKNuse · Zielfenster oder Prozess geändert.")
    stamp, before, *context = reference
    user = ctypes.windll.user32
    computer.check_focus(user, context)
    current = computer._screen()
    if time.monotonic() - stamp > 90 or before.size != current.size or before.tobytes() != current.tobytes():
        raise ValueError("DGKNuse · Bild geändert oder abgelaufen.")
    hwnd = target[0]

    def in_window(point):
        hit = win32gui.WindowFromPoint(point)
        if not hit or user.GetAncestor(hit, 2) != hwnd:
            raise ValueError("Ziel liegt außerhalb des freigegebenen Fensters.")
        return point

    def point(x, y):
        indices = (78, 79) if computer.multi() else (0, 1)
        if before.size != tuple(user.GetSystemMetrics(k) for k in indices):
            raise ValueError("Bildschirmskalierung prüfen.")
        return in_window(
            tuple(
                round(v * (size - 1) / 999) + (user.GetSystemMetrics(k) if computer.multi() else 0)
                for v, size, k in zip((x, y), before.size, (76, 77))
            )
        )

    if name == "desktop_click":
        point(args["x"], args["y"])
        computer.click(reference, **args)
    elif name == "desktop_key":
        computer.keypress(reference, **args)
    elif name == "window_action":
        action = args["action"]
        if action == "close":
            win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
        elif action == "move":
            x, y = args["x"], args["y"]
            if not all(
                user.GetSystemMetrics(k) <= v < user.GetSystemMetrics(k) + user.GetSystemMetrics(k + 2)
                for k, v in ((76, x), (77, y))
            ):
                raise ValueError("Position außerhalb des Desktops.")
            win32gui.SetWindowPos(hwnd, 0, x, y, 0, 0, win32con.SWP_NOSIZE | win32con.SWP_NOZORDER)
        else:
            win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE if action == "maximize" else win32con.SW_RESTORE)
    elif name == "desktop_scroll":
        in_window(win32gui.GetCursorPos())
        user.mouse_event(0x0800, 0, 0, args["ticks"] * 120, 0)
    elif name == "desktop_drag":
        a = point(args["x"], args["y"])
        b = point(args["to_x"], args["to_y"])
        if not user.SetCursorPos(*a):
            raise ValueError("Cursor nicht erreichbar")
        user.mouse_event(2, 0, 0, 0, 0)
        try:
            for i in range(1, 21):
                computer.check_focus(user, context)
                pos = in_window(tuple(round(x + (y - x) * i / 20) for x, y in zip(a, b)))
                if not user.SetCursorPos(*pos):
                    raise ValueError("Drag unterbrochen")
                time.sleep(0.015)
        finally:
            user.mouse_event(4, 0, 0, 0, 0)
    elif name == "field_text":
        from pywinauto import Desktop

        controls = Desktop(backend="uia").window(handle=hwnd).descendants(control_type="Edit")
        matches = [
            c
            for c in controls
            if c.has_keyboard_focus()
            and c.is_visible()
            and c.is_enabled()
            and not c.element_info.element.CurrentIsPassword
        ]
        if len(matches) != 1 or foreground() != target:
            raise ValueError("Kein eindeutig fokussiertes, freigegebenes Textfeld.")
        matches[0].iface_value.SetValue(args["text"])


async def manual(app, arg, consent):
    if not enabled() or app.ws.link:
        raise ValueError("Windows, DGKN_USE_APPS und getrennter Konnektor erforderlich.")
    cmd, _, value = arg.partition(" ")
    if cmd == "start":
        exe = allowed(value)
        if exe.is_relative_to(app.ws.cwd):
            raise ValueError("Für Projektprogramme /exe verwenden.")
        await consent(f"DGKNuse · {exe} ohne Argumente starten")
        if allowed(value) != exe:
            raise ValueError("Pfad geändert.")
        proc = subprocess.Popen(
            [str(exe)],
            cwd=exe.parent,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={k: v for k, v in os.environ.items() if not k.startswith("DGKN_")},
        )
        return f"Start angefordert · PID {proc.pid}"
    if cmd == "copy":
        validate("field_text", {"text": value})
        await consent(f"Zwischenablage ersetzen · {value!r} · Systemverlauf und Synchronisierung beachten")
        import win32clipboard

        win32clipboard.OpenClipboard()
        try:
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardText(value, 13)
        finally:
            win32clipboard.CloseClipboard()
        return "Text in Zwischenablage."
    if cmd == "windows":
        import win32gui
        import win32process
        import psutil

        await consent("Sichtbare Fenster freigegebener Anwendungen auflisten")
        rows = []

        def add(hwnd, _):
            if win32gui.IsWindowVisible(hwnd):
                try:
                    pid = win32process.GetWindowThreadProcessId(hwnd)[1]
                    path = allowed(psutil.Process(pid).exe())
                    rows.append(f"{pid} · {path.name} · {win32gui.GetWindowText(hwnd)[:100]}")
                except (ValueError, psutil.Error, OSError):
                    pass

        win32gui.EnumWindows(add, None)
        return "\n".join(rows) or "Keine freigegebenen Fenster."
    if cmd == "inspect":
        await consent("UI-Automation · nach drei Sekunden sichtbare Bedienelemente lokal lesen")
        await asyncio.sleep(3)
        return await asyncio.wait_for(asyncio.to_thread(inspect_window), 15)
    return await controlled(cmd, value, consent)


def manual_input(cmd, value):
    if cmd in ("maximize", "restore", "close") and not value:
        return "window_action", {"action": cmd}
    if cmd == "text":
        return "field_text", {"text": value}
    if cmd == "key":
        return "desktop_key", {"key": value}
    specs = {
        "move": ("window_action", ["x", "y"]),
        "drag": ("desktop_drag", ["x", "y", "to_x", "to_y"]),
        "scroll": ("desktop_scroll", ["ticks"]),
        "click": ("desktop_click", ["x", "y"]),
    }
    if cmd not in specs:
        raise ValueError(
            "/desktop windows|inspect|start|copy|text|key|move|drag|scroll|click|maximize|restore|close"
        )
    action, keys = specs[cmd]
    numbers = value.split()
    if len(numbers) != len(keys):
        raise ValueError("Erwartet · " + " ".join(keys))
    args = dict(zip(keys, map(int, numbers)))
    if cmd == "move":
        args["action"] = "move"
    return action, args


async def controlled(cmd, value, consent):
    name, args = manual_input(cmd, value)
    title, _ = validate(name, args)
    await consent(
        f"{title} · {args!r}\nNach drei Sekunden Fenster lokal prüfen. "
        "Die Aktion benötigt danach eine zweite Freigabe. Keine Bildübertragung."
    )
    await asyncio.sleep(3)
    target = foreground()
    _, reference = await asyncio.to_thread(computer.capture, "screen_view")
    if target != foreground() or target[0] != reference[2]:
        raise ValueError("Fensterwechsel während der Aufnahme.")
    await consent(
        f"{target[2]} · PID {target[1]} · {title} · {args!r}\nInnerhalb von drei Sekunden zum Ziel wechseln."
    )
    await asyncio.sleep(3)
    perform(reference, name, args, target)
    await asyncio.sleep(0.6)
    if cmd == "close":
        import win32gui

        return "Fenster geschlossen." if not win32gui.IsWindow(target[0]) else "Schließen noch offen."
    if foreground() != target:
        return "Fenster gewechselt · Ergebnis offen."
    changed = reference[1].tobytes() != computer._screen().tobytes()
    return "Bild geändert · Ergebnis prüfen." if changed else "Keine sichtbare Änderung."
