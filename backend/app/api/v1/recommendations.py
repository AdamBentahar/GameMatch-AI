"""
Recommendations API Endpoints.
HTTP routing only.
"""

from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.base import get_db
from app.models.user import User
from app.api.deps import get_current_user
from app.schemas.recommendation import (
    RecommendationListResponse,
    RecommendationFeedbackRequest,
)
from app.services.recommendation_service import RecommendationService

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])


@router.get("", response_model=RecommendationListResponse)
async def get_recommendations(
    strategy: str = Query(
        default="for_you",
        description="'for_you', 'because_liked', 'hidden_gems', 'short_games', 'deep_stories', 'challenge', 'discover_different', 'favorites'"
    ),
    seed_game_id: Optional[str] = Query(None, description="Anchor game ID for 'because_liked' strategy"),
    platforms: Optional[List[str]] = Query(None, description="Platform filter"),
    genres: Optional[List[str]] = Query(None, description="Genre filter"),
    max_content_rating: Optional[str] = Query(None, description="Content rating ceiling: E, E10+, T, M"),
    max_price: Optional[float] = Query(None, ge=0.0, description="Max game price"),
    exclude_seen: bool = Query(default=True, description="Exclude dismissed or ignored games"),
    exclude_owned: bool = Query(default=True, description="Exclude already rated games"),
    limit: int = Query(default=20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = RecommendationService(db)
    return await service.get_personalized_recommendations(
        user_id=current_user.id,
        strategy=strategy,
        seed_game_id=seed_game_id,
        platform_filter=platforms,
        genre_filter=genres,
        max_content_rating=max_content_rating,
        max_price=max_price,
        exclude_seen=exclude_seen,
        exclude_owned=exclude_owned,
        limit=limit,
    )


@router.get("/{game_id}/explain")
async def get_recommendation_explanation(
    game_id: str,
    spoilers: bool = Query(default=False),
    tone: str = Query(default="balanced"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    service = RecommendationService(db)
    return await service.get_game_recommendation_and_explanation(
        user_id=current_user.id,
        game_id=game_id,
        include_spoilers=spoilers,
        tone=tone,
    )


@router.post("/{recommendation_id}/feedback")
async def submit_feedback(
    recommendation_id: str,
    data: RecommendationFeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = RecommendationService(db)
    success = await service.submit_recommendation_feedback(
        recommendation_id=recommendation_id,
        user_id=current_user.id,
        feedback=data.feedback,
    )
    return {"success": success}
