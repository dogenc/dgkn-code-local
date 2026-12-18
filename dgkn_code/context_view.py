"""Bestandteile des nächsten Prompts und gezielte Änderungen an Tool-Ausgaben."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from xml.sax.saxutils import quoteattr


@dataclass
class Entry:
    group: str
    title: str
    text: str
    message: int = -1
    start: int = 0
    tool: str = ""
    slot: int = 0
    kept: bool = False

    @property
    def tokens(self) -> int:
        return round(len(self.text) / 3.5)


def tool_label(name: str, args: dict) -> str:
    return str(args.get({"run_shell": "command", "read_file": "path", "use_skill": "name"}.get(name)) or name)


def text_results(results: list[tuple[str, str, str]], note: str = "") -> dict:
    # Offsets trennen echte Tool-Grenzen auch dann, wenn eine Datei selbst XML-Beispiele enthält.
    blocks, spans = [], []
    offset = 0
    for name, title, body in results:
        prefix = f'<tool_result name={quoteattr(name)} source={quoteattr(title)}>\n'
        block = prefix + body + "\n</tool_result>"
        start = offset + len(prefix)
        spans.append([name, title, start, start + len(body)])
        blocks.append(block)
        offset += len(block) + 1
    if note:
        blocks.append(note)
    return {"role": "user", "content": "\n".join(blocks), "_dgkn": {"spans": spans}}


def retained_message(prefix: str, kept: list[tuple[str, str, str]]) -> dict:
    if not kept:
        return {"role": "user", "content": prefix}
    msg = text_results(kept)
    prefix += "\n\n"
    msg["content"] = prefix + msg["content"]
    for span in msg["_dgkn"]["spans"]:
        span[2] += len(prefix)
        span[3] += len(prefix)
    msg["_dgkn"]["keep"] = list(range(len(kept)))
    return msg


def tool_spans(msg: dict) -> list:
    meta = msg.get("_dgkn", {})
    body = msg.get("content") or ""
    if "spans" in meta:
        return meta["spans"]
    if msg["role"] == "tool":
        name = msg.get("tool_name", "Tool")
        return [(name, meta.get("title", name), 0, len(body))]
    if msg["role"] == "user" and body.startswith("[Ich habe selbst ausgeführt: "):
        title, _, output = body.partition("\n")
        return [("run_shell", title, len(body) - len(output), len(body))]
    if msg["role"] == "user" and body.startswith('<tool_result name="'):
        legacy = list(re.finditer(r'(?:^|\n)<tool_result name="(\w+)">\n(.*?)\n</tool_result>(?=\n|$)', body, re.S))
        if len(legacy) == body.count("<tool_result") == body.count("</tool_result>"):
            return [(m[1], m[1], m.start(2), m.end(2)) for m in legacy]
    return []


def kept_results(messages: list[dict]) -> list[tuple[str, str, str]]:
    kept = []
    for msg in messages:
        slots = msg.get("_dgkn", {}).get("keep", [])
        if slots:
            for slot, (name, title, start, end) in enumerate(tool_spans(msg)):
                if slot in slots:
                    kept.append((name, title, msg["content"][start:end]))
    return kept


def entries(agent) -> list[Entry]:
    result = []
    for i, msg in enumerate(agent.messages):
        body = msg.get("content") or ""
        role = msg["role"]
        meta = msg.get("_dgkn", {})
        if role == "system" and body == "".join(agent.system_parts.values()):
            result.extend(Entry(k, k, v) for k, v in agent.system_parts.items() if v)
            continue
        if msg.get("tool_calls"):
            result.append(Entry("Werkzeuge", "Tool-Aufrufe", json.dumps(msg["tool_calls"], ensure_ascii=False)))
        spans = tool_spans(msg)
        if spans:
            offset = 0
            if body.startswith("[Zusammenfassung") and meta.get("spans"):
                boundary = body.rfind("<tool_result ", 0, spans[0][2])
                if boundary > 0:
                    result.append(Entry("Gespräch", "Sitzungszusammenfassung", body[:boundary]))
                    offset = boundary
            framing = []
            for slot, (name, title, start, end) in enumerate(spans):
                group = {"read_file": "Dateien", "use_skill": "Skills"}.get(name, "Tool-Ausgaben")
                result.append(Entry(group, title, body[start:end], i, start, name, slot, slot in meta.get("keep", [])))
                framing.append(body[offset:start])
                offset = end
            framing.append(body[offset:])
            if any(framing):
                result.append(Entry("Werkzeuge", "Tool-Protokoll / Hinweise", "".join(framing)))
        elif body:
            group = "Skills" if body.startswith("[The user activated the skill '") else "Gespräch"
            title = {"user": "Du", "assistant": "Agent", "system": "System"}.get(role, role)
            result.append(Entry(group, title + " · " + body.splitlines()[0][:60], body))
    if agent.native_tools:
        result.append(Entry("Werkzeuge", "Tool-Definitionen", json.dumps(agent.tool_schemas(), ensure_ascii=False)))
    return result


def shortened(text: str) -> str:
    """Bewahrt Anfang, Ende und die Umgebung von Diagnosen wortgetreu."""
    if len(text) < 1200:
        return text
    lines = text.splitlines(keepends=True)
    wanted = set(range(min(3, len(lines)))) | set(range(max(0, len(lines) - 6), len(lines)))
    diagnostics = set()
    for i, line in enumerate(lines):
        if re.search(r"traceback|exception|assert|error\b|\bfailed\b|fehler|^E\s|^\s*File \"", line, re.I):
            diagnostics.update(range(max(0, i - 2), min(len(lines), i + 3)))
    wanted.update(diagnostics)
    parts = []
    previous = -1
    for i in sorted(wanted):
        if i > previous + 1:
            parts.append(f"[… {i - previous - 1} Zeilen gekürzt …]\n")
        line = lines[i]
        if i not in diagnostics and len(line) > 1000:
            line = line[:320] + f" [… {len(line) - 640} Zeichen gekürzt …] " + line[-320:]
        parts.append(line)
        previous = i
    compact = "".join(parts)
    return compact if len(compact) < len(text) else text


def trim_entry(messages: list[dict], entry: Entry) -> bool:
    if entry.tool != "run_shell":
        return False
    msg = messages[entry.message]
    start, end = entry.start, entry.start + len(entry.text)
    replacement = shortened(entry.text)
    if msg["content"][start:end] != entry.text or replacement == entry.text:
        return False
    msg["content"] = msg["content"][:start] + replacement + msg["content"][end:]
    removed = len(entry.text) - len(replacement)
    for i, span in enumerate(msg.get("_dgkn", {}).get("spans", [])):
        if i >= entry.slot:
            span[3] -= removed
        if i > entry.slot:
            span[2] -= removed
    return True
