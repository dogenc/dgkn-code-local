"""Version 1 declarative plugins. No Python imports or command interpolation."""

import json
import re
from . import control

CHECKS = {
    "pytest": "python -m pytest -q",
    "unittest": "python -m unittest discover",
    "compile": "python -m compileall -q .",
}


def manifest(name, steps):
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,40}", name):
        raise ValueError("Invalid plugin name")
    if (
        not isinstance(steps, list)
        or not 1 <= len(steps) <= 8
        or not all(
            isinstance(s, str) and s in {*CHECKS, "map", "metrics"} for s in steps
        )
    ):
        raise ValueError("Invalid plugin steps")
    return {
        "api": 1,
        "name": name,
        "steps": steps,
        "permissions": sorted({"sandbox" if s in CHECKS else s for s in steps}),
    }


def load(name):
    manifest(name, ["map"])
    p = control.directory() / "plugins" / (name + ".json")
    if p.is_symlink() or p.parent.is_symlink() or p.stat().st_size > 8192:
        raise ValueError("Invalid plugin")
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data != manifest(name, data.get("steps")):
        raise ValueError("Plugin permissions or schema invalid")
    return data
