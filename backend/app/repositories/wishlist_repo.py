"""
Wishlist and Analytics Repositories.
"""

from typing import Optional, List, Dict, Any
from sqlalchemy import select, delete, desc
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.wishlist import Wishlist
from app.models.analytics import AnalyticsEvent


class WishlistRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_user_wishlist(self, user_id: str) -> List[Wishlist]:
        stmt = (
            select(Wishlist)
            .options(selectinload(Wishlist.game))
            .where(Wishlist.user_id == user_id)
            .order_by(desc(Wishlist.created_at))
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def add_to_wishlist(self, user_id: str, game_id: str) -> Wishlist:
        stmt = select(Wishlist).where(Wishlist.user_id == user_id, Wishlist.game_id == game_id)
        result = await self.session.execute(stmt)
        item = result.scalars().first()
        if not item:
            item = Wishlist(user_id=user_id, game_id=game_id)
            self.session.add(item)
            await self.session.flush()
        return item

    async def remove_from_wishlist(self, user_id: str, game_id: str) -> bool:
        stmt = delete(Wishlist).where(Wishlist.user_id == user_id, Wishlist.game_id == game_id)
        result = await self.session.execute(stmt)
        return result.rowcount > 0


class AnalyticsRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def record_event(
        self,
        event_name: str,
        user_id: Optional[str] = None,
        properties: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
    ) -> AnalyticsEvent:
        event = AnalyticsEvent(
            event_name=event_name,
            user_id=user_id,
            properties=properties or {},
            session_id=session_id,
        )
        self.session.add(event)
        await self.session.flush()
        return event
