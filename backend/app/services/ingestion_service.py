"""
Catalogue Ingestion Service.
Orchestrates high-scale Steam discovery, deduplication, asynchronous multi-stage enrichment,
and deterministic 11-D feature vector generation across the entire provider catalogue.
"""

import logging
import asyncio
import time
from typing import Optional, List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone

from app.models.game import Game
from app.models.ingestion import CatalogueImportJob
from app.repositories.game_repo import GameRepository
from app.repositories.media_repo import MediaRepository
from app.repositories.ingestion_repo import IngestionRepository
from app.ingestion.providers.steam_catalog import SteamCatalogProvider
from app.ingestion.providers.steam_details import SteamDetailsProvider
from app.ingestion.pipeline.feature_vectors import DeterministicVectorGenerator
from app.schemas.ingestion import (
    CatalogueImportJobResponse,
    CatalogueStatsResponse,
    DiscoveredGamePayload,
)
from app.schemas.media import NormalizedMediaItem
from app.config.settings import settings


logger = logging.getLogger(__name__)


class IngestionService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.ingestion_repo = IngestionRepository(session)
        self.game_repo = GameRepository(session)
        self.media_repo = MediaRepository(session)
        self.steam_catalog = SteamCatalogProvider(api_key=getattr(settings, "STEAM_API_KEY", None))
        self.steam_details = SteamDetailsProvider()

    async def get_stats(self) -> CatalogueStatsResponse:
        return await self.ingestion_repo.get_catalogue_stats()

    async def list_jobs(self, limit: int = 20) -> List[CatalogueImportJobResponse]:
        jobs = await self.ingestion_repo.list_jobs(limit=limit)
        return [CatalogueImportJobResponse.model_validate(j) for j in jobs]

    async def run_full_discovery_pipeline(
        self,
        batch_limit: Optional[int] = None,
        job_id: Optional[str] = None,
    ) -> CatalogueImportJobResponse:
        """
        Executes continuous paginated Steam discovery until the catalogue is exhausted.
        Resumes seamlessly from the previous checkpoint.
        Phase 1: Pure Discovery. Does NOT block on media/metadata enrichment.
        """
        if job_id:
            job = await self.ingestion_repo.get_job_by_id(job_id)
        else:
            job = await self.ingestion_repo.get_or_create_resumable_job(
                provider="steam",
                job_type="discovery",
                batch_size=1000,
            )

        if not job:
            job = await self.ingestion_repo.create_import_job(
                provider="steam",
                job_type="discovery",
                batch_size=1000,
            )

        current_cursor = job.last_cursor
        total_processed = job.processed_count or 0
        total_imported = job.imported_count or 0
        total_failed = job.failed_count or 0
        batch_count = 0
        start_time = time.time()

        logger.info(
            f"[CATALOGUE DISCOVERY] Starting/Resuming full discovery job {job.id} "
            f"from cursor: {current_cursor} | Provider: {job.provider}"
        )

        while True:
            # Check if user requested pause
            current_db_job = await self.ingestion_repo.get_job_by_id(job.id)
            if current_db_job and current_db_job.status == "paused":
                logger.info(f"[CATALOGUE DISCOVERY] Job {job.id} was paused by user. Checkpoint safely saved.")
                return CatalogueImportJobResponse.model_validate(current_db_job)

            batch_count += 1
            batch_start = time.time()

            try:
                batch_result = await self.steam_catalog.fetch_app_batch(cursor=current_cursor)
                items = batch_result.get("items", [])
                next_cursor = batch_result.get("next_cursor")
                has_more = batch_result.get("has_more", False)
                total_in_batch = batch_result.get("total_in_batch", len(items))

                if items:
                    upsert_res = await self.ingestion_repo.bulk_upsert_discovered_games(items)
                    inserted = upsert_res.get("inserted", 0)
                    total_imported += inserted
                    total_processed += total_in_batch
                else:
                    total_processed += total_in_batch

                current_cursor = next_cursor
                elapsed_minutes = max(0.1, (time.time() - start_time) / 60.0)
                rate_per_min = round(total_processed / elapsed_minutes, 1)

                # Update job checkpoint
                job_status = "running" if (has_more and next_cursor) else "completed"
                job = await self.ingestion_repo.update_job_checkpoint(
                    job_id=job.id,
                    cursor=current_cursor,
                    processed=total_processed,
                    imported=total_imported,
                    failed=total_failed,
                    status=job_status,
                    extra_stats={
                        "last_batch_items": len(items),
                        "total_batches": batch_count,
                        "last_batch_duration_sec": round(time.time() - batch_start, 2),
                        "discovery_rate_per_min": rate_per_min,
                        "last_batch_time": datetime.now(timezone.utc).isoformat(),
                    },
                )

                logger.info(
                    f"[CATALOGUE DISCOVERY] Batch {batch_count:03d} Complete | "
                    f"Received: {total_in_batch} | Accepted: {len(items)} | Total DB Imported: {total_imported} | "
                    f"Rate: {rate_per_min}/min | Next Cursor: {current_cursor}"
                )

                if not has_more or not next_cursor:
                    logger.info(f"[CATALOGUE DISCOVERY] Steam discovery reached END of catalogue. Job {job.id} completed.")
                    break

                if batch_limit and batch_count >= batch_limit:
                    logger.info(f"[CATALOGUE DISCOVERY] Reached configured batch limit ({batch_limit}). Checkpoint saved.")
                    break

                # Gentle pacing between page queries
                await asyncio.sleep(0.15)

            except Exception as e:
                logger.error(f"[CATALOGUE DISCOVERY] Error in batch {batch_count}: {e}")
                total_failed += 1
                job = await self.ingestion_repo.update_job_checkpoint(
                    job_id=job.id,
                    cursor=current_cursor,
                    processed=total_processed,
                    imported=total_imported,
                    failed=total_failed,
                    status="running",
                    error_message=str(e),
                )
                await asyncio.sleep(2.0)

        return CatalogueImportJobResponse.model_validate(job)

    async def pause_import_jobs(self) -> int:
        return await self.ingestion_repo.pause_active_jobs(provider="steam")

    async def retry_failed_discovery(self) -> int:
        return await self.ingestion_repo.requeue_failed_games()

    async def enrich_single_game(self, game_id_or_slug: str) -> Optional[Game]:
        """
        On-demand / asynchronous enrichment: Fetches authentic Steam store metadata,
        cover, backgrounds, screenshots, and computes deterministic 11-D vectors.
        """
        game = await self.game_repo.get_by_id(game_id_or_slug)
        if not game:
            game = await self.game_repo.get_by_slug(game_id_or_slug)

        if not game:
            return None

        # Determine Steam App ID
        app_id = game.external_id or game.game_metadata.get("steam_appid")
        if not app_id:
            vector = DeterministicVectorGenerator.generate_vector(
                tags=game.tags,
                genres=game.genres,
            )
            game.feature_vector = vector
            game.ingestion_status = "ready"
            await self.session.commit()
            return game

        details = await self.steam_details.fetch_game_details(str(app_id))
        if not details:
            # Mark metadata as partial so it doesn't block future discovery
            game.ingestion_status = "ready"
            await self.session.commit()
            return game

        # Update metadata
        game.title = details.get("title") or game.title
        game.description = details.get("description") or game.description
        game.tagline = details.get("tagline") or game.tagline
        game.cover_image = details.get("cover_image") or game.cover_image
        game.banner_image = details.get("banner_image") or game.banner_image
        game.developer = details.get("developer") or game.developer
        game.publisher = details.get("publisher") or game.publisher
        if details.get("release_date"):
            game.release_date = details["release_date"]
        game.base_price = details.get("base_price", game.base_price)
        game.currency = details.get("currency", "USD")
        if details.get("critic_score"):
            game.critic_score = details["critic_score"]
        game.content_rating = details.get("content_rating", "T")
        game.platforms = details.get("platforms", game.platforms)
        game.genres = details.get("genres", game.genres)
        game.tags = details.get("tags", game.tags)

        # 11-D Vector
        vector = DeterministicVectorGenerator.generate_vector(
            tags=game.tags,
            genres=game.genres,
        )
        game.feature_vector = vector

        # Save rich media gallery
        media_items_to_add: List[NormalizedMediaItem] = []
        if game.cover_image:
            media_items_to_add.append(
                NormalizedMediaItem(
                    media_type="cover",
                    url=game.cover_image,
                    thumbnail_url=game.cover_image,
                    provider="steam",
                    is_primary=True,
                    sort_order=0,
                )
            )
        if game.banner_image:
            media_items_to_add.append(
                NormalizedMediaItem(
                    media_type="background",
                    url=game.banner_image,
                    thumbnail_url=game.banner_image,
                    provider="steam",
                    is_primary=False,
                    sort_order=0,
                )
            )

        for s in details.get("screenshots", []):
            media_items_to_add.append(
                NormalizedMediaItem(
                    media_type="screenshot",
                    url=s["url"],
                    thumbnail_url=s.get("thumbnail_url", s["url"]),
                    width=s.get("width", 1920),
                    height=s.get("height", 1080),
                    provider="steam",
                    is_primary=False,
                    sort_order=s.get("sort_order", 1),
                )
            )

        if media_items_to_add:
            await self.media_repo.batch_upsert_media(game.id, media_items_to_add)

        game.ingestion_status = "ready"
        await self.session.commit()
        await self.session.refresh(game)
        return game

    async def batch_enrich_pending(self, batch_size: int = 50) -> Dict[str, int]:
        """
        Enriches pending discovered games with store details and screenshots.
        Separated from discovery so discovery speed is never impaired.
        """
        pending_games = await self.ingestion_repo.get_pending_enrichment_games(limit=batch_size)
        enriched_count = 0
        failed_count = 0

        for game in pending_games:
            try:
                res = await self.enrich_single_game(game.id)
                if res and res.ingestion_status == "ready":
                    enriched_count += 1
                else:
                    failed_count += 1
            except Exception as e:
                logger.warning(f"Batch enrichment error for {game.title}: {e}")
                failed_count += 1
            await asyncio.sleep(0.06)

        return {"enriched": enriched_count, "failed": failed_count, "total_processed": len(pending_games)}

    async def rebuild_all_vectors(self) -> int:
        """
        Recomputes deterministic 11-D vectors for all games in the catalogue.
        """
        from sqlalchemy import select
        stmt = select(Game)
        result = await self.session.execute(stmt)
        games = result.scalars().all()

        rebuilt_count = 0
        for g in games:
            vector = DeterministicVectorGenerator.generate_vector(
                tags=g.tags,
                genres=g.genres,
            )
            g.feature_vector = vector
            rebuilt_count += 1

        await self.session.commit()
        return rebuilt_count

    async def run_incremental_sync(self) -> CatalogueImportJobResponse:
        """
        Discovers newly released or recently updated games without rebuilding database.
        """
        job = await self.ingestion_repo.create_import_job(
            provider="steam",
            job_type="discovery",
            batch_size=500,
        )
        return await self.run_full_discovery_pipeline(batch_limit=5, job_id=job.id)

