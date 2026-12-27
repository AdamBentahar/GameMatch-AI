"""
Wishlist and Price Tracking Model.
"""

from typing import Optional
from sqlalchemy import String, Float, ForeignKey, Boolean, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class Wishlist(Base, TimestampMixin):
    __tablename__ = "wishlist"
    __table_args__ = (
        UniqueConstraint("user_id", "game_id", name="uq_user_game_wishlist"),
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

    notify_on_sale: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    target_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="wishlist_items")
    game: Mapped["Game"] = relationship("Game", back_populates="wishlists")
