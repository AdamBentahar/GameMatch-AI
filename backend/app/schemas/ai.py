"""
AI Explanation Request, Context, and Response Schemas.
Enforces strict Pydantic validation on all LLM outputs.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class AIExplanationRequest(BaseModel):
    game_id: str
    include_spoilers: bool = False
    tone_preference: Optional[str] = Field(default="balanced", description="'concise', 'in_depth', 'balanced'")


class AIExplanationPayload(BaseModel):
    """
    Validated response schema returned by the AIService.
    Must adhere strictly to PRD specifications.
    """
    summary: str = Field(..., description="High-level narrative summary of why this game was recommended.")
    why_match: List[str] = Field(..., min_length=1, description="2-4 bullet points highlighting specific match reasons.")
    potential_mismatch: List[str] = Field(default_factory=list, description="0-2 caveats or friction points.")
    spoiler_free: bool = Field(default=True, description="Flag asserting response is spoiler-free.")
    model_used: Optional[str] = None
    cached: bool = False


class AIExplanationContext(BaseModel):
    """
    ONLY allowed inputs to the AI Layer.
    NEVER includes raw candidate lists, recalculation rights, or score modification permissions.
    """
    game_title: str
    game_genres: List[str]
    game_platforms: List[str]
    game_description: str
    game_tags: List[str]
    final_score: float
    confidence: float
    confidence_label: str
    positive_dimensions: List[Dict[str, Any]]
    negative_dimensions: List[Dict[str, Any]]
    user_top_affinities: List[str]
    include_spoilers: bool = False
    tone_preference: str = "balanced"
