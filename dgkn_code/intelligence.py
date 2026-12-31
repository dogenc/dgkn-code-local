"""Static Python analysis, bounded LSP requests and local model diagnostics."""
from __future__ import annotations

import ast
import asyncio
import base64
import json
import math
from pathlib import Path
import tempfile
import time

from . import connectors, drafts, knowledge, project, routing, terminal


def outline(root, name):
    tree = ast.parse(project.read_file(root, name), filename=name)
    rows = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            rows.append((node.lineno, ast.unparse(node)))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            calls = sorted({ast.unparse(c.func)[:60] for c in ast.walk(node) if isinstance(c, ast.Call)})
            rows.append((node.lineno, f"{node.name} bis Z.{node.end_lineno} → " + ", ".join(calls[:12])))
    return "\n".join(f"{n:4}  {text}" for n, text in sorted(rows)[:150]) or "Keine Definitionen."


async def edit_symbol(job, root, cfg, name, symbol, goal):
    original = drafts.snapshot(root, name)
    text = original.decode("utf-8-sig")
    nodes = [n for n in ast.parse(text).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
             and n.name == symbol]
    if len(nodes) != 1:
        raise ValueError("Eine eindeutige Python-Definition auf Modulebene wählen.")
    node = nodes[0]
    start = min([node.lineno] + [n.lineno for n in node.decorator_list])
    source = "".join(text.splitlines(True)[start-1:node.end_lineno])
    reply = await terminal.run(root, cfg, "ask", "Gib ausschließlich die überarbeitete vollständige "
                               "Python-Definition ohne Markdown zurück. Name unverändert. " + goal, stdin=source)
    new = reply["answer"].strip()
    if new.startswith(("```python\n", "```\n")) and new.endswith("```"):
        new = new.split("\n", 1)[1][:-3].rstrip()
    rewritten = ast.parse(new).body
    if len(rewritten) != 1 or type(rewritten[0]) is not type(node) or rewritten[0].name != symbol:
        raise ValueError("Modell hat die Symbolgrenze verletzt.")
    edit = {"old": source, "new": new + ("\n" if source.endswith("\n") else "")}
    job.draft = drafts.apply_edits(name, original, original, [edit])
    job.draft.verify(root)
    job.append(job.draft.diff)
    return "Entwurf"


async def language_server(root, name):
    """Use a private document copy, no project plugins or server-initiated edits."""
    data = project.read_file(root, name)
    exe = connectors.executable("pyright-langserver", root)
    if not exe or not name.endswith(".py"):
        raise ValueError("Python-Datei und pyright-langserver im PATH erforderlich.")
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "document.py"
        path.write_text(data, encoding="utf-8")
        proc = await asyncio.create_subprocess_exec(exe, "--stdio", cwd=work, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)

        async def send(**msg):
            payload = json.dumps(dict(jsonrpc="2.0", **msg)).encode()
            proc.stdin.write(f"Content-Length: {len(payload)}\r\n\r\n".encode() + payload)
            await proc.stdin.drain()

        async def receive():
            header = await proc.stdout.readuntil(b"\r\n\r\n")
            size = next((int(h.split(b":", 1)[1]) for h in header.splitlines()
                         if h.lower().startswith(b"content-length:")), -1)
            if not 0 < size <= 2_000_000:
                raise ValueError("Ungültige LSP-Antwort.")
            return json.loads(await proc.stdout.readexactly(size))

        try:
            await send(id=1, method="initialize", params={"processId": None, "rootUri": path.parent.as_uri(),
                                                         "capabilities": {}})
            for _ in range(100):
                msg = await receive()
                if "method" in msg and "id" in msg:
                    await send(id=msg["id"], error={"code": -32601, "message": "Unsupported"})
                elif msg.get("id") == 1:
                    if "error" in msg:
                        raise ValueError("LSP-Start fehlgeschlagen.")
                    await send(method="initialized", params={})
                    await send(method="textDocument/didOpen", params={"textDocument": {
                        "uri": path.as_uri(), "version": 1, "languageId": "python", "text": data}})
                elif msg.get("method") == "textDocument/publishDiagnostics" and msg["params"]["uri"] == path.as_uri():
                    return "\n".join(f"Z.{d['range']['start']['line']+1} {d['message']}" for d in
                                      msg["params"]["diagnostics"][:50]) or "Keine LSP-Meldung für diese Einzeldatei."
            raise ValueError("Keine Diagnose erhalten.")
        finally:
            if proc.returncode is None:
                proc.kill()
            await proc.wait()


async def semantic(root, client, cfg, model, query):
    if not terminal.local_host(cfg) or client.compat or model.lower().endswith((":cloud", "-cloud")):
        raise ValueError("Lokales Ollama-Embedding-Modell erforderlich.")
    meta = await client.model_info(model)
    if "embedding" not in meta["capabilities"] or any(meta["show"].get(k) for k in ("remote_model", "remote_host")):
        raise ValueError("Kein lokales Embedding-Modell.")
    await asyncio.to_thread(knowledge.index, root)
    with knowledge.database(root) as db:
        rows = db.execute("SELECT path,line,body FROM chunks ORDER BY path,line LIMIT 256").fetchall()
    if not rows:
        raise ValueError("Projektindex leer.")
    texts = [query] + [r[2][:1600] for r in rows]
    vectors = []
    for i in range(0, len(texts), 16):
        batch = texts[i:i+16]
        response = await client.client.post(client.host + "/api/embed", json={"model": model, "input": batch}, timeout=90)
        response.raise_for_status()
        embeddings = response.json()["embeddings"]
        if len(embeddings) != len(batch):
            raise ValueError("Unvollständige Embeddings.")
        for vector in embeddings:
            norm = math.hypot(*vector)
            if not norm or not math.isfinite(norm) or (vectors and len(vector) != len(vectors[0])):
                raise ValueError("Ungültiger Vektor.")
            vectors.append([v/norm for v in vector])
    scored = [(sum(a*b for a,b in zip(vectors[0], v)), row) for row,v in zip(rows,vectors[1:])]
    return f"{len(rows)} Abschnitte · Kosinusähnlichkeit\n" + "\n".join(
        f"{score:.3f} {p}:{line}\n{text[:350]}" for score,(p,line,text) in sorted(scored, reverse=True)[:6])


async def benchmark(job, client, cfg, names):
    from . import model_center
    models = await routing.available(client, cfg)
    if not names or len(names) > 12:
        raise ValueError("Ein bis zwölf Modelle angeben.")
    for name in names:
        model = next((m for m in models if m["name"] == name), None)
        if not model:
            raise ValueError(f"{name} nicht lokal verfügbar.")
        started = time.monotonic()
        result = await terminal.run(Path.cwd(), dict(cfg, model=name), "ask",
                                    "Python: Was ergibt sum(i*i for i in range(6) if i%2)? Nur die Zahl.")
        key = model_center.identity(cfg["host"], model)
        model_center.record(key, "python", int(result["answer"].strip()=="35"), time.monotonic()-started)
        tools = "–"
        if "tools" in model["caps"]:
            tick = time.monotonic()
            tools = "OK" if await asyncio.wait_for(routing.probe(client, dict(cfg, model=name)), 90) else "Fehler"
            model_center.record(key, "tools", int(tools=="OK"), time.monotonic()-tick)
        vision = "–"
        if "vision" in model["caps"]:
            image = base64.b64encode(Path(__file__).with_name("horse.png").read_bytes()).decode()
            tick = time.monotonic()
            reply = await asyncio.wait_for(terminal.complete(client, cfg, name, cfg["num_ctx"], "Only one word.",
                                            "What animal is shown?", "", image=image), 120)
            vision = "OK" if reply["answer"].lower().strip(". ") in ("horse", "pferd") else "offen"
            model_center.record(key, "vision-test", int(vision=="OK"), time.monotonic()-tick)
        quant = (model.get("details") or {}).get("quantization_level", "–")
        job.append(f"{name} · {quant} · Python {'OK' if result['answer'].strip()=='35' else 'offen'} · "
                   f"Tools {tools} · Bild {vision} · {time.monotonic()-started:.1f} s\n")


def dependents(root, name):
    """Static reverse import closure for Python, including relative imports."""
    project.read_file(root, name)
    if not name.endswith(".py"):
        raise ValueError("Python-Datei angeben.")
    knowledge.index(root)
    with knowledge.database(root) as db:
        paths = [row[0] for row in db.execute("SELECT path FROM files WHERE path LIKE '%.py' ORDER BY path")]
    name = Path(name).as_posix()
    if name not in paths:
        raise ValueError("Zieldatei nicht im Index.")

    def module(path):
        parts = list(Path(path).with_suffix("").parts)
        if parts[0] == "src" and len(parts) > 1:
            parts.pop(0)
        if parts[-1] == "__init__":
            parts.pop()
        return ".".join(parts)

    reverse = {}
    skipped = 0
    for path in paths:
        try:
            tree = ast.parse(project.read_file(root, path))
        except (OSError, ValueError, SyntaxError, RecursionError):
            skipped += 1
            continue
        identifiers = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                identifiers.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                prefix = []
                if node.level:
                    here = module(path).split(".")
                    if path.endswith("__init__.py"):
                        here.append("__init__")
                    prefix = here[:-node.level]
                base = ".".join(prefix + ([node.module] if node.module else []))
                identifiers.add(base)
                identifiers.update((base + "." + alias.name).lstrip(".") for alias in node.names)
        for key in identifiers - {""}:
            reverse.setdefault(key, set()).add(path)
    seen, pending = {name}, [name]
    lines = []
    for path in pending:
        for dep in sorted(reverse.get(module(path), set()) - seen):
            seen.add(dep)
            pending.append(dep)
            lines.append((dep, path))
    return lines, skipped


def impact(root, name):
    paths, skipped = dependents(root, name)
    lines = []
    for dep, path in paths:
        test = Path(dep).name.startswith("test_") or dep.endswith("_test.py")
        lines.append(("Test · " if test else "") + f"{dep} ← {path}")
    return f"{len(lines)} mögliche Folgen · {skipped} übersprungen\n" + "\n".join(lines[:100])
