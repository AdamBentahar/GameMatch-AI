"""
Recommendation Request and Response Schemas.
Deterministic structure returned by recommendation engine & API.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field
from app.schemas.game import GameResponse


class DimensionContribution(BaseModel):
    dimension: str
    display_name: str
    user_preference: float  # [0.0, 1.0]
    game_feature: float     # [0.0, 1.0]
    weight: float
    contribution_score: float  # positive or negative delta
    is_positive: bool
    summary: str


class RecommendationItem(BaseModel):
    game_id: str
    game: GameResponse
    score: float = Field(..., ge=0.0, le=100.0, description="Deterministic match score 0-100%")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Statistical confidence score 0.0-1.0")
    confidence_label: str  # "Low", "Moderate", "High", "Very High"
    positive_dimensions: List[DimensionContribution]
    negative_dimensions: List[DimensionContribution]
    supporting_features: List[str]
    business_rule_flags: List[str] = Field(default_factory=list)
    vector_version: str
    cached_explanation: Optional[Dict[str, Any]] = None
    recommendation_reason: Optional[str] = None
    matched_dimensions: List[str] = Field(default_factory=list)
    similar_to: Optional[str] = None
    strategy: str = "for_you"
    potential_mismatches: List[str] = Field(default_factory=list)


class RecommendationListResponse(BaseModel):
    items: List[RecommendationItem]
    total: int
    user_ratings_count: int
    user_confidence_score: float
    generated_at: datetime
    vector_version: str
    strategy: str = "for_you"



class RecommendationFeedbackRequest(BaseModel):
    feedback: str = Field(..., description="'helpful', 'not_interested', 'already_played', 'hide'")
    notes: Optional[str] = None
