"""Offline chat routing. Suggestions come only from the actual command menu."""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
import re
from .intent import Match, has_secret

# German names complement the canonical names and the menu descriptions.
LABELS = {
    "autoverify": "automatische prüfung|automatische nachprüfung",
    "webtest": "webseite testen|browser test|webtest",
    "preview": "vorschau|dateivorschau|datei ansehen",
    "live": "live vorschau|live ansicht",
    "desktop": "desktopsteuerung|windows steuerung",
    "apk": "apk testen|android app testen",
    "exe": "exe testen|windows sandbox",
    "build": "projekt bauen|projekt kompilieren|kompilieren",
    "debug": "debugger|haltepunkt setzen",
    "profile": "leistungsanalyse|profiler",
    "coverage": "testabdeckung|code abdeckung",
    "testgen": "tests generieren|testgenerator",
    "docs": "dokumentation erstellen|dokumentation|doku erstellen",
    "requirements": "anforderungen|projektziele|akzeptanzkriterien",
    "evidence": "prüfberichte|nachweise",
    "environment": "entwicklungsumgebung|umgebung prüfen|fehlende werkzeuge",
    "workspace": "arbeitsbereiche|worktrees",
    "recover": "sitzung wiederherstellen|abgebrochene sitzung",
    "hub": "modellverwaltung|modellzentrale",
    "advisor": "modellberatung|modellempfehlung",
    "route": "modellwahl erklären",
    "metrics": "modellstatistik|messwerte",
    "memory": "speicherverwaltung für modelle|speicherschutz",
    "handover": "übergabe|übergabenotiz",
    "challenge": "modellwettbewerb",
    "pipeline": "paket entwerfen|entwicklungspipeline",
    "preflight": "vorprüfung|syntaxprüfung",
    "risk": "risikoanalyse",
    "gate": "entwurf testen",
    "dgknuse": "computersteuerung|computer bedienen|desktop steuern",
    "mission": "missionsübersicht|mission control",
    "autopilot": "autopilot",
    "overnight": "nachtlauf|nachtmodus",
    "sandbox": "isolierte ausführung|sandbox",
    "verify": "projekt testen|tests ausführen|projekt prüfen|tests starten",
    "reproduce": "fehler reproduzieren",
    "release": "release prüfen|veröffentlichung prüfen",
    "deps": "abhängigkeiten|pakete prüfen",
    "parallel": "parallele entwürfe",
    "swarm": "agentenschwarm",
    "tests": "tests ergänzen",
    "migrate": "migration",
    "impact": "auswirkungsanalyse",
    "outline": "dateistruktur|codeübersicht",
    "symbol": "symbol bearbeiten",
    "lsp": "sprachserver",
    "semantic": "semantische suche",
    "benchmark": "modellbenchmark",
    "watch-code": "code überwachen",
    "snapshot": "datei sichern|sicherung erstellen",
    "restore": "datei wiederherstellen|sicherung wiederherstellen",
    "teach": "regel merken",
    "replay": "missionsverlauf",
    "visual": "visueller vergleich|layout prüfen",
    "design": "designanalyse",
    "voice": "diktat|spracheingabe",
    "mesh": "ssh knoten",
    "devices": "geräte|angeschlossene geräte|geräteliste",
    "research": "recherche|dokument untersuchen",
    "effort": "gründlichkeit|aufwand",
    "think": "denken|thinking",
    "intro": "startanimation",
    "gedanken": "gedankenanzeige",
    "yolo": "automatische freigabe",
    "ops": "betriebsstatus|enterprise status",
    "loop": "dauerlauf|endlosschleife",
    "storage": "projektspeicher|speicherverbrauch|cache|speicherplatz|projektdateien und cache",
    "compact": "kontext komprimieren|verlauf zusammenfassen",
    "kontext": "modellkontext|kontextfenster",
    "ergebnis": "änderungen|ergebnisse|letztes ergebnis|diff",
    "nl": "satzerkennung|befehlserkennung",
    "race": "lösungswettbewerb",
    "compare": "entwürfe vergleichen",
    "bench": "entwürfe testen",
    "repair": "vergleich reparieren",
    "score": "testergebnisse",
    "patch": "mehrere dateien ändern",
    "bundle": "entwürfe bündeln",
    "draft": "entwurf erstellen",
    "refine": "entwurf verbessern",
    "audit": "entwurf prüfen",
    "try": "entwurf ausprobieren",
    "apply": "entwurf übernehmen",
    "agents": "agenten|agentenarbeit|agententeam",
    "team": "teamanalyse|projektanalyse",
    "team-review": "teamprüfung|team review",
    "bg": "hintergrundauftrag",
    "jobs": "aufträge|hintergrundaufträge|laufende jobs",
    "logs": "protokolle|jobausgabe",
    "handoff": "job übergeben",
    "stop": "job stoppen|auftrag stoppen",
    "checkpoints": "prüfpunkte|dateiverlauf",
    "undo": "rückgängig|letzte änderung rückgängig machen",
    "redo": "wiederholen|änderung wiederholen",
    "radios": "funkdiagnose|hardware prüfen",
    "wifi": "wlan|funknetz",
    "bluetooth": "bluetooth suche",
    "connect": "verbindung|verbindungen|konnektoren",
    "android": "android werkzeuge",
    "adb": "android debug bridge",
    "ios": "iphone forensik|ios forensik",
    "obd": "fahrzeugdiagnose|autodiagnose",
    "ssh": "ssh terminal",
    "login": "anmeldung",
    "vault": "tresor|verbindungsprofile",
    "call": "werkzeug aufrufen",
    "github": "github zugriff",
    "gitlab": "gitlab zugriff",
    "brief": "job zusammenfassen",
    "index": "projektindex|suchindex|wissensdatenbank",
    "find": "codesuche|projekt durchsuchen",
    "learn": "lösung speichern",
    "recall": "fehlerspeicher|gespeicherte lösungen",
    "image": "bildanalyse|bild analysieren",
    "auto": "automatischer modellwechsel|automatische modellwahl",
    "map": "projektstruktur|projektübersicht|projektkarte",
    "plan": "planung|plan erstellen",
    "review": "codeprüfung|code review",
    "commit-message": "commit nachricht|commit text",
    "diagnose": "fehlerdiagnose",
    "doctor": "systemdiagnose|ollama prüfen",
    "skills": "fähigkeiten verwalten|installierte skills",
    "skill": "skill verwenden",
    "caps": "modellfähigkeiten|fähigkeiten des modells",
    "ports": "usb anschlüsse|anschlüsse",
    "device": "gerätenamen",
    "watch": "geräteregeln",
    "model": "modell|modell wechseln",
    "models": "modelle|lokale modelle|installierte modelle",
    "params": "parameter|einstellungen",
    "set": "parameter setzen",
    "usage": "tokenverbrauch|token verbrauch|statistik",
    "stand": "projektstand|arbeitsstand",
    "pause": "sitzung pausieren",
    "new": "frischer chat|neuer chat",
    "resume": "sitzung fortsetzen",
    "sessions": "sitzungen|gespeicherte sitzungen",
    "save": "chat speichern|sitzung speichern",
    "clear": "chat löschen|verlauf löschen",
    "cd": "ordner wechseln|projekt wechseln",
    "trust": "ordnervertrauen|freigaben",
    "menu": "menü|befehle",
    "dash": "dashboard",
    "logo": "pferdelogo|pferd",
    "help": "hilfe",
    "exit": "beenden|programm schließen",
}

EXTRA = {
    "connect ble": "ble sensor",
    "connect adb": "adb gerät",
    "connect obd": "auto verbinden",
    "connect tv": "fernseher verbinden",
    "connect electronics": "elektronik verbinden",
    "github branch": "branch erstellen",
    "github commit": "commit erstellen",
    "github push": "änderungen pushen",
    "github pr-create": "pull request erstellen",
    "skills add": "skill installieren",
    "skills find": "skill suchen",
    "skills on": "skill aktivieren",
    "skills off": "skill deaktivieren",
    "skills remove": "skill entfernen",
    "skills update": "skills aktualisieren",
    "skills auto": "skill suche",
    "skills autostart": "skill autostart",
}

DIRECT = {
    "fenster auflisten": "/desktop windows",
    "welche fenster sind offen": "/desktop windows",
    "welches modell empfiehlst du": "/advisor",
    "welches modell eignet sich zum programmieren": "/advisor code",
    "welches modell kann bilder sehen": "/advisor vision",
    "welche modelle habe ich": "/models",
    "zeige mir alle modelle": "/models",
    "welche geräte sind verbunden": "/devices",
    "erkenne angeschlossene geräte": "/devices",
    "suche nach geräten": "/devices",
    "wie viel kontext ist noch frei": "/kontext",
    "wie viele tokens habe ich verbraucht": "/usage",
    "was hast du geändert": "/ergebnis",
    "wo haben wir aufgehört": "/stand",
    "welche jobs laufen": "/jobs",
    "wie viel platz belegt das projekt": "/storage",
    "leere den vorschau cache": "/storage clean",
    "räume den speicher auf": "/storage",
    "zeige mir die erstellten dateien": "/storage",
    "starte einen neuen chat": "/new",
    "prüfe die änderungen": "/review",
    "prüfe die vorgemerkten änderungen": "/review staged",
    "erstelle eine commit nachricht": "/commit-message",
    "erstelle einen pull request": "/github pr-create",
    "pushe die änderungen": "/github push",
    "erstelle einen branch": "/github branch",
    "zeige mir die offenen fenster": "/desktop windows",
    "erstelle eine sicherung": "/snapshot",
    "erstelle die readme": "/docs README.md",
    "erstelle tests": "/testgen",
    "baue und teste das projekt": "/build",
    "führe alle tests aus": "/verify",
    "starte das agententeam": "/agents",
    "starte die agentenarbeit": "/agents",
    "starte die desktopsteuerung": "/dgknuse",
    "aktualisiere den projektindex": "/index",
    "aktualisiere die skills": "/skills update",
    "zeige mir die github issues": "/github issues",
    "zeige mir die gitlab issues": "/gitlab issues",
    "wlan anzeigen": "/wifi list",
    "bluetooth geräte suchen": "/bluetooth scan",
    "zeige mir die adb geräte": "/adb list",
    "welche tools fehlen": "/environment",
    "was kannst du": "/menu",
    "welche geräte sind angeschlossen": "/devices",
    "welche modelle sind installiert": "/models",
    "was kann mein modell": "/caps",
    "wie voll ist der kontext": "/kontext",
    "wie viel speicher belegt das projekt": "/storage",
    "wie viel speicher belegt der cache": "/storage",
    "welche dateien hast du erstellt": "/storage",
    "cache leeren": "/storage clean",
    "leere den cache": "/storage clean",
    "cache löschen": "/storage clean",
    "räume den cache auf": "/storage clean",
    "speicherplatz freigeben": "/storage",
    "suchindex leeren": "/storage index",
    "leere den suchindex": "/storage index",
    "fenster anzeigen": "/desktop windows",
    "offene fenster": "/desktop windows",
    "desktop untersuchen": "/desktop inspect",
    "tests ausführen": "/verify",
    "führe die tests aus": "/verify",
    "starte die tests": "/verify",
    "teste das projekt": "/verify",
    "kompiliere das projekt": "/build",
    "baue das projekt": "/build",
    "erstelle die dokumentation": "/docs",
    "zeige das dashboard": "/dash on",
    "dashboard anzeigen": "/dash on",
    "dashboard ausblenden": "/dash off",
    "mach die letzte änderung rückgängig": "/undo",
    "stelle die letzte sitzung wieder her": "/recover",
    "speichere die sitzung": "/save",
    "speichere den chat": "/save",
    "erstelle einen plan": "/plan",
}
SWITCHES = {
    "loop": "loop",
    "dauerlauf": "loop",
    "denken": "think",
    "thinking": "think",
    "intro": "intro",
    "dashboard": "dash",
    "automatische prüfungen": "autoverify",
    "yolo": "yolo",
    "yolo modus": "yolo",
    "modellwechsel": "auto",
    "automatischen modellwechsel": "auto",
    "automatische modellwahl": "auto",
    "automatische prüfung": "autoverify",
    "automatische nachprüfung": "autoverify",
    "automatische indexierung": "index",
    "speicherschutz": "memory",
    "gerätesuche": "ports",
    "befehlserkennung": "nl",
}
PATTERNS = [
    (
        r"(?:starte )?(?:agentenarbeit|agententeam|agenten) (?:für|mit) (\S+) (?:mit (?:dem )?ziel |für |[-–] )?(.+)",
        "/agents {} {}",
    ),
    (
        r"(?:ich möchte )?(?:das |die )?(?:datei )?(.+\.(?:html?|pdf|pptx|xlsx|docx|png|jpe?g|gif|webp|mp4|mov|webm)) (?:öffnen|ansehen|anzeigen)",
        "/preview {}",
    ),
    (r"(?:zeige?|öffne) (?:mir )?(?:die )?vorschau (?:von |für )?(.+)", "/preview {}"),
    (r"(?:installiere|lade) (?:das )?ollama[- ]modell (\S+)", "/hub pull {}"),
    (r"(?:speichere|exportiere) (?:den chat|die sitzung) als (.+\.md)", "/save {}"),
    (
        r"(?:erstelle|öffne) (?:einen )?pull request (?:gegen|für) (\S+) (?:mit titel )?(.+)",
        "/github pr-create {} {}",
    ),
    (
        r"(?:sichere|erstelle eine sicherung von) (?:die datei )?(\S+\.\w+)",
        "/snapshot {}",
    ),
    (r"(?:zeige?|analysiere) (?:mir )?(?:die )?struktur von (\S+\.py)", "/outline {}"),
    (
        r"(?:stelle|setze) (?:die )?temperatur (?:auf )?(\d+(?:\.\d+)?)",
        "/set temperature {}",
    ),
    (r"(?:wechsle|wechsel) (?:zu|auf) (?:das )?modell (\S+)", "/model {}"),
    (r"erstelle (?:einen )?arbeitsbereich (\S+)", "/workspace new {}"),
    (
        r"(?:prüfe|teste) (https?://\S+) (?:visuell|auf darstellungsfehler)",
        "/visual {}",
    ),
    (r"(?:starte|öffne) (?:ein )?ssh[- ]terminal (?:zu |für )?(\S+)", "/ssh {}"),
    (r"(?:lies vor)[: ]+(.+)", "/voice speak {}"),
    (
        r"(?:zeige? mir |öffne )?(?:die )?anforderungen (?:prüfen|überprüfen)",
        "/requirements review",
    ),
    (
        r"(?:öffne|zeige? (?:mir )?|vorschau (?:von |für )?) *(.+\.(?:html?|pdf|pptx|xlsx|docx|png|jpe?g|gif|webp|mp4|mov|webm))",
        "/preview {}",
    ),
    (r"(?:live[- ]vorschau (?:von |für )?)(.+\.html?)", "/live {}"),
    (r"(?:kompiliere|baue) (\S+\.(?:py|c|cpp|rs|js|go))", "/build {}"),
    (r"(?:debugge|debug) (\S+\.py:\d+)", "/debug {}"),
    (r"(?:suche|finde) (?:im projekt|im code) (?:nach )?(.+)", "/find {}"),
    (r"(?:erstelle (?:mir )?einen plan für|plane) (.+)", "/plan {}"),
    (r"(?:wechsle|wechsel) (?:in (?:den )?ordner|zum projekt) (.+)", "/cd {}"),
    (r"(?:steuere (?:den )?desktop|dgknuse)[: ]+(.+)", "/dgknuse {}"),
    (
        r"(?:füge (?:die )?anforderung hinzu|anforderung hinzufügen)[: ]+(.+)",
        "/requirements add {}",
    ),
    (r"(?:zeige? (?:mir )?(?:die )?logs (?:von |für )?(?:job )?)(\d+)", "/logs {}"),
    (r"(?:stoppe?|beende) (?:den )?(?:job|auftrag) (\d+)", "/stop {}"),
    (
        r"(?:zeige?|öffne) (?:speicherdatei|cachedatei|datei) ([0-9a-f]{12})",
        "/storage show {}",
    ),
    (r"lösche (?:speicherdatei|cachedatei|datei) ([0-9a-f]{12})", "/storage delete {}"),
    (
        r"(?:erstelle (?:einen )?(?:github )?branch|branch erstellen) (\S+)",
        "/github branch {}",
    ),
    (r"(?:installiere) (?:das )?modell (\S+)", "/hub pull {}"),
    (r"(?:setze?|stelle?) (?:den )?kontext (?:auf )?(\d+)", "/set num_ctx {}"),
]


def norm(text):
    return (
        " ".join(text.casefold().replace("-", " ").split())
        .replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
    )


def phrases(title):
    return {
        norm(title),
        *(norm(x) for x in (LABELS.get(title) or EXTRA.get(title) or title).split("|")),
    }


@dataclass(frozen=True)
class Action:
    title: str
    hint: str
    description: str
    value: str = ""
    suggested: bool = False

    @property
    def command(self):
        return ("/" + self.title + " " + self.value).strip()

    @property
    def required(self):
        return (
            not self.value
            and bool(self.hint)
            and (self.title == "preview" or not self.hint.startswith("["))
        )


def catalog(groups):
    for _, items in groups:
        for name, hint, desc in items:
            for title in (
                ["skills on", "skills off"] if name == "/skills on|off" else [name[1:]]
            ):
                yield Action(title, hint, desc)


def parse(text, actions):
    """Return candidate actions. Only complete direct patterns carry arguments."""
    t = text.strip().rstrip("?!").strip()
    if (
        not t
        or len(t) > 1000
        or t.startswith(("!", "/"))
        or not t.isprintable()
        or has_secret(t)
    ):
        return []
    if re.search(r"\b(?:nicht|nie|kein\w*|ohne|statt|keinesfalls)\b", t, re.I):
        return []
    t = re.sub(
        r"^(?:(?:bitte|kannst du|könntest du|ich möchte|ich will|ich würde gerne|mir|mal) +)+",
        "",
        t,
        flags=re.I,
    )
    t = re.sub(r" +bitte\.?$", "", t, flags=re.I)
    simple = re.sub(r"^zeig ", "zeige ", norm(t.rstrip(".")))
    actions = list(actions)

    def resolve(command):
        for a in sorted(actions, key=lambda a: -len(a.title)):
            if command == a.command or command.startswith(a.command + " "):
                return [
                    Action(
                        a.title,
                        a.hint,
                        a.description,
                        command[len(a.command) :].strip(),
                    )
                ]
        return []

    if re.match(
        r"^(?:implementiere|programmiere|schreibe|erkläre|wie kann|wie funktioniert|warum|was bedeutet) ",
        t,
        re.I,
    ):
        return []
    for pattern, fmt in PATTERNS:
        m = re.fullmatch(pattern, t, re.I)
        if m:
            return resolve(fmt.format(*(v.strip() for v in m.groups())))
    for phrase, command in DIRECT.items():
        if norm(phrase) == simple:
            return resolve(command)
    for phrase, cmd in SWITCHES.items():
        for enabled, words in (
            (True, ("an", "ein", "on", "einschalten", "aktivieren", "einblenden")),
            (False, ("aus", "off", "ausschalten", "deaktivieren", "ausblenden")),
        ):
            key = norm(phrase)
            core = re.sub(r"^(?:schalte?|mache?|stelle?) (?:mir )?", "", simple)
            core = re.sub(r"^(?:das|den|die) ", "", core)
            verb = "aktivier" if enabled else "deaktivier"
            if core in {key + " " + word for word in words} or re.fullmatch(
                verb + r"e? (?:das |den |die )?" + re.escape(key), simple
            ):
                return resolve("/" + cmd + (" on" if enabled else " off"))
    # A colon separates the action name from literal arguments, including mixed-case paths.
    head, sep, value = t.partition(":")
    explicit = re.match(
        r"^(?:(?:suche|finde|nutze|starte|öffne) )?(?:(?:die|den|eine) )?(?:dgkn |cli )?(?:funktion|befehl|aktion|plugin)(?: für| zu)? +",
        head,
        re.I,
    )
    if explicit:
        head = head[explicit.end() :]
    key = norm(head.strip().rstrip("."))
    prefix = r"^(?:zeig(?:e)?|oeffne|starte|pruefe|nutze|verwende|rufe|spiele|liste|ausfuehren|anzeigen|show|open|start|run) (?:mir )?"
    short = re.sub(prefix, "", key)
    short = re.sub(
        r"^(?:den|meine|meinen|meine[nr]?|die|das|alle|ein|eine|einen) ", "", short
    )
    short = re.sub(
        r" (?:anzeigen|oeffnen|starten|ausfuehren|ansehen|aufrufen|auf|lassen)$",
        "",
        short,
    )
    if short == "dashboard" and key != short and not sep:
        return resolve("/dash on")
    hits = []
    for a in actions:
        names = phrases(a.title)
        if key in names or short in names:
            hits.append(
                Action(a.title, a.hint, a.description, value.strip() if sep else "")
            )
    if hits:
        return hits
    # Broader search only on explicit control phrases. Never pass inferred arguments.
    if not explicit and not re.fullmatch(
        r"(?:zeige?|oeffne|starte) (?:mir )?(?:die |den |das )?[\w ]{3,48}", key
    ):
        return []
    tokens = {
        x
        for x in short.split()
        if len(x) > 2
        and x not in ("fuer", "mit", "und", "von", "zum", "zur", "der", "eine", "dem")
    }
    if not tokens:
        return []
    scores = []
    for a in actions:
        names = phrases(a.title)
        terms = set((" ".join(names) + " " + norm(a.description)).split())
        covered = sum(
            any(x == y or (len(x) >= 5 and y.startswith(x)) for y in terms)
            for x in tokens
        )
        similar = (
            max(SequenceMatcher(None, short, name).ratio() for name in names)
            if len(short) >= 5
            else 0
        )
        if covered == len(tokens) or similar >= 0.85 or (explicit and covered):
            scores.append((covered / len(tokens) + similar, a))
    return [
        Action(a.title, a.hint, a.description, suggested=True)
        for _, a in sorted(scores, key=lambda pair: -pair[0])[:8]
    ]


def direct(action):
    if (
        action.required
        or action.suggested
        or (
            not action.value
            and action.title in {"think", "intro", "dash", "ports", "memory"}
        )
    ):
        return None
    if action.title in {
        "usage",
        "caps",
        "params",
        "loop",
        "map",
        "devices",
        "storage",
        "models",
        "jobs",
        "ergebnis",
        "kontext",
        "stand",
        "sessions",
        "requirements",
        "evidence",
        "help",
        "menu",
        "logo",
        "dashboard",
        "dash",
        "checkpoints",
        "think",
        "intro",
        "auto",
        "autoverify",
        "ports",
        "memory",
        "preview",
        "live",
        "find",
        "doctor",
        "logs",
        "radios",
    }:
        # Never fast-track user-supplied subcommands or arbitrary arguments.
        if (
            not action.value
            or action.value in ("on", "off")
            or (action.title == "logs" and action.value.isdigit())
        ):
            return Match(action.command, action.description)
    return None
