"""
GameMedia ORM Model for rich screenshots, covers, artworks, backgrounds, and trailers.
"""

from typing import Optional
from sqlalchemy import String, Integer, Boolean, Text, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class GameMedia(Base, TimestampMixin):
    __tablename__ = "game_media"
    __table_args__ = (
        Index("ix_game_media_game_type", "game_id", "media_type"),
        Index("ix_game_media_game_sort", "game_id", "sort_order"),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
        index=True
    )
    game_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("games.id", ondelete="CASCADE"),
        index=True,
        nullable=False
    )
    # Media type: 'cover', 'screenshot', 'artwork', 'background', 'trailer'
    media_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="screenshot"
    )
    url: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    thumbnail_url: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True
    )
    width: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True
    )
    height: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True
    )
    provider: Mapped[str] = mapped_column(
        String(50),
        default="local_seed",
        nullable=False
    )
    external_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )
    sort_order: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )
    is_primary: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    # Relationships
    game: Mapped["Game"] = relationship("Game", back_populates="media_items")
