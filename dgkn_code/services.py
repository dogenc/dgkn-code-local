"""Bounded adapters for user-selected services. No user-defined shell commands."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

import httpx

from . import config, connectors, devices, electronics, obd, session, ssh_client, tools, wireless

CATALOG = {
    "ble": wireless.BLE,
    "adb": dict.fromkeys(devices.ACTIONS, "{}"),
    "obd": {"sources": "{}", "summary": "{}", "metric": "pid", "codes": "{}"},
    "tv": dict.fromkeys(["list", "status", *electronics.MEDIA, *electronics.REMOTE], "{}"),
    "electronics": dict.fromkeys(["list", "status", "on", "off"], "{}"),
    "docker": {"containers": "{}", "logs": "container", "start": "container", "stop": "container",
               "restart": "container", "compose_status": "{}", "compose_up": "{}", "compose_stop": "{}"},
    "ssh": {"status": "{}", "disk": "{}", "services": "{}", "service": "unit", "restart": "unit"},
    "postgres": {"tables": "{}", "columns": "table", "sample": "table, limit?"},
    "mysql": {"tables": "{}", "columns": "table", "sample": "table, limit?"},
    "slack": {"channels": "{}", "messages": "channel"},
    "discord": {"channels": "guild", "messages": "channel"},
    "jira": {"issues": "project", "issue": "key"},
    "browser": {"inspect": "width?", "click": "selector, width?", "fill": "selector, text, width?"},
    "hardware": {"boards": "{}", "bind": "device", "monitor": "baud?", "build": "{}", "upload": "{}"},
}
SECRETS = {"slack": ("DGKN_SLACK_TOKEN",), "discord": ("DGKN_DISCORD_TOKEN",),
           "jira": ("DGKN_JIRA_EMAIL", "DGKN_JIRA_TOKEN"), "postgres": ("DGKN_POSTGRES_DSN",),
           "mysql": ("DGKN_MYSQL_JSON",)}
MUTATING = {"start", "stop", "restart", "compose_up", "compose_stop", "bind", "build", "upload", "fill", "click"}


def selection(root, kind, target):
    if kind == "obd":
        return obd.catalog(root, target)
    if kind in ("tv", "electronics"):
        return electronics.catalog(kind, target)
    validate_target(kind, target)
    return CATALOG[kind].copy()


def validate_target(kind, target):
    if kind == "ble":
        wireless.validate_ble(target)
    elif kind == "adb":
        if not re.fullmatch(r"adb-[a-f0-9]{12}", target):
            raise ValueError("Autorisierte ADB-ID aus /adb list angeben.")
    elif kind == "ssh":
        ssh_client.endpoint(target)
    elif kind == "browser":
        url = urlsplit(target)
        if (url.scheme not in ("http", "https") or url.hostname not in ("localhost", "127.0.0.1", "::1")
                or url.username is not None or url.password is not None or url.query or url.fragment):
            raise ValueError("Lokale HTTP-Adresse ohne Zugangsdaten, Query oder Fragment angeben.")
        _ = url.port
    elif kind == "jira":
        if not re.fullmatch(r"[a-zA-Z0-9-]+\.atlassian\.net", target):
            raise ValueError("Jira-Cloud-Host angeben, z.B. team.atlassian.net.")
    elif target:
        raise ValueError("Dieser Konnektor benötigt keinen Zielparameter.")
    for key in SECRETS.get(kind, ()):
        if not os.getenv(key):
            raise ValueError(f"{key} fehlt. Zugangsdaten außerhalb von DGKN konfigurieren.")


def validate_args(kind, action, args):
    if action not in CATALOG[kind]:
        raise ValueError("Aktion nicht freigegeben.")
    fields = CATALOG[kind][action]
    keys = [] if fields == "{}" else fields.split(", ")
    if set(args) - {k.rstrip("?") for k in keys} or any(k not in args for k in keys if not k.endswith("?")):
        raise ValueError("Parameter: " + fields)
    ranges = {"limit": (1, 20), "baud": (300, 2000000), "width": (320, 2560)}
    for k, v in args.items():
        if k in ranges:
            low, high = ranges[k]
            if type(v) is not int or not low <= v <= high:
                raise ValueError(f"{k}: {low}–{high}")
        elif not isinstance(v, str) or not v or len(v) > 500:
            raise ValueError("Textparameter fehlt oder ist zu lang.")
        elif k not in ("text", "selector") and not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.@-]{0,127}", v):
            raise ValueError("Ungültiger Bezeichner.")
        elif k in ("guild", "channel") and not re.fullmatch(r"[A-Za-z0-9]+", v):
            raise ValueError("Numerische Discord-ID oder Slack-ID angeben.")


def process(root, name, args, timeout=30):
    exe = connectors.executable(name, root)
    if not exe:
        raise ValueError(f"{name} fehlt im PATH.")
    env = {k: v for k, v in os.environ.items() if not k.startswith("DGKN_")}
    with subprocess.Popen([exe, *args], cwd=root, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as proc:
        try:
            output, _ = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            raise ValueError("Zeitlimit erreicht. Zustand vor Wiederholung prüfen.") from None
        text = tools.truncate(output.decode("utf-8", "replace"), 15000)
        if proc.returncode:
            raise ValueError(f"{name} · Exit {proc.returncode} · {text[:500]}")
        return text or "Erfolgreich."


def docker(root, action, args):
    if action == "containers":
        argv = ["ps", "-a", "--format", "{{.ID}} {{.Names}} {{.Image}} {{.Status}}"]
    elif action.startswith("compose_"):
        argv = ["compose", *{"compose_status": ["ps"], "compose_up": ["up", "-d"],
                             "compose_stop": ["stop"]}[action]]
    else:
        argv = [action, *(["--tail", "100"] if action == "logs" else []), args["container"]]
    return process(root, "docker", argv, 120)


def ssh(root, target, action, args):
    commands = {"status": "uname -a && uptime", "disk": "df -h",
                "services": "systemctl list-units --type=service --no-pager --no-legend",
                "service": "systemctl status --no-pager", "restart": "systemctl restart"}
    cmd = commands[action]
    if "unit" in args:
        cmd += " " + args["unit"]
    return process(root, "ssh", [*ssh_client.arguments(target), cmd])


def database(kind, action, args):
    pg = kind == "postgres"
    try:
        if pg:
            import psycopg
            db = psycopg.connect(os.environ["DGKN_POSTGRES_DSN"], connect_timeout=7)
        else:
            import pymysql
            opts = json.loads(os.environ["DGKN_MYSQL_JSON"])
            db = pymysql.connect(**{k: opts[k] for k in ("host", "user", "password", "database", "port", "ssl")
                                    if k in opts}, connect_timeout=7, read_timeout=10)
        try:
            with db.cursor() as cur:
                cur.execute("SET TRANSACTION READ ONLY" if pg else "START TRANSACTION READ ONLY")
                if pg:
                    cur.execute("SET LOCAL statement_timeout = '10s'")
                schema = "current_schema()" if pg else "DATABASE()"
                cur.execute("SELECT table_name FROM information_schema.tables WHERE table_type='BASE TABLE' "
                            f"AND table_schema={schema} ORDER BY table_name LIMIT 100")
                tables = [r[0] for r in cur.fetchall()]
                if action == "tables":
                    return json.dumps(tables)
                table = args["table"]
                if table not in tables:
                    raise ValueError
                if action == "columns":
                    cur.execute("SELECT column_name,data_type FROM information_schema.columns "
                                f"WHERE table_schema={schema} AND table_name=%s ORDER BY ordinal_position", (table,))
                else:
                    quote = '"' if pg else "`"
                    cur.execute(f"SELECT * FROM {quote}{table}{quote} LIMIT %s", (args.get("limit", 5),))
                return json.dumps({"columns": [c[0] for c in cur.description], "rows": cur.fetchall()},
                                  default=str, ensure_ascii=False)
        finally:
            db.close()
    except ImportError:
        raise ValueError('Treiber fehlt: pip install -e ".[services]"') from None
    except Exception:
        raise ValueError("Datenbankabfrage fehlgeschlagen. Verbindung, Tabelle und Leserechte prüfen.") from None


async def collaboration(kind, target, action, args):
    headers, auth, params = {}, None, {}
    if kind == "slack":
        url = "https://slack.com/api/" + ("conversations.list" if action == "channels" else "conversations.history")
        headers["Authorization"] = "Bearer " + os.environ["DGKN_SLACK_TOKEN"]
        params = {"limit": 15, **args}
    elif kind == "discord":
        url = "https://discord.com/api/v10/" + (f"guilds/{args['guild']}/channels" if action == "channels"
                                               else f"channels/{args['channel']}/messages?limit=15")
        headers["Authorization"] = "Bot " + os.environ["DGKN_DISCORD_TOKEN"]
    else:
        auth = (os.environ["DGKN_JIRA_EMAIL"], os.environ["DGKN_JIRA_TOKEN"])
        url = f"https://{target}/rest/api/3/"
        if action == "issues":
            url += "search/jql"
            params = {"jql": f'project = "{args["project"]}" ORDER BY updated DESC',
                      "fields": "summary,status", "maxResults": 15}
        else:
            url += "issue/" + args["key"]
            params = {"fields": "summary,status,description"}
    async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
        response = await client.get(url, headers=headers, auth=auth, params=params or None)
        if response.status_code != 200:
            raise ValueError(f"{kind} · HTTP {response.status_code}. Konto und Leserechte prüfen.")
        data = response.json()
    if kind == "slack":
        if not data.get("ok"):
            raise ValueError("Slack verweigert den Zugriff. Scopes und Kanalmitgliedschaft prüfen.")
        data = data[action]
    elif kind == "jira":
        return json.dumps(data.get("issues", [data]), ensure_ascii=False)
    return json.dumps([{k: row[k] for k in ("id", "name", "text", "content", "ts", "timestamp", "user")
                        if k in row} for row in data[:100]], ensure_ascii=False)


async def browser(target, action, args):
    from playwright.async_api import async_playwright
    url = urlsplit(target)
    async with async_playwright() as pw:
        system_browser = os.getenv("DGKN_CHROMIUM")
        if system_browser and not Path(system_browser).is_absolute():
            raise ValueError("DGKN_CHROMIUM muss ein absoluter Pfad sein.")
        browser = await pw.chromium.launch(executable_path=system_browser or None)
        try:
            page = await browser.new_page(viewport={"width": args.get("width", 1280), "height": 900},
                                          service_workers="block", accept_downloads=False)
            page.set_default_timeout(10000)
            await page.route_web_socket("**/*", lambda ws: ws.close())

            async def local_only(route):
                dest = urlsplit(route.request.url)
                if (dest.scheme, dest.netloc) == (url.scheme, url.netloc):
                    await route.continue_()
                else:
                    await route.abort()

            await page.route("**/*", local_only)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)[:200]))
            await page.goto(target, wait_until="domcontentloaded")
            if action == "click":
                await page.locator(args["selector"]).click()
            elif action == "fill":
                await page.locator(args["selector"]).fill(args["text"])
            result = await page.evaluate("""() => ({
              title:document.title, width:innerWidth, scrollWidth:document.documentElement.scrollWidth,
              overflow:[...document.querySelectorAll('body *')].filter(e=>{
                const r=e.getBoundingClientRect();return r.width && (r.right>innerWidth+1||r.left< -1)
              }).slice(0,20).map(e=>e.tagName+'#'+e.id),
              text:document.body.innerText.slice(0,6000)})""")
            result["errors"] = errors[:10]
            if action == "visual":
                result.pop("text")
                return result, await page.screenshot(animations="disabled", timeout=10000)
            return json.dumps(result, ensure_ascii=False)
        finally:
            await browser.close()


def bound_device(root):
    file = config.CONFIG_DIR / "boards" / (session._key(root) + ".json")
    return json.loads(file.read_text())["id"] if file.exists() else ""


def hardware(root, action, args):
    ports = {r[0]: r for r in devices._serial() if not devices.vehicle_adapter(r[1])}
    folder = config.CONFIG_DIR / "boards"
    file = folder / (session._key(root) + ".json")
    if action == "boards":
        return json.dumps([(k, v[1], v[2]) for k, v in ports.items()], ensure_ascii=False)
    if action == "bind":
        key = args["device"]
        if key not in ports:
            raise ValueError("Gerät fehlt. Erst boards abrufen.")
        folder.mkdir(parents=True, exist_ok=True)
        session._atomic(file, {"id": key})
        return f"{key} für dieses Projekt gespeichert."
    if action == "build":
        return process(root, "pio", ["run"], 180)
    key = bound_device(root)
    if key not in ports:
        raise ValueError("Projektgerät fehlt. Erst boards und bind verwenden.")
    port = ports[key][-1]
    if action == "upload":
        return process(root, "pio", ["run", "--target", "upload", "--upload-port", port], 180)
    import serial
    with serial.Serial(port, baudrate=args.get("baud", 115200), timeout=3) as stream:
        return stream.read(4096).decode("utf-8", "replace") or "Keine Ausgabe in drei Sekunden."


async def invoke(link, action, args):
    kind, target = link.service, link.target
    validate_args(kind, action, args)
    try:
        if kind == "ble":
            return await asyncio.wait_for(wireless.bluetooth(target, action), 25)
        if kind == "adb":
            return await asyncio.to_thread(wireless.android_action, link.root, target, action)
        if kind == "obd":
            return await asyncio.to_thread(obd.read, link.root, target, action, args)
        if kind in ("tv", "electronics"):
            return await asyncio.to_thread(electronics.invoke, kind, target, action, args)
        if kind == "docker":
            return await asyncio.to_thread(docker, link.root, action, args)
        if kind == "ssh":
            return await asyncio.to_thread(ssh, link.root, target, action, args)
        if kind in ("postgres", "mysql"):
            return await asyncio.to_thread(database, kind, action, args)
        if kind == "hardware":
            return await asyncio.to_thread(hardware, link.root, action, args)
        if kind == "browser":
            return await asyncio.wait_for(browser(target, action, args), 40)
        return await asyncio.wait_for(collaboration(kind, target, action, args), 25)
    except ImportError:
        raise ValueError('Dienst fehlt. Installiere ".[services]" und für den Browser playwright install chromium.') from None
    except ValueError:
        raise
    except Exception:
        raise ValueError(f"{kind}: Aufruf fehlgeschlagen. Zugang, Installation und Ziel prüfen.") from None
