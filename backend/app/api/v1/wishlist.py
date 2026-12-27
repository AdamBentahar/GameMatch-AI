"""
Wishlist and Analytics API Endpoints.
"""

from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.base import get_db
from app.models.user import User
from app.api.deps import get_current_user
from app.repositories.wishlist_repo import WishlistRepository, AnalyticsRepository
from app.repositories.game_repo import GameRepository
from app.middleware.error_handler import APIError
from app.schemas.analytics import AnalyticsEventCreate, AnalyticsEventResponse
from app.schemas.game import GameResponse

wishlist_router = APIRouter(prefix="/wishlist", tags=["Wishlist"])
analytics_router = APIRouter(prefix="/analytics", tags=["Analytics"])


@wishlist_router.get("")
async def get_wishlist(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = WishlistRepository(db)
    items = await repo.get_user_wishlist(current_user.id)
    return [
        {
            "id": w.id,
            "game_id": w.game_id,
            "notify_on_sale": w.notify_on_sale,
            "target_price": w.target_price,
            "game": GameResponse.model_validate(w.game) if w.game else None,
            "created_at": w.created_at,
        }
        for w in items
    ]


@wishlist_router.post("/{game_id}", status_code=status.HTTP_201_CREATED)
async def add_to_wishlist(
    game_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    game_repo = GameRepository(db)
    game = await game_repo.get_by_id(game_id)
    if not game:
        game = await game_repo.get_by_slug(game_id)
    if not game:
        raise APIError(
            code="GAME_NOT_FOUND",
            message=f"Game '{game_id}' does not exist.",
            status_code=404,
        )

    repo = WishlistRepository(db)
    item = await repo.add_to_wishlist(current_user.id, game.id)
    return {"id": item.id, "game_id": item.game_id, "status": "added"}


@wishlist_router.delete("/{game_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_from_wishlist(
    game_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    game_repo = GameRepository(db)
    game = await game_repo.get_by_id(game_id)
    if not game:
        game = await game_repo.get_by_slug(game_id)
    target_id = game.id if game else game_id

    repo = WishlistRepository(db)
    await repo.remove_from_wishlist(current_user.id, target_id)


@analytics_router.post("/event", response_model=AnalyticsEventResponse, status_code=status.HTTP_201_CREATED)
async def record_analytics_event(
    data: AnalyticsEventCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = AnalyticsRepository(db)
    event = await repo.record_event(
        event_name=data.event_name,
        user_id=current_user.id if current_user else None,
        properties=data.properties,
        session_id=data.session_id,
    )
    return AnalyticsEventResponse.model_validate(event)
