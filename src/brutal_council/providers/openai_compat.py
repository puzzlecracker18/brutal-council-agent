"""OpenAI-compatible async adapter (OpenAI, OpenRouter, Groq, DeepSeek, Ollama)."""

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


class OpenAICompatProvider(LLMProvider):
    """Async adapter for `/v1/chat/completions` endpoints."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gpt-4o-mini",
        base_url: str = "https://api.openai.com/v1",
        provider_label: str = "openai",
        timeout_seconds: float = 45.0,
        max_retries: int = 2,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(timeout_seconds=timeout_seconds, max_retries=max_retries)
        self.api_key = api_key
        self.model_name = model
        self.provider_name = provider_label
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
        url = f"{self.base_url}/chat/completions"
        if image is not None:
            user_content: Any = [
                {"type": "text", "text": user_prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{image.mime_type};base64,{image.base64_data}"},
                },
            ]
        else:
            user_content = user_prompt

        body: dict[str, Any] = {
            "model": self.model_name,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
        }

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        async def _send() -> dict[str, Any]:
            resp = await self._client.post(url, headers=headers, json=body)
            if resp.status_code == 400 and "response_format" in resp.text:
                # Some self-hosted OpenAI-compatible servers reject response_format
                fallback_body = {k: v for k, v in body.items() if k != "response_format"}
                resp = await self._client.post(url, headers=headers, json=fallback_body)
            resp.raise_for_status()
            data = resp.json()
            choices = data.get("choices") or []
            if not choices:
                raise ProviderError(f"{self.provider_name} returned no choices: {data}")
            msg = choices[0].get("message", {}).get("content", "")
            return extract_json_object(str(msg))

        return await call_with_retries(_send, max_retries=self.max_retries)

    async def aclose(self) -> None:
        await self._client.aclose()
