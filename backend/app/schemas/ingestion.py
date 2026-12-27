"""
Catalogue Ingestion Pydantic Schemas.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class CatalogueImportJobBase(BaseModel):
    provider: str = "steam"
    job_type: str = "discovery"  # 'discovery', 'enrichment', 'vector_rebuild'


class CatalogueImportJobCreate(CatalogueImportJobBase):
    batch_size: int = Field(default=500, ge=10, le=5000)
    catalogue_mode: str = Field(default="quality_games", description="'quality_games', 'all_games', 'curated'")


class CatalogueImportJobResponse(CatalogueImportJobBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    status: str
    last_cursor: Optional[str] = None
    processed_count: int = 0
    imported_count: int = 0
    failed_count: int = 0
    error_message: Optional[str] = None
    metadata_stats: Dict[str, Any] = Field(default_factory=dict)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class CatalogueStatsResponse(BaseModel):
    total_games: int
    discovered: int
    metadata_complete: int
    media_complete: int
    vector_complete: int
    ready_games: int
    failed: int
    pending_enrichment: int = 0
    needs_enrichment: int = 0
    games_with_media_pct: float
    games_with_vector_pct: float
    health_score: float  # 0.0 - 100.0%
    active_jobs_count: int
    last_sync_at: Optional[datetime] = None
    provider_breakdown: Dict[str, int] = Field(default_factory=dict)
    latest_job: Optional[CatalogueImportJobResponse] = None

    # Recommendation Evaluation KPIs (Real data or None if insufficient telemetry)
    recommendation_ctr: Optional[float] = None
    wishlist_conversion: Optional[float] = None
    average_match_score: Optional[float] = None
    dismissal_rate: Optional[float] = None
    top_strategies: Dict[str, int] = Field(default_factory=dict)
    most_successful_recommendations: List[Dict[str, Any]] = Field(default_factory=list)



class ExternalGameIdResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    game_id: str
    provider: str
    external_id: str
    external_url: Optional[str] = None
    last_synced_at: Optional[datetime] = None


class DiscoveredGamePayload(BaseModel):
    provider: str = "steam"
    external_id: str
    title: str
    external_url: Optional[str] = None
    initial_metadata: Dict[str, Any] = Field(default_factory=dict)
