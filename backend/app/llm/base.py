"""
LLM Provider abstraction layer.

The application never calls Gemini, OpenAI, or Claude directly.
It always calls LLMProvider.complete() or LLMProvider.extract_json().

To add a new provider:
1. Subclass LLMProvider
2. Implement complete() and extract_json()
3. Add to the registry in get_llm_provider()

The backend is responsible for ALL deterministic logic.
The LLM is responsible ONLY for:
- Natural language understanding
- Structured extraction
- Explanation generation
- JSON formatting of LLM-determined content

Never move evidence calculation, RAG retrieval, or recommendation logic into the LLM.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any
import json

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class LLMResponse:
    """Standardised response from any LLM provider."""
    content: str
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    raw: Any = None  # original provider response, for debugging


class LLMProvider(ABC):
    """Abstract base class for all LLM providers."""

    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @property
    @abstractmethod
    def model_name(self) -> str: ...

    @abstractmethod
    async def complete(self, prompt: str, system: str | None = None) -> LLMResponse:
        """
        Send a prompt and return a text response.
        Args:
            prompt: The user/human turn content.
            system: Optional system instruction.
        """
        ...

    async def extract_json(self, prompt: str, system: str | None = None) -> dict:
        """
        Send a prompt that is expected to return a JSON object.
        Parses the response and returns a dict.
        Raises ValueError if the response is not valid JSON.
        """
        response = await self.complete(prompt, system)
        content = response.content.strip()

        # Strip markdown code fences if present (some models add them)
        if content.startswith("```"):
            lines = content.split("\n")
            # Remove first line (```json or ```) and last line (```)
            content = "\n".join(lines[1:-1]).strip()

        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            logger.error(
                "llm_json_parse_failed",
                provider=self.provider_name,
                model=self.model_name,
                error=str(e),
                content_preview=content[:200],
            )
            raise ValueError(f"LLM returned invalid JSON: {e}") from e
