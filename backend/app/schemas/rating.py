"""
User Ratings Schemas with Pydantic V2 ConfigDict.
"""

from typing import Optional, Dict, Any, List
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class RatingCreateRequest(BaseModel):
    game_id: str
    overall_rating: float = Field(..., ge=1.0, le=5.0, description="Rating between 1.0 and 5.0 stars")
    dimension_ratings: Optional[Dict[str, float]] = Field(
        default=None,
        description="Optional granular ratings per dimension (1.0 - 5.0)"
    )
    review_text: Optional[str] = Field(default=None, max_length=2000)
    playtime_hours: Optional[float] = Field(default=None, ge=0.0)


class RatingBatchCreateRequest(BaseModel):
    ratings: List[RatingCreateRequest]


class RatingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    game_id: str
    overall_rating: float
    dimension_ratings: Optional[Dict[str, float]] = None
    review_text: Optional[str] = None
    playtime_hours: Optional[float] = None
    created_at: datetime
    updated_at: datetime


class RatingWithGameResponse(RatingResponse):
    game_title: str
    game_slug: str
    game_cover_image: str
