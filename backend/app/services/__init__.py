"""
Services export.
"""

from app.services.auth_service import AuthService
from app.services.game_service import GameService
from app.services.rating_service import RatingService
from app.services.recommendation_service import RecommendationService
from app.services.compare_service import CompareService
from app.services.media_service import GameMediaService
from app.services.ingestion_service import IngestionService

__all__ = [
    "AuthService",
    "GameService",
    "RatingService",
    "RecommendationService",
    "CompareService",
    "GameMediaService",
    "IngestionService",
]


