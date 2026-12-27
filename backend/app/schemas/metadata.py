"""
Normalized Provider Game Metadata Schemas.
Used for cross-provider ingestion, identity matching, and fallback merging.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field
from app.schemas.media import NormalizedMediaItem


class NormalizedGameRecord(BaseModel):
    title: Optional[str] = None
    original_title: Optional[str] = None
    short_description: Optional[str] = None
    full_description: Optional[str] = None
    storyline: Optional[str] = None
    genres: List[str] = Field(default_factory=list)
    subgenres: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    developers: List[str] = Field(default_factory=list)
    publishers: List[str] = Field(default_factory=list)
    release_date: Optional[datetime] = None
    platforms: List[str] = Field(default_factory=list)
    gameplay_modes: List[str] = Field(default_factory=list)  # ["Single-player", "Co-op", "Multiplayer"]
    player_count: Optional[str] = None
    content_rating: Optional[str] = None
    game_engine: Optional[str] = None
    franchises: List[str] = Field(default_factory=list)
    series: List[str] = Field(default_factory=list)
    categories: List[str] = Field(default_factory=list)
    website: Optional[str] = None
    store_links: Dict[str, str] = Field(default_factory=dict)
    critic_score: Optional[int] = None
    user_score: Optional[float] = None
    popularity_score: float = 0.0
    playtime_main_hours: Optional[float] = None
    playtime_completionist_hours: Optional[float] = None
    base_price: Optional[float] = None
    currency: str = "USD"
    cover_image: Optional[str] = None
    banner_image: Optional[str] = None
    screenshots: List[NormalizedMediaItem] = Field(default_factory=list)
    external_ids: Dict[str, str] = Field(default_factory=dict)  # {"steam": "730", "rawg": "4200"}
