"""
User profile and taste profile schemas with Pydantic V2 ConfigDict.
"""

from typing import Optional, Dict, Any, List
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    display_name: str
    subscription_tier: str
    is_active: bool
    is_admin: bool
    steam_id: Optional[str] = None
    avatar_url: Optional[str] = None
    last_login_at: Optional[datetime] = None
    onboarding_completed: bool
    preference_vector: Optional[Dict[str, float]] = None
    custom_dimension_weights: Optional[Dict[str, float]] = None
    created_at: datetime
    updated_at: datetime


class UserUpdatePreferences(BaseModel):
    display_name: Optional[str] = None
    custom_dimension_weights: Optional[Dict[str, float]] = None
    steam_id: Optional[str] = None


class TasteProfileDimension(BaseModel):
    dimension_key: str
    display_name: str
    score: float  # 0.0 - 1.0
    weight: float
    description: str
    low_label: str
    high_label: str


class TasteProfileResponse(BaseModel):
    user_id: str
    onboarding_completed: bool
    total_ratings_count: int
    confidence_level: str  # "Low", "Moderate", "High", "Very High"
    primary_archetype: str  # e.g., "Story & Lore Seeker", "Hardcore Tactician", "Emergent Explorer"
    archetype_description: str
    dimensions: List[TasteProfileDimension]
    strongest_affinities: List[str]
    weakest_affinities: List[str]

    # Phase 4 Multi-Layer Profile Extensions
    multi_layer_profile: Optional[Dict[str, Any]] = None
    positive_preferences: Optional[Dict[str, Any]] = None
    negative_preferences: Optional[Dict[str, Any]] = None
    session_preferences: Optional[Dict[str, Any]] = None
    explanation: Optional[Dict[str, Any]] = None
