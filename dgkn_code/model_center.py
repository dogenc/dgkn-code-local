"""Local evidence, routing policy and explicit Ollama lifecycle operations."""

from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from contextlib import closing
import re
import sqlite3
import time
from urllib.parse import urlsplit

from . import config, estimate, routing, terminal

GIB = 2**30
COMMANDS = [
    ("/hub", "[list|pull|update|load|unload|delete] [Modell]", "Ollama-Modelle verwalten"),
    ("/advisor", "[code|plan|vision]", "Speicherbedarf und passende Modellgrößen"),
    ("/route", "Auftrag", "Modellwahl erklären, ohne Auftrag auszuführen"),
    ("/metrics", "[clear]", "Lokale Messungen pro Modell und Aufgabe"),
    ("/memory", "[on|off]", "Modelle bei Speicherdruck nach der Aufgabe freigeben"),
    ("/handover", "", "Letzte strukturierte Kontextübergabe"),
]


def identity(host, model):
    parsed = urlsplit(host)
    if parsed.username is not None or parsed.query or parsed.fragment:
        raise ValueError("Keine Zugangsdaten oder URL-Parameter im Modellhost verwenden.")
    return host.rstrip("/"), model["name"], model.get("digest") or model.get("modified_at") or ""


def database():
    folder = config.CONFIG_DIR / "models"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    file = folder / "evidence.sqlite3"
    if file.is_symlink():
        raise ValueError("Verlinkte Modelldatenbank.")
    db = sqlite3.connect(file, timeout=1)
    db.execute("""CREATE TABLE IF NOT EXISTS samples(
        id INTEGER PRIMARY KEY, host TEXT, name TEXT, version TEXT, task TEXT,
        result REAL, seconds REAL, speed REAL, measured INTEGER)""")
    return db


def record(key, task, result, seconds, speed=0):
    with closing(database()) as db, db:
        db.execute(
            "INSERT INTO samples VALUES(NULL,?,?,?,?,?,?,?,?)",
            (*key, task, result, seconds, speed, int(time.time())),
        )
        db.execute("DELETE FROM samples WHERE id NOT IN (SELECT id FROM samples ORDER BY id DESC LIMIT 5000)")


def evidence(host):
    groups = defaultdict(list)
    with closing(database()) as db:
        for name, version, task, result, seconds, speed in db.execute(
            "SELECT name,version,task,result,seconds,speed FROM samples WHERE host=? ORDER BY id DESC",
            (host.rstrip("/"),),
        ):
            rows = groups[name, version, task]
            if len(rows) < 30:
                rows.append((result, seconds, speed))
    return groups


def metrics(host):
    lines = ["Modell · Version · Aufgabe · bestanden/geprüft · Ø Zeit · Ø tok/s"]
    for (name, version, task), rows in sorted(evidence(host).items()):
        verified = [r for r, _, _ in rows if r is not None]
        rates = [s for _, _, s in rows if s]
        rate = f"{sum(rates) / len(rates):.1f}" if rates else "–"
        lines.append(
            f"{name} · {version[:10] or '–'} · {task} · {sum(verified):.2f}/{len(verified)}"
            f" · {sum(t for _, t, _ in rows) / len(rows):.1f}s · {rate}"
        )
    return "\n".join(lines) if len(lines) > 1 else "Noch keine Messungen. /benchmark Modell"


def adjust(row, kind, history):
    key = row["name"], row.get("digest") or row.get("modified_at") or ""
    rows = history.get((*key, kind), [])
    verified = [r for r, _, _ in rows if r is not None]
    score = 10 * (sum(verified) * 2 - len(verified)) / (len(verified) + 3)
    if verified[:2] == [0, 0]:
        score -= 10
    for test in {"code": ["python", "tools"], "plan": ["python"], "vision": ["vision-test", "tools"]}[kind]:
        probe = history.get((*key, test), [])
        if probe:
            if test == "tools" and probe[0][0] == 0:
                return None
            score += 3 if probe[0][0] else -5
    challenges = history.get((*key, "challenge"), [])
    if kind == "code" and challenges:
        value = sum(r for r, _, _ in challenges[:3]) / min(3, len(challenges))
        score += 12 * (value - 0.5)
    rates = [s for _, _, s in rows if s]
    if rates:
        score += min(sum(rates) / len(rates) / 40, 1)
    return score


def fit(app, row, minimum=0):
    live = app.hw_live
    if not live or not row.get("size") or not (live.ram_avail or live.vram_total):
        return None
    arch = estimate.ModelArch.from_show(row["name"], row["show"], row["size"])
    ctx = app.cfg["num_ctx"]
    if app.cfg.get("auto_ctx"):
        ctx, _ = app.estimator.recommend(arch, app.usable_vram(), app.ram_for_models())
    ctx = min(ctx, row["context"] or ctx)
    if ctx < minimum:
        return {"level": "context", "total": 0}
    return app.estimator.fit(arch, ctx, app.usable_vram(), app.ram_for_models())


async def rank(app, kind, minimum=0, exclude=None):
    rows = await routing.available(app.client, app.cfg)
    history = evidence(app.cfg["host"])
    ranked = []
    notes = []
    for row in rows:
        name = row["name"]
        if name == exclude:
            continue
        if app.ws.link and ("tools" not in row["caps"] or name in app.ws.failed_probes):
            notes.append(f"{name} · Konnektor gesperrt")
            continue
        if not routing.eligible(row, kind, minimum):
            notes.append(f"{name} · Fähigkeiten oder Kontext fehlen")
            continue
        value = adjust(row, kind, history)
        if value is None:
            notes.append(f"{name} · Tool-Probe fehlgeschlagen")
            continue
        memory = fit(app, row, minimum)
        if memory and memory["level"] in ("oom", "context"):
            notes.append(f"{name} · Speicher oder Kontext zu klein")
            continue
        label = "Speicher offen"
        if memory:
            label = f"{memory['total'] / GIB:.1f} GiB · {memory['level']}"
            value += 2 if memory["level"] == "gpu" else 0
        score = routing.preference(row, kind, app.cfg.get("model")) + value
        ranked.append((score, row["context"], name, label))
    ranked.sort(reverse=True)
    report = [f"{name} · {score:.1f} Punkte · {label}" for score, _, name, label in ranked]
    return [r[2] for r in ranked], "\n".join(report + notes)


def advise(app, kind):
    live = app.hw_live
    if not live:
        return "Noch keine Hardwaremessung."
    gpu = app.usable_vram() / GIB
    ram = app.ram_for_models() / GIB
    budget = max(gpu, ram * 0.75 + gpu)
    # Approximate Q4 weights plus overhead and a short KV cache. No registry calls.
    choices = {
        "code": [("qwen2.5-coder", n) for n in (1.5, 3, 7, 14, 32)],
        "vision": [("gemma3", n) for n in (4, 12, 27)],
        "plan": [("deepseek-r1", n) for n in (1.5, 7, 14, 32)],
    }
    if kind not in choices:
        raise ValueError("/advisor code|plan|vision")
    lines = [
        f"GPU-Budget {gpu:.1f} GiB · RAM verfügbar inkl. Ollama {ram:.1f} GiB",
        "Grobe Größenklassen · Q4 / Q8 bei kurzem Kontext · tatsächliche Tags und Fähigkeiten prüfen",
    ]
    for family, n in choices[kind]:
        q4, q8 = n * 0.68 + 1.5, n * 1.1 + 1.5
        if q4 <= budget:
            mode = "GPU" if q4 <= gpu else "mit RAM"
            quant = "Q8 möglich" if q8 <= (gpu if q4 <= gpu else budget) else "Q4 bevorzugt"
            lines.append(f"{family}:{n}b · {q4:.1f} / {q8:.1f} GiB · {mode} · {quant}")
    return "\n".join(lines) if len(lines) > 2 else "Zu wenig gemessener Speicher für die Vorschlagsliste."


def local_api(client):
    url = urlsplit(client.host)
    if (
        client.compat
        or url.scheme not in ("http", "https")
        or url.hostname not in ("127.0.0.1", "localhost", "::1")
        or url.username is not None
        or url.query
        or url.fragment
        or url.path.strip("/")
    ):
        raise ValueError("Verwaltung benötigt eine lokale Ollama-API ohne Pfad.")


async def lifecycle(client, action, name, ctx, progress):
    local_api(client)
    if action in ("pull", "update"):
        async with client.client.stream(
            "POST", client.host + "/api/pull", json={"model": name, "stream": True}, timeout=120
        ) as response:
            response.raise_for_status()
            success = False
            async for line in response.aiter_lines():
                if not line:
                    continue
                event = json.loads(line)
                if event.get("error"):
                    raise ValueError(terminal.plain(str(event["error"]))[:300])
                success = event.get("status") == "success"
                total = event.get("total") or 0
                percent = f" {100 * event.get('completed', 0) / total:.0f} %" if total else ""
                progress(terminal.plain(str(event.get("status", "")))[:90] + percent)
            if not success:
                raise ValueError("Download nicht bestätigt. /hub prüfen.")
    elif action == "delete":
        response = await client.client.request(
            "DELETE", client.host + "/api/delete", json={"model": name}, timeout=45
        )
        response.raise_for_status()
    elif action in ("load", "unload"):
        data = {"model": name, "stream": False, "keep_alive": 0 if action == "unload" else "10m"}
        if action == "load":
            data["options"] = {"num_ctx": ctx}
        response = await client.client.post(client.host + "/api/generate", json=data, timeout=180)
        response.raise_for_status()
        result = response.json()
        if not result.get("done") or result.get("error"):
            raise ValueError("Ollama hat den Vorgang nicht bestätigt.")
    else:
        raise ValueError("Unbekannte Aktion.")


async def hub(app, arg, confirm):
    local_api(app.client)
    action, _, name = arg.strip().partition(" ")
    models = await app.client.list_models()
    names = {m["name"]: m for m in models}
    if action in ("", "list"):
        loaded = {m["name"]: m for m in await app.client.ps()}
        lines = ["Ollama · Größe · Quantisierung · VRAM · Version"]
        for n, m in names.items():
            state = f"{loaded[n].get('size_vram', 0) / GIB:.1f} GiB" if n in loaded else "–"
            lines.append(
                f"{n} · {m.get('size', 0) / GIB:.1f} GiB · "
                f"{(m.get('details') or {}).get('quantization_level', '–')} · {state} · {m.get('digest', '')[:10]}"
            )
        return "\n".join(lines + ["/hub pull|update|load|unload|delete Modell · /benchmark ModellA ModellB"])
    if (
        action not in ("pull", "update", "load", "unload", "delete")
        or not re.fullmatch(r"(?:[\w][\w.-]*/)?[\w][\w.-]*:[\w][\w.-]*", name, re.ASCII)
        or ".." in name
    ):
        raise ValueError("Aktion und exakten Namen mit Tag angeben, z. B. /hub pull qwen2.5-coder:7b")
    if name.lower().endswith((":cloud", "-cloud")):
        raise ValueError("Nur lokale Modelle.")
    if action != "pull" and name not in names:
        raise ValueError("Modell fehlt. /hub")
    if action == "pull" and name in names:
        raise ValueError("Schon installiert. /hub update verwenden.")
    if app.job_pool.active or app.ws.link:
        raise ValueError("Zuerst Jobs abschließen und Verbindung trennen.")
    if action == "delete" and app.cfg.get("model") == name:
        raise ValueError("Aktives Modell zuerst über /model wechseln.")
    if action == "delete" and any(m["name"] == name for m in await app.client.ps()):
        raise ValueError("Zuerst /hub unload verwenden.")
    if action == "load":
        info = await app.client.model_info(name)
        if any(info["show"].get(k) for k in ("remote_host", "remote_model")):
            raise ValueError("Cloud-Modell gesperrt.")
        size = fit(app, dict(names[name], show=info["show"], context=info["context_length"]))
        if size and size["level"] == "oom":
            raise ValueError("Speicher zu klein. /advisor")
    detail = {
        "pull": "Download aus der Registry, möglicherweise mehrere GiB",
        "update": "Netzwerkdownload und Ersetzen des bisherigen Tags",
        "load": "Modell für zehn Minuten in den Speicher laden",
        "unload": "Modell serverweit entladen, auch andere Clients können betroffen sein",
        "delete": "Modell lokal löschen, erneuter Download kann erforderlich sein",
    }[action]
    await confirm(f"{name} · {detail}")
    latest = {m["name"]: m for m in await app.client.list_models()}
    if latest.get(name) != names.get(name) or app.job_pool.active or app.ws.link:
        raise ValueError("Modellbestand geändert. Bitte erneut prüfen.")
    active_update = action == "update" and app.cfg.get("model") == name and app.agent
    if active_update:
        app.agent.capabilities = []
        app.agent.refresh_system()
    await lifecycle(app.client, action, name, app.cfg["num_ctx"], lambda text: setattr(app, "phase", text))
    app.models_cache = await app.client.list_models()
    if active_update:
        await app.switch_model(name, announce=False)
    installed = next((m for m in app.models_cache if m["name"] == name), None)
    if (installed is None) != (action == "delete"):
        raise ValueError("Modellbestand nach Vorgang unerwartet. /hub prüfen.")
    return f"{action} · {name} · bestätigt" + (f" · {installed.get('digest', '')[:12]}" if installed else "")


def retention(app):
    live = app.hw_live
    if not app.smart_memory or not live or app.job_pool.active or app.ws.link:
        return None
    local_api(app.client)
    low_gpu = live.vram_total and live.vram_total - live.vram_used < max(GIB, live.vram_total * 0.12)
    low_ram = live.ram_total and live.ram_avail < max(2 * GIB, live.ram_total * 0.15)
    return 0 if low_gpu or low_ram else "5m"


async def observe(app, key, kind, started, error):
    if not key:
        return
    report = app.agent.report
    summary = report.summary() if report and not error else ""
    result = (
        0 if error or "Testlauf fehlgeschlagen" in summary else 1 if "Testlauf bestanden" in summary else None
    )
    try:
        record(key, kind, result, time.monotonic() - started, app.agent.stats.tok_per_s if not error else 0)
        if result == 0:
            rows = evidence(key[0]).get((*key[1:], kind), [])
            if [r for r, _, _ in rows if r is not None][:2] == [0, 0]:
                names, _ = await asyncio.wait_for(rank(app, kind, app.agent.estimate_tokens(), key[1]), 8)
                msg = f"Alternative · /model {names[0]}" if names else "Keine passende Alternative."
                await app.info("Zwei Fehlversuche · " + msg + " · Keine automatische Wiederholung.")
    except terminal.ERRORS + (sqlite3.Error, KeyError, TypeError):
        app.notify("Modellstatistik oder Ersatzmodell nicht verfügbar.", severity="warning")


async def dispatch(app, cmd, arg, confirm):
    host = app.cfg["host"]
    if cmd == "/hub":
        return await hub(app, arg, confirm)
    if cmd == "/advisor":
        return advise(app, arg or "code")
    if cmd == "/metrics":
        if arg == "clear":
            await confirm("Lokale Modellmessungen dieses Servers löschen")
            with closing(database()) as db, db:
                db.execute("DELETE FROM samples WHERE host=?", (host.rstrip("/"),))
        return metrics(host)
    if cmd == "/memory":
        if arg:
            if arg not in ("on", "off"):
                raise ValueError("/memory on|off")
            if arg == "on":
                local_api(app.client)
                await confirm(
                    "Bei knappem RAM oder VRAM das Chatmodell nach einer Antwort serverweit freigeben. "
                    "Andere Clients können betroffen sein."
                )
            app.smart_memory = arg == "on"
        return "Smart Memory · " + ("an" if app.smart_memory else "aus")
    if cmd == "/route":
        kind = routing.task_kind(arg)
        minimum = (app.agent.estimate_tokens() if app.agent else 0) + len(arg) // 3
        names, report = await rank(app, kind, minimum)
        return f"{kind} → {names[0] if names else 'kein Treffer'}\n{report}"
    if cmd == "/handover":
        from . import session

        return session.handover_text(app.ws.cwd)
    raise ValueError("Unbekannter Befehl.")
