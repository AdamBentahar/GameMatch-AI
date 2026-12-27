"""
Ingestion Database Repository.
Handles high-throughput bulk persistence for CatalogueImportJobs, GameExternalIds,
and large-scale catalogue deduplication across 100,000+ games.
"""

from typing import Optional, List, Dict, Any, Set
from datetime import datetime, timezone
from sqlalchemy import select, func, update, and_, or_, delete
from sqlalchemy.ext.asyncio import AsyncSession
import re
import uuid

from app.models.ingestion import CatalogueImportJob, GameExternalId
from app.models.game import Game
from app.models.media import GameMedia
from app.models.recommendation import RecommendationHistory
from app.models.interaction import UserInteraction
from app.schemas.ingestion import DiscoveredGamePayload, CatalogueStatsResponse
from app.ingestion.pipeline.feature_vectors import DeterministicVectorGenerator


def generate_slug_from_title(title: str, fallback_id: str) -> str:
    cleaned = re.sub(r"[^\w\s-]", "", title.lower()).strip()
    slug = re.sub(r"[-\s]+", "-", cleaned)
    if not slug:
        slug = f"game-{fallback_id}"
    return slug


class IngestionRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_import_job(
        self,
        provider: str = "steam",
        job_type: str = "discovery",
        batch_size: int = 1000,
    ) -> CatalogueImportJob:
        job = CatalogueImportJob(
            provider=provider,
            job_type=job_type,
            status="running",
            started_at=datetime.now(timezone.utc),
            metadata_stats={"batch_size": batch_size},
        )
        self.session.add(job)
        await self.session.commit()
        await self.session.refresh(job)
        return job

    async def get_latest_running_or_paused_job(self, provider: str = "steam") -> Optional[CatalogueImportJob]:
        stmt = (
            select(CatalogueImportJob)
            .where(CatalogueImportJob.provider == provider, CatalogueImportJob.status.in_(["running", "paused"]))
            .order_by(CatalogueImportJob.created_at.desc())
            .limit(1)
        )
        res = await self.session.execute(stmt)
        return res.scalars().first()

    async def get_job_by_id(self, job_id: str) -> Optional[CatalogueImportJob]:
        stmt = select(CatalogueImportJob).where(CatalogueImportJob.id == job_id)
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def list_jobs(self, limit: int = 20) -> List[CatalogueImportJob]:
        stmt = select(CatalogueImportJob).order_by(CatalogueImportJob.created_at.desc()).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_job_checkpoint(
        self,
        job_id: str,
        cursor: Optional[str],
        processed: int,
        imported: int,
        failed: int,
        status: str,
        error_message: Optional[str] = None,
        extra_stats: Optional[Dict[str, Any]] = None,
    ) -> Optional[CatalogueImportJob]:
        job = await self.get_job_by_id(job_id)
        if not job:
            return None

        job.last_cursor = cursor
        job.processed_count = processed
        job.imported_count = imported
        job.failed_count = failed
        job.status = status
        if error_message:
            job.error_message = error_message
        if extra_stats:
            merged = dict(job.metadata_stats or {})
            merged.update(extra_stats)
            job.metadata_stats = merged

        if status in ["completed", "failed"]:
            job.completed_at = datetime.now(timezone.utc)

        await self.session.commit()
        await self.session.refresh(job)
        return job

    async def bulk_upsert_discovered_games(
        self,
        items: List[DiscoveredGamePayload],
    ) -> Dict[str, int]:
        """
        High-throughput batch insertion of discovered games.
        Inserts new games and establishes GameExternalId mappings in a single transaction.
        """
        if not items:
            return {"inserted": 0, "updated": 0, "skipped": 0}

        ext_ids = [item.external_id for item in items]
        provider = items[0].provider if items else "steam"

        # 1. Fetch existing external identities and game records in batch
        stmt_existing = select(GameExternalId.external_id).where(
            GameExternalId.provider == provider,
            GameExternalId.external_id.in_(ext_ids),
        )
        res_existing = await self.session.execute(stmt_existing)
        existing_external_ids: Set[str] = set(res_existing.scalars().all())

        candidate_slugs = [generate_slug_from_title(item.title, item.external_id) for item in items]
        stmt_existing_slugs = select(Game.slug).where(Game.slug.in_(candidate_slugs))
        res_slugs = await self.session.execute(stmt_existing_slugs)
        existing_db_slugs: Set[str] = set(res_slugs.scalars().all())

        new_games_to_add: List[Game] = []
        new_ext_links_to_add: List[GameExternalId] = []
        used_slugs_in_batch: Set[str] = set(existing_db_slugs)

        inserted_count = 0
        skipped_count = 0

        # Baseline deterministic feature vector for discovered state
        default_vector = DeterministicVectorGenerator.generate_vector(
            tags=["Game", "Steam", "Discovered"],
            genres=["Action"],
        )

        for payload in items:
            if payload.external_id in existing_external_ids:
                skipped_count += 1
                continue

            base_slug = generate_slug_from_title(payload.title, payload.external_id)
            slug = base_slug
            if slug in used_slugs_in_batch:
                slug = f"{base_slug}-{payload.external_id}"
            used_slugs_in_batch.add(slug)


            game_id = f"game-steam-{payload.external_id}"
            cover_url = f"https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{payload.external_id}/header.jpg"

            dev = payload.initial_metadata.get("developer")
            pub = payload.initial_metadata.get("publisher")
            price = payload.initial_metadata.get("base_price", 0.0)
            userscore = payload.initial_metadata.get("userscore")
            desc = payload.initial_metadata.get("description", f"{payload.title} on Steam.")

            game = Game(
                id=game_id,
                external_id=payload.external_id,
                title=payload.title,
                slug=slug,
                description=desc,
                cover_image=cover_url,
                developer=dev,
                publisher=pub,
                base_price=price,
                currency="USD",
                user_score=float(userscore) if userscore else None,
                platforms=["PC"],
                genres=["Action"],
                tags=["Steam"],
                feature_vector=default_vector,
                game_metadata={"steam_appid": payload.external_id, **payload.initial_metadata},
                ingestion_status="discovered",
            )
            new_games_to_add.append(game)

            ext_link = GameExternalId(
                game_id=game_id,
                provider=payload.provider,
                external_id=payload.external_id,
                external_url=payload.external_url or f"https://store.steampowered.com/app/{payload.external_id}",
                last_synced_at=datetime.now(timezone.utc),
            )
            new_ext_links_to_add.append(ext_link)
            inserted_count += 1

        if new_games_to_add:
            self.session.add_all(new_games_to_add)
            self.session.add_all(new_ext_links_to_add)
            await self.session.commit()

        return {
            "inserted": inserted_count,
            "updated": 0,
            "skipped": skipped_count,
        }

    async def upsert_discovered_game(self, payload: DiscoveredGamePayload) -> Optional[Game]:
        """
        Single-game discovery helper for tests and individual sync.
        """
        # Check existing external id
        stmt_ext = select(GameExternalId).where(
            GameExternalId.provider == payload.provider,
            GameExternalId.external_id == payload.external_id,
        )
        res_ext = await self.session.execute(stmt_ext)
        existing_ext = res_ext.scalars().first()

        if existing_ext:
            stmt_game = select(Game).where(Game.id == existing_ext.game_id)
            res_game = await self.session.execute(stmt_game)
            return res_game.scalars().first()

        await self.bulk_upsert_discovered_games([payload])
        stmt_game = select(Game).where(Game.external_id == payload.external_id)
        res_game = await self.session.execute(stmt_game)
        return res_game.scalars().first()


    async def get_pending_enrichment_games(self, limit: int = 50) -> List[Game]:
        stmt = select(Game).where(Game.ingestion_status.in_(["discovered", "metadata_pending"])).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_pending_media_games(self, limit: int = 50) -> List[Game]:
        stmt = select(Game).where(Game.ingestion_status.in_(["metadata_complete", "media_pending"])).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_pending_vector_games(self, limit: int = 100) -> List[Game]:
        stmt = select(Game).where(Game.ingestion_status.in_(["media_complete", "vector_pending"])).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_failed_games(self, limit: int = 50) -> List[Game]:
        stmt = select(Game).where(Game.ingestion_status == "failed").limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def requeue_failed_games(self) -> int:
        """
        Re-queues all failed games to 'discovered' so background enrichment workers can retry them.
        """
        stmt = (
            update(Game)
            .where(Game.ingestion_status == "failed")
            .values(ingestion_status="discovered")
        )
        res = await self.session.execute(stmt)
        await self.session.commit()
        return res.rowcount or 0

    async def pause_active_jobs(self, provider: str = "steam") -> int:
        stmt = (
            update(CatalogueImportJob)
            .where(CatalogueImportJob.provider == provider, CatalogueImportJob.status == "running")
            .values(status="paused")
        )
        res = await self.session.execute(stmt)
        await self.session.commit()
        return res.rowcount or 0

    async def get_or_create_resumable_job(
        self,
        provider: str = "steam",
        job_type: str = "discovery",
        batch_size: int = 1000,
    ) -> CatalogueImportJob:
        """
        Retrieves the most recent running or paused job to resume from checkpoint,
        or creates a new active job if none exist.
        """
        stmt = (
            select(CatalogueImportJob)
            .where(CatalogueImportJob.provider == provider)
            .order_by(CatalogueImportJob.created_at.desc())
            .limit(1)
        )
        res = await self.session.execute(stmt)
        job = res.scalars().first()

        if job and job.status in ["running", "paused"] and job.last_cursor:
            job.status = "running"
            await self.session.commit()
            await self.session.refresh(job)
            return job

        # Create new job
        return await self.create_import_job(
            provider=provider,
            job_type=job_type,
            batch_size=batch_size,
        )

    async def get_catalogue_stats(self) -> CatalogueStatsResponse:
        total_games = await self.session.scalar(select(func.count(Game.id))) or 0
        discovered = await self.session.scalar(select(func.count(Game.id)).where(Game.ingestion_status == "discovered")) or 0
        metadata_complete = await self.session.scalar(
            select(func.count(Game.id)).where(
                or_(
                    Game.ingestion_status.in_(["ready", "metadata_complete"]),
                    and_(Game.description.is_not(None), Game.description != "")
                )
            )
        ) or 0
        media_complete = await self.session.scalar(
            select(func.count(Game.id)).where(
                or_(
                    Game.ingestion_status.in_(["ready", "media_complete"]),
                    Game.media_completeness >= 40.0
                )
            )
        ) or 0
        vector_complete = await self.session.scalar(
            select(func.count(Game.id)).where(Game.feature_vector.is_not(None))
        ) or 0
        ready_games = await self.session.scalar(select(func.count(Game.id)).where(Game.ingestion_status == "ready")) or 0
        failed = await self.session.scalar(select(func.count(Game.id)).where(Game.ingestion_status == "failed")) or 0

        # Needs enrichment: games that are discovered or have quality score < 70
        needs_enrichment = await self.session.scalar(
            select(func.count(Game.id)).where(
                or_(
                    Game.quality_score < 70.0,
                    Game.ingestion_status.in_(["discovered", "failed", "pending"])
                )
            )
        ) or (total_games - ready_games)

        active_jobs = await self.session.scalar(
            select(func.count(CatalogueImportJob.id)).where(CatalogueImportJob.status == "running")
        ) or 0

        # Latest job
        stmt_latest = select(CatalogueImportJob).order_by(CatalogueImportJob.created_at.desc()).limit(1)
        res_latest = await self.session.execute(stmt_latest)
        latest_job_model = res_latest.scalars().first()

        last_job_time = latest_job_model.updated_at if latest_job_model else None

        # Provider breakdown from game_external_ids
        stmt_providers = select(GameExternalId.provider, func.count(GameExternalId.id)).group_by(GameExternalId.provider)
        res_prov = await self.session.execute(stmt_providers)
        provider_counts = {prov: count for prov, count in res_prov.all()}

        media_pct = round((media_complete / max(1, total_games) * 100.0), 1) if total_games > 0 else 0.0
        vector_pct = round((vector_complete / max(1, total_games) * 100.0), 1) if total_games > 0 else 0.0
        health_score = round(min(100.0, ((ready_games + metadata_complete) / max(1, total_games)) * 100.0), 1) if total_games > 0 else 100.0
        pending_enrichment = needs_enrichment

        # Real Recommendation KPIs from telemetry (No fake numbers)
        rec_clicks = await self.session.scalar(
            select(func.count(UserInteraction.id)).where(UserInteraction.interaction_type == "rec_click")
        ) or 0
        rec_impressions = await self.session.scalar(
            select(func.count(UserInteraction.id)).where(UserInteraction.interaction_type == "rec_impression")
        ) or 0
        wishlist_conversions = await self.session.scalar(
            select(func.count(UserInteraction.id)).where(UserInteraction.interaction_type == "wishlist_add")
        ) or 0
        rec_dismissals = await self.session.scalar(
            select(func.count(UserInteraction.id)).where(UserInteraction.interaction_type.in_(["not_interested", "rec_dismiss"]))
        ) or 0

        avg_match_raw = await self.session.scalar(select(func.avg(RecommendationHistory.score)))
        avg_match = round(float(avg_match_raw), 1) if avg_match_raw is not None else None

        recommendation_ctr = round((rec_clicks / rec_impressions) * 100.0, 1) if rec_impressions > 0 else None
        wishlist_conv_pct = round((wishlist_conversions / rec_clicks) * 100.0, 1) if rec_clicks > 0 else None
        dismissal_pct = round((rec_dismissals / rec_impressions) * 100.0, 1) if rec_impressions > 0 else None

        # Real Strategy breakdown from interactions
        stmt_strat = select(UserInteraction.properties).where(UserInteraction.interaction_type.in_(["rec_impression", "rec_click"]))
        res_strat = await self.session.execute(stmt_strat)
        strat_rows = res_strat.scalars().all()
        strategy_counts = {}
        for prop in strat_rows:
            if isinstance(prop, dict) and "recommendation_strategy" in prop:
                strat = prop["recommendation_strategy"]
                strategy_counts[strat] = strategy_counts.get(strat, 0) + 1
        top_strategies = strategy_counts

        from app.schemas.ingestion import CatalogueImportJobResponse
        latest_job_response = CatalogueImportJobResponse.model_validate(latest_job_model) if latest_job_model else None

        return CatalogueStatsResponse(
            total_games=total_games,
            discovered=discovered,
            metadata_complete=metadata_complete,
            media_complete=media_complete,
            vector_complete=vector_complete,
            ready_games=ready_games,
            failed=failed,
            pending_enrichment=pending_enrichment,
            needs_enrichment=needs_enrichment,
            games_with_media_pct=media_pct,
            games_with_vector_pct=vector_pct,
            health_score=health_score,
            active_jobs_count=active_jobs,
            last_sync_at=last_job_time,
            provider_breakdown=provider_counts,
            latest_job=latest_job_response,
            recommendation_ctr=recommendation_ctr,
            wishlist_conversion=wishlist_conv_pct,
            average_match_score=avg_match,
            dismissal_rate=dismissal_pct,
            top_strategies=top_strategies,
        )
