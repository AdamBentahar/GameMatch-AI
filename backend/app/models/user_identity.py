"""
User Identity ORM Model.
Tracks multi-provider OAuth credentials (e.g. Google sub identifiers).
"""

from typing import Optional
from sqlalchemy import String, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class UserIdentity(Base, TimestampMixin):
    __tablename__ = "user_identities"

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
    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="google"
    )
    # Google's permanent stable subject identifier (sub)
    provider_user_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True
    )
    provider_email: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="identities"
    )

    __table_args__ = (
        UniqueConstraint("provider", "provider_user_id", name="uq_provider_user_id"),
    )
