"""
Canonical Game Platform ORM Model.
Stores relational, normalized, verified platform availability per game from authoritative providers.
"""

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import String, Boolean, Float, DateTime, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class GamePlatform(Base, TimestampMixin):
    __tablename__ = "game_platforms"
    __table_args__ = (
        UniqueConstraint("game_id", "platform", "source", name="uq_game_platform_source"),
        Index("ix_game_platforms_game_id", "game_id"),
        Index("ix_game_platforms_platform", "platform"),
        Index("ix_game_platforms_platform_slug", "platform_slug"),
        Index("ix_game_platforms_verified", "is_verified"),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
    )
    game_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
    )
    # Canonical normalized name: "PC", "Mac", "Linux", "PS4", "PS5", "Xbox One", "Xbox Series X|S", "Nintendo Switch", "Nintendo Switch 2", "iOS", "Android"
    platform: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )
    # URL/Filter-safe slug: "pc", "mac", "linux", "ps4", "ps5", "xbox-one", "xbox-series-xs", "nintendo-switch", "nintendo-switch-2", "ios", "android"
    platform_slug: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )
    # Source provider: "steam", "rawg", "igdb", "curated_verified"
    source: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )
    source_external_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )
    release_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        default=1.0,
        nullable=False
    )
    # Preserved original provider value for auditing and debugging
    raw_platform_name: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Relationships
    game: Mapped["Game"] = relationship("Game", back_populates="platform_records")
