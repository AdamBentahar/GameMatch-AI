"""
Games API Endpoints.
HTTP routing only.
"""

from typing import Optional, List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.base import get_db
from app.schemas.game import GameResponse, GameSearchFilter, PaginatedGamesResponse
from app.services.game_service import GameService

router = APIRouter(prefix="/games", tags=["Games"])


@router.get("/trending", response_model=List[GameResponse])
async def get_trending_games(
    limit: int = Query(default=8, ge=1, le=20),
    db: AsyncSession = Depends(get_db)
):
    service = GameService(db)
    return await service.get_trending(limit=limit)


@router.get("/search", response_model=PaginatedGamesResponse)
async def search_games(
    q: Optional[str] = Query(None, description="Search query across title, description, developer"),
    genres: Optional[List[str]] = Query(None, description="Genre filters"),
    platforms: Optional[List[str]] = Query(None, description="Platform filters"),
    max_price: Optional[float] = Query(None, ge=0.0, description="Max base price in USD"),
    min_critic_score: Optional[int] = Query(None, ge=0, le=100),
    sort_by: Optional[str] = Query(None, description="Sort order: critic_score, title, price_asc, price_desc, release_date"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    service = GameService(db)
    filters = GameSearchFilter(
        q=q,
        genres=genres,
        platforms=platforms,
        max_price=max_price,
        min_critic_score=min_critic_score,
        sort_by=sort_by,
        page=page,
        page_size=page_size,
    )
    return await service.search_games(filters)


from app.schemas.media import GameMediaGalleryResponse
from app.services.media_service import GameMediaService
from app.ingestion.pipeline.enrichment_queue import enrichment_queue, PRIORITY_HIGH


@router.get("/platforms/stats")
async def get_platform_statistics(db: AsyncSession = Depends(get_db)):
    """Retrieve canonical relational platform statistics and audit breakdown."""
    service = GameService(db)
    return await service.get_platform_stats()


@router.get("/{identifier}", response_model=GameResponse)
async def get_game_details(
    identifier: str,
    db: AsyncSession = Depends(get_db)
):
    service = GameService(db)
    game = await service.get_by_id_or_slug(identifier)
    
    # On-demand enrichment: if data is incomplete or un-enriched, enqueue with high priority
    if game and (game.quality_score < 70.0 or game.ingestion_status != "ready"):
        enrichment_queue.enqueue(game.id, priority=PRIORITY_HIGH)

    return game


@router.get("/{identifier}/status")
async def get_game_enrichment_status(
    identifier: str,
    db: AsyncSession = Depends(get_db)
):
    service = GameService(db)
    game = await service.get_by_id_or_slug(identifier)
    return {
        "id": game.id,
        "title": game.title,
        "ingestion_status": game.ingestion_status,
        "quality_score": game.quality_score,
        "metadata_completeness": game.metadata_completeness,
        "media_completeness": game.media_completeness,
        "feature_completeness": game.feature_completeness,
        "screenshot_count": len(game.media_items),
        "is_ready": game.quality_score >= 70.0 or game.ingestion_status == "ready",
        "last_enriched_at": game.last_enriched_at,
    }


@router.get("/{identifier}/media", response_model=GameMediaGalleryResponse)
async def get_game_media(
    identifier: str,
    db: AsyncSession = Depends(get_db)
):
    media_service = GameMediaService(db)
    return await media_service.get_game_media_gallery(identifier)


@router.post("/{identifier}/sync-media", response_model=GameMediaGalleryResponse)
async def sync_game_media(
    identifier: str,
    force: bool = Query(default=False),
    db: AsyncSession = Depends(get_db)
):
    media_service = GameMediaService(db)
    return await media_service.sync_game_media(identifier, force=force)


