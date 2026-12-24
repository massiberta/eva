from typing import cast

from eva.core.config import settings
from eva.llm.base import LLMProvider


def get_llm_provider() -> LLMProvider:
    provider = settings.llm_provider.lower()
    if provider == "gemini":
        from eva.llm.gemini import GeminiProvider

        return GeminiProvider(api_key=settings.gemini_api_key, model=settings.gemini_model)
    if provider == "claude":
        from eva.llm.claude import ClaudeProvider

        return cast(
            LLMProvider,
            ClaudeProvider(api_key=settings.anthropic_api_key, model=settings.anthropic_model),
        )
    if provider == "ollama":
        from eva.llm.ollama import OllamaProvider

        return cast(
            LLMProvider,
            OllamaProvider(base_url=settings.ollama_base_url, model=settings.ollama_model),
        )
    raise ValueError(f"Provider LLM non supportato: {provider}")
