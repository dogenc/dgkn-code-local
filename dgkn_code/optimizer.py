"""Bound model discovery, preflight capacities and keep explicit user selections."""

import asyncio
import psutil
from . import fleet


async def choose(client, models, mode, budget=None):
    if not fleet.local(client.host):
        raise ValueError("Auto requires local Ollama")
    if budget is None:
        budget = int(psutil.virtual_memory().available * 0.75)
    try:
        resident = {row["name"] for row in await asyncio.wait_for(client.ps(), 4)}
    except (OSError, ValueError, asyncio.TimeoutError):
        resident = set()
    limit = asyncio.Semaphore(4)

    async def probe(row):
        name = row["name"]
        size = int(row.get("size") or 0)
        if name.lower().endswith((":cloud", "-cloud")) or (
            name not in resident and size > budget
        ):
            return None
        async with limit:
            try:
                info = await asyncio.wait_for(client.model_info(name), 5)
            except Exception:
                return None
        caps = set(info.get("capabilities") or ())
        meta = info["show"]
        if (
            meta.get("remote_host")
            or meta.get("remote_model")
            or not caps.intersection({"completion", "tools"})
        ):
            return None
        if mode == "agent" and "tools" not in caps:
            return None
        if mode == "vision" and "vision" not in caps:
            return None
        ctx = info.get("context_length") or 0
        if ctx and ctx < 2048:
            return None
        score = 4 * (name in resident) + 2 * ("tools" in caps)
        if mode in ("agent", "review", "draft", "patch", "code"):
            score += 5 * ("code" in name.lower())
        if mode == "plan":
            score += 5 * ("thinking" in caps)
        return score, min(ctx, 32768), -size, name, info

    results = await asyncio.gather(*(probe(row) for row in models[:32]))
    choices = [r for r in results if r]
    if not choices:
        raise ValueError("No compatible local model in memory budget · /models")
    best = max(choices, key=lambda row: row[:4])
    return best[-2:]
