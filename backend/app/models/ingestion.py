"""
Ingestion Job and External Game Identity Models.
Supports large-scale resumable catalogue discovery, checkpointing, and multi-provider deduplication.
"""

from datetime import datetime, timezone
from typing import Optional, Dict, Any
from sqlalchemy import String, Integer, Text, JSON, DateTime, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class CatalogueImportJob(Base, TimestampMixin):
    __tablename__ = "catalogue_import_jobs"
    __table_args__ = (
        Index("ix_import_jobs_status", "status"),
        Index("ix_import_jobs_provider_type", "provider", "job_type"),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
        index=True
    )
    provider: Mapped[str] = mapped_column(
        String(50),
        default="steam",
        nullable=False
    )
    job_type: Mapped[str] = mapped_column(
        String(50),
        default="discovery",  # 'discovery', 'enrichment', 'vector_rebuild'
        nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(50),
        default="pending",  # 'pending', 'running', 'paused', 'completed', 'failed'
        nullable=False
    )
    last_cursor: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Resumption checkpoint cursor or last processed external ID"
    )
    processed_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )
    imported_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )
    failed_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True
    )
    metadata_stats: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        nullable=False
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )


class GameExternalId(Base, TimestampMixin):
    __tablename__ = "game_external_ids"
    __table_args__ = (
        UniqueConstraint("provider", "external_id", name="uq_provider_external_id"),
        Index("ix_external_ids_game_provider", "game_id", "provider"),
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
    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False  # 'steam', 'igdb', 'rawg'
    )
    external_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True
    )
    external_url: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True
    )
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Relationship
    game: Mapped["Game"] = relationship("Game", back_populates="external_identities")
