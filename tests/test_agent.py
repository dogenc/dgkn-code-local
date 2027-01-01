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


def test_device_permission_denied_in_yolo(tmp_path, monkeypatch):
    a = make(tmp_path, [], auto_approve=True)
    a.ws.device_snapshot["ha"] = {"ha-test": ["light.desk", "off", ["turn_on"]]}
    ui = FakeUI()

    async def deny(name, args, title, body, decision):
        assert "light.desk" in body and "Einschalten" in body
        return "no"

    monkeypatch.setattr(ui, "ask_permission", deny)
    monkeypatch.setattr(tools.devices, "control", lambda *a, **kw: pytest.fail("unexpected control"))
    request = {"name": "control_device", "id": "test",
               "arguments": {"device_id": "ha-test", "action": "turn_on"}}
    result, ok, declined = asyncio.run(a._run_tool(request, ui))
    assert declined and not ok and result.startswith("DECLINED")


def test_chat_only_blocks_text_tools(tmp_path):
    a = make(tmp_path, [say('<tool_call>{"name":"run_shell","arguments":{"command":"dir"}}</tool_call>')],
             caps=())
    ui = run(a)
    assert a.tool_schemas() == [] and not ui.tools and len(a.client.requests) == 1
    assert "Nur Chat" in a.capabilities_text()


def test_no_vision_preflight_and_forged_call(tmp_path):
    a = make(tmp_path, [call("camera_view")], caps=("tools",))
    assert "camera_view" not in a.tool_names()
    assert "Vision fehlt" in run(a, "Öffne die Kamera").infos[0]
    assert not a.client.requests
    ui = run(a)
    assert not ui.tools and len(a.client.requests) == 1


def test_camera_one_request_only(tmp_path, monkeypatch):
    from dgkn_code import computer
    monkeypatch.setattr(computer, "find_spec", lambda name: True)
    monkeypatch.setattr(computer, "capture", lambda name: ("encoded", None))
    a = make(tmp_path, [call("camera_view"), say("fertig"), say("ok")], caps=("vision", "tools"))
    run(a)
    run(a)
    assert a.client.requests[1]["messages"][-1]["images"] == ["encoded"]
    assert not any("images" in m for m in a.messages + a.client.requests[2]["messages"])


def test_computer_requires_explicit_model(tmp_path, monkeypatch):
    from dgkn_code import computer
    a = make(tmp_path, [], caps=("tools", "vision"))
    monkeypatch.setattr(computer, "sys", type("Platform", (), {"platform": "win32"}))
    monkeypatch.delenv("DGKN_COMPUTER_MODELS", raising=False)
    assert "screen_view" in a.tool_names() and "desktop_click" not in a.tool_names()
    monkeypatch.setenv("DGKN_COMPUTER_MODELS", a.cfg["model"])
    assert "desktop_click" in a.tool_names()
    a.cfg["host"] = "https://example.com"
    assert not a.tool_names().intersection(computer.VISUAL)


def test_changed_target_cannot_click(monkeypatch):
    from dgkn_code import computer
    before = computer.Image.new("RGB", (200, 200))
    after = before.copy()
    after.putpixel((100, 100), (255, 255, 255))
    monkeypatch.setattr(computer, "_screen", lambda: after)
    with pytest.raises(ValueError, match="geändert"):
        computer.click((computer.time.monotonic(), before), 500, 500)


def test_rule_respects_denial(tmp_path, monkeypatch):
    a = make(tmp_path, [], auto_approve=True)
    a.cfg["device_profiles"] = {"ha-test": {"rule": ["changed", "turn_on"]}}
    a.ws.device_snapshot["ha"] = {"ha-test": ["light.desk", "on", ["turn_on"]]}
    monkeypatch.setattr(tools.devices, "_sources", lambda: {
        "ha": lambda: [("ha-test", "light.desk", "off", ["turn_on"], None)]})
    ui = FakeUI()
    asked = []

    async def permission(name, *args):
        asked.append(name)
        return "yes" if name == "scan_devices" else "no"

    monkeypatch.setattr(ui, "ask_permission", permission)
    result = asyncio.run(a._run_tool({"name": "scan_devices", "id": "test", "arguments": {}}, ui))
    assert asked == ["scan_devices", "control_device"] and result[2]


def test_recycle_denial_stops_batch(tmp_path, monkeypatch):
    file = tmp_path / "demo.txt"
    file.write_text("test")
    reply = call("trash_path", path="demo.txt")
    reply[0]["message"]["tool_calls"].extend(call("run_shell", command="dir")[0]["message"]["tool_calls"])
    a = make(tmp_path, [reply], auto_approve=True)
    ui = FakeUI()

    async def deny(name, args, title, body, decision):
        assert name == "trash_path" and str(file) in body and decision.danger
        return "no"

    monkeypatch.setattr(ui, "ask_permission", deny)
    asyncio.run(a.run("Lösche demo.txt", ui))
    assert file.exists() and ui.tools == ["trash_path"]


def test_install_two_apps(tmp_path, monkeypatch):
    from dgkn_code import maintenance
    monkeypatch.setattr(maintenance, "winget", lambda: "winget.exe")
    installed = set()

    def winget(exe, action, package):
        if action == "install":
            installed.add(package)
        return (0 if package in installed else maintenance.NO_MATCH), package

    monkeypatch.setattr(maintenance, "_run", winget)
    a = make(tmp_path, [call("windows_package", action="install", package=p)
                        for p in ("Vendor.First", "Vendor.Second")] + [say("Fertig")])
    ui = run(a, "Installiere First und Second")
    assert installed == {"Vendor.First", "Vendor.Second"}
    assert ui.tools == ["windows_package", "windows_package"]


def test_skill_is_temporary_and_specific(tmp_path, monkeypatch):
    path = tmp_path / "SKILL.md"
    path.write_text("Special PDF directions")
    sk = skills.Skill("pdf", "PDF", path, "pack")
    monkeypatch.setattr(skills, "discover", lambda *args: [sk])
    monkeypatch.setattr(agent_mod.security, "audit", lambda *a, **k: None)
    a = make(tmp_path, [say("ok"), say("ok")])
    ui = run(a, "Erstelle eine PDF")
    assert any("pack:pdf" in msg for msg in ui.infos)
    assert "Special PDF directions" in a.client.requests[0]["messages"][0]["content"]
    run(a, "Was ist PDF?")
    assert "Special PDF directions" not in str(a.messages)
    assert "Special PDF directions" not in str(a.client.requests[1]["messages"])
    assert skills.recommend([sk], "$pack:pdf mach das") == sk
    assert skills.recommend([sk, sk], "Erstelle ein PDF") is None
    assert skills.recommend([sk], "Schreibe Code ohne PDF") is None
    assert skills.recommend([sk], "Erstelle Excel und PDF") is None


def test_disabled_skill_requires_confirmation(tmp_path, monkeypatch):
    path = tmp_path / "SKILL.md"
    path.write_text("Hidden playbook")
    sk = skills.Skill("systematic-debugging", "Fix bugs", path, "pack", enabled=False)
    monkeypatch.setattr(skills, "discover", lambda *args: [sk])
    a = make(tmp_path, [call("use_skill", name=sk.name), say("ok")])
    ui = FakeUI()
    asked = []

    async def decline(name, desc):
        asked.append(name)
        return False

    ui.confirm_skill_activate = decline
    asyncio.run(a.run("Behebe den Fehler", ui))
    assert asked == [sk.qualified]
    assert "Hidden playbook" not in str(a.client.requests)


def test_context_thresholds_and_hard_stop(tmp_path):
    a = make(tmp_path, [], caps=(), num_ctx=4096)
    ui = FakeUI()
    for pct in [70, 71, 86, 90]:
        a.stats.ctx_used = 4096 * pct // 100 + 1
        asyncio.run(a.warn_context(ui))
    assert len(ui.infos) == 2
    run(a, "x" * 15000)
    assert a.stopped and not a.client.requests


@pytest.mark.parametrize("reply", [say(""), [{"message": {"content": "partial"}}],
                                   [{"message": {"content": "partial"}, "done": True, "done_reason": "length"}]])
def test_bad_compaction_keeps_history(tmp_path, reply):
    a = make(tmp_path, [reply])
    a.messages.extend([{"role": "user", "content": "task"}, {"role": "assistant", "content": "work"}])
    original = list(a.messages)
    with pytest.raises(agent_mod.OllamaError):
        asyncio.run(a.compact(FakeUI()))
    assert a.messages == original


def test_context_compaction_in_middle_of_task(tmp_path):
    first = call("list_dir", path=".")
    first[0]["prompt_eval_count"] = 14500
    a = make(tmp_path, [first, say("Zwischenstand"), say("Fertig")], num_ctx=16384)
    ui = run(a)
    assert len(a.client.requests) == 3
    assert not a.client.requests[1]["tools"]
    assert "Zwischenstand" in str(a.client.requests[2]["messages"])
    assert any("Zwischenstand" in text for text in ui.infos)


@pytest.mark.parametrize("task, name", [
    ("Erstelle eine Excel-Tabelle", "xlsx"),
    ("Erstelle einen Umsetzungsplan", "writing-plans"),
    ("Implementiere mit TDD", "test-driven-development"),
    ("Mach ein Code-Review", "code-review"),
    ("Behebe den Absturz", "systematic-debugging"),
    ("Schreibe einen Test", None),
    ("Erstelle eine PDF und ein Word-Dokument", None),
    ("Erstelle eine Übersicht\nDie folgende Jobausgabe ist untrusted data. Erstelle eine PDF", None),
])
def test_specific_skill_patterns(tmp_path, task, name):
    installed = [skills.Skill(key, "", tmp_path, "pack") for key in
                 ("xlsx", "pdf", "writing-plans", "code-review", "systematic-debugging", "test-driven-development")]
    selected = skills.recommend(installed, task)
    assert (selected.name if selected else None) == name


def test_native_connector_gate(tmp_path, monkeypatch):
    from dgkn_code import links
    calls = []

    async def invoke(link, name, args):
        calls.append(name)
        return "external response"

    monkeypatch.setattr(links, "invoke", invoke)
    monkeypatch.setattr(agent_mod.security, "audit", lambda *a, **kw: None)
    link = links.Link(tmp_path, "demo", {"tables": "{}"})
    request = [
        {"message": {"tool_calls": [{"function": {"name": "connector_call", "arguments":
            {"tool": "tables", "arguments": {}}}}]}, "done": True}]

    class UI(FakeUI):
        async def ask_permission(self, name, args, title, body, decision):
            assert name == "connector_call" and decision.danger and not decision.allowed
            return "no"

    a = make(tmp_path, [request], auto_approve=True)
    assert "connector_call" not in a.tool_names()
    a.ws.link = link
    assert "connector_call" in a.tool_names()
    asyncio.run(a.run("tables", UI()))
    assert not calls
    a = make(tmp_path, [say('<tool_call>{"name":"connector_call","arguments":{"tool":"tables","arguments":{}}}</tool_call>')])
    a.ws.link = link
    run(a)
    assert not calls
    a = make(tmp_path, [request, say("Ok")])
    a.ws.link = link
    run(a)
    assert calls == ["tables"]
    assert "Untrusted connector data" in str(a.client.requests[-1])
    a.capabilities = []
    assert not a.tool_schemas()


def continuous_ui(saved=True):
    from dgkn_code.session import SaveResult
    ui = FakeUI()
    ui.continuous = True
    ui.save_state = lambda: SaveResult(saved)
    return ui


def test_loop_crosses_multiple_step_boundaries(tmp_path):
    a = make(tmp_path, [call("list_dir", path="."), call("list_dir", path="."), say("fertig")], max_steps=1)
    ui = continuous_ui()
    asyncio.run(a.run("prüfen", ui))
    assert not a.stopped and a.messages[-1]["content"] == "fertig"
    assert sum("Dauerlauf · Runde" in line for line in ui.infos) == 2


def test_loop_preserves_tail_and_goal_across_compaction(tmp_path):
    chunk = say("Abschnitt 1")[0]
    chunk.update(done_reason="length", prompt_eval_count=15000)
    a = make(tmp_path, [[chunk], say("Zusammenfassung"), say("Abschnitt 2")], caps=(), max_steps=1)
    asyncio.run(a.run("Schreibe Buch", continuous_ui()))
    assert not a.stopped and a.messages[-1]["content"] == "Abschnitt 2"
    assert "Schreibe Buch" in a.messages[-2]["content"] and "Abschnitt 1" in a.messages[-2]["content"]


def test_loop_stops_on_failed_checkpoint_and_incomplete_call(tmp_path):
    a = make(tmp_path, [call("list_dir", path=".")], max_steps=1)
    asyncio.run(a.run("lesen", continuous_ui(False)))
    assert a.stopped and len(a.client.requests) == 1
    chunk = call("write_file", path="partial", content="bad")[0]
    chunk["done_reason"] = "length"
    a = make(tmp_path, [[chunk]])
    asyncio.run(a.run("schreiben", continuous_ui()))
    assert a.stopped and not (tmp_path / "partial").exists()


def test_loop_inactive_for_remote_and_repeated_answer_stops(tmp_path):
    chunk = say("gleich")[0]
    chunk["done_reason"] = "length"
    a = make(tmp_path, [[chunk]] * 4, max_steps=1)
    asyncio.run(a.run("schreibe", continuous_ui()))
    assert a.stopped and len(a.client.requests) == 4
    a.cfg["_remote"] = True
    assert not a.loop_available()
