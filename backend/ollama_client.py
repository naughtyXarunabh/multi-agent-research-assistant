from __future__ import annotations

import json
from typing import AsyncGenerator, Optional

from httpx import AsyncClient, Timeout
from loguru import logger

from backend.config import get_settings

settings = get_settings()


class OllamaClient:
    def __init__(self, base_url: str | None = None):
        self._base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self._client = AsyncClient(timeout=Timeout(300.0))

    async def list_models(self) -> list[dict]:
        resp = await self._client.get(f"{self._base_url}/api/tags")
        resp.raise_for_status()
        data = resp.json()
        return data.get("models", [])

    async def chat_stream(
        self,
        model: str,
        messages: list[dict],
        temperature: float | None = None,
        max_tokens: int | None = None,
        system: str | None = None,
    ) -> AsyncGenerator[str, None]:
        msgs = list(messages)
        if system:
            msgs.insert(0, {"role": "system", "content": system})

        body = {
            "model": model or settings.default_model,
            "messages": msgs,
            "stream": True,
            "options": {
                "temperature": temperature if temperature is not None else settings.temperature,
                "num_predict": max_tokens if max_tokens is not None else settings.max_tokens,
            },
        }

        async with self._client.stream("POST", f"{self._base_url}/api/chat", json=body, timeout=None) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.strip():
                    continue
                try:
                    chunk = json.loads(line)
                except json.JSONDecodeError:
                    continue
                delta = chunk.get("message", {}).get("content", "")
                if delta:
                    yield delta
                if chunk.get("done"):
                    meta = {k: chunk[k] for k in ("eval_count", "eval_duration", "total_duration") if k in chunk}
                yield f"\n<|METADATA|>{json.dumps(meta)}"

    async def chat(
        self,
        model: str,
        messages: list[dict],
        temperature: float | None = None,
        max_tokens: int | None = None,
        system: str | None = None,
    ) -> str:
        full = ""
        async for chunk in self.chat_stream(model, messages, temperature, max_tokens, system):
            if chunk.startswith("\n<|METADATA|>"):
                break
            full += chunk
        return full

    async def embed(self, model: str | None, texts: list[str]) -> list[list[float]]:
        resp = await self._client.post(
            f"{self._base_url}/api/embed",
            json={"model": model or settings.embed_model, "input": texts},
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("embeddings", [])

    async def health(self) -> bool:
        try:
            resp = await self._client.get(f"{self._base_url}/api/tags", timeout=Timeout(5.0))
            return resp.status_code == 200
        except Exception:
            return False


ollama = OllamaClient()
