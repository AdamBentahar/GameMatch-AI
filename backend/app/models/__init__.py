"""
SQLAlchemy ORM models export.
"""

from app.models.base import Base, TimestampMixin, engine, AsyncSessionLocal, get_db, generate_uuid
from app.models.user import User
from app.models.game import Game
from app.models.rating import UserRating
from app.models.recommendation import RecommendationHistory
from app.models.wishlist import Wishlist
from app.models.analytics import AnalyticsEvent
from app.models.media import GameMedia
from app.models.ingestion import CatalogueImportJob, GameExternalId
from app.models.interaction import UserInteraction
from app.models.user_identity import UserIdentity
from app.models.chat import ChatConversation, ChatMessage
from app.models.game_knowledge import GameKnowledge
from app.models.game_platform import GamePlatform

__all__ = [
    "Base",
    "TimestampMixin",
    "engine",
    "AsyncSessionLocal",
    "get_db",
    "generate_uuid",
    "User",
    "UserIdentity",
    "ChatConversation",
    "ChatMessage",
    "Game",
    "GamePlatform",
    "GameKnowledge",
    "UserRating",
    "RecommendationHistory",
    "Wishlist",
    "AnalyticsEvent",
    "GameMedia",
    "CatalogueImportJob",
    "GameExternalId",
    "UserInteraction",
]


