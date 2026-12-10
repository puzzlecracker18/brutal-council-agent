"""Provider factory resolving credentials cleanly from explicit config or env vars."""

from __future__ import annotations

import os

from brutal_council.models import CouncilConfig
from brutal_council.providers.anthropic_provider import AnthropicProvider
from brutal_council.providers.base import LLMProvider
from brutal_council.providers.gemini import GeminiProvider
from brutal_council.providers.offline_forensic import OfflineForensicProvider
from brutal_council.providers.openai_compat import OpenAICompatProvider


def detect_available_providers() -> dict[str, bool]:
    """Inspect environment variables to report configured provider availability."""
    return {
        "gemini": bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")),
        "openai": bool(os.getenv("OPENAI_API_KEY")),
        "openrouter": bool(os.getenv("OPENROUTER_API_KEY")),
        "groq": bool(os.getenv("GROQ_API_KEY")),
        "deepseek": bool(os.getenv("DEEPSEEK_API_KEY")),
        "anthropic": bool(os.getenv("ANTHROPIC_API_KEY")),
        "offline": True,
    }


def create_provider(config: CouncilConfig) -> LLMProvider:
    """Instantiate the configured LLMProvider or auto-select the best configured backend."""
    choice = (config.provider or "auto").lower().strip()
    timeout = config.timeout_seconds
    retries = config.max_retries

    if choice == "auto":
        if config.api_key and config.base_url:
            choice = "openai"
        elif os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
            choice = "gemini"
        elif os.getenv("ANTHROPIC_API_KEY"):
            choice = "anthropic"
        elif os.getenv("OPENAI_API_KEY"):
            choice = "openai"
        elif os.getenv("OPENROUTER_API_KEY"):
            choice = "openrouter"
        elif os.getenv("GROQ_API_KEY"):
            choice = "groq"
        elif os.getenv("DEEPSEEK_API_KEY"):
            choice = "deepseek"
        else:
            choice = "offline"

    if choice == "gemini":
        key = config.api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""
        if not key:
            raise ValueError("Gemini provider selected, but GEMINI_API_KEY is not set.")
        return GeminiProvider(
            api_key=key,
            model=config.model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            base_url=config.base_url or "https://generativelanguage.googleapis.com/v1beta",
            timeout_seconds=timeout,
            max_retries=retries,
        )

    if choice == "anthropic":
        key = config.api_key or os.getenv("ANTHROPIC_API_KEY") or ""
        if not key:
            raise ValueError("Anthropic provider selected, but ANTHROPIC_API_KEY is not set.")
        return AnthropicProvider(
            api_key=key,
            model=config.model or os.getenv("ANTHROPIC_MODEL", "claude-3-7-sonnet-latest"),
            base_url=config.base_url or "https://api.anthropic.com",
            timeout_seconds=timeout,
            max_retries=retries,
        )

    if choice in {"openai", "openrouter", "groq", "deepseek", "ollama", "openai_compat"}:
        presets = {
            "openai": ("OPENAI_API_KEY", "https://api.openai.com/v1", "gpt-4o-mini"),
            "openrouter": ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1", "google/gemini-2.5-flash"),
            "groq": ("GROQ_API_KEY", "https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
            "deepseek": ("DEEPSEEK_API_KEY", "https://api.deepseek.com/v1", "deepseek-chat"),
            "ollama": ("", "http://localhost:11434/v1", "llama3.2"),
            "openai_compat": ("OPENAI_API_KEY", "https://api.openai.com/v1", "gpt-4o-mini"),
        }
        env_var, default_url, default_model = presets[choice]
        key = config.api_key or (os.getenv(env_var, "") if env_var else "")
        if env_var and choice != "ollama" and not key and not config.base_url:
            raise ValueError(f"{choice} provider selected, but {env_var} is not set.")
        return OpenAICompatProvider(
            api_key=key,
            model=config.model or default_model,
            base_url=config.base_url or default_url,
            provider_label=choice,
            timeout_seconds=timeout,
            max_retries=retries,
        )

    if choice in {"offline", "offline-forensic", "heuristic"}:
        return OfflineForensicProvider(timeout_seconds=timeout, max_retries=retries)

    raise ValueError(
        f"Unknown provider '{config.provider}'. Expected auto, gemini, openai, openrouter, groq, deepseek, anthropic, ollama, or offline."
    )
