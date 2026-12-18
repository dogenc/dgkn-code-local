"""Tests für das Speichern und Fortsetzen von Sitzungen."""
from dataclasses import dataclass

import pytest

from dgkn_code import session


@dataclass
class FakeStats:
    total_in: int = 10
    total_out: int = 20
    requests: int = 2
    ctx_used: int = 123


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(session, "SESSIONS_DIR", tmp_path / "sessions")


def msgs():
    return [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "Baue mir einen Taschenrechner"},
        {"role": "assistant", "content": "Mache ich", "tool_calls": [{"function": {"name": "write_file", "arguments": {}}}]},
        {"role": "tool", "tool_name": "write_file", "content": "ok"},
    ]


def test_save_peek_load_roundtrip(tmp_path):
    cwd = tmp_path / "proj"
    session.save(cwd, "qwen3:8b", "high", msgs(), FakeStats(), 16384)
    meta = session.peek(cwd)
    assert meta and meta["title"] == "Baue mir einen Taschenrechner"
    assert meta["model"] == "qwen3:8b" and meta["effort"] == "high"
    assert meta["stats"]["total_out"] == 20
    full = session.load(cwd)
    assert len(full["messages"]) == 4 and full["messages"][0]["role"] == "system"


def test_same_cwd_same_file_other_cwd_differs(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    assert session.path_for(a) == session.path_for(a)
    assert session.path_for(a) != session.path_for(b)


def test_empty_session_not_saved(tmp_path):
    session.save(tmp_path, "m", "medium", [{"role": "system", "content": "sys"}], FakeStats(), 8192)
    assert session.peek(tmp_path) is None


def test_delete(tmp_path):
    session.save(tmp_path, "m", "medium", msgs(), FakeStats(), 8192)
    assert session.peek(tmp_path) is not None
    assert session.delete(tmp_path) and session.peek(tmp_path) is None


def test_truncation_keeps_system_and_recent(tmp_path):
    big = [{"role": "system", "content": "sys"}]
    big += [{"role": "user", "content": f"nachricht {i}"} for i in range(session.MAX_MESSAGES + 50)]
    session.save(tmp_path, "m", "low", big, FakeStats(), 8192)
    full = session.load(tmp_path)
    assert len(full["messages"]) == session.MAX_MESSAGES
    assert full["messages"][0]["role"] == "system"
    assert full["messages"][-1]["content"].endswith(str(session.MAX_MESSAGES + 50 - 1))


def test_title_skips_internal_messages(tmp_path):
    m = [{"role": "system", "content": "sys"},
         {"role": "user", "content": "[Ich habe selbst ausgeführt: dir]"},
         {"role": "user", "content": "echte Frage?"}]
    session.save(tmp_path, "m", "low", m, FakeStats(), 8192)
    assert session.peek(tmp_path)["title"] == "echte Frage?"
