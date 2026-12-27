"""
API v1 Router Aggregator.
"""

from fastapi import APIRouter
from app.api.v1.auth import router as auth_router
from app.api.v1.games import router as games_router
from app.api.v1.ratings import router as ratings_router
from app.api.v1.recommendations import router as recommendations_router
from app.api.v1.compare import router as compare_router
from app.api.v1.profile import router as profile_router
from app.api.v1.wishlist import wishlist_router, analytics_router
from app.api.v1.health import health_router
from app.api.v1.admin_ingestion import router as admin_ingestion_router
from app.api.v1.quiz import router as quiz_router
from app.api.v1.interactions import router as interactions_router
from app.api.v1.chat import router as chat_router

api_v1_router = APIRouter()

api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(games_router)
api_v1_router.include_router(ratings_router)
api_v1_router.include_router(recommendations_router)
api_v1_router.include_router(compare_router)
api_v1_router.include_router(profile_router)
api_v1_router.include_router(wishlist_router)
api_v1_router.include_router(analytics_router)
api_v1_router.include_router(admin_ingestion_router)
api_v1_router.include_router(quiz_router)
api_v1_router.include_router(interactions_router)
api_v1_router.include_router(chat_router)

__all__ = ["api_v1_router"]


