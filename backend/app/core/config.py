"""
Application settings — updated for MongoDB.
"""
from functools import lru_cache
from typing import Literal
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────────────────
    app_env: Literal["development", "production"] = "development"
    app_secret_key: str = "change-me"
    app_debug: bool = True
    app_version: str = "1.0.0"
    app_name: str = "Food Intelligence Assistant"
    
    # Evidence Engine Configuration
    evidence_lookback_hours: int = 6

    # ── Database (MongoDB) ───────────────────────────────────────────────────
    # Local:      mongodb://localhost:27017
    # Atlas:      mongodb+srv://user:pass@cluster.mongodb.net/
    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "food_intelligence"

    # ── Auth ─────────────────────────────────────────────────────────────────
    jwt_secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 1440
    bootstrap_admin_email: str | None = None
    bootstrap_admin_password: SecretStr | None = None

    # ── LLM Provider ─────────────────────────────────────────────────────────
    llm_provider: Literal["gemini", "openai", "anthropic", "deepseek"] = "gemini"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_max_tokens: int = 8192
    gemini_temperature: float = 0.1

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-haiku-20241022"

    deepseek_api_key: str = ""
    deepseek_model: str = "deepseek-chat"

    # ── Embeddings ───────────────────────────────────────────────────────────
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_dimension: int = 384
    embedding_similarity_threshold: float = 0.75

    # "local"  = Python cosine similarity (works with local MongoDB, no Atlas needed)
    # "atlas"  = MongoDB Atlas Vector Search (production)
    vector_search_strategy: Literal["local", "atlas"] = "local"

    # ── Cloudinary ───────────────────────────────────────────────────────────
    cloudinary_cloud_name: str = ""
    cloudinary_api_key: str = ""
    cloudinary_api_secret: str = ""

    # ── CORS ─────────────────────────────────────────────────────────────────
    allowed_origins: str = "http://localhost:3000"

    def get_allowed_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    # ── Logging ──────────────────────────────────────────────────────────────
    log_level: str = "INFO"

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
