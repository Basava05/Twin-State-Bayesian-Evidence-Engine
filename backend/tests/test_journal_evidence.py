"""Evidence regression checks. Set JOURNAL_TEST_MONGO_URI for isolated API tests."""
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from urllib.parse import urlsplit
from uuid import uuid4

import pytest

from app.db.models import FoodIngredientEntry
from app.services.journal_evidence import collect_evidence, first_reactions_by_meal

NOW = datetime(2026, 1, 2, 12, tzinfo=timezone.utc)


def ingredient(name):
    return FoodIngredientEntry(ingredient_id=name, ingredient_name=name, source_dataset="synthetic")


def test_reconciliation_deduplicates_ingredient_pairs_and_meal_reactions():
    meal = SimpleNamespace(id="meal", logged_at=NOW)
    first = SimpleNamespace(
        id="s1", created_at=NOW, logged_at=NOW + timedelta(minutes=5),
        linked_meal_ids=["meal", "meal", "missing"], is_red_flag=False,
        severity=2, onset_delay_minutes=5,
    )
    second = SimpleNamespace(
        **(vars(first) | {"id": "s2", "created_at": NOW + timedelta(hours=1), "severity": 4})
    )
    flagged = SimpleNamespace(**(vars(first) | {"id": "s0", "is_red_flag": True}))
    linked = first_reactions_by_meal([meal], [second, first, flagged])
    assert linked == {"meal": first}
    entries = {"meal": [ingredient("rice"), ingredient("dal"), ingredient("rice")]}
    totals = collect_evidence([meal], entries, linked)
    assert totals["rice"].exposure_count == totals["rice"].reaction_count == 1
    assert totals["rice"].pairs == {"dal": 1}
    assert totals["dal"].pairs == {"rice": 1}
    assert totals["rice"].severity_sum == 2
    assert totals["rice"].onset_delays == [5]

    after_delete = collect_evidence([meal], entries, first_reactions_by_meal([meal], [flagged]))
    assert after_delete["rice"].exposure_count == 1
    assert after_delete["rice"].reaction_count == 0
    assert after_delete["rice"].pairs == {"dal": 1}


@pytest.fixture
def api(monkeypatch):
    uri = os.environ.get("JOURNAL_TEST_MONGO_URI")
    if not uri:
        pytest.skip("requires an isolated loopback MongoDB server")
    assert (
        urlsplit(uri).scheme == "mongodb"
        and urlsplit(uri).hostname in {"localhost", "127.0.0.1", "::1"}
        and "," not in urlsplit(uri).netloc
    ), "test MongoDB must be an isolated loopback instance"

    from fastapi.testclient import TestClient
    from pymongo import MongoClient
    from app.core.config import get_settings
    from app.db.models import Food, Provenance
    from app.main import app

    settings = get_settings()
    name = "gutdetective_journal_test_" + uuid4().hex[:16]
    monkeypatch.setattr(settings, "mongodb_url", uri)
    monkeypatch.setattr(settings, "mongodb_db_name", name)
    monkeypatch.setattr(settings, "evidence_lookback_hours", 6)

    async def seed_foods():
        for food_name, names in (("audit old", ["rice", "dal"]), ("audit new", ["new"])):
            await Food(
                canonical_name=food_name, ingredients=[ingredient(item) for item in names],
                decomposition_status="complete", provenance=Provenance(source_dataset="synthetic"),
            ).insert()

    with MongoClient(uri, serverSelectionTimeoutMS=3000) as mongo, TestClient(app) as client:
        client.portal.call(seed_foods)
        account = client.post("/api/auth/register", json={
            "email": "journal-fixture@example.com", "password": "Isolated-Fixture-Only", "full_name": "Fixture",
        })
        assert account.status_code == 201, account.text
        client.headers["Authorization"] = f"Bearer {account.json()['access_token']}"
        user = client.get("/api/users/me").json()
        yield client, mongo[name], user["id"]


def meal_data(food, when):
    return {"food_name": food, "meal_type": "lunch", "logged_at": when.isoformat()}


def symptom_data(when, **kwargs):
    return {"symptom_name": "bloating", "severity": 2, "logged_at": when.isoformat()} | kwargs


def request(client, method, path, data=None):
    response = client.request(method, f"/api/journal/{path}", json=data)
    assert response.is_success, response.text
    return response.json()


def test_journal_edits_and_deletes_reconcile_history(api):
    client, db, uid = api
    old = request(client, "POST", "meal", meal_data("audit old", NOW))["id"]
    symptom = request(client, "POST", "symptom", symptom_data(NOW + timedelta(hours=1)))["id"]
    query = {"user_id": uid, "ingredient_id": "rice"}

    record = db.ingredient_evidence.find_one(query)
    assert record["exposure_count"] == record["reaction_count"] == 1
    assert record["co_occurring_counts"] == {"dal": 1}
    assert db.symptom_logs.find_one({"_id": symptom})["auto_link_lookback_hours"] == 6

    request(client, "PUT", f"meals/{old}", meal_data("audit new", NOW))
    changed = db.meal_logs.find_one({"_id": old})
    assert changed["food_id"] == db.foods.find_one({"canonical_name": "audit new"})["_id"]
    assert db.ingredient_evidence.find_one(query) is None
    replacement = {"user_id": uid, "ingredient_id": "new"}
    assert db.ingredient_evidence.find_one(replacement)["reaction_count"] == 1

    request(client, "PUT", f"symptoms/{symptom}", symptom_data(NOW + timedelta(hours=7)))
    assert db.symptom_logs.find_one({"_id": symptom})["linked_meal_ids"] == []
    assert db.ingredient_evidence.find_one(replacement)["reaction_count"] == 0
    request(client, "PUT", f"symptoms/{symptom}", symptom_data(NOW + timedelta(hours=1)))
    assert db.ingredient_evidence.find_one(replacement)["reaction_count"] == 1

    request(client, "DELETE", f"symptoms/{symptom}")
    record = db.ingredient_evidence.find_one(replacement)
    assert record["reaction_count"] == 0 and record["no_reaction_count"] == 1
    assert not db.meal_logs.find_one({"_id": old})["has_triggered_reaction"]

    next_symptom = request(client, "POST", "symptom", symptom_data(NOW + timedelta(hours=1)))["id"]
    request(client, "DELETE", f"meals/{old}")
    assert db.symptom_logs.find_one({"_id": next_symptom})["linked_meal_ids"] == []
    assert db.ingredient_evidence.find_one(replacement) is None


def test_journal_keeps_manual_and_historical_links_on_unrelated_update(api):
    client, db, uid = api
    item = request(client, "POST", "meal", meal_data("audit old", NOW))["id"]
    when = NOW + timedelta(hours=12)
    manual = request(client, "POST", "symptom", symptom_data(when, linked_meal_ids=[item]))["id"]
    request(client, "PUT", f"symptoms/{manual}", symptom_data(when, severity=3))
    assert db.symptom_logs.find_one({"_id": manual})["linked_meal_ids"] == [item]

    from app.core.config import get_settings
    get_settings().evidence_lookback_hours = 48
    historical = request(client, "POST", "symptom", symptom_data(when))["id"]
    get_settings().evidence_lookback_hours = 6
    request(client, "PUT", f"symptoms/{historical}", symptom_data(when, severity=3))
    assert db.symptom_logs.find_one({"_id": historical})["linked_meal_ids"] == [item]
    request(client, "PUT", f"symptoms/{historical}", symptom_data(when + timedelta(hours=1)))
    data = db.symptom_logs.find_one({"_id": historical})
    assert data["auto_link_lookback_hours"] == 48 and data["linked_meal_ids"] == [item]

    legacy = request(client, "POST", "symptom", symptom_data(when, linked_meal_ids=[item]))["id"]
    db.symptom_logs.update_one({"_id": legacy}, {"$unset": {"auto_link_lookback_hours": ""}})
    request(client, "PUT", f"symptoms/{legacy}", symptom_data(when, notes="typo corrected"))
    assert db.symptom_logs.find_one({"_id": legacy})["linked_meal_ids"] == [item]

    request(client, "PUT", f"meals/{item}", meal_data("audit old", NOW - timedelta(days=3)))
    assert db.symptom_logs.find_one({"_id": historical})["linked_meal_ids"] == []
    assert db.symptom_logs.find_one({"_id": manual})["linked_meal_ids"] == [item]
