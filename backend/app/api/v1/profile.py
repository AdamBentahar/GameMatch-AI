"""
Profile and Taste Profile API Endpoints.
"""

from typing import Dict, Any
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.base import get_db
from app.models.user import User
from app.api.deps import get_current_user
from app.schemas.user import TasteProfileResponse, UserUpdatePreferences, UserResponse
from app.services.rating_service import RatingService
from app.repositories.user_repo import UserRepository

router = APIRouter(prefix="/profile", tags=["Profile"])


@router.get("/taste-profile", response_model=TasteProfileResponse)
async def get_taste_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = RatingService(db)
    return await service.get_taste_profile(current_user.id)


@router.put("/preferences", response_model=UserResponse)
async def update_preferences(
    data: UserUpdatePreferences,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user_repo = UserRepository(db)
    if data.custom_dimension_weights is not None:
        await user_repo.update_custom_weights(current_user.id, data.custom_dimension_weights)
    if data.display_name or data.steam_id:
        await user_repo.update_profile(current_user.id, display_name=data.display_name, steam_id=data.steam_id)

    updated_user = await user_repo.get_by_id(current_user.id)
    return UserResponse.model_validate(updated_user)
