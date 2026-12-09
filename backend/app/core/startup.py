"""Validate deployment credentials and bootstrap an explicitly configured administrator."""

from dataclasses import dataclass, field

from fastapi.concurrency import run_in_threadpool
from pydantic import EmailStr, TypeAdapter, ValidationError
from pymongo.errors import DuplicateKeyError

from app.core.config import Settings
from app.core.security import hash_password, verify_password
from app.db.models import User

# Refuse known insecure accounts left behind by a previous app version in production.
# This value is used only for validation; it is never written to an account.
_LEGACY_SEED_PASSWORD = "admin123"


@dataclass(frozen=True)
class AdminBootstrap:
    email: str
    password: str = field(repr=False)


def validate_startup_credentials(settings: Settings) -> AdminBootstrap | None:
    """Fail startup on unsafe production JWT settings or incomplete bootstrap settings."""
    if settings.is_production:
        jwt_key = settings.jwt_secret_key.strip()
        prefix = jwt_key.lower().replace("_", "-")
        placeholders = ("change-me", "changeme", "replace-me", "your-secret", "example")
        if len(jwt_key.encode("utf-8")) < 32 or prefix.startswith(placeholders):
            raise RuntimeError("Production requires a non-placeholder JWT_SECRET_KEY of at least 32 bytes.")

    email = (settings.bootstrap_admin_email or "").strip()
    password = (
        settings.bootstrap_admin_password.get_secret_value()
        if settings.bootstrap_admin_password is not None
        else ""
    )
    if not (email or password):
        return None
    if not (email and password):
        raise RuntimeError("Set both BOOTSTRAP_ADMIN_EMAIL and BOOTSTRAP_ADMIN_PASSWORD, or neither.")
    if len(password.strip()) < 12 or len(password.encode("utf-8")) > 72:
        raise RuntimeError("BOOTSTRAP_ADMIN_PASSWORD must have at least 12 characters and at most 72 bytes.")
    try:
        email = TypeAdapter(EmailStr).validate_python(email)
    except ValidationError:
        raise RuntimeError("BOOTSTRAP_ADMIN_EMAIL must be a valid email address.") from None

    return AdminBootstrap(email=email, password=password)


async def bootstrap_admin_if_needed(credentials: AdminBootstrap | None) -> bool:
    """Create the first admin once; never change an existing account's password or role."""
    if credentials is None:
        return False

    existing = await User.find_one({"email": credentials.email})
    if existing is not None:
        if not existing.is_admin:
            raise RuntimeError("The bootstrap email belongs to a non-admin account; no role was changed.")
        return False

    if await User.find_one({"is_admin": True}) is not None:
        return False

    user = User(
        email=credentials.email,
        full_name="System Admin",
        hashed_password=await run_in_threadpool(hash_password, credentials.password),
        is_admin=True,
    )
    try:
        await user.insert()
    except DuplicateKeyError:
        # Multiple workers can start at once. A matching admin means another worker finished.
        existing = await User.find_one({"email": credentials.email})
        if existing is None or not existing.is_admin:
            raise RuntimeError("Administrator bootstrap could not complete safely.") from None
        return False
    return True


async def reject_legacy_admin_passwords() -> None:
    """Block startup if a production database still contains an insecure demo admin."""
    async for admin in User.find({"is_admin": True}):
        if await run_in_threadpool(verify_password, _LEGACY_SEED_PASSWORD, admin.hashed_password):
            raise RuntimeError(
                "An administrator still has a legacy demo password. "
                "Rotate that password or remove the demo account before deploying."
            )
