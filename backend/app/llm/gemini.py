"""
Google Gemini Flash implementation of LLMProvider.
Uses google-generativeai SDK.
Temperature is kept low (0.1) for near-deterministic extraction outputs.
"""
from app.llm.base import LLMProvider, LLMResponse
from app.core.config import Settings
from app.core.logging import get_logger
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import google.generativeai as genai

logger = get_logger(__name__)


class GeminiProvider(LLMProvider):

    def __init__(self, settings: Settings) -> None:
        api_key = settings.gemini_api_key.strip()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set in environment variables.")
        self._model_name = settings.gemini_model
        genai.configure(api_key=api_key)
        
        self._model = genai.GenerativeModel(
            model_name=settings.gemini_model,
            generation_config=genai.GenerationConfig(
                temperature=settings.gemini_temperature,
                max_output_tokens=settings.gemini_max_tokens,
            ),
        )

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self._model_name

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    async def complete(self, prompt: str, system: str | None = None) -> LLMResponse:
        """
        Call Gemini Flash. System instruction is prepended as a separate turn
        because Gemini Flash supports system_instruction in the model config.
        """
        logger.debug("gemini_request", model=self.model_name, prompt_length=len(prompt))

        if system:
            prompt = f"System Instruction:\n{system}\n\nUser Input:\n{prompt}"

        model = self._model

        response = await model.generate_content_async(prompt)

        logger.debug(
            "gemini_response",
            model=self.model_name,
            finish_reason=str(response.candidates[0].finish_reason) if response.candidates else "unknown",
        )

        return LLMResponse(
            content=response.text,
            provider=self.provider_name,
            model=self.model_name,
            input_tokens=response.usage_metadata.prompt_token_count if response.usage_metadata else 0,
            output_tokens=response.usage_metadata.candidates_token_count if response.usage_metadata else 0,
            raw=response,
        )
