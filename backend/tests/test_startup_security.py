"""Local development remains easy; unsafe production startup fails closed."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from fastapi.testclient import TestClient
import pytest

from app import main
from app.core import startup
from app.core.config import Settings


def settings(**opts):
    return Settings(
        _env_file=None,
        **opts,
    )


@pytest.mark.parametrize("secret", ["change-me", "change-me-" + "x" * 50, "short"])
def test_production_rejects_default_or_short_jwt_secret(secret):
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        startup.validate_startup_credentials(settings(app_env="production", jwt_secret_key=secret))


def test_bootstrap_requires_opt_in_and_named_account(monkeypatch):
    no_lookup = AsyncMock(side_effect=AssertionError("No admin lookup in unconfigured dev"))
    monkeypatch.setattr(startup.User, "find_one", no_lookup)
    assert startup.validate_startup_credentials(settings(app_env="development")) is None
    assert asyncio.run(startup.bootstrap_admin_if_needed(None)) is False

    with pytest.raises(RuntimeError, match="Set both"):
        startup.validate_startup_credentials(settings(bootstrap_admin_email="new-admin@example.com"))
    with pytest.raises(RuntimeError, match="at least 12"):
        startup.validate_startup_credentials(settings(
            bootstrap_admin_email="new-admin@example.com",
            bootstrap_admin_password="short",
        ))


def test_explicit_bootstrap_creates_first_admin_but_never_promotes(monkeypatch):
    credentials = startup.validate_startup_credentials(settings(
        bootstrap_admin_email="new-admin@example.com",
        bootstrap_admin_password="test secret: long example",
    ))
    assert credentials is not None
    assert credentials.password not in repr(credentials)

    record = SimpleNamespace(insert=AsyncMock())
    constructor = Mock(return_value=record)
    lookup = AsyncMock(side_effect=[None, None, SimpleNamespace(is_admin=True)])
    constructor.find_one = lookup
    monkeypatch.setattr(startup, "User", constructor)
    monkeypatch.setattr(startup, "hash_password", lambda secret: "hash:" + secret)

    assert asyncio.run(startup.bootstrap_admin_if_needed(credentials)) is True
    assert asyncio.run(startup.bootstrap_admin_if_needed(credentials)) is False
    record.insert.assert_awaited_once()
    constructor.assert_called_once_with(
        email=credentials.email,
        full_name="System Admin",
        hashed_password="hash:" + credentials.password,
        is_admin=True,
    )

    constructor.find_one = AsyncMock(return_value=SimpleNamespace(is_admin=False))
    with pytest.raises(RuntimeError, match="non-admin account"):
        asyncio.run(startup.bootstrap_admin_if_needed(credentials))
    record.insert.assert_awaited_once()


def test_production_fails_before_opening_database_with_placeholder(monkeypatch):
    monkeypatch.setattr(main, "settings", settings(app_env="production", jwt_secret_key="change-me"))
    init = AsyncMock()
    monkeypatch.setattr(main, "init_db", init)
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        with TestClient(main.app):
            pytest.fail("App must not start with an unsafe JWT secret")
    init.assert_not_awaited()


def test_legacy_admin_does_not_pass_production_startup(monkeypatch):
    monkeypatch.setattr(main, "settings", settings(
        app_env="production",
        jwt_secret_key="a private sample secret unrelated to app data",
    ))
    init = AsyncMock()
    close = AsyncMock()
    monkeypatch.setattr(main, "init_db", init)
    monkeypatch.setattr(main, "close_db", close)

    async def rows():
        yield SimpleNamespace(hashed_password="legacy-fixture-hash")

    monkeypatch.setattr(startup.User, "find", Mock(return_value=rows()))
    monkeypatch.setattr(startup, "verify_password", Mock(return_value=True))
    with pytest.raises(RuntimeError, match="legacy demo password"):
        with TestClient(main.app):
            pytest.fail("App must not start with an insecure legacy admin")
    init.assert_awaited_once()
    close.assert_awaited_once()
