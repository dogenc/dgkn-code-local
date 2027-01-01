"""Schlanker async Client für die Ollama-API."""
from __future__ import annotations

import json
from urllib.parse import urlsplit
from typing import AsyncIterator

import httpx


class OllamaError(Exception):
    pass


class Ollama:
    def __init__(self, host: str):
        self.host = host.rstrip("/")
        self._digests = {}
        self._sources = {}
        self.compat = self.host.endswith("/v1")
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(None, connect=10.0), trust_env=False)

    async def compatible(self, path, body=None):
        if urlsplit(self.host).hostname not in ("localhost", "127.0.0.1", "::1"):
            raise OllamaError("Kompatible lokale Server nur über Loopback.")
        try:
            url = self.host + "/" + path
            response = await (self.client.get(url, timeout=15) if body is None else
                              self.client.post(url, json=body, timeout=300))
            response.raise_for_status()
            return response.json()
        except (ValueError, httpx.HTTPError) as exc:
            raise OllamaError("Lokale /v1-API nicht verfügbar oder ungültig.") from exc

    async def close(self) -> None:
        await self.client.aclose()

    async def list_models(self) -> list[dict]:
        if self.compat:
            return [{"name": item["id"], "size": 0} for item in (await self.compatible("models")).get("data", [])
                    if isinstance(item, dict) and isinstance(item.get("id"), str)]
        from . import fleet
        if len(fleet.hosts(self.host)) > 1:
            return await fleet.discover(self)
        try:
            r = await self.client.get(f"{self.host}/api/tags", timeout=15)
        except httpx.HTTPError as e:
            raise OllamaError(f"Ollama nicht erreichbar unter {self.host} ({e.__class__.__name__}). Läuft 'ollama serve'?") from e
        r.raise_for_status()
        rows = r.json().get("models", [])
        self._digests = {row["name"]: row["digest"] for row in rows if row.get("digest") and row.get("name")}
        return rows

    async def show(self, model: str) -> dict:
        if self.compat:
            return {"capabilities": ["completion"], "details": {}, "model_info": {}}
        if self._sources:
            from . import fleet
            return await fleet.metadata(self, model)
        r = await self.client.post(f"{self.host}/api/show", json={"model": model}, timeout=15)
        if r.status_code != 200:
            raise OllamaError(r.text)
        return r.json()

    async def model_info(self, model: str) -> dict:
        """Fähigkeiten + maximaler Kontext eines Modells."""
        d = await self.show(model)
        ctx = 0
        for k, v in (d.get("model_info") or {}).items():
            if k.endswith(".context_length"):
                ctx = int(v)
        return {
            "capabilities": d.get("capabilities") or [],
            "context_length": ctx,
            "details": d.get("details") or {},
            "show": d,
        }

    async def ps(self) -> list[dict]:
        """Aktuell geladene Modelle inkl. echtem VRAM-Verbrauch."""
        if self.compat:
            return []
        try:
            r = await self.client.get(f"{self.host}/api/ps", timeout=5)
            return r.json().get("models", []) if r.status_code == 200 else []
        except (httpx.HTTPError, ValueError):
            return []

    async def chat_stream(
        self,
        model: str,
        messages: list[dict],
        tools: list[dict] | None,
        options: dict,
        think: bool | None,
        keep_alive: str | int = "30m",
    ) -> AsyncIterator[dict]:
        from . import fleet
        stream = fleet.dispatch(self, model, (messages, tools, options, think, keep_alive))
        try:
            async for chunk in stream:
                yield chunk
        finally:
            await stream.aclose()

    async def _chat(self, endpoint, model, messages, tools, options, think, keep_alive):
        if self.compat:
            if tools or any(m.get("images") for m in messages):
                raise OllamaError("Die lokale /v1-Schnittstelle unterstützt hier nur Text.")
            body = {"model": model, "messages": [{"role": m["role"], "content": m.get("content", "")}
                    for m in messages], "temperature": options.get("temperature", .2), "stream": False}
            data = await self.compatible("chat/completions", body)
            try:
                choice = data["choices"][0]
                msg = choice["message"]
                if msg.get("tool_calls") or not isinstance(msg.get("content"), str):
                    raise OllamaError("Keine reine Textantwort.")
                usage = data.get("usage") or {}
                yield {"message": msg, "done": True, "done_reason": choice.get("finish_reason"),
                       "prompt_eval_count": usage.get("prompt_tokens", 0),
                       "eval_count": usage.get("completion_tokens", 0)}
            except (TypeError, KeyError, IndexError, AttributeError) as exc:
                raise OllamaError("Ungültige lokale Modellantwort.") from exc
            return
        payload: dict = {
            "model": model,
            "messages": messages,
            "stream": True,
            "options": options,
            "keep_alive": keep_alive,
        }
        if tools:
            payload["tools"] = tools
        if think is not None:
            payload["think"] = think
        try:
            async with self.client.stream("POST", f"{endpoint}/api/chat", json=payload) as r:
                if r.status_code != 200:
                    body = (await r.aread()).decode("utf-8", "replace")
                    try:
                        body = json.loads(body).get("error", body)
                    except ValueError:
                        pass
                    raise OllamaError(f"HTTP {r.status_code}: {body}")
                async for line in r.aiter_lines():
                    if not line.strip():
                        continue
                    chunk = json.loads(line)
                    if "error" in chunk:
                        raise OllamaError(chunk["error"])
                    yield chunk
        except httpx.HTTPError as e:
            raise OllamaError(f"Verbindung zu Ollama verloren: {e}") from e
