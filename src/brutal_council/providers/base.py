"""Abstract LLM provider contract, retry mechanics, and strict JSON extraction."""

from __future__ import annotations

import asyncio
import json
import random
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from brutal_council.models import ImagePayload

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class ProviderError(RuntimeError):
    """Raised when an upstream LLM provider fails permanently or returns invalid JSON."""


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """
    Parse a JSON object cleanly even if wrapped in markdown code fences or prose.
    Raises ProviderError if no valid JSON dict can be decoded.
    """
    cleaned = raw_text.strip()
    if not cleaned:
        raise ProviderError("Provider returned empty response instead of JSON.")

    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    if start != -1:
        depth = 0
        in_str = False
        escape = False
        for idx in range(start, len(cleaned)):
            ch = cleaned[idx]
            if escape:
                escape = False
                continue
            if ch == "\\":
                escape = True
                continue
            if ch == '"':
                in_str = not in_str
                continue
            if in_str:
                continue
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    candidate = cleaned[start : idx + 1]
                    try:
                        parsed = json.loads(candidate)
                        if isinstance(parsed, dict):
                            return parsed
                    except json.JSONDecodeError:
                        break

    raise ProviderError(f"Could not extract JSON object from model output: {cleaned[:240]!r}")


async def call_with_retries(
    fn: Callable[[], Awaitable[dict[str, Any]]],
    *,
    max_retries: int = 2,
    base_delay: float = 0.75,
) -> dict[str, Any]:
    """Execute an async provider call with jittered exponential backoff on transient failures."""
    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return await fn()
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status not in RETRYABLE_STATUS_CODES or attempt == max_retries:
                raise ProviderError(
                    f"HTTP {status} from provider: {exc.response.text[:300]}"
                ) from exc
            last_exc = exc
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            if attempt == max_retries:
                raise ProviderError(f"Network error contacting provider: {exc}") from exc
            last_exc = exc

        sleep_for = base_delay * (2**attempt) + random.uniform(0.05, 0.35)
        await asyncio.sleep(sleep_for)

    raise ProviderError(f"Exhausted retries: {last_exc}")


class LLMProvider(ABC):
    """Unified async provider contract consumed by BrutalCouncilAgent."""

    provider_name: str
    model_name: str

    def __init__(self, timeout_seconds: float = 45.0, max_retries: int = 2) -> None:
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries

    @abstractmethod
    async def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        image: ImagePayload | None = None,
        temperature: float = 0.25,
    ) -> dict[str, Any]:
        """Execute a completion constrained to return a JSON dictionary."""

    async def aclose(self) -> None:
        """Release any underlying HTTP pools."""
        return None
