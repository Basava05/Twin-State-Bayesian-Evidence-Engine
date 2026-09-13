"""
LLM provider registry and factory.
Import get_llm_provider() everywhere you need an LLM instance.
Switching providers is a single env var change: LLM_PROVIDER=openai
"""
from functools import lru_cache
from app.llm.base import LLMProvider
from app.core.config import get_settings

settings = get_settings()


@lru_cache(maxsize=1)
def get_llm_provider() -> LLMProvider:
    """
    Returns the active LLM provider based on LLM_PROVIDER env var.
    Cached — only one instance created per application lifecycle.
    """
    provider = settings.llm_provider

    if provider == "gemini":
        from app.llm.gemini import GeminiProvider
        return GeminiProvider()

    elif provider == "openai":
        # Placeholder — implement OpenAIProvider when needed
        raise NotImplementedError(
            "OpenAI provider is not yet implemented. "
            "Set LLM_PROVIDER=gemini to use Gemini Flash."
        )

    elif provider == "anthropic":
        raise NotImplementedError("Anthropic provider is not yet implemented.")

    elif provider == "deepseek":
        raise NotImplementedError("DeepSeek provider is not yet implemented.")

    else:
        raise ValueError(f"Unknown LLM provider: {provider!r}. Valid: gemini, openai, anthropic, deepseek")
