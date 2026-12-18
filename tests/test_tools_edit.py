"""edit_file soll typische Kopierfehler kleiner Modelle verzeihen – aber nur eindeutig."""
import pytest

from dgkn_code.tools import _edit_apply, _read_file, Workspace

SRC = "def add(a, b):\n    return a + b + 1\n\n\ndef mul(a, b):\n    return a * b\n"


def test_exact_match():
    assert "return a + b\n" in _edit_apply(SRC, "return a + b + 1", "return a + b", False)


def test_extra_leading_space_from_line_format():
    out = _edit_apply(SRC, " def add(a, b):\n     return a + b + 1", " def add(a, b):\n     return a + b", False)
    assert out.startswith("def add(a, b):\n    return a + b\n")


@pytest.mark.parametrize("old,new", [
    ("1\tdef add(a, b):\n2\t    return a + b + 1", "1\tdef add(a, b):\n2\t    return a + b"),
    ("  1| def add(a, b):\n  2|     return a + b + 1", "  1| def add(a, b):\n  2|     return a + b"),
])
def test_copied_line_numbers(old, new):
    assert _edit_apply(SRC, old, new, False).startswith("def add(a, b):\n    return a + b\n")


def test_not_found_still_errors():
    with pytest.raises(ValueError, match="nicht gefunden"):
        _edit_apply(SRC, "return a - b", "x", False)


def test_ambiguous_repair_refused():
    src = "x = 1\ny = 1\n"
    with pytest.raises(ValueError):
        _edit_apply(src, " = 1", "= 2", False)  # mehrdeutig -> keine Reparatur


def test_read_file_uses_tab_format(tmp_path):
    (tmp_path / "a.py").write_text("print(1)\n", encoding="utf-8")
    assert _read_file(Workspace(tmp_path, True), {"path": "a.py"}) == "1\tprint(1)"
