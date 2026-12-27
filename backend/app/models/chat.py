"""
Chat Conversation and Message ORM Models.
Stores persistent conversation history and assistant message metadata for GameMatch AI.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy import String, Text, ForeignKey, JSON, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class ChatConversation(Base, TimestampMixin):
    __tablename__ = "chat_conversations"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
        index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        default="New Game Discovery"
    )
    context_game_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("games.id", ondelete="SET NULL"),
        nullable=True
    )
    # Phase 4 Conversational Tracking
    active_game_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        nullable=True
    )
    # Spoiler preference: "no_spoilers", "minor_spoilers", "full_spoilers"
    spoiler_preference: Mapped[str] = mapped_column(
        String(20),
        default="no_spoilers",
        nullable=False
    )
    # Active conversational intent & temporary constraints
    session_intent: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        default=dict
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="conversations"
    )
    messages: Mapped[List["ChatMessage"]] = relationship(
        "ChatMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="ChatMessage.created_at"
    )


class ChatMessage(Base, TimestampMixin):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid,
        index=True
    )
    conversation_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("chat_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False  # "user", "assistant", "system"
    )
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    # Recommended game cards structured data: [{"game_id": "...", "title": "...", "match_score": 94, "reason": "..."}]
    structured_games: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSON,
        nullable=True,
        default=list
    )
    # Logged tool execution history
    tool_calls: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSON,
        nullable=True,
        default=list
    )
    tool_results: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSON,
        nullable=True,
        default=list
    )

    # Relationships
    conversation: Mapped["ChatConversation"] = relationship(
        "ChatConversation",
        back_populates="messages"
    )
