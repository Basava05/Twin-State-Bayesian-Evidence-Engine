import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import chat as chat_api
from app.core.config import Settings
from app.db.models import FoodEmbedding
from app.llm import factory
from app.llm.base import LLMUnavailableError, OfflineLLMProvider
from app.services import rag_service
from app.services.food_service import FoodService


@pytest.fixture(autouse=True)
def clean_provider_cache():
    factory.get_llm_provider.cache_clear()
    yield
    factory.get_llm_provider.cache_clear()


def test_no_key_never_attempts_generation(monkeypatch):
    monkeypatch.setattr(factory, "get_settings", lambda: Settings(gemini_api_key=" "))
    provider = factory.get_llm_provider()
    assert isinstance(provider, OfflineLLMProvider)
    with pytest.raises(LLMUnavailableError):
        asyncio.run(provider.complete("Demo input"))


def test_configured_gemini_reaches_existing_sdk(monkeypatch):
    from app.llm import gemini

    model_name = "gemini-3.8-flash"
    monkeypatch.setattr(
        factory, "get_settings",
        lambda: Settings(gemini_api_key="fake-test-key", gemini_model=model_name),
    )
    configure = Mock()
    fake_response = SimpleNamespace(text='{"meals": []}', candidates=[], usage_metadata=None)
    generate = AsyncMock(return_value=fake_response)
    create_model = Mock(return_value=SimpleNamespace(generate_content_async=generate))
    monkeypatch.setattr(gemini.genai, "configure", configure)
    monkeypatch.setattr(gemini.genai, "GenerativeModel", create_model)

    provider = factory.get_llm_provider()
    assert asyncio.run(provider.extract_json("Synthetic text")) == {"meals": []}
    assert provider.model_name == model_name
    configure.assert_called_once_with(api_key="fake-test-key")
    assert create_model.call_args.kwargs["model_name"] == model_name
    generate.assert_awaited_once_with("Synthetic text")


@pytest.mark.parametrize("question", ["What about garlic?", "What does my food log say about garlic?"])
def test_chat_endpoint_uses_stored_evidence_without_a_key(monkeypatch, question):
    monkeypatch.setattr(factory, "get_settings", lambda: Settings(gemini_api_key=""))
    ingredient = SimpleNamespace(ingredient_id="garlic", ingredient_name="Garlic")
    food = SimpleNamespace(id="food-1", canonical_name="garlic", ingredients=[ingredient])
    stored_evidence = SimpleNamespace(
        exposure_count=6,
        reaction_count=1,
        no_reaction_count=5,
        avg_severity=1,
        onset_delays_minutes=[],
        last_exposure_at=None,
        last_reaction_at=None,
        co_occurring_ingredient_ids=[],
        co_occurring_ingredient_names=[],
    )
    empty_query = SimpleNamespace(to_list=AsyncMock(return_value=[]))
    empty_query.sort = empty_query.limit = lambda *_: empty_query
    empty_log = SimpleNamespace(user_id=None, logged_at=0, find=lambda *_: empty_query)
    stored_recs = Mock(return_value=SimpleNamespace(id="rec", insert=AsyncMock()))
    stored_message = Mock(return_value=SimpleNamespace(id="msg", insert=AsyncMock()))
    monkeypatch.setattr(FoodService, "resolve_food_ingredients", AsyncMock(return_value=food))
    monkeypatch.setattr(rag_service, "MealLog", empty_log)
    monkeypatch.setattr(rag_service, "SymptomLog", empty_log)
    monkeypatch.setattr(FoodEmbedding, "food_id", None, raising=False)
    monkeypatch.setattr(FoodEmbedding, "find_one", AsyncMock(return_value=None))
    monkeypatch.setattr(
        rag_service, "IngredientEvidence",
        SimpleNamespace(user_id=None, ingredient_id=None, find_one=AsyncMock(return_value=stored_evidence)),
    )
    monkeypatch.setattr(rag_service, "AIRecommendation", stored_recs)
    monkeypatch.setattr(rag_service, "ChatMessage", stored_message)
    monkeypatch.setattr(
        rag_service.RAGService, "_get_or_create_session",
        AsyncMock(return_value=SimpleNamespace(id="session-1")),
    )
    app = FastAPI()
    app.include_router(chat_api.router, prefix="/api/chat")
    app.dependency_overrides[chat_api.get_current_user] = lambda: SimpleNamespace(id="test-user")

    with TestClient(app) as client:
        response = client.post("/api/chat/", json={"message": question})

    assert response.status_code == 200
    payload = response.json()
    assert payload["recommendation_type"] == "watch"
    assert "1 reaction(s) over 6 logged exposure(s)" in payload["response"]
    assert "AI text generation is not configured" in payload["response"]
    assert stored_recs.call_args.kwargs["llm_provider"] == "offline"
    assert payload["evidence"]["evidence_records"][0]["reaction_count"] == 1
