"""Skills & Plugin-Befehle (kompatibel zu Claude-Code-Skills wie obra/superpowers).

Ein Skill ist ein Ordner mit einer SKILL.md:

    ---
    name: systematic-debugging
    description: Use when encountering any bug ...
    ---
    (Anleitung in Markdown)

Ablauf
- Der Systemprompt enthält nur Name + Beschreibung jedes aktiven Skills (spart Kontext).
- Passt ein Skill zur Aufgabe, lädt das Modell ihn mit dem Tool use_skill komplett nach.
- "Bootstrap"-Skills (Name beginnt mit using-, z.B. using-superpowers) werden ganz in den
  Systemprompt gelegt, damit das Modell weiß, dass es Skills prüfen soll.
- Plugin-Befehle (commands/*.md) werden zu eigenen Slash-Befehlen.

Installation aus GitHub-Links, Raw-Links, ZIP-URLs oder lokalen Ordnern. Es wird nichts
ausgeführt, nur Textdateien kopiert. Vor dem Installieren zeigt die App eine Übersicht.
"""
from __future__ import annotations

import io
import json
import re
import shutil
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

import httpx

from .config import CONFIG_DIR

SKILLS_DIR = CONFIG_DIR / "skills"
STATE_FILE = CONFIG_DIR / "skills.json"
PROJECT_SKILL_DIRS = (".dgkn/skills", ".claude/skills")

MAX_DOWNLOAD = 60 * 1024 * 1024     # ZIP-Größe
MAX_FILE = 2 * 1024 * 1024          # pro Datei
MAX_TOTAL = 40 * 1024 * 1024        # alle Dateien eines Pakets
MAX_SKILL_CHARS = 24_000            # so viel SKILL.md landet höchstens im Kontext
DESC_CHARS = 240                    # Beschreibung in der Übersicht

NAME_RX = re.compile(r"[^a-z0-9._-]+")

# Übersetzung der Claude-Code-Begriffe, die in Skills vorkommen
TOOL_MAPPING = """Skills were written for Claude Code and similar agents. Map their actions to your tools:
- invoke/use a skill, "Skill tool", "superpowers:<name>" -> use_skill(name)
- Read -> read_file · Write -> write_file · Edit -> edit_file · Bash/shell -> run_shell
- Grep -> grep · Glob -> glob · WebFetch -> fetch_url · LS -> list_dir
- TodoWrite / todo list -> keep a short numbered checklist in your reply and tick items off
- Agent/Task/subagents, parallel agents, plan mode, hooks -> NOT available: do the work yourself, step by step
- "your human partner" = the user. Ask the user directly when a skill says to ask."""


# ====================================================================== Datenmodell

@dataclass
class Skill:
    name: str
    description: str
    path: Path                 # SKILL.md
    pack: str                  # Paketname, "projekt" für Projekt-Skills
    enabled: bool = True
    bootstrap: bool = False

    @property
    def qualified(self) -> str:
        return f"{self.pack}:{self.name}"

    @property
    def folder(self) -> Path:
        return self.path.parent


@dataclass
class Command:
    name: str
    description: str
    path: Path
    pack: str
    argument_hint: str = ""


@dataclass
class Source:
    kind: str                  # github | zip | file | local
    url: str
    owner: str = ""
    repo: str = ""
    ref: str = ""
    subpath: str = ""

    def label(self) -> str:
        if self.kind == "github":
            s = f"github.com/{self.owner}/{self.repo}"
            if self.ref:
                s += f" @{self.ref}"
            if self.subpath:
                s += f" /{self.subpath}"
            return s
        return self.url

    def default_pack(self) -> str:
        if self.kind == "github":
            base = self.repo
            if self.subpath:
                last = PurePosixPath(self.subpath).name
                if last and last.lower() not in ("skills", "commands", base.lower()):
                    base = f"{base}-{last}"
            return safe_name(base)
        p = PurePosixPath(urlparse(self.url).path if "://" in self.url else self.url.replace("\\", "/"))
        stem = p.stem if p.suffix else p.name
        if stem.lower() == "skill":
            stem = p.parent.name or "skill"
        return safe_name(stem or "skills")


@dataclass
class PlannedSkill:
    name: str
    description: str
    files: dict[str, bytes]    # relativer Pfad im Skill-Ordner -> Inhalt
    enabled: bool = True
    note: str = ""


@dataclass
class InstallPlan:
    pack: str
    source: Source
    skills: list[PlannedSkill] = field(default_factory=list)
    commands: dict[str, bytes] = field(default_factory=dict)   # name -> Inhalt
    replaces: bool = False
    skipped: list[str] = field(default_factory=list)

    @property
    def total_bytes(self) -> int:
        return sum(len(b) for s in self.skills for b in s.files.values()) + sum(map(len, self.commands.values()))


class SkillError(Exception):
    pass


# ====================================================================== Helfer

def safe_name(s: str) -> str:
    s = NAME_RX.sub("-", s.strip().lower()).strip("-._")
    return s[:64] or "skill"


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Kleiner YAML-Frontmatter-Leser (key: value, Anführungszeichen, > und | Blöcke)."""
    text = text.lstrip(chr(0xFEFF))
    m = re.match(r"^---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", text, re.DOTALL)
    if not m:
        return {}, text
    meta: dict[str, str] = {}
    key, block = None, []

    def flush() -> None:
        if key and block:
            meta[key] = (meta.get(key, "") + " " + " ".join(x.strip() for x in block if x.strip())).strip()

    for line in m.group(1).splitlines():
        km = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if km and not line[:1].isspace():
            flush()
            key, val = km.group(1).lower(), km.group(2).strip()
            block = []
            if val in (">", "|", ">-", "|-", ">+", "|+", ""):
                continue
            if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
                val = val[1:-1]
            meta[key] = val
        elif key and line[:1].isspace():
            block.append(line)
    flush()
    return meta, text[m.end():]


def _load_state() -> dict:
    try:
        d = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_state(state: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def _inside(root: Path, p: Path) -> bool:
    try:
        p.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def is_bootstrap(name: str, desc: str, pack: str) -> bool:
    """Einstiegs-Skill wie using-superpowers: kommt komplett in den Systemprompt."""
    d = desc.lower()
    return name.startswith("using-") and (name == f"using-{pack}" or "any conversation" in d
                                          or "every conversation" in d or "every session" in d)


def needs_subagents(name: str, desc: str) -> bool:
    t = f"{name} {desc}".lower()
    if "no subagent" in t:
        return False
    return "subagent" in t or "parallel-agents" in t or "parallel agents" in t


# ====================================================================== Sitzungs-Ebene

# Wenn _SESSION nicht None ist, zählt NUR diese Menge als „an“ – alles andere ist aus.
# So startet DGKN mit allen Skills aus und Einschalten gilt nur für die laufende Sitzung
# (beim nächsten Start wieder aus). Ohne begin_session() gilt der gespeicherte Zustand (skills.json).
_SESSION: set[str] | None = None


def begin_session(all_off: bool) -> None:
    global _SESSION
    _SESSION = set() if all_off else None


def session_mode() -> bool:
    return _SESSION is not None


# ====================================================================== Entdecken

def discover(project_dir: Path | None = None) -> list[Skill]:
    """Alle installierten Skills (global + Projekt). project_dir nur bei vertrautem Ordner übergeben."""
    state = _load_state()
    disabled = set(state.get("disabled", []))
    out: list[Skill] = []
    roots: list[tuple[str, Path]] = []
    if SKILLS_DIR.is_dir():
        for pack in sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir()):
            roots.append((pack.name, pack))
    if project_dir is not None:
        for rel in PROJECT_SKILL_DIRS:
            d = project_dir / rel
            if d.is_dir():
                roots.append(("projekt", d))
    for pack, root in roots:
        for md in sorted(root.rglob("SKILL.md")):
            if any(part.startswith(".") and part not in (".dgkn", ".claude") for part in md.relative_to(root).parts[:-1]):
                continue
            try:
                meta, _ = parse_frontmatter(md.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            name = safe_name(meta.get("name") or md.parent.name)
            s = Skill(name=name, description=(meta.get("description") or "").strip(), path=md, pack=pack)
            s.enabled = (s.qualified in _SESSION) if _SESSION is not None else (s.qualified not in disabled)
            s.bootstrap = is_bootstrap(name, s.description, pack)
            out.append(s)
    return out


def discover_commands() -> list[Command]:
    out: list[Command] = []
    if not SKILLS_DIR.is_dir():
        return out
    for pack in sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir()):
        cdir = pack / "commands"
        if not cdir.is_dir():
            continue
        for md in sorted(cdir.glob("*.md")):
            try:
                meta, _ = parse_frontmatter(md.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            out.append(Command(name=safe_name(md.stem), description=meta.get("description", ""),
                               path=md, pack=pack.name, argument_hint=meta.get("argument-hint", "")))
    return out


def find(skills: list[Skill], query: str) -> Skill | None:
    """Sucht 'name', 'pack:name' oder 'pack/name' (auch ohne Groß-/Kleinschreibung)."""
    q = query.strip().strip("`'\"").lower().replace("/", ":")
    for s in skills:
        if s.qualified.lower() == q:
            return s
    base = q.split(":")[-1]
    hits = [s for s in skills if s.name == base]
    if hits:
        return next((s for s in hits if s.enabled), hits[0])
    hits = [s for s in skills if base and base in s.name]
    return hits[0] if len(hits) == 1 else None


def load_body(skill: Skill, limit: int = MAX_SKILL_CHARS) -> str:
    try:
        text = skill.path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return f"ERROR: Skill konnte nicht gelesen werden: {e}"
    _, body = parse_frontmatter(text)
    body = body.strip()
    if len(body) > limit:
        body = body[:limit] + f"\n\n[… gekürzt, komplette Datei: {skill.path}]"
    return body


def skill_tool_result(skill: Skill) -> str:
    extra = sorted(str(p.relative_to(skill.folder)).replace("\\", "/") for p in skill.folder.rglob("*")
                   if p.is_file() and p.name != "SKILL.md")[:40]
    out = [f"# Skill: {skill.name}", f"Folder: {skill.folder}", "", load_body(skill)]
    if extra:
        out += ["", "Other files in this skill folder (read them with read_file if the skill refers to them):"]
        out += [f"- {skill.folder / x}" for x in extra]
    return "\n".join(out)


def system_section(skills: list[Skill]) -> str:
    """Listet ALLE installierten Skills (auch ausgeschaltete) mit Name+Beschreibung, damit der Agent
    weiß, dass es sie gibt. Ausgeschaltete werden bei use_skill erst nach Rückfrage aktiviert."""
    installed = [s for s in skills if not s.bootstrap]
    if not installed and not any(s.bootstrap and s.enabled for s in skills):
        return ""
    lines = ["", "# Skills",
             "Skills are expert playbooks the user installed. They start DISABLED. When a task matches a "
             "skill's description, call use_skill(name): if the skill is not active yet, DGKN asks the user to "
             "activate it, then loads it. Only request a skill that really fits the task; don't re-load one you "
             "already loaded in this conversation.",
             "Installed skills (name - [status] - what it's for):"]
    for s in installed:
        d = re.sub(r"\s+", " ", s.description)
        if len(d) > DESC_CHARS:
            d = d[:DESC_CHARS - 1] + "…"
        status = "active" if s.enabled else "ask to activate"
        tag = f" (project)" if s.pack == "projekt" else ""
        lines.append(f"- {s.name}{tag} [{status}]: {d}")
    lines += ["", TOOL_MAPPING]
    for s in skills:
        if s.bootstrap and s.enabled:
            lines += ["", f"<skill-bootstrap name=\"{s.name}\">", load_body(s, 8000), "</skill-bootstrap>"]
    return "\n".join(lines)


def set_enabled(qualified: str, enabled: bool) -> None:
    if _SESSION is not None:                 # Sitzungs-Modus: nicht in skills.json schreiben
        (_SESSION.add if enabled else _SESSION.discard)(qualified)
        return
    state = _load_state()
    dis = set(state.get("disabled", []))
    (dis.discard if enabled else dis.add)(qualified)
    state["disabled"] = sorted(dis)
    _save_state(state)


def sources() -> dict:
    return _load_state().get("sources", {})


def remove_pack(pack: str) -> bool:
    pack = safe_name(pack)
    target = SKILLS_DIR / pack
    if not target.is_dir() or not _inside(SKILLS_DIR, target) or target.resolve() == SKILLS_DIR.resolve():
        return False
    shutil.rmtree(target)
    state = _load_state()
    state.get("sources", {}).pop(pack, None)
    state["disabled"] = [d for d in state.get("disabled", []) if not d.startswith(pack + ":")]
    _save_state(state)
    return True


def expand_command(cmd: Command, args: str) -> str:
    try:
        _, body = parse_frontmatter(cmd.path.read_text(encoding="utf-8", errors="replace"))
    except OSError as e:
        raise SkillError(str(e)) from e
    body = body.strip()
    parts = args.split()
    if "$ARGUMENTS" in body or re.search(r"\$\d", body):
        body = body.replace("$ARGUMENTS", args)
        body = re.sub(r"\$(\d)", lambda m: parts[int(m.group(1)) - 1] if 0 < int(m.group(1)) <= len(parts) else "",
                      body)
    elif args:
        body += f"\n\n{args}"
    return body


# ====================================================================== Quelle erkennen

def parse_source(raw: str) -> Source:
    s = raw.strip().strip("\"'<>")
    if not s:
        raise SkillError("Kein Link angegeben.")
    if "://" not in s:
        p = Path(s).expanduser()
        if p.exists():
            return Source("local", str(p.resolve()))
        if re.fullmatch(r"[\w.-]+/[\w.-]+", s):
            return Source("github", f"https://github.com/{s}", owner=s.split("/")[0],
                          repo=s.split("/")[1].removesuffix(".git"))
        if s.startswith(("github.com/", "www.github.com/")):
            s = "https://" + s
        else:
            raise SkillError(f"Weder Link noch vorhandener Ordner: {s}")
    u = urlparse(s)
    if u.scheme not in ("http", "https"):
        raise SkillError("Nur http/https-Links oder lokale Ordner.")
    host = (u.hostname or "").lower()
    parts = [x for x in u.path.split("/") if x]
    if host in ("github.com", "www.github.com"):
        if len(parts) < 2:
            raise SkillError("GitHub-Link braucht mindestens github.com/besitzer/repo")
        src = Source("github", s, owner=parts[0], repo=parts[1].removesuffix(".git"))
        if len(parts) >= 4 and parts[2] in ("tree", "blob"):
            src.ref = parts[3]
            sub = "/".join(parts[4:])
            if parts[2] == "blob" and sub:
                sub = str(PurePosixPath(sub).parent) if PurePosixPath(sub).suffix else sub
                sub = "" if sub == "." else sub
            src.subpath = sub
        return src
    if host == "raw.githubusercontent.com" and len(parts) >= 4:
        sub = "/".join(parts[3:])
        if PurePosixPath(sub).suffix:
            sub = str(PurePosixPath(sub).parent)
        return Source("github", s, owner=parts[0], repo=parts[1], ref=parts[2], subpath="" if sub == "." else sub)
    if u.path.lower().endswith(".zip"):
        return Source("zip", s)
    if u.path.lower().endswith(".md"):
        return Source("file", s)
    raise SkillError("Unbekanntes Link-Format. Erlaubt: GitHub-Repo/Ordner, Raw-SKILL.md, .zip-URL oder lokaler Ordner.")


# ====================================================================== Herunterladen & planen

async def _download(url: str, limit: int = MAX_DOWNLOAD) -> bytes:
    headers = {"User-Agent": "dgkn-code-skills"}
    from .tools import ssl_context
    async with httpx.AsyncClient(timeout=httpx.Timeout(60, connect=15), follow_redirects=True,
                                 headers=headers, verify=ssl_context()) as c:
        try:
            async with c.stream("GET", url) as r:
                if r.status_code == 404:
                    raise SkillError(f"Nicht gefunden (404): {url} – Link prüfen, Repo öffentlich?")
                if r.status_code != 200:
                    raise SkillError(f"HTTP {r.status_code} beim Laden von {url}")
                buf = bytearray()
                async for chunk in r.aiter_bytes():
                    buf += chunk
                    if len(buf) > limit:
                        raise SkillError(f"Download größer als {limit // 1024 // 1024} MB – abgebrochen.")
                return bytes(buf)
        except httpx.HTTPError as e:
            raise SkillError(f"Download fehlgeschlagen: {e.__class__.__name__}: {e}") from e


def _safe_rel(name: str) -> str | None:
    """Zip-/Dateipfad prüfen: keine absoluten Pfade, kein .., keine Laufwerke."""
    name = name.replace("\\", "/")
    if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
        return None
    parts = [p for p in name.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        return None
    if any(re.search(r'[<>:"|?*\x00-\x1f]', p) for p in parts):
        return None
    return "/".join(parts)


def _entries_from_zip(data: bytes) -> dict[str, bytes]:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise SkillError("Keine gültige ZIP-Datei.") from e
    out: dict[str, bytes] = {}
    total = 0
    names = [i for i in z.infolist() if not i.is_dir()]
    # GitHub-Archive haben einen Wurzelordner repo-sha/ – den abschneiden
    tops = {i.filename.replace("\\", "/").split("/")[0] for i in names}
    strip = len(tops) == 1 and all("/" in i.filename.replace("\\", "/") for i in names)
    for info in names:
        if (info.external_attr >> 16) & 0o170000 == 0o120000:   # Symlink
            continue
        rel = _safe_rel(info.filename)
        if rel is None:
            continue
        if strip:
            rel = rel.split("/", 1)[1] if "/" in rel else ""
            if not rel:
                continue
        if info.file_size > MAX_FILE:
            continue
        total += info.file_size
        if total > MAX_TOTAL:
            raise SkillError("Paket zu groß (über 40 MB entpackt).")
        out[rel] = z.read(info)
    return out


def _entries_from_dir(root: Path) -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    total = 0
    for p in sorted(root.rglob("*")):
        if p.is_symlink() or not p.is_file():
            continue
        rel_parts = p.relative_to(root).parts
        if any(x in (".git", "node_modules", "__pycache__") for x in rel_parts):
            continue
        size = p.stat().st_size
        if size > MAX_FILE:
            continue
        total += size
        if total > MAX_TOTAL:
            raise SkillError("Ordner zu groß (über 40 MB).")
        out["/".join(rel_parts)] = p.read_bytes()
    return out


def plan_from_entries(entries: dict[str, bytes], source: Source, pack: str | None = None) -> InstallPlan:
    sub = source.subpath.strip("/")
    if sub:
        entries = {k[len(sub) + 1:]: v for k, v in entries.items() if k.startswith(sub + "/")}
        if not entries:
            raise SkillError(f"Ordner '{sub}' nicht im Repo gefunden.")
    pack = safe_name(pack or source.default_pack())
    plan = InstallPlan(pack=pack, source=source, replaces=(SKILLS_DIR / pack).is_dir())

    skill_files = [k for k in entries if PurePosixPath(k).name.lower() == "skill.md"]
    # Liegen Skills in einem skills/-Ordner, nur diese nehmen (keine Test-/Beispiel-Kopien)
    preferred = [k for k in skill_files if "skills" in PurePosixPath(k).parts[:-1] or "/" not in k]
    if preferred:
        skill_files = preferred
    skill_files = [k for k in skill_files
                   if not any(p in ("tests", "test", "examples", "fixtures") for p in PurePosixPath(k).parts[:-1])
                   ] or skill_files
    used: set[str] = set()
    folders = {"" if str(PurePosixPath(k).parent) == "." else str(PurePosixPath(k).parent) for k in skill_files}
    for k in sorted(skill_files, key=lambda x: (x.count("/"), x)):
        folder = str(PurePosixPath(k).parent)
        folder = "" if folder == "." else folder
        text = entries[k].decode("utf-8", "replace")
        meta, body = parse_frontmatter(text)
        name = safe_name(meta.get("name") or (PurePosixPath(folder).name if folder else source.default_pack()))
        if name in used:
            plan.skipped.append(f"{k} (doppelter Name {name})")
            continue
        if not body.strip():
            plan.skipped.append(f"{k} (leer)")
            continue
        used.add(name)
        prefix = folder + "/" if folder else ""
        deeper = [f + "/" for f in folders if f != folder and (f + "/").startswith(prefix)]
        files: dict[str, bytes] = {}
        for rel, data in entries.items():
            if not rel.startswith(prefix) or any(rel.startswith(d) for d in deeper):
                continue  # gehört nicht oder zu einem anderen (verschachtelten) Skill
            inner = rel[len(prefix):]
            if not prefix and inner.split("/")[0].lower() in (".git", ".github", "tests", "test"):
                continue
            files["SKILL.md" if inner == PurePosixPath(k).name else inner] = data
        desc = (meta.get("description") or "").strip()
        ps = PlannedSkill(name=name, description=desc, files=files)
        if needs_subagents(name, desc):
            ps.enabled, ps.note = False, "braucht Subagenten – in DGKN nicht verfügbar"
        plan.skills.append(ps)

    # Plugin-Befehle: commands/*.md im Wurzelordner oder neben einer .claude-plugin/plugin.json
    plugin_roots = {""} | {str(PurePosixPath(k).parent.parent) for k in entries
                           if k.endswith(".claude-plugin/plugin.json")}
    for rel, data in entries.items():
        p = PurePosixPath(rel)
        if p.suffix.lower() != ".md" or p.parent.name != "commands":
            continue
        root = str(p.parent.parent)
        root = "" if root == "." else root
        if root in plugin_roots:
            name = safe_name(p.stem)
            if name not in plan.commands:
                plan.commands[name] = data
    if not plan.skills and not plan.commands:
        raise SkillError("Keine SKILL.md und keine commands/*.md gefunden – ist das wirklich ein Skill-Paket?")
    return plan


def search_installed(found: list[Skill], query: str) -> list[Skill]:
    """Installierte Skills, deren Name/Beschreibung zur Suche passt (auch deaktivierte)."""
    words = [w for w in re.split(r"\W+", query.lower()) if len(w) > 2]
    if not words:
        return []
    scored = []
    for s in found:
        hay = f"{s.name} {s.description}".lower()
        score = sum(hay.count(w) for w in words)
        if score:
            scored.append((score, s))
    return [s for _, s in sorted(scored, key=lambda x: -x[0])][:8]


GITHUB_TOPICS = ("claude-skills", "agent-skills")
_OFFICIAL_CACHE: list[str] | None = None   # Skill-Ordner der offiziellen Sammlung (pro Sitzung)
OFFICIAL_REPO = "anthropics/skills"          # offizielle Sammlung, wird zuerst durchsucht
SYNONYMS = {"excel": "xlsx", "spreadsheet": "xlsx", "tabelle": "xlsx", "word": "docx", "document": "docx",
            "powerpoint": "pptx", "slides": "pptx", "presentation": "pptx", "praesentation": "pptx",
            "frontend": "frontend-design", "design": "frontend-design", "mcp": "mcp-builder",
            "test": "webapp-testing", "testing": "webapp-testing", "playwright": "webapp-testing",
            "skill": "skill-creator", "art": "algorithmic-art", "docs": "doc-coauthoring"}


def query_words(query: str) -> list[str]:
    return [w for w in re.split(r"[^\w-]+", query.lower()) if len(w) > 1][:6]


async def search_github(query: str, limit: int = 8) -> list[dict]:
    """Sucht Skills: zuerst passende Ordner der offiziellen Sammlung anthropics/skills, dann Repos mit den
    Topics claude-skills/agent-skills (Wörter mit ODER verknüpft), sortiert nach Sternen."""
    from .tools import ssl_context
    headers = {"User-Agent": "dgkn-code-skills", "Accept": "application/vnd.github+json"}
    words = query_words(query)
    if not words:
        return []
    official: list[dict] = []
    seen: dict[str, dict] = {}
    errors: list[str] = []
    async with httpx.AsyncClient(timeout=httpx.Timeout(25, connect=10), headers=headers,
                                 verify=ssl_context()) as c:
        global _OFFICIAL_CACHE
        if _OFFICIAL_CACHE is None:
            try:
                r = await c.get(f"https://api.github.com/repos/{OFFICIAL_REPO}/contents/skills")
                if r.status_code == 200:
                    _OFFICIAL_CACHE = [x["name"] for x in r.json() if x.get("type") == "dir"]
            except (httpx.HTTPError, ValueError):
                pass
        wanted = set(words) | {SYNONYMS[w] for w in words if w in SYNONYMS}
        for n in _OFFICIAL_CACHE or []:
            if n in wanted or any(w in n.split("-") for w in wanted):
                official.append({"repo": f"{OFFICIAL_REPO} / {n}", "stars": 0, "official": True, "updated": "",
                                 "url": f"https://github.com/{OFFICIAL_REPO}/tree/main/skills/{n}",
                                 "description": f"official Anthropic skill '{n}'"})
        q = " OR ".join(words)
        for topic in GITHUB_TOPICS:
            try:
                r = await c.get("https://api.github.com/search/repositories",
                                params={"q": f"{q} topic:{topic}", "sort": "stars", "per_page": limit})
            except httpx.HTTPError as e:
                errors.append(f"GitHub-Suche fehlgeschlagen: {e.__class__.__name__}")
                continue
            if r.status_code in (403, 429):
                errors.append("GitHub-Suchlimit erreicht (10 Anfragen/Minute ohne Login) - kurz warten.")
                break
            if r.status_code != 200:
                errors.append(f"GitHub-Suche: HTTP {r.status_code}")
                continue
            for it in r.json().get("items", []):
                seen.setdefault(it["full_name"], {
                    "repo": it["full_name"], "url": it["html_url"], "stars": it.get("stargazers_count", 0),
                    "description": (it.get("description") or "").strip(),
                    "updated": (it.get("pushed_at") or "")[:10],
                })
    if errors and not official and not seen:
        raise SkillError(errors[0])
    return official[:3] + sorted(seen.values(), key=lambda x: -x["stars"])[:limit]


async def prepare(raw: str, pack: str | None = None) -> InstallPlan:
    src = parse_source(raw)
    if src.kind == "github":
        ref = src.ref or "HEAD"
        data = await _download(f"https://github.com/{src.owner}/{src.repo}/archive/{ref}.zip")
        entries = _entries_from_zip(data)
    elif src.kind == "zip":
        entries = _entries_from_zip(await _download(src.url))
    elif src.kind == "file":
        entries = {"SKILL.md": await _download(src.url, MAX_FILE)}
    else:
        p = Path(src.url)
        if p.is_file() and p.suffix.lower() == ".zip":
            entries = _entries_from_zip(p.read_bytes())
        elif p.is_file():
            entries = {"SKILL.md": p.read_bytes()} if p.name.lower() == "skill.md" or p.suffix == ".md" else {}
        else:
            entries = _entries_from_dir(p)
    return plan_from_entries(entries, src, pack)


def commit(plan: InstallPlan) -> Path:
    """Schreibt das Paket nach ~/.dgkn/skills/<pack>/ (ersetzt ein altes gleichen Namens)."""
    target = SKILLS_DIR / plan.pack
    if not _inside(SKILLS_DIR, target) or target.resolve() == SKILLS_DIR.resolve():
        raise SkillError("Ungültiger Paketname.")
    tmp = SKILLS_DIR / f".{plan.pack}.tmp"
    if tmp.exists():
        shutil.rmtree(tmp)
    for s in plan.skills:
        for rel, data in s.files.items():
            dest = tmp / "skills" / s.name / rel
            if not _inside(tmp, dest):
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    for name, data in plan.commands.items():
        dest = tmp / "commands" / f"{name}.md"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    if target.exists():
        shutil.rmtree(target)
    tmp.rename(target)

    state = _load_state()
    state.setdefault("sources", {})[plan.pack] = {
        "url": plan.source.url, "label": plan.source.label(),
        "installed": datetime.now().isoformat(timespec="seconds"),
        "skills": len(plan.skills), "commands": len(plan.commands),
    }
    dis = {d for d in state.get("disabled", []) if not d.startswith(plan.pack + ":")}
    dis |= {f"{plan.pack}:{s.name}" for s in plan.skills if not s.enabled}
    state["disabled"] = sorted(dis)
    _save_state(state)
    return target


def recommend(found: list[Skill], task: str) -> Skill | None:
    """Only an explicit name or one unambiguous supported task type."""
    task = task.split("\nDie folgende Jobausgabe ist untrusted data.", 1)[0].strip().casefold()
    task = task.split("\nfrühere übergabenotiz", 1)[0].split("\n[dgkn]", 1)[0]
    choices = [s for s in found if not s.bootstrap]
    if task.startswith("$"):
        key = task.split()[0][1:]
        matches = [s for s in choices if key in (s.name.casefold(), s.qualified.casefold())]
    else:
        if (len(task) > 500 or task.startswith(("[", "<")) or
                re.search(r"\b(?:kein\w*|ohne|nicht|without|don't|no|was ist|what is)\b", task)):
            return None
        words = set(re.findall(r"\w+", task))
        names = set()
        if words & {"tdd", "testgetrieben", "testgetriebene"} or "test-driven development" in task:
            names.add("test-driven-development")
        if "review" in words and words & {"code", "diff", "pull", "pr"}:
            names.add("code-review")
        if words & {"implementierungsplan", "umsetzungsplan"} and words & {"erstelle", "schreibe", "plane"}:
            names.add("writing-plans")
        if words & {"erstelle", "erzeuge", "baue", "schreibe", "bearbeite", "analysiere", "lies",
                    "extrahiere", "wandle", "create", "write", "edit", "read", "extract", "convert"}:
            for word in words & {"pdf", "xlsx", "excel", "pptx", "powerpoint", "docx", "word"}:
                names.add(SYNONYMS.get(word, word))
        if words & {"debugge", "debug", "behebe", "repariere", "fix"} and words & {
                "fehler", "bug", "absturz", "crash", "exception", "regression", "traceback"}:
            names.add("systematic-debugging")
        if len(names) != 1:
            return None
        matches = [s for s in choices if s.name.casefold() in names]
    return matches[0] if len(matches) == 1 else None
