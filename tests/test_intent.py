"""Tests für die natürlichsprachige Befehlserkennung."""
import pytest

from dgkn_code import intent


@pytest.mark.parametrize("text,command", [
    ("such nach skills für pdf", "/skills find pdf"),
    ("suche mal nach einem skill zu excel", "/skills find excel"),
    ("mach den skill superpowers aus", "/skills off superpowers"),
    ("deaktiviere skill using-git-worktrees", "/skills off using-git-worktrees"),
    ("schalt skill pdf an", "/skills on pdf"),
    ("aktiviere skill brainstorming", "/skills on brainstorming"),
    ("installier skill https://github.com/obra/superpowers", "/skills add https://github.com/obra/superpowers"),
    ("installiere mir skills für word", "/skills find word"),
    ("setz effort auf high", "/effort high"),
    ("stell den effort zu max", "/effort max"),
    ("arbeite gründlicher", "/effort high"),
    ("mach es schneller", "/effort low"),
    ("wechsel zu modell qwen3", "/model qwen3"),
    ("mach weiter wo du aufgehört hast", "/resume"),
    ("zeig mir die befehle", "/menu"),
    ("was kann ich hier machen?", "/menu"),
    ("fass den kontext zusammen", "/compact"),
    ("yolo an", "/yolo"),
])
def test_matches(text, command):
    m = intent.match(text)
    assert m is not None and m.command == command


@pytest.mark.parametrize("text", [
    "schreibe einen skill-manager in python",
    "erkläre mir was effort bedeutet",
    "finde den bug in app.py",
    "such in calc.py nach der funktion add",
    "baue ein dropdown menü für die befehle",
    "wie funktioniert das model file in ollama?",
    "",
    "/skills off x",       # schon ein Befehl
    "a" * 200,             # zu lang
])
def test_non_matches(text):
    assert intent.match(text) is None


def test_clear_requires_confirm():
    m = intent.match("neue sitzung")
    assert m and m.command == "/clear" and m.confirm is True


def test_no_empty_argument_commands():
    # Patterns dürfen nie einen leeren Parameter liefern
    for t in ["mach den skill  aus", "setz effort auf", "such nach skills für"]:
        m = intent.match(t)
        assert m is None or m.command.split()[-1] not in ("off", "on", "find", "auf")


@pytest.mark.parametrize("text,expected", [
    ("https://github.com/obra/superpowers installieren", "/skills add https://github.com/obra/superpowers"),
    ("github.com/obra/superpowers als skill installieren", "/skills add github.com/obra/superpowers"),
    ("installiere https://github.com/obra/superpowers", "/skills add https://github.com/obra/superpowers"),
    ("installiere obra/superpowers", "/skills add obra/superpowers"),
    ("add obra/superpowers", "/skills add obra/superpowers"),
    ("füge https://example.com/pack.zip hinzu", "/skills add https://example.com/pack.zip"),
    ("aktiviere superpowers skill", "/skills on superpowers"),
    ("mach den superpowers skill an", "/skills on superpowers"),
])
def test_skill_install_and_activate_nl(text, expected):
    m = intent.match(text)
    assert m and m.command == expected


@pytest.mark.parametrize("text", [
    "installiere python auf meinem rechner",   # keine URL/Paket -> echte Aufgabe
    "erkläre mir wie superpowers funktioniert",
])
def test_install_not_hijacking_tasks(text):
    assert intent.match(text) is None
