"""
Repositories export.
"""

from app.repositories.user_repo import UserRepository
from app.repositories.game_repo import GameRepository
from app.repositories.rating_repo import RatingRepository
from app.repositories.recommendation_repo import RecommendationRepository
from app.repositories.wishlist_repo import WishlistRepository, AnalyticsRepository
from app.repositories.media_repo import MediaRepository
from app.repositories.ingestion_repo import IngestionRepository

__all__ = [
    "UserRepository",
    "GameRepository",
    "RatingRepository",
    "RecommendationRepository",
    "WishlistRepository",
    "AnalyticsRepository",
    "MediaRepository",
    "IngestionRepository",
]


