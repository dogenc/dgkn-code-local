"""Tests für Effort, Denk-Budget, Leer-Antwort-Schutz und Schleifen-Erkennung (mit Fake-Ollama)."""
import asyncio

import pytest

from dgkn_code import agent as agent_mod, config, skills, tools
from dgkn_code.agent import Agent


class FakeClient:
    """Spielt vorbereitete Antworten ab. Jede Antwort = Liste von Chunks."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []

    async def chat_stream(self, model, messages, tools_, options, think, keep_alive="30m"):
        self.requests.append({"messages": list(messages), "think": think, "tools": tools_})
        for chunk in self.replies.pop(0):
            yield chunk


class FakeUI:
    def __init__(self):
        self.infos, self.tools = [], []

    async def on_turn_start(self): pass
    async def on_thinking(self, d): pass
    async def on_content(self, d): pass
    async def on_turn_end(self): pass
    async def on_tool_start(self, cid, name, args): self.tools.append(name)
    async def on_tool_end(self, cid, name, result, ok): pass
    async def ask_permission(self, *a): return "yes"
    async def on_stats(self, s): pass
    async def on_info(self, t): self.infos.append(t)


def say(text):
    return [{"message": {"content": text}, "done": True, "eval_count": 1}]


def think(n_chars):
    return [{"message": {"thinking": "x" * 500}} for _ in range(n_chars // 500)] + [{"message": {}, "done": True}]


def call(tool, **args):
    return [{"message": {"tool_calls": [{"function": {"name": tool, "arguments": args}}]}, "done": True}]


@pytest.fixture(autouse=True)
def no_skills(tmp_path, monkeypatch):
    monkeypatch.setattr(skills, "SKILLS_DIR", tmp_path / "noskills")
    monkeypatch.setattr(skills, "STATE_FILE", tmp_path / "skills.json")
    monkeypatch.setattr(skills, "_SESSION", None)


def make(tmp_path, replies, caps=("tools", "thinking"), **cfg):
    c = dict(config.DEFAULTS, model="qwen3:8b", **cfg)
    a = Agent(FakeClient(replies), tools.Workspace(tmp_path, trusted=True), c, list(caps))
    a.reset()
    return a


def run(a, text="los"):
    ui = FakeUI()
    asyncio.run(a.run(text, ui))
    return ui


def test_effort_prompt_and_think_value(tmp_path):
    a = make(tmp_path, [], effort="high")
    assert "Effort: HIGH" in a.messages[0]["content"] and a.think_value() is True
    a.cfg["effort"], a.cfg["think"] = "low", False
    a.refresh_system()
    assert "Effort: LOW" in a.messages[0]["content"] and a.think_value() is False
    a.cfg["model"], a.cfg["effort"], a.cfg["think"] = "gpt-oss:20b", "high", True
    assert a.think_value() == "high"
    assert make(tmp_path, [], caps=("tools",)).think_value() is None


def test_think_budget_cuts_and_retries_without_thinking(tmp_path):
    a = make(tmp_path, [think(20000), say("fertig")], think_budget=1000)
    ui = run(a)
    req2 = a.client.requests[1]
    assert req2["think"] is False
    assert "thinking budget" in req2["messages"][-1]["content"]
    assert a.messages[-1] == {"role": "assistant", "content": "fertig"}
    assert all("thinking budget" not in (m.get("content") or "") for m in a.messages)  # Hinweis nur temporär
    assert any("Denk-Budget" in i for i in ui.infos)


def test_budget_never_exceeds_half_context(tmp_path):
    a = make(tmp_path, [], think_budget=50000, num_ctx=8192)
    assert a.think_budget() == 4096


def test_empty_reply_gets_one_nudge(tmp_path):
    a = make(tmp_path, [think(1000), say("ok")], think_budget=0)
    run(a)
    assert "empty" in a.client.requests[1]["messages"][-1]["content"]
    assert a.messages[-1]["content"] == "ok"


def test_loop_guard_nudges_then_stops(tmp_path):
    (tmp_path / "a.txt").write_text("hi", encoding="utf-8")
    replies = [call("read_file", path="a.txt") for _ in range(5)] + [say("x")]
    a = make(tmp_path, replies, think_budget=0)
    ui = run(a)
    notices = [m["content"] for m in a.messages if m["role"] == "user" and "[DGKN notice]" in m["content"]]
    assert len(notices) == 2 and "identical arguments 3 times" in notices[0]
    assert any("angehalten" in i for i in ui.infos)
    assert len(a.client.requests) == 5  # nach dem 5. identischen Aufruf ist Schluss


def test_loop_guard_same_error(tmp_path):
    replies = [call("read_file", path="fehlt1.txt"), call("read_file", path="fehlt2.txt"), say("x")]
    a = make(tmp_path, replies, think_budget=0)
    run(a)
    assert any("same error" in (m.get("content") or "") for m in a.messages)


def test_edit_resets_repeat_counter(tmp_path):
    (tmp_path / "a.txt").write_text("v0", encoding="utf-8")
    replies = []
    for i in range(3):
        replies += [call("read_file", path="a.txt"),
                    call("edit_file", path="a.txt", old_text=f"v{i}", new_text=f"v{i + 1}")]
    replies.append(say("fertig"))
    a = make(tmp_path, replies, think_budget=0, auto_approve=True)
    run(a)
    assert not any("[DGKN notice]" in (m.get("content") or "") for m in a.messages)


def test_use_skill_tool(tmp_path, monkeypatch):
    sdir = tmp_path / "noskills" / "pack" / "skills" / "dbg"
    sdir.mkdir(parents=True)
    (sdir / "SKILL.md").write_text("---\nname: dbg\ndescription: Use for bugs\n---\nStep 1: reproduce", encoding="utf-8")
    a = make(tmp_path, [call("use_skill", name="dbg"), say("ok")], think_budget=0)
    assert "use_skill" in {t["function"]["name"] for t in a.tool_schemas()}
    assert "- dbg [active]: Use for bugs" in a.messages[0]["content"]
    run(a)
    tool_msg = next(m for m in a.messages if m["role"] == "tool")
    assert "Step 1: reproduce" in tool_msg["content"]


def test_find_skills_local_and_github(tmp_path, monkeypatch):
    sdir = tmp_path / "noskills" / "pack" / "skills" / "pdf"
    sdir.mkdir(parents=True)
    (sdir / "SKILL.md").write_text("---\nname: pdf\ndescription: Work with PDF files\n---\nx", encoding="utf-8")
    skills.set_enabled("pack:pdf", False)

    async def fake_search(q, limit=8):
        return [{"repo": "o/pdf-skills", "url": "https://github.com/o/pdf-skills", "stars": 42,
                 "description": "PDF skills", "updated": "2026-12-01"}]
    monkeypatch.setattr(skills, "search_github", fake_search)
    a = make(tmp_path, [call("find_skills", query="pdf"), say("ok")], think_budget=0)
    assert {"find_skills", "install_skill"} <= a.tool_names()
    run(a)
    res = next(m for m in a.messages if m["role"] == "tool")["content"]
    assert "DISABLED" in res and "https://github.com/o/pdf-skills" in res and "install_skill" in res


def test_install_skill_needs_ui_confirmation(tmp_path):
    class ProposeUI(FakeUI):
        def __init__(self, answer):
            super().__init__()
            self.answer, self.proposed = answer, []

        async def propose_skill_install(self, source, reason):
            self.proposed.append((source, reason))
            if not self.answer:
                return "DECLINED: The user did not install this skill pack."
            d = tmp_path / "noskills" / "new" / "skills" / "xlsx"
            d.mkdir(parents=True)
            (d / "SKILL.md").write_text("---\nname: xlsx\ndescription: Excel\n---\nx", encoding="utf-8")
            return "INSTALLED pack 'new' with 1 active skills"

    for answer in (False, True):  # erst ablehnen, dann annehmen
        a = make(tmp_path, [call("install_skill", source="https://github.com/o/r", reason="Excel"), say("weiter")],
                 think_budget=0)
        ui = ProposeUI(answer)
        asyncio.run(a.run("mach was", ui))
        assert ui.proposed == [("https://github.com/o/r", "Excel")]
        assert a.messages[-1]["content"] == "weiter"  # Agent macht in beiden Fällen weiter
        assert ("- xlsx [active]: Excel" in a.messages[0]["content"]) == answer


def test_install_skill_without_ui_support(tmp_path):
    a = make(tmp_path, [call("install_skill", source="x", reason="y"), say("ok")], think_budget=0)
    run(a)
    assert "not possible" in next(m for m in a.messages if m["role"] == "tool")["content"]


def test_discovery_can_be_disabled(tmp_path):
    a = make(tmp_path, [], skill_discovery=False)
    assert "find_skills" not in a.tool_names() and "Finding new skills" not in a.messages[0]["content"]


def test_use_skill_on_found_but_missing_skill_offers_install(tmp_path, monkeypatch):
    async def fake_search(q, limit=8):
        return [{"repo": "anthropics/skills / xlsx", "official": True, "stars": 0, "updated": "", "description": "x",
                 "url": "https://github.com/anthropics/skills/tree/main/skills/xlsx"}]
    monkeypatch.setattr(skills, "search_github", fake_search)

    class UIx(FakeUI):
        proposed = []

        async def propose_skill_install(self, source, reason):
            self.proposed.append(source)
            d = tmp_path / "noskills" / "skills-xlsx" / "skills" / "xlsx"
            d.mkdir(parents=True)
            (d / "SKILL.md").write_text("---\nname: xlsx\ndescription: Excel\n---\nUse openpyxl", encoding="utf-8")
            return "INSTALLED pack 'skills-xlsx'"

    a = make(tmp_path, [call("find_skills", query="excel"), call("use_skill", name="xlsx"), say("ok")], think_budget=0)
    ui = UIx()
    asyncio.run(a.run("excel bitte", ui))
    assert ui.proposed == ["https://github.com/anthropics/skills/tree/main/skills/xlsx"]
    assert "Use openpyxl" in [m for m in a.messages if m["role"] == "tool"][-1]["content"]


def test_use_skill_asks_before_activating_disabled(tmp_path):
    sdir = tmp_path / "noskills" / "pack" / "skills" / "dbg"
    sdir.mkdir(parents=True)
    (sdir / "SKILL.md").write_text("---\nname: dbg\ndescription: Use for bugs\n---\nStep 1: reproduce", encoding="utf-8")

    class UIc(FakeUI):
        def __init__(self, ans):
            super().__init__()
            self.ans, self.asked = ans, []

        async def confirm_skill_activate(self, name, desc):
            self.asked.append(name)
            return self.ans

    skills.begin_session(all_off=True)
    a = make(tmp_path, [call("use_skill", name="dbg"), say("ok")], think_budget=0)
    assert not a.active_skills()                      # beim Start aus
    assert "- dbg [ask to activate]: Use for bugs" in a.messages[0]["content"]
    ui = UIc(True)
    asyncio.run(a.run("fix the bug", ui))
    assert ui.asked == ["dbg"]                        # hat gefragt
    assert "Step 1: reproduce" in [m for m in a.messages if m["role"] == "tool"][-1]["content"]
    assert [s.name for s in a.active_skills()] == ["dbg"]   # jetzt an (für die Sitzung)

    skills.begin_session(all_off=True)
    b = make(tmp_path, [call("use_skill", name="dbg"), say("weiter")], think_budget=0)
    ui2 = UIc(False)
    asyncio.run(b.run("fix the bug", ui2))
    assert ui2.asked == ["dbg"]
    assert not b.active_skills()                      # abgelehnt -> bleibt aus
    assert b.messages[-1]["content"] == "weiter"
