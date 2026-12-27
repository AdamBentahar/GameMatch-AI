"""
Game Knowledge ORM Model.
Stores structured factual and qualitative ground truth about games for GameMatch AI:
- Multiple endings, ending paths, spoiler summaries
- Mechanics (crafting, stealth, turn-based, character customization, NG+, permadeath, respec)
- Modes (offline, pauseable, co-op, pvp)
- Narrative structure (linear, branching, romance, tone, missable content)
- Technical details (best edition, current state, performance)
"""

from datetime import datetime, timezone
from typing import Optional, Any, Dict
from sqlalchemy import String, Float, Text, JSON, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class GameKnowledge(Base, TimestampMixin):
    __tablename__ = "game_knowledge"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
        index=True
    )
    game_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    # Category: "narrative", "gameplay", "technical", "experience", "structure", "meta"
    category: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True
    )
    # Key: "multiple_endings", "ending_count", "stealth", "crafting", "romance", "new_game_plus", etc.
    key: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True
    )
    # Value: boolean, number, string, list, or structured dictionary
    value: Mapped[Any] = mapped_column(
        JSON,
        nullable=False
    )
    # Confidence in this specific knowledge fact (0.0 to 1.0)
    confidence: Mapped[float] = mapped_column(
        Float,
        default=1.0,
        nullable=False
    )
    # Source: "curated_expert", "official_docs", "steam_tags", "verified_analysis"
    source: Mapped[str] = mapped_column(
        String(100),
        default="curated_expert",
        nullable=False
    )
    # Spoiler sensitivity: "none" (safe for everyone), "minor" (premise/structure only), "full" (major plot/ending reveals)
    spoiler_level: Mapped[str] = mapped_column(
        String(20),
        default="none",
        nullable=False
    )
    # High-level plain text explanation for conversational synthesis
    summary: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True
    )

    # Relationships
    game: Mapped["Game"] = relationship(
        "Game",
        back_populates="knowledge_entries"
    )
