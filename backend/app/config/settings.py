"""
Application Settings and Configuration using Pydantic BaseSettings.
All configuration is driven by environment variables with sensible defaults.
"""

import os
from pathlib import Path
from typing import List, Optional, Dict, Any
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator
from app.config.dimensions import DEFAULT_DIMENSION_WEIGHTS


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # Application
    APP_NAME: str = "GameMatch AI"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"  # development, staging, production
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Security & Auth
    SECRET_KEY: str = "gamematch-dev-insecure-secret-key-change-in-prod-09876543210"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    SESSION_COOKIE_NAME: str = "gamematch_session"
    SESSION_COOKIE_SECURE: bool = False  # Set to True in production with HTTPS
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "lax"

    # Google OAuth
    GOOGLE_CLIENT_ID: Optional[str] = None
    GOOGLE_CLIENT_SECRET: Optional[str] = None

    # Database
    # Default to unified root SQLite database or override via DATABASE_URL
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite+aiosqlite:///{Path(__file__).resolve().parent.parent.parent.parent / 'gamematch.db'}"
    )
    DB_ECHO: bool = False

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def validate_database_url(cls, v: Any) -> str:
        root_db = Path(__file__).resolve().parent.parent.parent.parent / "gamematch.db"
        if not v or v == "sqlite+aiosqlite:///./gamematch.db":
            return f"sqlite+aiosqlite:///{root_db.as_posix()}"
        return str(v)

    # Redis / Cache
    REDIS_URL: Optional[str] = "redis://localhost:6379/0"
    REDIS_ENABLED: bool = False
    CACHE_EXPIRY_RECOMMENDATIONS: int = 3600  # 1 hour
    CACHE_EXPIRY_EXPLANATIONS: int = 86400  # 24 hours

    # AI / LLM Layer
    AI_PROVIDER: str = "mock"  # "openai", "mock"
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_API_BASE: Optional[str] = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4o-mini"
    AI_MODEL: str = "gpt-4o-mini"
    AI_TIMEOUT_SECONDS: float = 12.0
    AI_TEMPERATURE: float = 0.4

    # Metadata Providers
    IGDB_CLIENT_ID: Optional[str] = None
    IGDB_CLIENT_SECRET: Optional[str] = None
    RAWG_API_KEY: Optional[str] = None
    STEAM_API_KEY: Optional[str] = None

    # Telemetry & Monitoring
    SENTRY_DSN: Optional[str] = None
    POSTHOG_KEY: Optional[str] = None

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Any) -> List[str]:
        if isinstance(v, str):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, list):
            return v
        return [
            "http://localhost:3000",
            "http://localhost:3001",
            "http://127.0.0.1:3000",
            "http://localhost:8000",
        ]

    # Recommendation Weights (overridable)
    DIMENSION_WEIGHTS: Dict[str, float] = Field(default_factory=lambda: DEFAULT_DIMENSION_WEIGHTS.copy())

    # Recommendation Engine Hyperparameters
    VECTOR_SCHEMA_VERSION: str = "2.0.0"
    RECENCY_HALF_LIFE_DAYS: float = 180.0  # Weight decays by half after 180 days
    MIN_RATINGS_FOR_HIGH_CONFIDENCE: int = 5
    NEUTRAL_RATING_THRESHOLD: float = 3.0

    # Configurable Interaction Weights (tunable)
    INTERACTION_WEIGHTS: Dict[str, float] = Field(
        default_factory=lambda: {
            "rating_5": 2.5,
            "rating_4": 1.5,
            "rating_3": 0.0,
            "rating_2": -1.5,
            "rating_1": -2.5,
            "favorite": 2.0,
            "wishlist_add": 1.2,
            "wishlist_remove": -0.5,
            "like": 1.0,
            "dislike": -1.2,
            "not_interested": -2.5,
            "dismiss_recommendation": -0.8,
            "click_recommendation": 0.8,
            "ignore_recommendation": -0.3,
            "view_details": 0.3,
            "repeated_view": 0.6,
            "screenshot_view": 0.2,
            "compare": 0.4,
            "search": 0.2,
        }
    )

    # Exploration vs Exploitation mix (75% personalized, 15% exploration, 10% serendipity)
    RATIO_PERSONALIZED: float = 0.75
    RATIO_EXPLORATION: float = 0.15
    RATIO_SERENDIPITY: float = 0.10


settings = Settings()

