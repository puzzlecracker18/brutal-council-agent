"""Google Gemini native async REST adapter with multimodal vision and JSON output."""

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


class GeminiProvider(LLMProvider):
    """Async adapter for Google Gemini `generateContent` REST endpoints."""

    provider_name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-2.5-flash",
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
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
        url = f"{self.base_url}/models/{self.model_name}:generateContent"
        parts: list[dict[str, Any]] = [{"text": user_prompt}]
        if image is not None:
            parts.append(
                {
                    "inlineData": {
                        "mimeType": image.mime_type,
                        "data": image.base64_data,
                    }
                }
            )

        body: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
        }

        async def _send() -> dict[str, Any]:
            resp = await self._client.post(
                url,
                headers={
                    "x-goog-api-key": self.api_key,
                    "Content-Type": "application/json",
                },
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise ProviderError(f"Gemini returned no candidates: {data}")
            resp_parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(str(p.get("text", "")) for p in resp_parts)
            return extract_json_object(text)

        return await call_with_retries(_send, max_retries=self.max_retries)

    async def aclose(self) -> None:
        await self._client.aclose()
