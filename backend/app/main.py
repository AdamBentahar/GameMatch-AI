"""
GameMatch AI - FastAPI Application Entrypoint.
Production-grade SaaS backend architecture.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config.settings import settings
from app.models.base import Base, engine
from app.api.v1 import api_v1_router
from app.middleware.error_handler import (
    APIError,
    api_error_handler,
    http_exception_handler,
    validation_exception_handler,
    unhandled_exception_handler,
)
from app.middleware.rate_limit import RequestContextMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database tables on startup (if not exists)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        from sqlalchemy import text
        game_cols = [
            ("ingestion_status", "VARCHAR(50) DEFAULT 'ready'"),
            ("original_title", "VARCHAR(255)"),
            ("short_description", "TEXT"),
            ("storyline", "TEXT"),
            ("subgenres", "JSON DEFAULT '[]'"),
            ("gameplay_modes", "JSON DEFAULT '[]'"),
            ("player_count", "VARCHAR(50)"),
            ("game_engine", "VARCHAR(100)"),
            ("franchises", "JSON DEFAULT '[]'"),
            ("series", "JSON DEFAULT '[]'"),
            ("categories", "JSON DEFAULT '[]'"),
            ("website", "VARCHAR(500)"),
            ("store_links", "JSON DEFAULT '{}'"),
            ("popularity_score", "FLOAT DEFAULT 0.0"),
            ("playtime_main_hours", "FLOAT"),
            ("playtime_completionist_hours", "FLOAT"),
            ("metadata_completeness", "FLOAT DEFAULT 0.0"),
            ("media_completeness", "FLOAT DEFAULT 0.0"),
            ("feature_completeness", "FLOAT DEFAULT 0.0"),
            ("quality_score", "FLOAT DEFAULT 0.0"),
            ("enrichment_priority", "INTEGER DEFAULT 0"),
            ("last_enriched_at", "DATETIME"),
            ("semantic_profile", "JSON DEFAULT '{}'"),
            ("game_features", "JSON DEFAULT '{}'"),
        ]
        for col, col_type in game_cols:
            try:
                await conn.execute(text(f"ALTER TABLE games ADD COLUMN {col} {col_type}"))
            except Exception:
                pass

        user_cols = [
            ("positive_taste_vector", "JSON"),
            ("negative_taste_vector", "JSON"),
            ("dimension_confidence", "JSON"),
            ("taste_quiz_answers", "JSON"),
            ("avatar_url", "VARCHAR(500)"),
            ("last_login_at", "DATETIME"),
            ("multi_layer_profile", "JSON DEFAULT '{}'"),
            ("session_preferences", "JSON DEFAULT '{}'"),
            ("taste_evidence", "JSON DEFAULT '[]'"),
        ]
        for col, col_type in user_cols:
            try:
                await conn.execute(text(f"ALTER TABLE users ADD COLUMN {col} {col_type}"))
            except Exception:
                pass

        convo_cols = [
            ("active_game_id", "VARCHAR(36)"),
            ("spoiler_preference", "VARCHAR(20) DEFAULT 'no_spoilers'"),
            ("session_intent", "JSON DEFAULT '{}'"),
        ]
        for col, col_type in convo_cols:
            try:
                await conn.execute(text(f"ALTER TABLE chat_conversations ADD COLUMN {col} {col_type}"))
            except Exception:
                pass

    from app.ingestion.pipeline.enrichment_queue import enrichment_queue
    enrichment_queue.start()

    yield

    # Cleanup worker and database engine on shutdown
    enrichment_queue.stop()
    await engine.dispose()



app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "GameMatch AI is a personalized game-discovery SaaS engine. "
        "Deterministic recommendation decision engine with an isolated AI natural language explanation layer."
    ),
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url=f"{settings.API_V1_PREFIX}/docs",
    redoc_url=f"{settings.API_V1_PREFIX}/redoc",
    lifespan=lifespan,
)

# Custom Middlewares
app.add_middleware(RequestContextMiddleware)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Response-Time-Ms"],
)

# Centralized Exception Handlers
app.add_exception_handler(APIError, api_error_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

# Register API v1 Router
app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)


@app.get("/")
async def root():
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": f"{settings.API_V1_PREFIX}/docs",
        "health": f"{settings.API_V1_PREFIX}/health",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
