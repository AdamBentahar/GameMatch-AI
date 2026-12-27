"""
GameMedia and Screenshot Schemas with Pydantic V2 ConfigDict.
"""

from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class GameMediaBase(BaseModel):
    media_type: str = Field(default="screenshot", description="'cover', 'screenshot', 'artwork', 'background', 'trailer'")
    url: str
    thumbnail_url: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    provider: str = "local_seed"
    external_id: Optional[str] = None
    sort_order: int = 0
    is_primary: bool = False


class GameMediaCreate(GameMediaBase):
    pass


class GameMediaResponse(GameMediaBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    game_id: str
    created_at: datetime
    updated_at: datetime


class NormalizedMediaItem(BaseModel):
    media_type: str  # 'cover', 'screenshot', 'artwork', 'background', 'trailer'
    url: str
    thumbnail_url: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    provider: str = "igdb"
    external_id: Optional[str] = None
    sort_order: int = 0
    is_primary: bool = False


class NormalizedGameMedia(BaseModel):
    cover: Optional[NormalizedMediaItem] = None
    background: Optional[NormalizedMediaItem] = None
    screenshots: List[NormalizedMediaItem] = Field(default_factory=list)
    artworks: List[NormalizedMediaItem] = Field(default_factory=list)
    trailers: List[NormalizedMediaItem] = Field(default_factory=list)


class GameMediaGalleryResponse(BaseModel):
    game_id: str
    game_title: str
    cover: Optional[GameMediaResponse] = None
    background: Optional[GameMediaResponse] = None
    screenshots: List[GameMediaResponse] = Field(default_factory=list)
    artworks: List[GameMediaResponse] = Field(default_factory=list)
    trailers: List[GameMediaResponse] = Field(default_factory=list)
    total_items: int = 0
