import asyncio

import pytest

from dgkn_code import chat_actions as chat, config, skills
from dgkn_code.app import COMMAND_GROUPS, COMMANDS, CommandPicker, DGKNApp, ProfileInput

ACTIONS = list(chat.catalog(COMMAND_GROUPS))


def test_menu_coverage():
    assert set(chat.LABELS) == {s[1:] for s in COMMANDS}
    for action in ACTIONS:
        assert action in chat.parse("Funktion " + action.title, ACTIONS)
        assert action.title in chat.LABELS or action.title in chat.EXTRA
    for phrase, target in chat.DIRECT.items():
        assert chat.parse(phrase, ACTIONS)[0].command == target


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Kannst du mir den Dauerlauf einschalten?", "/loop on"),
        ("Bitte schalte das Dashboard aus", "/dash off"),
        ("Zeig mir den Speicherverbrauch", "/storage"),
        ("Zeig mir den Modellkontext", "/kontext"),
        ("Welche Geräte sind angeschlossen?", "/devices"),
        ("Welches Modell kann Bilder sehen?", "/advisor vision"),
        ("Wie viele Tokens habe ich verbraucht?", "/usage"),
        ("Starte Agentenarbeit für Main.py mit dem Ziel Fix", "/agents Main.py Fix"),
        ("Öffne Bericht.pdf", "/preview Bericht.pdf"),
        ("Öffne die Vorschau von Meine Datei.pdf", "/preview Meine Datei.pdf"),
        ("Funktion Planung: Neue API", "/plan Neue API"),
        ("Erstelle einen Branch Feature/Ticket", "/github branch Feature/Ticket"),
        ("Schalte YOLO aus", "/yolo off"),
        ("Zeige mir die Testabdeckung", "/coverage"),
        ("Zeig mir die Logs von Job 3", "/logs 3"),
        ("Ich möchte das Projekt kompilieren", "/build"),
        ("Räume den Cache auf", "/storage clean"),
        ("Öffne die Modellverwaltung", "/hub"),
        ("Zeig mir die offenen Fenster", "/desktop windows"),
        ("Funktion Debugger", "/debug"),
    ],
)
def test_routes(text, expected):
    assert [a.command for a in chat.parse(text, ACTIONS)] == [expected]


@pytest.mark.parametrize(
    "text",
    [
        "Baue ein Dashboard in meine App",
        "Schreibe Tests für den Debugger",
        "Starte keine Agenten",
        "Leere den Cache nicht",
        "Wie kann ich das Projekt kompilieren?",
        "Finde den Bug in app.py",
        "Erkläre die Testabdeckung",
        "Funktion login: token=private",
        "Funktion Debugger:\n!whoami",
        "/jobs",
        "!pwd",
    ],
)
def test_preserve_chat(text):
    assert not chat.parse(text, ACTIONS)


def test_suggestions_do_not_run():
    for text in [
        "Funktion prüfen",
        "Funktion Modellverwaltng",
        "Leere den Cache",
        "Starte Agentenarbeit",
        "Aktiviere YOLO",
        "Funktion Hintergrundauftrag: echo OK",
    ]:
        options = chat.parse(text, ACTIONS)
        assert options and not any(chat.direct(a) for a in options)
    assert len(chat.parse("Funktion prüfen", ACTIONS)) > 1


def test_ui_no_model(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS))
    monkeypatch.setattr(config, "save", lambda c: None)
    monkeypatch.setattr(config, "append_history", lambda line: None)
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    app = DGKNApp(tmp_path, no_intro=True)
    app.ws.trusted = True
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)

    async def run():
        async with app.run_test(size=(120, 40)) as pilot:

            async def submit(value):
                app.focused.value = value
                await pilot.press("enter")
                await pilot.pause(0.12)

            await submit("Schalte den Dauerlauf aus")
            assert not app.continuous
            await submit("Schalte YOLO an")
            assert isinstance(app.screen, CommandPicker) and not app.cfg["auto_approve"]
            await pilot.press("escape")
            await pilot.pause()
            assert not app.cfg["auto_approve"]
            await submit("Starte Agentenarbeit")
            assert isinstance(app.screen, CommandPicker)
            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, ProfileInput)
            await submit("Main.py Fehler prüfen")
            assert app.prompt.value == "/agents Main.py Fehler prüfen"
            app.prompt.value = ""
            await submit("Starte den Debugger")
            await pilot.press("enter")
            await pilot.pause()
            await submit("password=SECRET")
            assert not app.prompt.value

    asyncio.run(run())
