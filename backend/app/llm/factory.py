"""
LLM provider registry and factory.
Import get_llm_provider() everywhere you need an LLM instance.
Use LLM_PROVIDER=gemini and set GEMINI_API_KEY to enable generation.
Without a configured provider, chat summarizes evidence without model generation.
"""
from functools import lru_cache
from app.llm.base import LLMProvider, OfflineLLMProvider
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@lru_cache(maxsize=1)
def get_llm_provider() -> LLMProvider:
    """
    Returns the active LLM provider based on LLM_PROVIDER env var.
    Cached — only one instance created per application lifecycle.
    """
    settings = get_settings()

    if settings.llm_provider == "gemini" and settings.gemini_api_key.strip():
        from app.llm.gemini import GeminiProvider
        return GeminiProvider(settings)

    reason = "missing_api_key" if settings.llm_provider == "gemini" else "unsupported_provider"
    logger.info("llm_provider_offline", provider=settings.llm_provider, reason=reason)
    return OfflineLLMProvider()
