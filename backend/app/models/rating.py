"""
UserRating ORM Model.
"""

from typing import Optional, Dict, Any
from sqlalchemy import String, Float, ForeignKey, JSON, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class UserRating(Base, TimestampMixin):
    __tablename__ = "user_ratings"
    __table_args__ = (
        UniqueConstraint("user_id", "game_id", name="uq_user_game_rating"),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
        index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False
    )
    game_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("games.id", ondelete="CASCADE"),
        index=True,
        nullable=False
    )

    # 1.0 to 5.0 stars
    overall_rating: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    # Optional fine-grained dimension ratings: { "narrative_depth": 5.0, "combat_depth": 3.0 }
    dimension_ratings: Mapped[Optional[Dict[str, float]]] = mapped_column(
        JSON,
        nullable=True
    )

    # User review notes
    review_text: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True
    )

    # Playtime hours when rated
    playtime_hours: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="ratings")
    game: Mapped["Game"] = relationship("Game", back_populates="ratings")
