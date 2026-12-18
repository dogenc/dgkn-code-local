"""Schlanker async Client für die Ollama-API."""
from __future__ import annotations

import json
from typing import AsyncIterator

import httpx


class OllamaError(Exception):
    pass


class Ollama:
    def __init__(self, host: str):
        self.host = host.rstrip("/")
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(None, connect=10.0))

    async def close(self) -> None:
        await self.client.aclose()

    async def list_models(self) -> list[dict]:
        try:
            r = await self.client.get(f"{self.host}/api/tags")
        except httpx.HTTPError as e:
            raise OllamaError(f"Ollama nicht erreichbar unter {self.host} ({e.__class__.__name__}). Läuft 'ollama serve'?") from e
        r.raise_for_status()
        return r.json().get("models", [])

    async def show(self, model: str) -> dict:
        r = await self.client.post(f"{self.host}/api/show", json={"model": model})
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
        keep_alive: str = "30m",
    ) -> AsyncIterator[dict]:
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
            async with self.client.stream("POST", f"{self.host}/api/chat", json=payload) as r:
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
