"""
UserInteraction ORM Model.
Tracks both explicit signals (ratings, likes, dislikes, favorites, not interested)
and implicit signals (game details view, clicks, ignores, compares, searches, dismissals)
to continuously learn and refine user taste profiles.
"""

from typing import Optional, Dict, Any
from sqlalchemy import String, Float, ForeignKey, JSON, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class UserInteraction(Base, TimestampMixin):
    __tablename__ = "user_interactions"
    __table_args__ = (
        Index("ix_interactions_user_type", "user_id", "interaction_type"),
        Index("ix_interactions_user_game", "user_id", "game_id"),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
        index=True,
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    game_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("games.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    # Interaction Type:
    # Explicit: 'rating', 'like', 'dislike', 'wishlist_add', 'wishlist_remove', 'favorite', 'not_interested'
    # Implicit: 'view_details', 'screenshot_view', 'rec_impression', 'rec_click', 'rec_dismiss', 'rec_ignore', 'compare', 'search'
    interaction_type: Mapped[str] = mapped_column(
        String(50),
        index=True,
        nullable=False,
    )

    # Signal weight: positive (e.g. +2.5 for rating 5) or negative (e.g. -2.5 for not interested)
    signal_weight: Mapped[float] = mapped_column(
        Float,
        default=1.0,
        nullable=False,
    )

    # Contextual payload: { "duration_seconds": 45, "query": "cyberpunk", "recommendation_strategy": "for_you" }
    properties: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="interactions")
    game: Mapped[Optional["Game"]] = relationship("Game")
