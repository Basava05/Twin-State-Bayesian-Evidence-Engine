"""
MongoDB connection using Motor (async driver) + Beanie (ODM).

Local dev:  mongodb://localhost:27017   (no auth needed)
Production: mongodb+srv://...           (Atlas connection string from env)

Switching between them = change MONGODB_URL in .env — zero code change.
"""
from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()

# Module-level client (created once at startup)
_client: AsyncIOMotorClient | None = None


def get_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        raise RuntimeError("MongoDB client not initialised. Call init_db() at startup.")
    return _client


async def init_db() -> None:
    """
    Called once at FastAPI startup (via lifespan).
    Initialises Motor client + Beanie ODM with all document models.
    """
    global _client
    from app.db.models import (
        User, Ingredient, Food,
        FoodEmbedding, MealLog, SymptomLog,
        ContextLog, MedicineLog, IngredientEvidence,
        AIRecommendation, ChatSession, ChatMessage,
        SleepLog, StressLog, WaterLog, ExerciseLog,
    )

    logger.info("mongodb_connecting", url=settings.mongodb_url.split("@")[-1])  # hide credentials

    _client = AsyncIOMotorClient(settings.mongodb_url)
    db = _client[settings.mongodb_db_name]

    await init_beanie(
        database=db,
        document_models=[
            User, Ingredient, Food,
            FoodEmbedding, MealLog, SymptomLog,
            ContextLog, MedicineLog, IngredientEvidence,
            AIRecommendation, ChatSession, ChatMessage,
            SleepLog, StressLog, WaterLog, ExerciseLog,
        ],
    )

    logger.info("mongodb_connected", db=settings.mongodb_db_name)


async def close_db() -> None:
    """Called at FastAPI shutdown."""
    global _client
    if _client:
        _client.close()
        _client = None
        logger.info("mongodb_disconnected")
