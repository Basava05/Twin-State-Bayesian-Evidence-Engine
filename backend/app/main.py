"""
FastAPI application entry point.

Startup order:
1. Configure structured logging
2. Connect to MongoDB (Motor + Beanie init)
3. Register all API routers
4. CORS middleware

Shutdown:
1. Close MongoDB connection
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.database import init_db, close_db

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — startup and shutdown."""
    configure_logging()
    logger = get_logger(__name__) # Trigger hot reload for .env change
    logger.info("app_starting", version=settings.app_version, env=settings.app_env)

    from app.db.models import User
    from app.core.security import hash_password
    
    await init_db()
    
    # Create default admin if not exists
    admin_email = "admin@example.com"
    existing_admin = await User.find_one(User.email == admin_email)
    if not existing_admin:
        admin_user = User(
            email=admin_email,
            full_name="System Admin",
            hashed_password=hash_password("admin123"),
            is_admin=True,
        )
        await admin_user.insert()
        logger.info("default_admin_created", email=admin_email)
        
    logger.info("app_ready")

    yield  # Application runs here

    await close_db()
    logger.info("app_shutdown")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    docs_url="/docs" if settings.is_development else None,
    redoc_url="/redoc" if settings.is_development else None,
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
from app.api.auth import router as auth_router
from app.api.journal import router as journal_router
from app.api.food import router as food_router
from app.api.chat import router as chat_router
from app.api.insights import router as insights_router
from app.api.memory import router as memory_router
from app.api.users import router as users_router
from app.api.admin import router as admin_router

app.include_router(auth_router, prefix="/api/auth", tags=["auth"])
app.include_router(journal_router, prefix="/api/journal", tags=["journal"])
app.include_router(food_router, prefix="/api/food", tags=["food"])
app.include_router(chat_router, prefix="/api/chat", tags=["chat"])
app.include_router(insights_router, prefix="/api/insights", tags=["insights"])
app.include_router(memory_router, prefix="/api/memory", tags=["memory"])
app.include_router(users_router, prefix="/api/users", tags=["users"])
app.include_router(admin_router, prefix="/api/admin", tags=["admin"])


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "version": settings.app_version,
        "env": settings.app_env,
    }
