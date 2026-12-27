"""
User ORM Model.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import String, Boolean, JSON, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
        index=True
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False
    )
    password_hash: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )
    display_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )
    avatar_url: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True
    )
    last_login_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True
    )
    subscription_tier: Mapped[str] = mapped_column(
        String(50),
        default="free",
        nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )
    is_admin: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )
    steam_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )

    # Cached 11-D preference vector: { "combat_depth": 0.8, ... }
    preference_vector: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True
    )
    # Positive preference vector (what the user loves): { "narrative_depth": 0.92, ... }
    positive_taste_vector: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True
    )
    # Negative preference vector (what the user dislikes): { "horror_tolerance": 0.08, ... }
    negative_taste_vector: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True
    )
    # Per-dimension confidence [0.0, 1.0]: { "narrative_depth": 0.85, "horror_tolerance": 0.30, ... }
    dimension_confidence: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True
    )
    # Stored onboarding taste quiz responses
    taste_quiz_answers: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True
    )

    # Phase 4 Multi-Layer Profile: genres, themes, gameplay, narrative, experience, social
    multi_layer_profile: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        default=dict
    )
    # Temporary session preferences (overrides current session without mutating long-term taste)
    session_preferences: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        default=dict
    )
    # Logged natural language and explicit evidence signals
    taste_evidence: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSON,
        nullable=True,
        default=list
    )

    # Dimension weights customized by the user if any: { "combat_depth": 1.5, ... }
    custom_dimension_weights: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True
    )
    # Onboarding status flag
    onboarding_completed: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    # Relationships
    ratings: Mapped[List["UserRating"]] = relationship(
        "UserRating",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    recommendation_histories: Mapped[List["RecommendationHistory"]] = relationship(
        "RecommendationHistory",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    wishlist_items: Mapped[List["Wishlist"]] = relationship(
        "Wishlist",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    interactions: Mapped[List["UserInteraction"]] = relationship(
        "UserInteraction",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    identities: Mapped[List["UserIdentity"]] = relationship(
        "UserIdentity",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    conversations: Mapped[List["ChatConversation"]] = relationship(
        "ChatConversation",
        back_populates="user",
        cascade="all, delete-orphan"
    )
