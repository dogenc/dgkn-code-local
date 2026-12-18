"""Tests für die Fehler-Bremsen: tolerantes edit_file, Syntax-Check, erst-lesen-dann-ändern,
<think>-Erkennung im Text und Qwen-XML-Tool-Calls."""
import asyncio
from pathlib import Path

import pytest

from dgkn_code import tools
from dgkn_code.agent import Agent, ThinkSplitter
from dgkn_code.tools import _edit_apply, check_syntax

from test_agent import FakeUI, call, make, say  # noqa: F401  (Fixture no_skills wird per conftest-Import aktiv)
from test_agent import no_skills  # noqa: F401

SRC = "class A:\n    def f(self):\n        x = 1\n        return x\n\n    def g(self):\n        return 2\n"


# ---------------------------------------------------------------- edit_file tolerant, aber eindeutig
def test_fuzzy_trailing_whitespace():
    out = _edit_apply(SRC, "        x = 1   \n        return x  ", "        x = 2\n        return x", False)
    assert "x = 2" in out and "x = 1" not in out


def test_fuzzy_wrong_indentation_is_shifted():
    # Modell hat die Einrückung verloren -> new wird auf die echte Einrückung verschoben
    out = _edit_apply(SRC, "x = 1\nreturn x", "x = 1\nif x:\n    return x", False)
    assert "        x = 1\n        if x:\n            return x\n" in out


def test_fuzzy_ambiguous_refused():
    src = "a:\n    return 1\nb:\n    return 1\n"
    with pytest.raises(ValueError):
        _edit_apply(src, "return 1", "return 2", False)


def test_not_found_shows_closest_place():
    with pytest.raises(ValueError) as e:
        _edit_apply(SRC, "    def f(self):\n        y = 1", "x", False)
    msg = str(e.value)
    assert "Most similar place" in msg and "def f(self):" in msg


def test_edit_returns_changed_lines(tmp_path):
    (tmp_path / "a.py").write_text(SRC, encoding="utf-8")
    out = tools._edit_file(tools.Workspace(tmp_path, True),
                           {"path": "a.py", "old_text": "return 2", "new_text": "return 3"})
    assert "Result (lines 4-7)" in out and "7\t        return 3" in out


# ---------------------------------------------------------------- Syntax-Check
@pytest.mark.parametrize("name,content,bad", [
    ("a.py", "def f(:\n  pass\n", True),
    ("a.py", "def f():\n    pass\n", False),
    ("a.json", '{"a": 1,}', True),
    ("a.json", '{"a": 1}', False),
    ("a.toml", "a = = 1", True),
    ("a.txt", "def f(:", False),
])
def test_check_syntax(tmp_path, name, content, bad):
    assert (check_syntax(tmp_path / name, content) is not None) == bad


def test_broken_write_warns(tmp_path):
    out = tools._write_file(tools.Workspace(tmp_path, True), {"path": "b.py", "content": "if x\n  y\n"})
    assert tools.SYNTAX_MARK in out and not out.startswith("ERROR")


def test_auto_check_can_be_disabled(tmp_path):
    out = tools._write_file(tools.Workspace(tmp_path, True), {"path": "b.py", "content": "if x\n"},
                            {"auto_check": False})
    assert tools.SYNTAX_MARK not in out


# ---------------------------------------------------------------- <think> im Textstrom
def feed_all(chunks):
    sp, out = ThinkSplitter(), []
    for c in chunks:
        out += sp.feed(c)
    out += sp.flush()
    res = {"thinking": "", "content": ""}
    for k, t in out:
        res[k] += t
    return res


def test_think_tags_split_across_chunks():
    r = feed_all(["<thi", "nk>ich über", "lege</th", "ink>Antwort ", "hier"])
    assert r == {"thinking": "ich überlege", "content": "Antwort hier"}


def test_plain_text_and_lone_lt():
    assert feed_all(["a < b und ", "x<y"]) == {"thinking": "", "content": "a < b und x<y"}


def test_agent_routes_think_tags_to_thinking(tmp_path):
    a = make(tmp_path, [[{"message": {"content": "<think>plan"}}, {"message": {"content": "</think>Fertig."},
                          "done": True}]])

    class UI(FakeUI):
        def __init__(self):
            super().__init__()
            self.thought, self.said = "", ""

        async def on_thinking(self, d): self.thought += d
        async def on_content(self, d): self.said += d

    ui = UI()
    asyncio.run(a.run("hi", ui))
    assert ui.thought == "plan" and ui.said == "Fertig."
    assert a.messages[-1]["content"] == "Fertig."


def test_lone_closing_tag_is_stripped(tmp_path):
    a = make(tmp_path, [say("überlegung...</think>\n\nAntwort")])
    asyncio.run(a.run("hi", FakeUI()))
    assert a.messages[-1]["content"] == "Antwort"


# ---------------------------------------------------------------- Qwen-XML-Tool-Calls als Text
def test_xml_tool_call_fallback(tmp_path):
    (tmp_path / "x.txt").write_text("hallo\n", encoding="utf-8")
    xml = "Ich lese.\n<tool_call>\n<function=read_file>\n<parameter=path>\nx.txt\n</parameter>\n" \
          "<parameter=limit>\n5\n</parameter>\n</function>\n</tool_call>"
    a = make(tmp_path, [say(xml), say("ok")])
    ui = FakeUI()
    asyncio.run(a.run("lies", ui))
    assert ui.tools == ["read_file"]
    tool_msg = next(m for m in a.messages if m["role"] == "tool")
    assert "hallo" in tool_msg["content"]
    asst = next(m for m in a.messages if m["role"] == "assistant")
    assert "<function=" not in asst["content"] and asst["tool_calls"][0]["function"]["arguments"]["limit"] == 5


# ---------------------------------------------------------------- erst lesen, dann ändern
def test_edit_without_read_is_refused(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    a = make(tmp_path, [call("edit_file", path="a.py", old_text="x = 1", new_text="x = 2"),
                        call("read_file", path="a.py"),
                        call("edit_file", path="a.py", old_text="x = 1", new_text="x = 2"),
                        say("ok")], think_budget=0, auto_approve=True)
    asyncio.run(a.run("ändern", FakeUI()))
    results = [m["content"] for m in a.messages if m["role"] == "tool"]
    assert results[0].startswith("ERROR: You have not read")
    assert results[2].startswith("Bearbeitet")
    assert (tmp_path / "a.py").read_text(encoding="utf-8") == "x = 2\n"


def test_new_file_needs_no_read_and_counts_as_seen(tmp_path):
    a = make(tmp_path, [call("write_file", path="n.py", content="a = 1\n"),
                        call("edit_file", path="n.py", old_text="a = 1", new_text="a = 2"),
                        say("ok")], think_budget=0, auto_approve=True)
    asyncio.run(a.run("neu", FakeUI()))
    assert (tmp_path / "n.py").read_text(encoding="utf-8") == "a = 2\n"


def test_external_change_requires_reread(tmp_path):
    import os
    f = tmp_path / "a.py"
    f.write_text("x = 1\n", encoding="utf-8")
    a = make(tmp_path, [], think_budget=0)
    a._mark_seen("read_file", {"path": "a.py"}, True)
    f.write_text("x = 5\n", encoding="utf-8")
    os.utime(f, ns=(f.stat().st_atime_ns, f.stat().st_mtime_ns + 10_000_000))
    assert "changed since" in a._edit_guard("edit_file", {"path": "a.py"})
