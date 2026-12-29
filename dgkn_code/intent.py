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
    service: str = ""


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
    if re.fullmatch(
        r"(?:(?:ich (?:will|möchte)|kannst du|bitte) )?(?:(?:starte|öffne|lies|prüfe|analysiere) )?"
        r"(?:(?:meine?|das|die|eine?) )?(?:(?:ios|iphone|ipad)[ -]?(?:forensik|forensics)"
        r"(?: (?:starten|öffnen|durchführen))?|(?:iphone|ipad|ios[ -]?gerät)"
        r" (?:auslesen|aus|forensisch (?:untersuchen|prüfen|analysieren))|forensik (?:für|auf) (?:mein )?(?:iphone|ipad|ios)(?: starten)?)"
        r"(?: (?:ohne (?:ki|modell)|mit (?:ki|agenten)))?(?: bitte)?[.!?]*", " ".join(t.split()), re.I):
        return Match("/ios", "iOS-Forensik auswählen")
    backup = re.fullmatch(r"(?:(?:zwei|meine) )?(?:apple|ios|iphone|ipad)[ -]?backups? "
                          r"(prüfen|analysieren|vergleichen)[.!?]*", t, re.I)
    if backup:
        action = "compare" if backup[1].lower() == "vergleichen" else "backup"
        return Match("/ios " + action, "Apple-Backup lokal prüfen")
    direct = connection(t)
    if direct:
        return direct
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


def has_secret(text):
    """Catch common credential pastes before history, UI echo or inference."""
    if re.search(r"(?i)\b(?:adb|kopplungscode|pairing.code)\b.*\b[0-9]{6}\b", text):
        return True
    return bool(re.search(
        r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----|(?:gh[pousr]_|github_pat_|glpat-|xox[baprs]-)[\w-]{8,}"
        r"|(?:^|\s)[\w.-]+:[^\s@]+@[^\s]+|[a-z][\w+.-]*://[^/\s:@]+:[^/\s@]+@|\bBearer\s+[\w.-]{10,}"
        r"|\b(?:password|passwort|passphrase|token|api[_ -]?key|gh_token|github_token)"
        r"[\"']?\s*(?:[:=]|ist\b)\s*\S+", text, re.I))


def connection(text):
    t = re.sub(r"\s+", " ", text.strip().rstrip(".!?"))
    t = re.sub(r"^(?:bitte |kannst du (?:bitte )?)", "", t, flags=re.I)
    t = re.sub(r" bitte$", "", t, flags=re.I)
    t = re.sub(r"^(?:ich )?(?:will|möchte|moechte|würde gerne) (?:gerne? )?", "", t, flags=re.I)
    if re.fullmatch(r"(?:prüfe (?:meine )?hardware|hardware prüfen|welche hardware fehlt|funkdiagnose)", t, re.I):
        return Match("/radios", "Adapter, Treiber und Hilfsprogramme prüfen")
    if re.fullmatch(r"wlan[ -]status", t, re.I):
        return Match("/wifi status", "Aktuelle WLAN-Verbindung prüfen")
    if re.fullmatch(r"(?:wlan(?:-profile)? anzeigen|zeige? (?:mir )?(?:meine )?wlan-profile)", t, re.I):
        return Match("/wifi list", "gespeicherte WLAN-Profile")
    m = re.fullmatch(r"verbinde (?:mich )?(?:mit (?:dem )?)?wlan (.+)", t, re.I)
    if m and m[1].lower() not in ("nicht", "nie"):
        return Match("/wifi connect " + m[1], "gespeichertes WLAN-Profil aktivieren")
    if re.fullmatch(r"(?:bluetooth(?:-geräte)? (?:suchen|anzeigen)|suche bluetooth-geräte)", t, re.I):
        return Match("/bluetooth scan", "Bluetooth LE suchen")
    m = re.fullmatch(r"verbinde (?:mich )?(?:mit )?(?:bluetooth|ble) ([a-f0-9:]{17})", t, re.I)
    if m:
        return Match("/connect ble " + m[1], "Bluetooth LE prüfen")
    if re.fullmatch(r"(?:(?:starte|öffne) )?(?:die )?android[ -]?(?:forensik|forensics?)(?: starten)?", t, re.I):
        return Match("/android forensic", "Android lokal prüfen · Freigabe vor Gerätezugriff")
    if re.fullmatch(r"(?:(?:starte|öffne) )?android[ -](?:flash[ -]?tool|flashen|ota)(?: starten)?", t, re.I):
        return Match("/android ota", "Nur die Anleitung für das Android-Update anzeigen")
    if re.fullmatch(r"(?:android )?(?:fastboot(?: flashen| starten)?|bootloader entsperren)", t, re.I):
        return Match("/android fastboot", "Fastboot-Anleitung ohne Schreibzugriff")
    if re.fullmatch(r"(?:android )?sdk[ -]tools(?: prüfen| anzeigen| installieren)?", t, re.I):
        return Match("/android tools", "SDK-Werkzeuge und Installationshinweis")
    if re.fullmatch(r"adb(?:-geräte)? anzeigen", t, re.I):
        return Match("/adb list", "ADB-Transporte prüfen")
    m = re.fullmatch(r"(verbinde|kopple|koppel|trenne) (?:mich )?(?:per )?adb (?:mit )?([0-9.]+:[0-9]+)", t, re.I)
    if m:
        op = {"verbinde": "connect", "trenne": "disconnect"}.get(m[1].lower(), "pair")
        return Match(f"/adb {op} {m[2]}", "ADB über das lokale Netz")
    if re.fullmatch(r"(?:(?:starte|öffne) )?(?:den )?obd(?:[ -]commander)?(?: starten| öffnen)?", t, re.I):
        return Match("/obd", "passive Motorwerte und lokale Messberichte")
    if re.fullmatch(r"obd[ -](?:grenzwerte|messbereiche) prüfen", t, re.I):
        return Match("/obd check", "Eigene Messbereiche für CSV prüfen")
    if re.fullmatch(r"obd[ -](?:bericht|messbericht|messkurven)(?: anzeigen)?(?: erstellen)?", t, re.I):
        return Match("/obd report", "CSV lokal auswerten")
    if re.fullmatch(r"(?:zwei )?obd[ -](?:aufzeichnungen|messungen) vergleichen", t, re.I):
        return Match("/obd compare", "zwei Motoraufzeichnungen vergleichen")
    if re.fullmatch(r"(?:auto|obd|fahrzeug|motorsteuergerät) (?:lesen|auslesen|verbinden)|"
                    r"verbinde (?:mein )?(?:auto|fahrzeug|obd)", t, re.I):
        return Match("/connect obd", "passive Motorwerte · keine Fahrzeugbefehle")
    if re.fullmatch(r"(?:fernseher|tv) verbinden", t, re.I):
        return Match("/connect tv", "Fernseher auswählen")
    if re.fullmatch(r"(?:elektronik|elektronische geräte) verbinden", t, re.I):
        return Match("/connect electronics", "freigegebene Elektronik")
    m = re.fullmatch(r"(?:verbinde |öffne )(obd|tv|fernseher|elektronik) ([\w.:-]+)", t, re.I)
    if m:
        service = {"fernseher": "tv", "elektronik": "electronics"}.get(m[1].lower(), m[1].lower())
        return Match(f"/connect {service} {m[2]}", "Gerätequelle auswählen")
    actions = {"obd quellen": ("obd", "sources"), "motorcodes anzeigen": ("obd", "codes"), "motorwerte anzeigen": ("obd", "summary"),
               "drehzahl anzeigen": ("obd", 'metric {"pid":"0C"}'), "fernseher anzeigen": ("tv", "list"),
               "fernseher lauter": ("tv", "volume_up"), "fernseher leiser": ("tv", "volume_down"),
               "fernseher aus": ("tv", "off"), "fernseher an": ("tv", "on"),
               "fernseher pause": ("tv", "pause"), "fernseher weiter": ("tv", "play"),
               "elektronik anzeigen": ("electronics", "list")}
    if t.lower() in actions:
        service, action = actions[t.lower()]
        return Match("/call " + action, "Geräteaktion mit Freigabe", service=service)
    if re.fullmatch(r"welche[rs]? (?:lokalen? )?(?:ki[- ])?modell(?:e)? (?:kann|können|unterstützt|unterstützen) "
                    r"(?:sich mit )?(?:das|github|gitlab|ssh|konnektoren|tool calling)(?: überhaupt)?(?: verbinden| nutzen| bedienen)?", t, re.I):
        return Match("/connect models", "lokale Modellfähigkeiten prüfen")
    if re.fullmatch(r"(?:teste (?:mein )?modell|teste tool calling|tool calling testen)", t, re.I):
        return Match("/connect test", "lokaler Werkzeugtest")
    if re.fullmatch(r"(?:zeige? (?:mir )?(?:meine )?verbindungen|verbindungsstatus)", t, re.I):
        return Match("/connect", "Verbindungen anzeigen")
    if re.fullmatch(r"(?:verbindung trennen|trenne (?:die )?verbindung)", t, re.I):
        return Match("/connect off", "Verbindung trennen")
    if re.fullmatch(r"(?:zeige? (?:mir )?(?:meine )?profile|profile anzeigen)", t, re.I):
        return Match("/vault list", "gesicherte Verbindungen")
    m = re.fullmatch(r"(speichere?|sichere?|öffne|lade|lösche) (?:die )?(?:verbindung|profil) (?:als )?([\w-]+)", t, re.I)
    if m:
        op = m[1].lower()
        action = "save" if op.startswith("s") else "delete" if op == "lösche" else "open"
        return Match(f"/vault {action} {m[2].lower()}", "lokaler Profiltresor")
    m = re.fullmatch(r"(?:mich )?(?:bei )?(github|gitlab) (?:anmelden|login)|melde mich bei (github|gitlab) an", t, re.I)
    if m:
        return Match("/login " + (m[1] or m[2]).lower(), "offizielle Anbieter-CLI")
    m = re.fullmatch(r"(?:zeige? (?:mir )?)?(?:die )?github (issues|prs|pull requests|runs|issue \d+|pr \d+)", t, re.I)
    if m:
        return Match("/github " + m[1].lower().replace("pull requests", "prs"), "GitHub für origin lesen", True)
    m = re.fullmatch(r"(?:zeige? (?:mir )?(?:den )?)?ssh[ -](status|speicher|dienste)", t, re.I)
    if m:
        action = {"status": "status", "speicher": "disk", "dienste": "services"}[m[1].lower()]
        return Match("/call " + action, "aktives SSH-Ziel abfragen", service="ssh")
    m = re.fullmatch(r"(?:erstelle? (?:einen )?)?github[ -]branch ([a-z0-9][a-z0-9._/-]*)", t, re.I)
    if m:
        return Match("/github branch " + m[1], "lokalen Branch nach Freigabe erstellen")
    if re.fullmatch(r"(?:auf github pushen|pushe? (?:den branch )?auf github)", t, re.I):
        return Match("/github push", "GitHub-Push prüfen und freigeben", True)
    m = re.fullmatch(r"github commit (.+)|github (?:pr|pull request) nach ([\w./-]+) (.+)", t, re.I)
    if m:
        action = "commit " + m[1] if m[1] else f"pr-create {m[2]} {m[3]}"
        return Match("/github " + action, "GitHub-Aktion prüfen und freigeben", True)
    if re.fullmatch(r"(?:öffne |starte )?(?:das )?ssh[ -]terminal", t, re.I):
        return Match("/ssh", "interaktive OpenSSH-Sitzung")
    m = re.fullmatch(r"(?:öffne |starte )?(?:das )?ssh[ -]terminal (?:für |mit )?(\S+)", t, re.I)
    if m:
        return Match("/ssh " + m[1], "interaktive OpenSSH-Sitzung")
    m = re.fullmatch(r"(?:verbinde (?:mich )?(?:per |über )?ssh (?:mit )?|"
                     r"verbinde (?:mich )?mit )(\S+)(?: als ([\w.-]+))?(?: (?:auf )?port (\d+))?(?: per ssh)?", t, re.I)
    if m and m[1].lower() not in ("nicht", "nie", "nichts") and (
            "ssh " in t.lower() or t.lower().endswith(" per ssh")):
        dest = (m[2] + "@" if m[2] else "") + m[1] + (":" + m[3] if m[3] else "")
        return Match("/connect ssh " + dest, "SSH-Ziel prüfen")
    m = re.fullmatch(r"(?:mich )?(?:per |über )?ssh (?:mit )?([\w.\[\]:@-]+) verbinden", t, re.I)
    if m and m[1].lower() not in ("nicht", "nie", "nichts"):
        return Match("/connect ssh " + m[1], "SSH-Ziel prüfen")
    prefix = r"(?:mich )?(?:(?:mit|per|über) )?"
    service = r"(github|gitlab|docker|postgres|mysql|discord|slack|hardware|ssh|mcp|sqlite|jira|browser)"
    target = r"(?: (?:mit )?([a-z0-9][a-z0-9._-]{0,100}|https?://[^\s]+|[\w./-]+\.db))?"
    for pattern in (r"verbinde " + prefix + service + target, prefix + service + target + " verbinden"):
        m = re.fullmatch(pattern, t, re.I)
        if m:
            kind, value = m[1].lower(), m[2] or ""
            if value and (kind not in ("ssh", "mcp", "sqlite", "jira", "browser")
                          or value.lower() in ("nicht", "nie", "nichts")):
                return None
            return Match(("/connect " + kind + " " + value).strip(), "Verbindung prüfen")
    return None
