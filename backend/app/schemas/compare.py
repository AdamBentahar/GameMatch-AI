"""
Game Compare Request and Response Schemas.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from app.schemas.game import GameResponse


class GameCompareItem(BaseModel):
    game: GameResponse
    match_score: Optional[float] = None
    confidence: Optional[float] = None
    strengths: List[str]
    potential_drawbacks: List[str]
    dimension_scores: Dict[str, float]


class CompareResponse(BaseModel):
    games: List[GameCompareItem]
    common_genres: List[str]
    divergent_dimensions: List[str]
    dimension_comparison: Dict[str, Dict[str, float]]  # dimension_key -> { game_id: score }
    summary: str
