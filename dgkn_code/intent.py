"""Erkennt in normalem Chat-Text eindeutige DGKN-Befehle, z.B. „such nach skills für pdf“
oder „mach den skill superpowers aus“, und wandelt sie in Slash-Befehle um.

Bewusst konservativ: Es wird nur umgeleitet, wenn der ganze Satz klar ein Steuerbefehl für DGKN ist.
Eine echte Programmieraufgabe wie „schreibe einen Skill-Manager in Python“ bleibt eine Aufgabe für den Agenten.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

EFFORTS = {"low", "medium", "high", "max", "niedrig", "mittel", "hoch", "maximal"}
EFFORT_MAP = {"niedrig": "low", "mittel": "medium", "hoch": "high", "maximal": "max"}


@dataclass
class Match:
    command: str        # fertiger Slash-Befehl, z.B. "/skills off superpowers"
    explanation: str    # kurze Erklärung für den Nutzer
    confirm: bool = False  # True = lieber vorher nachfragen (z.B. Verlauf löschen)


def _eff(word: str) -> str:
    return EFFORT_MAP.get(word, word)


# Jede Regel: (Regex, Funktion(Match-Objekt) -> Match|None). Reihenfolge = Priorität.
# Anker ^\s* und möglichst vollständige Sätze, damit keine echten Aufgaben gekapert werden.
def _rules():
    def eff(m):
        return Match(f"/effort {_eff(m.group('x'))}", f"Effort auf {_eff(m.group('x'))} setzen")

    def skill_off(m):
        return Match(f"/skills off {m.group('x').strip()}", f"Skill/Paket „{m.group('x').strip()}“ deaktivieren")

    def skill_on(m):
        return Match(f"/skills on {m.group('x').strip()}", f"Skill/Paket „{m.group('x').strip()}“ aktivieren")

    def _clean(x: str) -> str:
        return re.sub(r"^(?:für|fuer|for|zu|nach|about)\s+", "", x.strip(), flags=re.IGNORECASE).strip()

    def skill_find(m):
        x = _clean(m.group("x"))
        return Match(f"/skills find {x}", f"Nach Skills für „{x}“ suchen")

    def skill_add(m):
        x = _clean(m.group("x"))
        if re.search(r"(github\.com|https?://|\.zip$|^[\w.-]+/[\w.-]+$)", x):
            return Match(f"/skills add {x}", f"Skills von {x} installieren")
        return Match(f"/skills find {x}", f"Nach Skills für „{x}“ suchen (zum Installieren)")

    def skill_add_url(m):
        x = m.group("x").strip().strip("\"'<>")
        return Match(f"/skills add {x}", f"Skills von {x} installieren")

    def model(m):
        return Match(f"/model {m.group('x').strip()}", f"Modell auf „{m.group('x').strip()}“ wechseln")

    rules = [
        # Skills suchen
        (r"^\s*(?:such[e']?|finde|search)\s+(?:mal\s+)?(?:nach\s+)?(?:einem?\s+)?skills?\s+(?:für|fuer|zu|nach|about|for)?\s*(?P<x>.+?)\s*[?.!]*$", skill_find),
        (r"^\s*(?:gibt(?:'s| es)|hast du|finde(?:st)? du)\s+.*skills?\s+(?:für|fuer|zu|for)\s+(?P<x>.+?)\s*[?.!]*$", skill_find),
        # Skill an/aus
        (r"^\s*(?:mach[e']?|schalt[e']?|stell[e']?)\s+(?:den\s+|das\s+)?skills?\s+(?P<x>.+?)\s+(?:aus|ab|off)\s*[.!]*$", skill_off),
        (r"^\s*(?:deaktivier[e']?|disable|deaktiviere)\s+(?:den\s+|das\s+)?skills?\s+(?P<x>.+?)\s*[.!]*$", skill_off),
        (r"^\s*(?:mach[e']?|schalt[e']?|stell[e']?)\s+(?:den\s+|das\s+)?skills?\s+(?P<x>.+?)\s+(?:an|ein|on)\s*[.!]*$", skill_on),
        (r"^\s*(?:aktivier[e']?|enable|aktiviere)\s+(?:den\s+|das\s+)?skills?\s+(?P<x>.+?)\s*[.!]*$", skill_on),
        # Skill an: Name VOR dem Wort „skill“, z.B. „aktiviere superpowers skill“
        (r"^\s*(?:aktivier[e']?|enable|mach[e']?|schalt[e']?|stell[e']?)\s+(?:den\s+|das\s+)?(?P<x>[\w.:/-]+)\s+skills?(?:\s+(?:an|ein|on))?\s*[.!]*$", skill_on),
        # Skill installieren: Link ZUERST, Verb danach, z.B. „https://github.com/obra/superpowers installieren“
        (r"^\s*(?P<x>https?://\S+|github\.com/\S+|[\w.-]+/[\w.-]+|\S+\.zip)\s+(?:als\s+skills?\s+)?(?:installier\w*|install\w*|hinzu\w*|füg\w*|fueg\w*|add\w*)\s*[.!]*$", skill_add_url),
        # Skill installieren: Verb zuerst, dann Link (ohne das Wort „skill“)
        (r"^\s*(?:installier\w*|install\w*|füg\w*|fueg\w*|add\w*)\s+(?:mir\s+|den\s+|das\s+)?(?P<x>https?://\S+|github\.com/\S+|[\w.-]+/[\w.-]+|\S+\.zip)(?:\s+hinzu)?\s*(?:als\s+skills?)?\s*[.!]*$", skill_add_url),
        # Skill installieren (mit dem Wort „skill“)
        (r"^\s*(?:installier[e']?|install|füg[e']?|fueg[e']?|add)\s+(?:den\s+|das\s+|mir\s+)?skills?\s*(?:hinzu\s+)?(?P<x>.+?)(?:\s+hinzu)?\s*[.!]*$", skill_add),
        # Effort
        (r"^\s*(?:setz[e']?|stell[e']?|schalt[e']?|mach[e']?|nutz[e']?)\s+(?:den\s+|die\s+)?effort\s+(?:auf\s+|zu\s+)?(?P<x>low|medium|high|max|niedrig|mittel|hoch|maximal)\s*[.!]*$", eff),
        (r"^\s*(?:arbeite|sei)\s+(?:bitte\s+)?(?P<g>gründlicher|gruendlicher|sorgfältiger|sorgfaeltiger|genauer)\s*[.!]*$",
         lambda m: Match("/effort high", "Gründlicher arbeiten (effort high)")),
        (r"^\s*(?:arbeite|sei|mach[e']?\s+(?:es\s+)?)\s*(?:bitte\s+)?(?P<g>schneller|zügiger|zuegiger|kürzer|kuerzer)\s*[.!]*$",
         lambda m: Match("/effort low", "Schneller arbeiten (effort low)")),
        # Modell
        (r"^\s*(?:wechsel[e']?|wechsle|nutz[e']?|lad[e']?|nimm|benutze)\s+(?:zu(?:m)?\s+|das\s+)?modell\s+(?P<x>.+?)\s*[.!]*$", model),
        # Sitzung fortsetzen / anzeigen
        (r"^\s*(?:mach[e']?\s+(?:bitte\s+)?weiter|setz[e']?\s+fort|fortsetzen|weitermachen|continue|resume)\s*(?:wo\s+du\s+aufgehört(?:\s+hast)?|von\s+vorhin)?\s*[.!]*$",
         lambda m: Match("/resume", "Letzte Sitzung fortsetzen")),
        # Menü / Hilfe
        (r"^\s*(?:zeig[e']?\s+(?:mir\s+)?(?:die\s+)?(?:befehle|commands|kommandos|das\s+menü|das\s+menu)|welche\s+befehle\s+gibt(?:'s| es)|was\s+kann\s+ich\s+(?:hier\s+)?(?:alles\s+)?(?:machen|eingeben|tippen))\s*[?.!]*$",
         lambda m: Match("/menu", "Befehlsmenü öffnen")),
        # YOLO
        (r"^\s*(?:aktivier[e']?\s+)?yolo(?:[- ]modus)?\s+(?:an|ein|on)\s*[.!]*$",
         lambda m: Match("/yolo", "YOLO-Modus umschalten")),
        # Kontext komprimieren
        (r"^\s*(?:fass[e']?|komprimier[e']?|verkürz[e']?|verkuerz[e']?)\s+(?:bitte\s+)?(?:den\s+)?(?:kontext|verlauf|chat)\s+(?:zusammen\s*)?[.!]*$",
         lambda m: Match("/compact", "Kontext zusammenfassen")),
        # Neue Sitzung (mit Rückfrage)
        (r"^\s*(?:neue\s+sitzung|starte?\s+neu|verlauf\s+löschen|verlauf\s+loeschen|alles\s+löschen|lösch[e']?\s+den\s+verlauf)\s*[.!]*$",
         lambda m: Match("/clear", "Neue Sitzung (Verlauf löschen)", confirm=True)),
    ]
    return [(re.compile(rx, re.IGNORECASE), fn) for rx, fn in rules]


RULES = _rules()


def match(text: str) -> Match | None:
    t = text.strip()
    if not t or t.startswith(("/", "!")):
        return None
    if len(t) > 160:            # lange Sätze sind fast immer echte Aufgaben
        return None
    for rx, fn in RULES:
        m = rx.match(t)
        if m:
            try:
                res = fn(m)
            except (IndexError, ValueError):
                res = None
            if res and res.command.strip() not in ("/skills off", "/skills on", "/skills find",
                                                    "/skills add", "/model", "/effort"):
                return res
    return None
