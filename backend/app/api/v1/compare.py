"""
Compare API Endpoint.
"""

from typing import List
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.base import get_db
from app.models.user import User
from app.api.deps import get_optional_current_user
from app.schemas.compare import CompareResponse
from app.services.compare_service import CompareService

router = APIRouter(prefix="/compare", tags=["Compare"])


class CompareRequest(BaseModel):
    game_ids: List[str] = Field(..., min_length=2, max_length=4, description="List of 2 to 4 game UUIDs to compare")


@router.post("", response_model=CompareResponse)
async def compare_games(
    data: CompareRequest,
    current_user: User = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = CompareService(db)
    user_id = current_user.id if current_user else None
    return await service.compare_games(game_ids=data.game_ids, user_id=user_id)
