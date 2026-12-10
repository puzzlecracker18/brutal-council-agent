"""Anthropic Claude native async REST adapter with multimodal vision support."""

from __future__ import annotations

from typing import Any

import httpx

from brutal_council.models import ImagePayload
from brutal_council.providers.base import (
    LLMProvider,
    ProviderError,
    call_with_retries,
    extract_json_object,
)


class AnthropicProvider(LLMProvider):
    """Async adapter for Anthropic `/v1/messages`."""

    provider_name = "anthropic"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "claude-3-7-sonnet-latest",
        base_url: str = "https://api.anthropic.com",
        timeout_seconds: float = 45.0,
        max_retries: int = 2,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(timeout_seconds=timeout_seconds, max_retries=max_retries)
        self.api_key = api_key
        self.model_name = model
        self.base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(timeout=timeout_seconds, transport=transport)

    async def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        image: ImagePayload | None = None,
        temperature: float = 0.25,
    ) -> dict[str, Any]:
        url = f"{self.base_url}/v1/messages"
        content_blocks: list[dict[str, Any]] = []
        if image is not None:
            content_blocks.append(
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": image.mime_type,
                        "data": image.base64_data,
                    },
                }
            )
        content_blocks.append({"type": "text", "text": user_prompt})

        body: dict[str, Any] = {
            "model": self.model_name,
            "max_tokens": 2048,
            "temperature": temperature,
            "system": f"{system_prompt}\nRespond ONLY with a single valid JSON object.",
            "messages": [{"role": "user", "content": content_blocks}],
        }

        async def _send() -> dict[str, Any]:
            resp = await self._client.post(
                url,
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()
            blocks = data.get("content") or []
            text = "".join(
                str(b.get("text", "")) for b in blocks if b.get("type") == "text"
            )
            if not text:
                raise ProviderError(f"Anthropic returned empty content: {data}")
            return extract_json_object(text)

        return await call_with_retries(_send, max_retries=self.max_retries)

    async def aclose(self) -> None:
        await self._client.aclose()
