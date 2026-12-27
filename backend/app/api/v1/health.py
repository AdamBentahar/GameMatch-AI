"""
Health Check and System Diagnostics Endpoint.
"""

from fastapi import APIRouter
from app.config.settings import settings
from app.config.dimensions import DIMENSION_KEYS

health_router = APIRouter(tags=["Health"])


@health_router.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "vector_version": settings.VECTOR_SCHEMA_VERSION,
        "dimensions_count": len(DIMENSION_KEYS),
        "ai_provider": settings.AI_PROVIDER,
    }
