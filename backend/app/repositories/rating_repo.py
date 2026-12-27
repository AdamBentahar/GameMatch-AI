"""
User Rating Database Repository.
Strict database access only - no business logic.
"""

from typing import Optional, List, Tuple, Dict, Any
from sqlalchemy import select, func, desc, delete
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.rating import UserRating
from app.models.game import Game


class RatingRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_user_and_game(self, user_id: str, game_id: str) -> Optional[UserRating]:
        stmt = select(UserRating).where(
            UserRating.user_id == user_id,
            UserRating.game_id == game_id,
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def get_all_for_user(self, user_id: str) -> List[UserRating]:
        stmt = (
            select(UserRating)
            .options(selectinload(UserRating.game))
            .where(UserRating.user_id == user_id)
            .order_by(desc(UserRating.created_at))
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_rated_game_ids_for_user(self, user_id: str) -> List[str]:
        stmt = select(UserRating.game_id).where(UserRating.user_id == user_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_for_user(self, user_id: str) -> int:
        stmt = select(func.count(UserRating.id)).where(UserRating.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def upsert_rating(
        self,
        user_id: str,
        game_id: str,
        overall_rating: float,
        dimension_ratings: Optional[Dict[str, float]] = None,
        review_text: Optional[str] = None,
        playtime_hours: Optional[float] = None,
    ) -> UserRating:
        rating = await self.get_by_user_and_game(user_id, game_id)
        if rating:
            rating.overall_rating = overall_rating
            rating.dimension_ratings = dimension_ratings
            if review_text is not None:
                rating.review_text = review_text
            if playtime_hours is not None:
                rating.playtime_hours = playtime_hours
        else:
            rating = UserRating(
                user_id=user_id,
                game_id=game_id,
                overall_rating=overall_rating,
                dimension_ratings=dimension_ratings,
                review_text=review_text,
                playtime_hours=playtime_hours,
            )
            self.session.add(rating)

        await self.session.flush()
        return rating

    async def delete_rating(self, user_id: str, game_id: str) -> bool:
        stmt = delete(UserRating).where(
            UserRating.user_id == user_id,
            UserRating.game_id == game_id,
        )
        result = await self.session.execute(stmt)
        return result.rowcount > 0
