"""
Game ORM Model.
"""

from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy import String, Float, Text, JSON, DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class Game(Base, TimestampMixin):
    __tablename__ = "games"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
        index=True
    )
    external_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        index=True,
        nullable=True
    )
    title: Mapped[str] = mapped_column(
        String(255),
        index=True,
        nullable=False
    )
    slug: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False
    )
    tagline: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    cover_image: Mapped[str] = mapped_column(
        String(500),
        nullable=False
    )
    banner_image: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True
    )
    developer: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True
    )
    publisher: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True
    )
    release_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    base_price: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False
    )
    currency: Mapped[str] = mapped_column(
        String(10),
        default="USD",
        nullable=False
    )
    critic_score: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True
    )
    user_score: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True
    )
    content_rating: Mapped[str] = mapped_column(
        String(20),
        default="T",  # E, E10+, T, M, AO
        nullable=False
    )

    # Platforms list: ["PC", "PS5", "Xbox Series X", "Nintendo Switch"]
    platforms: Mapped[List[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )
    # Genres list: ["Action RPG", "Open World", "Sci-Fi"]
    genres: Mapped[List[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )
    # Tags list: ["Cyberpunk", "Story Rich", "Character Customization"]
    tags: Mapped[List[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )

    # The 11-Dimensional Feature Vector: { "combat_depth": 0.85, ... } (values in [0.0, 1.0])
    feature_vector: Mapped[Dict[str, float]] = mapped_column(
        JSON,
        nullable=False
    )

    # Additional metadata: screenshots, trailers, system requirements, archetype
    game_metadata: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        nullable=False
    )

    # Enriched Real Metadata
    original_title: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )
    short_description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True
    )
    storyline: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True
    )
    subgenres: Mapped[List[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )
    gameplay_modes: Mapped[List[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False  # e.g. ["Single-player", "Co-op", "PvP"]
    )
    player_count: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True
    )
    game_engine: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )
    franchises: Mapped[List[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )
    series: Mapped[List[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )
    categories: Mapped[List[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )
    website: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True
    )
    store_links: Mapped[Dict[str, str]] = mapped_column(
        JSON,
        default=dict,
        nullable=False
    )
    popularity_score: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False
    )
    playtime_main_hours: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True
    )
    playtime_completionist_hours: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True
    )

    # Data Completeness & Quality Scoring (0.0 to 100.0)
    metadata_completeness: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False
    )
    media_completeness: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False
    )
    feature_completeness: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False
    )
    quality_score: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False
    )

    # Ingestion & Enrichment Priority (0=low, 1=medium, 2=high)
    enrichment_priority: Mapped[int] = mapped_column(
        Integer,
        default=0,
        index=True,
        nullable=False
    )
    last_enriched_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Ingestion status: 'discovered', 'metadata_pending', 'metadata_complete', 'media_pending', 'media_complete', 'vector_pending', 'ready', 'failed'
    ingestion_status: Mapped[str] = mapped_column(
        String(50),
        default="ready",
        index=True,
        nullable=False
    )

    # Phase 4 Semantic & Feature Extensions
    semantic_profile: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        default=dict
    )
    game_features: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        default=dict
    )

    # Relationships
    ratings: Mapped[List["UserRating"]] = relationship(
        "UserRating",
        back_populates="game",
        cascade="all, delete-orphan"
    )
    recommendation_histories: Mapped[List["RecommendationHistory"]] = relationship(
        "RecommendationHistory",
        back_populates="game",
        cascade="all, delete-orphan"
    )
    wishlists: Mapped[List["Wishlist"]] = relationship(
        "Wishlist",
        back_populates="game",
        cascade="all, delete-orphan"
    )
    media_items: Mapped[List["GameMedia"]] = relationship(
        "GameMedia",
        back_populates="game",
        cascade="all, delete-orphan",
        order_by="GameMedia.sort_order",
        lazy="selectin",
    )
    external_identities: Mapped[List["GameExternalId"]] = relationship(
        "GameExternalId",
        back_populates="game",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    knowledge_entries: Mapped[List["GameKnowledge"]] = relationship(
        "GameKnowledge",
        back_populates="game",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    platform_records: Mapped[List["GamePlatform"]] = relationship(
        "GamePlatform",
        back_populates="game",
        cascade="all, delete-orphan",
        lazy="selectin",
    )



