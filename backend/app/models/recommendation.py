"""
RecommendationHistory ORM Model.
Stores deterministic recommendations and cached explanation links.
"""

from typing import Optional, Dict, Any, List
from sqlalchemy import String, Float, ForeignKey, JSON, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class RecommendationHistory(Base, TimestampMixin):
    __tablename__ = "recommendation_history"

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

    # Deterministic recommendation outputs
    score: Mapped[float] = mapped_column(Float, nullable=False)  # 0 - 100
    confidence: Mapped[float] = mapped_column(Float, nullable=False)  # 0.0 - 1.0
    vector_version: Mapped[str] = mapped_column(String(50), nullable=False)

    # Top positive & negative contributing dimensions
    positive_dimensions: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )
    negative_dimensions: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )

    # Semantic cache key for LLM explanation
    explanation_cache_key: Mapped[Optional[str]] = mapped_column(
        String(255),
        index=True,
        nullable=True
    )

    # Cached AI explanation text & points (if generated)
    cached_explanation: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True
    )

    # User feedback on this recommendation: "helpful", "not_interested", "already_played"
    user_feedback: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="recommendation_histories")
    game: Mapped["Game"] = relationship("Game", back_populates="recommendation_histories")
