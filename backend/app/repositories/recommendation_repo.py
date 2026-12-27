"""
Recommendation History Database Repository.
Strict database access only.
"""

from typing import Optional, List, Dict, Any
from sqlalchemy import select, desc, delete
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.recommendation import RecommendationHistory


class RecommendationRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_latest_for_user(self, user_id: str, limit: int = 20) -> List[RecommendationHistory]:
        stmt = (
            select(RecommendationHistory)
            .options(selectinload(RecommendationHistory.game))
            .where(RecommendationHistory.user_id == user_id)
            .order_by(desc(RecommendationHistory.created_at))
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_user_and_game(self, user_id: str, game_id: str) -> Optional[RecommendationHistory]:
        stmt = (
            select(RecommendationHistory)
            .options(selectinload(RecommendationHistory.game))
            .where(
                RecommendationHistory.user_id == user_id,
                RecommendationHistory.game_id == game_id,
            )
            .order_by(desc(RecommendationHistory.created_at))
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def save_recommendation(
        self,
        user_id: str,
        game_id: str,
        score: float,
        confidence: float,
        vector_version: str,
        positive_dimensions: List[Dict[str, Any]],
        negative_dimensions: List[Dict[str, Any]],
        explanation_cache_key: Optional[str] = None,
        cached_explanation: Optional[Dict[str, Any]] = None,
    ) -> RecommendationHistory:
        rec = RecommendationHistory(
            user_id=user_id,
            game_id=game_id,
            score=score,
            confidence=confidence,
            vector_version=vector_version,
            positive_dimensions=positive_dimensions,
            negative_dimensions=negative_dimensions,
            explanation_cache_key=explanation_cache_key,
            cached_explanation=cached_explanation,
        )
        self.session.add(rec)
        await self.session.flush()
        return rec

    async def save_batch(self, recs: List[RecommendationHistory]) -> None:
        self.session.add_all(recs)
        await self.session.flush()

    async def update_feedback(
        self,
        recommendation_id: str,
        user_id: str,
        feedback: str
    ) -> Optional[RecommendationHistory]:
        stmt = select(RecommendationHistory).where(
            RecommendationHistory.id == recommendation_id,
            RecommendationHistory.user_id == user_id,
        )
        result = await self.session.execute(stmt)
        rec = result.scalars().first()
        if rec:
            rec.user_feedback = feedback
            await self.session.flush()
        return rec
