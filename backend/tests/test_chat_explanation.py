import asyncio
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.services.chat_explanation import explain_chat_evidence


def test_grounded_chat_uses_existing_provider_and_preserves_evidence():
    evidence = {
        "recommendation_type": "watch",
        "evidence_records": [{"ingredient_name": "garlic", "exposure_count": 6}],
        "co_occurrence_warnings": ["Garlic often appears with onion."],
    }
    before = deepcopy(evidence)
    provider = SimpleNamespace(complete=AsyncMock(return_value=SimpleNamespace(content="Grounded answer")))
    result = asyncio.run(
        explain_chat_evidence(
            message="What about garlic {and onion}?",
            evidence=evidence,
            food_names="garlic",
            provider=provider,
        )
    )

    assert result == "Grounded answer"
    assert evidence == before
    provider.complete.assert_awaited_once()
    args, kwargs = provider.complete.await_args
    assert "What about garlic {and onion}?" in args[0]
    assert '"exposure_count": 6' in args[0]
    assert evidence["co_occurrence_warnings"][0] in args[0]
    assert kwargs["system"]


@pytest.mark.parametrize("records", [[], [{"ingredient_name": "garlic", "exposure_count": 1, "reaction_count": 0}]])
def test_insufficient_evidence_does_not_call_provider(records):
    evidence = {"recommendation_type": "insufficient_data", "evidence_records": records}
    provider = SimpleNamespace(complete=AsyncMock())

    result = asyncio.run(
        explain_chat_evidence(message="Is it safe?", evidence=evidence, food_names="garlic", provider=provider)
    )

    assert "Status: insufficient data" in result
    provider.complete.assert_not_awaited()


@pytest.mark.parametrize("provider_fails", [True, False], ids=["error", "blank"])
def test_provider_error_or_blank_returns_deterministic_evidence(provider_fails):
    evidence = {
        "recommendation_type": "watch",
        "evidence_records": [
            {
                "ingredient_name": "garlic",
                "exposure_count": 6,
                "reaction_count": 3,
                "reaction_rate_posterior_mean": 0.5,
                "credible_interval_95": {"lower": 0.2, "upper": 0.8},
                "is_meaningful": True,
            }
        ],
        "limitations": ["Sparse logs."],
        "co_occurrence_warnings": ["Garlic often appears with onion."],
    }
    before = deepcopy(evidence)
    complete = AsyncMock(
        side_effect=RuntimeError("offline") if provider_fails else None,
        return_value=SimpleNamespace(content=" \n"),
    )

    result = asyncio.run(
        explain_chat_evidence(
            message="What about garlic?",
            evidence=evidence,
            food_names="garlic",
            provider=SimpleNamespace(complete=complete),
        )
    )

    complete.assert_awaited_once()
    assert "garlic: 3 reaction(s) over 6 logged exposure(s); estimated reaction probability 50.0% (95% credible interval: 20.0%–80.0%)" in result
    assert "Sparse logs." in result
    assert "Garlic often appears with onion." in result
    assert evidence == before


@pytest.mark.parametrize("exposures, expected_status", [(1, "insufficient_data"), (6, "safe")])
def test_chat_endpoint_uses_graph_and_persists_evidence(monkeypatch, exposures, expected_status):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api import chat as chat_api
    from app.db.models import FoodEmbedding
    from app.services import rag_service
    from app.services.food_service import FoodService

    provider = SimpleNamespace(
        extract_json=AsyncMock(return_value={"meals": [{"food_name": "garlic"}]}),
        complete=AsyncMock(return_value=SimpleNamespace(content="Grounded answer")),
        provider_name="test",
        model_name="fake",
    )
    ingredient = SimpleNamespace(ingredient_id="garlic", ingredient_name="Garlic")
    food = SimpleNamespace(id="food-1", canonical_name="garlic", ingredients=[ingredient])
    stored_evidence = SimpleNamespace(
        exposure_count=exposures,
        reaction_count=0,
        no_reaction_count=exposures,
        avg_severity=0,
        onset_delays_minutes=[],
        last_exposure_at=None,
        last_reaction_at=None,
        co_occurring_ingredient_ids=[],
        co_occurring_ingredient_names=[],
    )

    empty_query = SimpleNamespace(to_list=AsyncMock(return_value=[]))
    empty_query.sort = lambda *_: empty_query
    empty_query.limit = lambda *_: empty_query
    empty_log = SimpleNamespace(user_id=None, logged_at=0, find=lambda *_: empty_query)

    writes = []

    def stored_document(**kwargs):
        document = SimpleNamespace(id=f"doc-{len(writes) + 1}", **kwargs)

        async def insert():
            writes.append(document)

        document.insert = insert
        return document

    monkeypatch.setattr(rag_service, "get_llm_provider", lambda: provider)
    monkeypatch.setattr(FoodService, "resolve_food_ingredients", AsyncMock(return_value=food))
    monkeypatch.setattr(rag_service, "MealLog", empty_log)
    monkeypatch.setattr(rag_service, "SymptomLog", empty_log)
    monkeypatch.setattr(FoodEmbedding, "food_id", None, raising=False)
    monkeypatch.setattr(FoodEmbedding, "find_one", AsyncMock(return_value=None))
    monkeypatch.setattr(
        rag_service,
        "IngredientEvidence",
        SimpleNamespace(user_id=None, ingredient_id=None, find_one=AsyncMock(return_value=stored_evidence)),
    )
    monkeypatch.setattr(rag_service, "AIRecommendation", stored_document)
    monkeypatch.setattr(rag_service, "ChatMessage", stored_document)
    monkeypatch.setattr(
        rag_service.RAGService,
        "_get_or_create_session",
        AsyncMock(return_value=SimpleNamespace(id="session-1")),
    )
    app = FastAPI()
    app.include_router(chat_api.router, prefix="/api/chat")
    app.dependency_overrides[chat_api.get_current_user] = lambda: SimpleNamespace(id="test-user")

    with TestClient(app) as client:
        response = client.post("/api/chat/", json={"message": "What about garlic?"})

    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {"session_id", "message_id", "recommendation_type", "response", "evidence"}
    assert payload["recommendation_type"] == expected_status
    assert payload["evidence"]["evidence_records"][0]["exposure_count"] == exposures
    assert payload["evidence"] == writes[0].evidence_snapshot == writes[2].evidence
    assert payload["response"] == writes[0].recommendation_text == writes[2].content
    if expected_status == "insufficient_data":
        provider.complete.assert_not_awaited()
        assert "Status: insufficient data" in payload["response"]
    else:
        provider.complete.assert_awaited_once()
        assert payload["response"] == "Grounded answer"
