"""
Ratings API Endpoints.
HTTP routing only.
"""

from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.base import get_db
from app.models.user import User
from app.api.deps import get_current_user
from app.schemas.rating import (
    RatingCreateRequest,
    RatingBatchCreateRequest,
    RatingResponse,
    RatingWithGameResponse,
)
from app.services.rating_service import RatingService

router = APIRouter(prefix="/ratings", tags=["Ratings"])


@router.post("", response_model=RatingResponse, status_code=status.HTTP_201_CREATED)
async def submit_rating(
    data: RatingCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = RatingService(db)
    return await service.submit_rating(current_user.id, data)


@router.post("/batch", response_model=List[RatingResponse], status_code=status.HTTP_201_CREATED)
async def submit_batch_ratings(
    data: RatingBatchCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = RatingService(db)
    return await service.submit_batch_ratings(current_user.id, data)


@router.get("", response_model=List[RatingWithGameResponse])
async def get_user_ratings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = RatingService(db)
    return await service.get_user_ratings(current_user.id)


@router.delete("/{game_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_rating(
    game_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = RatingService(db)
    await service.delete_rating(current_user.id, game_id)
