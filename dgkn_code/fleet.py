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
    identity = pins().get(model) or owner._digests.get(model)
    if not identity and isinstance(results[0], dict) and results[0].get(model):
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


def pins():
    import json
    import re

    try:
        values = json.loads(os.getenv("DGKN_MODEL_PINS", "{}"))
        if not isinstance(values, dict) or not all(
            isinstance(d, str) and re.fullmatch(r"[a-f0-9]{64}", d)
            for d in values.values()
        ):
            raise ValueError
        return values
    except ValueError as exc:
        raise OllamaError(
            "DGKN_MODEL_PINS requires a JSON object with SHA-256 digests"
        ) from exc


async def discover(owner):
    """Cold start via a replica requires a previously pinned, exact model identity."""
    nodes = hosts(owner.host)
    expected = pins()

    async def read(url):
        response = await owner.client.get(url + "/api/tags", timeout=5)
        response.raise_for_status()
        return response.json()["models"]

    responses = await asyncio.gather(*(read(n) for n in nodes), return_exceptions=True)
    master = responses[0]
    identities = dict(owner._digests)
    if isinstance(master, list):
        identities = {row["name"]: row.get("digest") for row in master}
    elif (
        isinstance(master, httpx.HTTPStatusError) and master.response.status_code < 500
    ):
        raise master
    identities.update(expected)
    selected = {}
    sources = {}
    for url, rows in zip(nodes, responses):
        if not isinstance(rows, list):
            continue
        for row in rows:
            name = row["name"]
            if url != owner.host and (
                not identities.get(name) or name.endswith((":cloud", "-cloud"))
            ):
                continue
            if row.get("digest") != identities.get(name):
                continue
            selected.setdefault(name, row)
            sources.setdefault(name, []).append(url)
    if not selected and not isinstance(master, list):
        raise OllamaError("Primary offline and no replica matches a known digest")
    owner._digests = identities
    owner._sources = sources
    return list(selected.values())


async def metadata(owner, model):
    for url in owner._sources.get(model, []):
        try:
            r = await owner.client.post(
                url + "/api/show", json={"model": model}, timeout=10
            )
            if 400 <= r.status_code < 500:
                raise OllamaError(r.text)
            r.raise_for_status()
            info = r.json()
            if url != owner.host and (
                info.get("remote_host") or info.get("remote_model")
            ):
                continue
            return info
        except httpx.HTTPError:
            continue
    raise OllamaError("No matching replica with local model metadata")
