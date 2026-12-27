"""
Admin Ingestion and Catalogue Management API Endpoints.
Provides complete control over full-catalogue discovery, resumption,
multi-stage asynchronous enrichment, retry queues, and health metrics.
"""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, Query, BackgroundTasks, Body
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.models.base import get_db, AsyncSessionLocal
from app.models.game import Game
from app.models.media import GameMedia
from app.models.ingestion import GameExternalId, CatalogueImportJob
from app.schemas.ingestion import (
    CatalogueImportJobCreate,
    CatalogueImportJobResponse,
    CatalogueStatsResponse,
)
from app.schemas.game import GameResponse
from app.services.ingestion_service import IngestionService
from app.repositories.ingestion_repo import IngestionRepository


router = APIRouter(prefix="/admin/ingestion", tags=["Admin Ingestion"])


async def _background_discovery_worker(job_id: str, batch_limit: Optional[int] = None):
    """
    Isolated async background worker for continuous discovery.
    Runs asynchronously without holding the HTTP connection open.
    """
    async with AsyncSessionLocal() as session:
        service = IngestionService(session)
        await service.run_full_discovery_pipeline(batch_limit=batch_limit, job_id=job_id)


async def _background_enrichment_worker(batch_size: int = 50):
    """
    Isolated async background worker for batch enrichment.
    """
    async with AsyncSessionLocal() as session:
        service = IngestionService(session)
        await service.batch_enrich_pending(batch_size=batch_size)


@router.get("/stats", response_model=CatalogueStatsResponse)
async def get_catalogue_stats(
    db: AsyncSession = Depends(get_db)
):
    service = IngestionService(db)
    return await service.get_stats()


@router.get("/jobs", response_model=List[CatalogueImportJobResponse])
async def list_import_jobs(
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    service = IngestionService(db)
    return await service.list_jobs(limit=limit)


@router.post("/jobs/start", response_model=CatalogueImportJobResponse)
async def start_discovery_import(
    background_tasks: BackgroundTasks,
    payload: Optional[Dict[str, Any]] = Body(default=None),
    batch_limit: Optional[int] = Query(default=None, ge=1),
    db: AsyncSession = Depends(get_db)
):
    """
    Starts or resumes a full Steam catalogue discovery job in the background.
    Returns immediately with the active job state.
    """
    repo = IngestionRepository(db)
    job = await repo.get_or_create_resumable_job(provider="steam", job_type="discovery", batch_size=1000)

    # Queue background task
    effective_limit = batch_limit or (payload.get("batch_limit") if payload else None)
    background_tasks.add_task(_background_discovery_worker, job.id, effective_limit)

    return CatalogueImportJobResponse.model_validate(job)


@router.post("/jobs/resume", response_model=CatalogueImportJobResponse)
async def resume_import_job(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Resumes the most recent paused discovery job from its checkpoint cursor.
    """
    repo = IngestionRepository(db)
    job = await repo.get_or_create_resumable_job(provider="steam", job_type="discovery")
    background_tasks.add_task(_background_discovery_worker, job.id)
    return CatalogueImportJobResponse.model_validate(job)


@router.post("/jobs/pause", response_model=Dict[str, Any])
async def pause_import_jobs(
    db: AsyncSession = Depends(get_db)
):
    """
    Pauses all active running import jobs safely, persisting checkpoint cursors.
    """
    service = IngestionService(db)
    count = await service.pause_import_jobs()
    return {"message": f"Successfully paused {count} active import jobs", "paused_count": count}


@router.post("/jobs/retry-failed", response_model=Dict[str, Any])
async def retry_failed_games(
    db: AsyncSession = Depends(get_db)
):
    """
    Re-queues all failed discovery/enrichment games so they can be reprocessed.
    """
    service = IngestionService(db)
    count = await service.retry_failed_discovery()
    return {"message": f"Re-queued {count} failed games for retry", "requeued_count": count}


@router.post("/jobs/refresh", response_model=CatalogueImportJobResponse)
async def refresh_catalogue_incremental(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Triggers an incremental sync to discover newly added games without rebuilding the catalogue.
    """
    repo = IngestionRepository(db)
    job = await repo.create_import_job(provider="steam", job_type="discovery", batch_size=500)
    background_tasks.add_task(_background_discovery_worker, job.id, 5)
    return CatalogueImportJobResponse.model_validate(job)


@router.post("/games/{identifier}/enrich", response_model=GameResponse)
async def enrich_single_game(
    identifier: str,
    db: AsyncSession = Depends(get_db)
):
    service = IngestionService(db)
    enriched = await service.enrich_single_game(identifier)
    return GameResponse.model_validate(enriched)


@router.post("/enrich-batch", response_model=Dict[str, int])
async def enrich_pending_batch(
    batch_size: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db)
):
    service = IngestionService(db)
    return await service.batch_enrich_pending(batch_size=batch_size)


@router.post("/rebuild-vectors", response_model=Dict[str, int])
async def rebuild_all_feature_vectors(
    db: AsyncSession = Depends(get_db)
):
    service = IngestionService(db)
    count = await service.rebuild_all_vectors()
    return {"rebuilt_count": count}


@router.get("/health-check", response_model=Dict[str, Any])
async def catalogue_health_check(
    db: AsyncSession = Depends(get_db)
):
    total_games = await db.scalar(select(func.count(Game.id))) or 0
    steam_links = await db.scalar(select(func.count(GameExternalId.id)).where(GameExternalId.provider == "steam")) or 0
    rawg_links = await db.scalar(select(func.count(GameExternalId.id)).where(GameExternalId.provider == "rawg")) or 0
    igdb_links = await db.scalar(select(func.count(GameExternalId.id)).where(GameExternalId.provider == "igdb")) or 0

    discovered = await db.scalar(select(func.count(Game.id)).where(Game.ingestion_status == "discovered")) or 0
    metadata_complete = await db.scalar(select(func.count(Game.id)).where(Game.ingestion_status == "metadata_complete")) or 0
    media_complete = await db.scalar(select(func.count(Game.id)).where(Game.ingestion_status == "media_complete")) or 0
    vector_complete = await db.scalar(select(func.count(Game.id)).where(Game.ingestion_status == "vector_complete")) or 0
    ready_games = await db.scalar(select(func.count(Game.id)).where(Game.ingestion_status == "ready")) or 0
    failed = await db.scalar(select(func.count(Game.id)).where(Game.ingestion_status == "failed")) or 0

    total_media = await db.scalar(select(func.count(GameMedia.id))) or 0
    screenshots = await db.scalar(select(func.count(GameMedia.id)).where(GameMedia.media_type == "screenshot")) or 0

    return {
        "total_games": total_games,
        "external_identities": {
            "steam": steam_links,
            "rawg": rawg_links,
            "igdb": igdb_links,
        },
        "lifecycle_status": {
            "discovered": discovered,
            "metadata_complete": metadata_complete,
            "media_complete": media_complete,
            "vector_complete": vector_complete,
            "ready": ready_games,
            "failed": failed,
        },
        "media_assets": {
            "total_media_items": total_media,
            "total_screenshots": screenshots,
        },
        "health_score": round(min(100.0, ((ready_games + discovered) / max(1, total_games)) * 100.0), 1) if total_games > 0 else 100.0,
    }

