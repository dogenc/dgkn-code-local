"""Ausführungsbelege einer Aufgabe, getrennt vom Modellkontext."""
from __future__ import annotations

import re
from dataclasses import dataclass, field


_RUNNER = re.compile(
    r"^(?:(?:python(?:3(?:\.\d+)?)?|py)(?:\.exe)?\s+-m\s+)?pytest(?:\.exe)?\b"
    r"|^(?:python(?:3(?:\.\d+)?)?|py)(?:\.exe)?\s+-m\s+unittest\b"
    r"|^(?:npm(?:\.cmd)?\s+(?:run\s+)?test|pnpm\s+test|yarn\s+test|node\s+--test"
    r"|go\s+test|cargo\s+test|dotnet\s+test|npx\s+(?:vitest|jest))\b", re.I)
_PASSED = re.compile(r"\b[1-9]\d*\s+(?:passed|successful)\b|\bPassed:\s*[1-9]\d*"
                     r"|^ok\s+\S|^# pass [1-9]\d*|^Ran [1-9]\d* tests? .*\n\s*OK\b", re.M | re.I)
_FAILED = re.compile(r"\b[1-9]\d*\s+(?:failed|errors?)\b|^FAILED(?:\s|$)|^FAIL\s|^not ok\s|\bFailed:\s*[1-9]", re.M | re.I)


@dataclass
class TaskReport:
    changes: list[dict] = field(default_factory=list)
    commands: list[dict] = field(default_factory=list)

    def shell(self, command: str, output: str) -> None:
        command = command.strip()
        simple = not re.search(r"[;&|<>$`\r\n]", command)
        test = simple and bool(_RUNNER.match(command)) and not re.search(
            r"(?:^|\s)(?:--help|-h|--version|--collect-only|--listTests|--list-tests)(?:\s|$)", command)
        code = re.match(r"^\[exit code (-?\d+)\]", output)
        exit_code = int(code[1]) if code else None
        state = "ungeprüft"
        if test:
            if _FAILED.search(output) or (exit_code is not None and exit_code != 0):
                state = "fehlgeschlagen"
            elif exit_code == 0 and _PASSED.search(output):
                state = "bestanden"
        self.commands.append(dict(command=command, output=output, test=test, state=state,
                                  revision=len(self.changes)))

    def verify_files(self, root):
        import hashlib
        from .history import check_path
        for change in {c["path"]:c for c in self.changes}.values():
            if not change.get("digest"):
                continue
            path = root / change["path"]
            try:
                check_path(root,path)
                with path.open("rb") as stream:
                    actual = hashlib.sha256(stream.read(2_000_001)).hexdigest()
                change["current"] = path.stat().st_size <= 2_000_000 and actual == change["digest"]
            except (OSError,ValueError,RuntimeError):
                change["current"] = False

    def summary(self) -> str:
        files = len({c["path"] for c in self.changes})
        parts = [f"{files} {'Datei' if files == 1 else 'Dateien'} per Dateiwerkzeug geändert"]
        latest = {c["path"]:c for c in self.changes}.values()
        if any(c.get("current") is False for c in latest):
            return " · ".join(parts + ["Dateistand abweichend oder unprüfbar", "Tests offen"])
        if any(c.get("syntax") == "Fehler" for c in latest):
            return " · ".join(parts + ["Syntaxfehler", "Tests offen"])
        if any(c.get("syntax")=="offen" for c in latest):
            parts.append("Syntax teilweise offen")
        tests = [c for c in self.commands if c["test"]]
        if not tests:
            return " · ".join(parts + ["Tests offen"])
        # Ein beliebiger Shell-Befehl könnte Dateien außerhalb der Dateiwerkzeuge verändert haben.
        last_shell = max((i for i, c in enumerate(self.commands) if not c["test"]), default=-1)
        current = {c["command"]: c for c in self.commands[last_shell + 1:] if c["revision"] == len(self.changes)}
        if not current:
            parts.append("Tests nach Änderung offen" if tests[-1]["revision"] < len(self.changes)
                         else "Letzter Test vor weiterem Shell-Befehl")
        else:
            states = [c["state"] for c in current.values()]
            if any(state == "fehlgeschlagen" for state in states):
                parts.append("Testlauf fehlgeschlagen")
            elif all(state == "bestanden" for state in states):
                parts.append("Testlauf bestanden")
            else:
                parts.append("Testergebnis unbestätigt")
            if any(c["revision"] == 0 and self.changes and _FAILED.search(c["output"])
                   and current.get(c["command"], {}).get("state") == "bestanden" for c in tests):
                parts.append("gleicher Aufruf vor Änderung fehlgeschlagen")
        # Ein Standardaufruf belegt nur den durch den Runner erfassten Umfang.
        if not any(re.fullmatch(r"(?:(?:python3?|py) -m )?pytest(?:\s+(?:-q|-v|--quiet|--verbose))*",
                                c["command"]) and c["state"] == "bestanden" for c in current.values()):
            parts.append("Gesamtsuite offen")
        else:
            parts.append("pytest-Standardlauf geprüft")
        return " · ".join(parts)
