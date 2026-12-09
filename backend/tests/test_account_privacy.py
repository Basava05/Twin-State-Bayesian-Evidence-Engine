"""Account export/deletion must include every account-owned collection."""

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from beanie import Document
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import users
from app.db import models


def test_registry_contains_all_account_owned_documents():
    owned = {
        value for value in vars(models).values()
        if isinstance(value, type)
        and issubclass(value, Document)
        and "user_id" in value.model_fields
    }
    registered = {document for _, document in users._USER_DATA_COLLECTIONS}
    assert registered == owned


def test_export_and_delete_only_authenticated_users_data(monkeypatch):
    user = SimpleNamespace(
        id="synthetic-owner",
        email="owner@example.com",
        full_name="Synthetic Owner",
        profile={},
        created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        hashed_password="must-not-be-in-export",
        delete=AsyncMock(),
    )
    collection_mocks = {}
    for key, document in users._USER_DATA_COLLECTIONS:
        row = SimpleNamespace(model_dump=Mock(return_value={"user_id": user.id, "kind": key}))
        query = SimpleNamespace(to_list=AsyncMock(return_value=[row]), delete=AsyncMock())
        find = Mock(return_value=query)
        monkeypatch.setattr(document, "find", find)
        collection_mocks[key] = (find, query, row)
    for shared in (models.Food, models.Ingredient, models.FoodEmbedding):
        monkeypatch.setattr(shared, "find", Mock(side_effect=AssertionError("Shared catalogs must not be touched")))

    app = FastAPI()
    app.include_router(users.router, prefix="/api/users")
    app.dependency_overrides[users.get_current_user] = lambda: user
    with TestClient(app) as client:
        export = client.get("/api/users/export")
        assert export.status_code == 200
        assert export.headers["cache-control"] == "no-store"
        assert "hashed_password" not in export.text
        payload = export.json()
        assert payload["user_profile"]["id"] == user.id
        for key, (find, query, row) in collection_mocks.items():
            find.assert_called_once_with({"user_id": user.id})
            query.to_list.assert_awaited_once()
            row.model_dump.assert_called_once_with(mode="json")
            assert payload[key] == [{"user_id": user.id, "kind": key}]
            find.reset_mock()

        delete = client.delete("/api/users/delete-account")
        assert delete.status_code == 200
        for find, query, _ in collection_mocks.values():
            find.assert_called_once_with({"user_id": user.id})
            query.delete.assert_awaited_once()
    user.delete.assert_awaited_once()
