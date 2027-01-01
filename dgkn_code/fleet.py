"""Opt-in local replicas. Never replay a partially delivered completion."""

from __future__ import annotations

import asyncio
import os
import time
from urllib.parse import urlsplit
from collections import Counter

import httpx

from .ollama_client import OllamaError

loads = Counter()
served = Counter()
cooldown = {}


def local(url):
    p = urlsplit(url)
    return (
        p.scheme == "http"
        and p.hostname in {"127.0.0.1", "localhost", "::1"}
        and not (p.username or p.password or p.query or p.fragment or p.path.strip("/"))
        and p.port
    )


def hosts(primary):
    raw = os.getenv("DGKN_REPLICAS", "")
    if not raw or not local(primary):
        return [primary]
    urls = list(
        dict.fromkeys([primary] + [s.strip().rstrip("/") for s in raw.split(",")])
    )
    if len(urls) > 8 or not all(local(s) for s in urls):
        raise OllamaError(
            "DGKN_REPLICAS requires up to eight local Ollama HTTP endpoints with ports."
        )
    return urls


async def inventory(client, url):
    response = await client.get(url + "/api/tags", timeout=4)
    response.raise_for_status()
    return {m["name"]: m.get("digest") for m in response.json()["models"]}


async def dispatch(owner, model, args):
    nodes = hosts(owner.host)
    if len(nodes) == 1 or model.lower().endswith((":cloud", "-cloud")):
        stream = owner._chat(owner.host, model, *args)
        try:
            async for part in stream:
                yield part
        finally:
            await stream.aclose()
        return
    results = await asyncio.gather(
        *(inventory(owner.client, u) for u in nodes), return_exceptions=True
    )
    identity = owner._digests.get(model)
    if isinstance(results[0], dict) and results[0].get(model):
        identity = results[0][model]
        owner._digests[model] = identity
    if not identity:
        raise OllamaError("No verified primary model digest for failover.")
    candidates = [
        url
        for url, models in zip(nodes, results)
        if isinstance(models, dict) and models.get(model) == identity
    ]
    for url in sorted(
        candidates,
        key=lambda u: (cooldown.get(u, 0) > time.monotonic(), loads[u], served[u]),
    ):
        sent = False
        loads[url] += 1
        served[url] += 1
        try:
            stream = owner._chat(url, model, *args)
            try:
                first = await asyncio.wait_for(anext(stream), 120)
                sent = True
                final = first.get("done")
                yield first
                async for part in stream:
                    final = part.get("done")
                    yield part
                if not final:
                    raise OllamaError("Incomplete response")
                return
            finally:
                await stream.aclose()
        except (
            OllamaError,
            asyncio.TimeoutError,
            httpx.HTTPError,
            StopAsyncIteration,
        ) as exc:
            if sent:
                raise
            cooldown[url] = time.monotonic() + 30
            if isinstance(exc, OllamaError) and str(exc).startswith("HTTP 4"):
                raise
        finally:
            loads[url] -= 1
    raise OllamaError("No available local replica with matching model digest.")
