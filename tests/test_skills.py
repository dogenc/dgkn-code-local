"""Tests für Skills: Link-Erkennung, Frontmatter, Installationsplan, sichere Installation."""
import io
import zipfile

import pytest

from dgkn_code import security, skills, tools
from dgkn_code.config import DEFAULTS


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch):
    d = tmp_path / "store"
    monkeypatch.setattr(skills, "SKILLS_DIR", d / "skills")
    monkeypatch.setattr(skills, "STATE_FILE", d / "skills.json")
    monkeypatch.setattr(skills, "CONFIG_DIR", d)
    monkeypatch.setattr(skills, "_SESSION", None)
    monkeypatch.setattr(security, "SKILLS_DIR", d / "skills")
    return d


def make_zip(files: dict[str, str], root="repo-abc123/") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for k, v in files.items():
            z.writestr(root + k, v)
    return buf.getvalue()


SKILL = "---\nname: {n}\ndescription: Use when {n} is needed\n---\n# {n}\nDo the thing.\n"


@pytest.mark.parametrize("raw,kind,pack,sub", [
    ("https://github.com/obra/superpowers", "github", "superpowers", ""),
    ("obra/superpowers", "github", "superpowers", ""),
    ("https://github.com/anthropics/skills/tree/main/skills/pdf", "github", "skills-pdf", "skills/pdf"),
    ("https://github.com/anthropics/skills/blob/main/skills/pdf/SKILL.md", "github", "skills-pdf", "skills/pdf"),
    ("https://raw.githubusercontent.com/o/r/main/x/SKILL.md", "github", "r-x", "x"),
    ("https://example.com/my-pack.zip", "zip", "my-pack", ""),
])
def test_parse_source(raw, kind, pack, sub):
    s = skills.parse_source(raw)
    assert (s.kind, s.default_pack(), s.subpath) == (kind, pack, sub)


def test_parse_source_rejects_garbage():
    with pytest.raises(skills.SkillError):
        skills.parse_source("ftp://x/y")
    with pytest.raises(skills.SkillError):
        skills.parse_source("das ist kein link")


def test_frontmatter_variants():
    meta, body = skills.parse_frontmatter('---\nname: a\ndescription: "Use when x: y"\n---\nBody')
    assert meta == {"name": "a", "description": "Use when x: y"} and body == "Body"
    meta, _ = skills.parse_frontmatter("---\nname: b\ndescription: >\n  line one\n  line two\n---\n")
    assert meta["description"] == "line one line two"
    meta, _ = skills.parse_frontmatter("---\nname: c\ndescription: start\n  continued\n---\n")
    assert meta["description"] == "start continued"
    assert skills.parse_frontmatter("kein frontmatter") == ({}, "kein frontmatter")


def test_plan_from_repo_zip():
    data = make_zip({
        "README.md": "readme",
        "skills/debugging/SKILL.md": SKILL.format(n="debugging"),
        "skills/debugging/notes.md": "extra",
        "skills/using-pack/SKILL.md": SKILL.format(n="using-pack"),
        "skills/parallel/SKILL.md": "---\nname: parallel\ndescription: dispatch subagents in parallel\n---\nx",
        "tests/skills/debugging/SKILL.md": SKILL.format(n="debugging"),
        "commands/plan.md": "---\ndescription: Make a plan\n---\nPlan $ARGUMENTS",
    })
    plan = skills.plan_from_entries(skills._entries_from_zip(data), skills.parse_source("o/pack"))
    names = {s.name: s for s in plan.skills}
    assert set(names) == {"debugging", "using-pack", "parallel"}
    assert set(names["debugging"].files) == {"SKILL.md", "notes.md"}
    assert not names["parallel"].enabled and names["debugging"].enabled
    assert list(plan.commands) == ["plan"]


def test_zip_slip_and_symlinks_ignored():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("../../evil/SKILL.md", SKILL.format(n="evil"))
        z.writestr("C:/Windows/SKILL.md", SKILL.format(n="evil2"))
        info = zipfile.ZipInfo("link/SKILL.md")
        info.external_attr = 0o120777 << 16
        z.writestr(info, "/etc/passwd")
        z.writestr("ok/SKILL.md", SKILL.format(n="ok"))
    entries = skills._entries_from_zip(buf.getvalue())
    assert list(entries) == ["ok/SKILL.md"]


def test_commit_discover_toggle_remove(store):
    data = make_zip({"skills/a/SKILL.md": SKILL.format(n="a"), "skills/using-pack/SKILL.md": SKILL.format(n="using-pack"),
                     "skills/b/SKILL.md": "---\nname: b\ndescription: uses subagents\n---\nx"})
    plan = skills.plan_from_entries(skills._entries_from_zip(data), skills.parse_source("o/pack"))
    target = skills.commit(plan)
    assert (target / "skills" / "a" / "SKILL.md").is_file()
    found = {s.name: s for s in skills.discover()}
    assert found["a"].enabled and not found["b"].enabled and found["using-pack"].bootstrap
    sec = skills.system_section(list(found.values()))
    assert "- a [active]: Use when a is needed" in sec and "- b [ask to activate]:" in sec
    assert '<skill-bootstrap name="using-pack">' in sec and "use_skill" in sec
    skills.set_enabled("pack:a", False)
    assert not {s.name: s for s in skills.discover()}["a"].enabled
    assert skills.find(skills.discover(), "pack:a").name == "a"
    assert skills.remove_pack("pack") and skills.discover() == []
    assert not skills.remove_pack("..") and not skills.remove_pack("")


def test_project_skills_only_when_given(tmp_path):
    proj = tmp_path / "proj"
    (proj / ".claude" / "skills" / "local").mkdir(parents=True)
    (proj / ".claude" / "skills" / "local" / "SKILL.md").write_text(SKILL.format(n="local"), encoding="utf-8")
    assert skills.discover(None) == []
    assert [s.qualified for s in skills.discover(proj)] == ["projekt:local"]


def test_expand_command(tmp_path):
    f = tmp_path / "c.md"
    f.write_text("---\ndescription: x\n---\nDo $ARGUMENTS now ($1)", encoding="utf-8")
    cmd = skills.Command("c", "x", f, "p")
    assert skills.expand_command(cmd, "foo bar") == "Do foo bar now (foo)"
    f.write_text("Plain", encoding="utf-8")
    assert skills.expand_command(cmd, "extra") == "Plain\n\nextra"


def test_skill_files_readable_without_prompt(tmp_path, store):
    md = store / "skills" / "pack" / "skills" / "a" / "ref.md"
    md.parent.mkdir(parents=True)
    md.write_text("x", encoding="utf-8")
    ws = tools.Workspace(tmp_path / "proj", trusted=True)
    (tmp_path / "proj").mkdir()
    c = dict(DEFAULTS)
    assert security.Policy().assess(ws, "read_file", {"path": str(md)}, c).allowed
    d = security.Policy().assess(ws, "write_file", {"path": str(md), "content": "y"}, c)
    assert not d.allowed and d.danger  # schreiben bleibt geschützt


def test_session_mode_starts_all_off_and_is_not_persisted(store):
    data = make_zip({"skills/a/SKILL.md": SKILL.format(n="a"), "skills/b/SKILL.md": SKILL.format(n="b")})
    skills.commit(skills.plan_from_entries(skills._entries_from_zip(data), skills.parse_source("o/pack")))
    # Persistiert wären beide an:
    skills.begin_session(all_off=False)
    assert all(s.enabled for s in skills.discover())
    # Sitzung mit allen aus:
    skills.begin_session(all_off=True)
    assert all(not s.enabled for s in skills.discover())
    skills.set_enabled("pack:a", True)
    found = {s.name: s for s in skills.discover()}
    assert found["a"].enabled and not found["b"].enabled
    # nicht nach skills.json geschrieben:
    import json
    st = json.loads(skills.STATE_FILE.read_text(encoding="utf-8"))
    assert "pack:a" not in st.get("disabled", [])
    # neue Sitzung -> wieder alles aus:
    skills.begin_session(all_off=True)
    assert all(not s.enabled for s in skills.discover())
