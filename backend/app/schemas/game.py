"""
Game and Catalog Schemas with Pydantic V2 ConfigDict.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict, field_validator
from app.utils.text_sanitizer import sanitize_title, sanitize_text, sanitize_list
from app.utils.platform_normalizer import normalize_platform_list


class GameBase(BaseModel):
    title: str
    slug: str
    tagline: Optional[str] = None
    description: Optional[str] = "Description unavailable."
    cover_image: Optional[str] = ""
    banner_image: Optional[str] = None
    developer: Optional[str] = None
    publisher: Optional[str] = None
    release_date: Optional[datetime] = None
    base_price: float = 0.0
    currency: str = "USD"
    critic_score: Optional[int] = None
    user_score: Optional[float] = None
    content_rating: str = "T"
    platforms: List[str] = Field(default_factory=list)
    genres: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    feature_vector: Dict[str, float]
    game_metadata: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, v: Any) -> str:
        return sanitize_title(str(v)) if v is not None else "Untitled Game"

    @field_validator("description", "tagline", "short_description", "storyline", mode="before")
    @classmethod
    def clean_description_fields(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_text(str(v))
        return cleaned if cleaned else None

    @field_validator("platforms", mode="before")
    @classmethod
    def clean_platforms(cls, v: Any) -> List[str]:
        if not v or not isinstance(v, list):
            return []
        return normalize_platform_list(v)

    @field_validator("genres", "tags", "subgenres", "categories", mode="before")
    @classmethod
    def clean_lists(cls, v: Any) -> List[str]:
        if not v or not isinstance(v, list):
            return []
        return sanitize_list(v)


    # Enriched real metadata fields
    original_title: Optional[str] = None
    short_description: Optional[str] = None
    storyline: Optional[str] = None
    subgenres: List[str] = Field(default_factory=list)
    gameplay_modes: List[str] = Field(default_factory=list)
    player_count: Optional[str] = None
    game_engine: Optional[str] = None
    franchises: List[str] = Field(default_factory=list)
    series: List[str] = Field(default_factory=list)
    categories: List[str] = Field(default_factory=list)
    website: Optional[str] = None
    store_links: Dict[str, str] = Field(default_factory=dict)
    popularity_score: float = 0.0
    playtime_main_hours: Optional[float] = None
    playtime_completionist_hours: Optional[float] = None

    # Quality and completeness
    metadata_completeness: float = 0.0
    media_completeness: float = 0.0
    feature_completeness: float = 0.0
    quality_score: float = 0.0
    enrichment_priority: int = 0
    ingestion_status: str = "ready"
    last_enriched_at: Optional[datetime] = None


from app.schemas.media import GameMediaResponse


class GameResponse(GameBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    external_id: Optional[str] = None
    media_items: List[GameMediaResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime




class GameSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    slug: str
    cover_image: str
    genres: List[str]
    platforms: List[str]
    base_price: float
    currency: str
    critic_score: Optional[int]
    content_rating: str

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, v: Any) -> str:
        return sanitize_title(str(v)) if v is not None else "Untitled Game"

    @field_validator("platforms", mode="before")
    @classmethod
    def clean_platforms(cls, v: Any) -> List[str]:
        if not v or not isinstance(v, list):
            return []
        return normalize_platform_list(v)

    @field_validator("genres", mode="before")
    @classmethod
    def clean_genres(cls, v: Any) -> List[str]:
        if not v or not isinstance(v, list):
            return []
        return sanitize_list(v)



class GameSearchFilter(BaseModel):
    q: Optional[str] = None
    genres: Optional[List[str]] = None
    platforms: Optional[List[str]] = None
    max_price: Optional[float] = None
    min_critic_score: Optional[int] = None
    sort_by: Optional[str] = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class PaginatedGamesResponse(BaseModel):
    items: List[GameResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
