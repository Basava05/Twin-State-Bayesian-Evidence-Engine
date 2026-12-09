"""
MongoDB document models using Beanie ODM.

Design principles:
- Every document has a user_id field → supports multi-user without schema redesign
- Every log entry has: logged_at, source, created_at
- Embeddings stored as List[float] — cosine similarity in Python locally,
  Atlas Vector Search index in production (same field, no code change)
- No migrations needed — MongoDB is schemaless
- UUIDs stored as strings (portable, readable in Mongo shell)
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from beanie import Document, Indexed, Link, before_event, Insert, Replace
from pydantic import BaseModel, Field
from pymongo import IndexModel, ASCENDING, DESCENDING


# ── Helpers ───────────────────────────────────────────────────────────────────

def new_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ── Enums ─────────────────────────────────────────────────────────────────────

class MealType(str, Enum):
    breakfast = "breakfast"
    lunch = "lunch"
    dinner = "dinner"
    snack = "snack"
    drink = "drink"
    other = "other"


class LogSource(str, Enum):
    manual = "manual"
    voice = "voice"
    photo = "photo"
    import_csv = "import_csv"


class CookingMethod(str, Enum):
    raw = "raw"
    boiled = "boiled"
    fried = "fried"
    deep_fried = "deep_fried"
    roasted = "roasted"
    steamed = "steamed"
    fermented = "fermented"
    grilled = "grilled"
    baked = "baked"
    pressure_cooked = "pressure_cooked"
    unknown = "unknown"


class RecommendationType(str, Enum):
    caution = "caution"
    safe = "safe"
    insufficient_data = "insufficient_data"
    watch = "watch"


# ── Embedded sub-documents (not separate collections) ────────────────────────

class NutritionInfo(BaseModel):
    """Nutrition per 100g — stored inline in Food and Ingredient documents."""
    calories_kcal: Optional[float] = None
    protein_g: Optional[float] = None
    fat_g: Optional[float] = None
    carbs_g: Optional[float] = None
    fibre_g: Optional[float] = None


class Provenance(BaseModel):
    """Source information for any database entry."""
    source_dataset: str   # "INDB" | "USDA" | "curated" | "user"
    source_id: Optional[str] = None
    confidence: float = 1.0
    last_verified: datetime = Field(default_factory=utcnow)


class CredibleInterval(BaseModel):
    lower: float
    upper: float


# ── Core User Document ────────────────────────────────────────────────────────

class User(Document):
    id: str = Field(default_factory=new_id)
    email: str
    hashed_password: str
    full_name: str
    is_active: bool = True
    is_admin: bool = False
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: Optional[datetime] = None

    # Flexible profile — diet preferences, timezone, allergies
    profile: dict[str, Any] = Field(default_factory=dict)
    # e.g. {"diet_type": "vegetarian", "allergies": ["gluten"], "timezone": "Asia/Kolkata"}

    class Settings:
        name = "users"
        indexes = [
            IndexModel([("email", ASCENDING)], unique=True),
        ]


# ── Food Knowledge Graph Documents ────────────────────────────────────────────

class IngredientFlags(BaseModel):
    """Boolean property flags for an ingredient — fast filter queries."""
    is_dairy: bool = False
    is_gluten: bool = False
    is_fermented: bool = False
    is_high_oil: bool = False
    is_high_fibre: bool = False
    is_probiotic: bool = False
    is_nightshade: bool = False
    is_allium: bool = False       # onion, garlic, leek family


class Ingredient(Document):
    """
    Atomic ingredient node. Decomposition source required — never guessed by LLM.
    """
    id: str = Field(default_factory=new_id)
    canonical_name: str
    aliases: list[str] = Field(default_factory=list)
    # e.g. ["urd dal", "black lentil", "uzhunnu parippu", "minapa pappu"]

    category: Optional[str] = None   # "legume" | "spice" | "dairy" | "grain" | "vegetable"

    flags: IngredientFlags = Field(default_factory=IngredientFlags)
    allergens: list[str] = Field(default_factory=list)
    # possible values: "gluten", "dairy", "nuts", "soy", "egg", "shellfish", "sesame"

    nutrition: NutritionInfo = Field(default_factory=NutritionInfo)
    provenance: Provenance

    created_at: datetime = Field(default_factory=utcnow)

    class Settings:
        name = "ingredients"
        indexes = [
            IndexModel([("canonical_name", ASCENDING)], unique=True),
            IndexModel([("aliases", ASCENDING)]),
            IndexModel([("category", ASCENDING)]),
        ]


class FoodIngredientEntry(BaseModel):
    """
    Ingredient entry within a Food document (embedded, not a separate collection).
    Stores the edge data: quantity, cooking method, confidence.
    """
    ingredient_id: str
    ingredient_name: str   # denormalised for query convenience
    quantity_g: Optional[float] = None
    quantity_unit: Optional[str] = None
    is_optional: bool = False
    cooking_method: CookingMethod = CookingMethod.unknown
    source_dataset: str
    confidence: float = 1.0


class Food(Document):
    """
    Food document. Always decomposed — decomposition_status tracks completeness.
    """
    id: str = Field(default_factory=new_id)
    canonical_name: str
    aliases: list[str] = Field(default_factory=list)
    # e.g. ["Curd Rice", "Mosaranna", "Thayir Sadam", "Daddojanam"]

    cuisine: Optional[str] = None       # "South Indian" | "North Indian" | "Continental"
    category: Optional[str] = None      # "main course" | "snack" | "beverage"
    meal_types: list[str] = Field(default_factory=list)

    cooking_method: CookingMethod = CookingMethod.unknown
    is_vegetarian: bool = True
    is_vegan: bool = False
    is_verified: bool = True

    # Ingredient decomposition (embedded — avoids join overhead for common queries)
    ingredients: list[FoodIngredientEntry] = Field(default_factory=list)

    # "complete" = all ingredients resolved
    # "partial"  = some ingredients unresolved (flagged as unknown)
    # "unknown"  = decomposition not available for this food
    decomposition_status: str = "unknown"
    is_decomposable: bool = True

    nutrition: NutritionInfo = Field(default_factory=NutritionInfo)

    # Cloudinary
    image_url: Optional[str] = None
    image_public_id: Optional[str] = None

    provenance: Provenance
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: Optional[datetime] = None

    class Settings:
        name = "foods"
        indexes = [
            IndexModel([("canonical_name", ASCENDING)], unique=True),
            IndexModel([("aliases", ASCENDING)]),
            IndexModel([("cuisine", ASCENDING)]),
            IndexModel([("decomposition_status", ASCENDING)]),
            # Text index for search
            IndexModel([("canonical_name", "text"), ("aliases", "text"), ("cuisine", "text")]),
        ]


class FoodEmbedding(Document):
    """
    Food embedding document for semantic similarity search.

    Local dev:   cosine similarity computed in Python over all embeddings
    Production:  MongoDB Atlas Vector Search index on the 'embedding' field

    The embedding field and the code that uses it are IDENTICAL in both cases.
    Only the query mechanism changes (Python loop vs Atlas $vectorSearch).
    """
    id: str = Field(default_factory=new_id)
    food_id: str
    food_name: str   # denormalised

    # 384-dimensional vector from all-MiniLM-L6-v2
    # In Atlas, create a vectorSearch index on this field with dimension=384
    embedding: list[float]

    # The text that was embedded — stored for reproducibility and debugging
    embedding_text: str
    # e.g. "masala dosa fermented south_indian breakfast rice urad_dal potato mustard"

    embedding_model: str
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: Optional[datetime] = None

    class Settings:
        name = "food_embeddings"
        indexes = [
            IndexModel([("food_id", ASCENDING)], unique=True),
        ]


# ── User Journal Documents ────────────────────────────────────────────────────

class MealLog(Document):
    """Core meal log entry."""
    id: str = Field(default_factory=new_id)
    user_id: str   # FK → User.id

    # Resolved food reference (None if food not yet in DB)
    food_id: Optional[str] = None
    food_name_raw: str   # always stored verbatim
    # None denotes historical entries logged before snapshotting.
    ingredient_snapshot: Optional[list[FoodIngredientEntry]] = None

    meal_type: MealType
    portion_description: Optional[str] = None
    portion_grams: Optional[float] = None

    logged_at: datetime   # when the meal was eaten
    created_at: datetime = Field(default_factory=utcnow)
    source: LogSource = LogSource.manual

    raw_input: Optional[str] = None   # original voice/text for audit
    notes: Optional[str] = None
    
    # Flag to prevent a meal from incrementing reactions multiple times
    has_triggered_reaction: bool = False

    class Settings:
        name = "meal_logs"
        indexes = [
            IndexModel([("user_id", ASCENDING), ("logged_at", DESCENDING)]),
            IndexModel([("food_id", ASCENDING)]),
        ]


class SymptomLog(Document):
    """User-reported symptom entry."""
    id: str = Field(default_factory=new_id)
    user_id: str

    symptom_name: str        # canonical: "bloating" | "gas" | "acidity" | "pain"
    symptom_name_raw: Optional[str] = None

    severity: int            # 1=mild, 2=moderate, 3=severe, 4=very_severe

    # Red-flag routing
    is_red_flag: bool = False
    red_flag_reason: Optional[str] = None

    onset_description: Optional[str] = None
    onset_delay_minutes: Optional[int] = None

    # Linked meal IDs (set by the journal entry flow)
    linked_meal_ids: list[str] = Field(default_factory=list)
    # None means manually linked or an older record with unknown provenance.
    auto_link_lookback_hours: Optional[int] = None

    logged_at: datetime
    created_at: datetime = Field(default_factory=utcnow)
    source: LogSource = LogSource.manual
    raw_input: Optional[str] = None
    notes: Optional[str] = None

    class Settings:
        name = "symptom_logs"
        indexes = [
            IndexModel([("user_id", ASCENDING), ("logged_at", DESCENDING)]),
            IndexModel([("user_id", ASCENDING), ("linked_meal_ids", ASCENDING)]),
        ]


class ContextLog(Document):
    """Daily context — sleep, stress, water, exercise. Used as confounders."""
    id: str = Field(default_factory=new_id)
    user_id: str

    logged_at: datetime
    created_at: datetime = Field(default_factory=utcnow)
    source: LogSource = LogSource.manual

    sleep_hours: Optional[float] = None
    sleep_quality: Optional[int] = None     # 1–5
    stress_level: Optional[int] = None      # 1–5
    water_ml: Optional[int] = None
    exercise_minutes: Optional[int] = None
    exercise_type: Optional[str] = None
    mood_score: Optional[int] = None        # 1–5
    notes: Optional[str] = None

    class Settings:
        name = "context_logs"
        indexes = [
            IndexModel([("user_id", ASCENDING), ("logged_at", DESCENDING)]),
        ]


class SleepLog(Document):
    id: str = Field(default_factory=new_id)
    user_id: str
    date: datetime
    hours_slept: float
    quality_score: int  # 1-10

    class Settings:
        name = "sleep_logs"
        indexes = [
            IndexModel([("user_id", ASCENDING), ("date", DESCENDING)]),
        ]


class StressLog(Document):
    id: str = Field(default_factory=new_id)
    user_id: str
    date: datetime
    stress_level: int  # 1-10
    notes: Optional[str] = None

    class Settings:
        name = "stress_logs"
        indexes = [
            IndexModel([("user_id", ASCENDING), ("date", DESCENDING)]),
        ]


class WaterLog(Document):
    id: str = Field(default_factory=new_id)
    user_id: str
    date: datetime
    glasses_consumed: int

    class Settings:
        name = "water_logs"
        indexes = [
            IndexModel([("user_id", ASCENDING), ("date", DESCENDING)]),
        ]


class ExerciseLog(Document):
    id: str = Field(default_factory=new_id)
    user_id: str
    date: datetime
    type: str  # cardio/strength/yoga
    duration_minutes: int

    class Settings:
        name = "exercise_logs"
        indexes = [
            IndexModel([("user_id", ASCENDING), ("date", DESCENDING)]),
        ]


class MedicineLog(Document):
    """Medications and supplements that may affect GI symptoms."""
    id: str = Field(default_factory=new_id)
    user_id: str

    medicine_name: str
    dose_description: Optional[str] = None
    logged_at: datetime
    created_at: datetime = Field(default_factory=utcnow)
    source: LogSource = LogSource.manual
    notes: Optional[str] = None

    class Settings:
        name = "medicine_logs"
        indexes = [
            IndexModel([("user_id", ASCENDING), ("logged_at", DESCENDING)]),
        ]


# ── Twin-State Evidence Engine Document ──────────────────────────────────────

class IngredientEvidence(Document):
    """
    Per-user, per-ingredient Beta-Binomial evidence record.

    Statistical model: Beta(1 + reactions, 1 + no_reactions)
    Prior: Beta(1, 1) — uniform, no assumptions.

    This is the core document the recommendation engine reads.
    It is NEVER fabricated — only updated from actual logged data.
    """
    id: str = Field(default_factory=new_id)
    user_id: str
    ingredient_id: str
    ingredient_name: str   # denormalised for display

    # Raw counts
    exposure_count: int = 0
    reaction_count: int = 0
    no_reaction_count: int = 0

    # Severity (average, 1–4 scale)
    avg_severity: Optional[float] = None

    # Onset delays in minutes
    onset_delays_minutes: list[int] = Field(default_factory=list)

    # Cached credible interval (recomputed after each update)
    evidence_count: int = 0
    credible_interval_lower: Optional[float] = None
    credible_interval_upper: Optional[float] = None

    # Timestamps
    last_occurrence: Optional[datetime] = None
    last_exposure_at: Optional[datetime] = None
    last_reaction_at: Optional[datetime] = None

    # Co-occurrence detection
    co_occurring_ingredient_ids: list[str] = Field(default_factory=list)
    co_occurring_ingredient_names: list[str] = Field(default_factory=list)
    co_occurring_counts: dict[str, int] = Field(default_factory=dict)

    # Contextual correlations (e.g., stress, sleep)
    context_correlations: dict = Field(default_factory=dict)

    created_at: datetime = Field(default_factory=utcnow)
    updated_at: Optional[datetime] = None

    class Settings:
        name = "ingredient_evidence"
        indexes = [
            IndexModel(
                [("user_id", ASCENDING), ("ingredient_id", ASCENDING)],
                unique=True
            ),
            IndexModel([("user_id", ASCENDING), ("reaction_count", DESCENDING)]),
        ]


# ── AI Recommendation & Chat Documents ───────────────────────────────────────

class AIRecommendation(Document):
    """
    Full audit record of every AI recommendation.
    Stores the complete evidence snapshot so any response can be reproduced.
    """
    id: str = Field(default_factory=new_id)
    user_id: str

    query_text: str
    food_id: Optional[str] = None
    food_name: Optional[str] = None

    recommendation_type: RecommendationType
    recommendation_text: str

    # Full evidence snapshot — everything the RAG pipeline retrieved
    evidence_snapshot: dict[str, Any] = Field(default_factory=dict)
    # {
    #   "ingredients_checked": [...],
    #   "evidence_records": [...],
    #   "similar_meals": [...],
    #   "symptom_logs": [...],
    #   "co_occurrence_warnings": [...],
    #   "data_limitations": [...]
    # }

    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    prompt_version: Optional[str] = None

    created_at: datetime = Field(default_factory=utcnow)

    class Settings:
        name = "ai_recommendations"
        indexes = [
            IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)]),
            IndexModel([("food_id", ASCENDING)]),
        ]


class ChatSession(Document):
    """Groups chat messages into sessions."""
    id: str = Field(default_factory=new_id)
    user_id: str
    title: Optional[str] = None
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: Optional[datetime] = None

    class Settings:
        name = "chat_sessions"
        indexes = [
            IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)]),
        ]


class ChatMessage(Document):
    """Individual chat message — user or assistant."""
    id: str = Field(default_factory=new_id)
    session_id: str
    user_id: str

    role: str   # "user" | "assistant"
    content: str

    # For assistant messages: linked recommendation ID (if generated)
    recommendation_id: Optional[str] = None

    # Structured evidence for the Evidence Panel in the UI
    evidence: Optional[dict[str, Any]] = None

    created_at: datetime = Field(default_factory=utcnow)

    class Settings:
        name = "chat_messages"
        indexes = [
            IndexModel([("session_id", ASCENDING), ("created_at", ASCENDING)]),
            IndexModel([("user_id", ASCENDING)]),
        ]
