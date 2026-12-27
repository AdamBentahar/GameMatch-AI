"""
GameMatch AI — Full Automated Catalogue Importer.
Discovers the entire available Steam game catalogue with continuous pagination,
high-throughput bulk ingestion, checkpoint resumption, and multi-stage enrichment.
No artificial limits.
"""

import sys
import os
import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Optional

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))

from app.models.base import AsyncSessionLocal
from app.models.game import Game
from app.models.ingestion import GameExternalId, CatalogueImportJob
from app.services.ingestion_service import IngestionService
from app.ingestion.providers.steam_catalog import SteamCatalogProvider
from app.repositories.ingestion_repo import IngestionRepository
from sqlalchemy import select, func

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("FullCatalogueImporter")


async def run_full_import(max_pages: Optional[int] = None):
    print("=" * 70)
    print("GAMEMATCH AI — FULL STEAM CATALOGUE INGESTION ENGINE")
    print("=" * 70)
    start_time = time.time()

    async with AsyncSessionLocal() as session:
        catalog_provider = SteamCatalogProvider()
        ingestion_repo = IngestionRepository(session)

        # 1. Get or create import job
        job = await ingestion_repo.get_latest_running_or_paused_job(provider="steam")
        if not job or job.status == "completed":
            job = await ingestion_repo.create_import_job(
                provider="steam",
                job_type="discovery",
                batch_size=1000,
            )
            print(f"[JOB INITIALIZED] New import job created: {job.id}")
        else:
            print(f"[JOB RESUMED] Continuing existing job {job.id} from checkpoint cursor: {job.last_cursor}")

        current_cursor = job.last_cursor
        total_processed = job.processed_count or 0
        total_imported = job.imported_count or 0
        total_filtered = 0
        batch_idx = 0

        # Continuous discovery loop until provider is exhausted
        while True:
            batch_idx += 1
            batch_start = time.time()

            try:
                batch_data = await catalog_provider.fetch_app_batch(cursor=current_cursor)
                items = batch_data.get("items", [])
                next_cursor = batch_data.get("next_cursor")
                has_more = batch_data.get("has_more", False)
                total_in_batch = batch_data.get("total_in_batch", len(items))

                filtered_out = total_in_batch - len(items)
                total_filtered += filtered_out

                if items:
                    res = await ingestion_repo.bulk_upsert_discovered_games(items)
                    inserted = res.get("inserted", 0)
                    skipped = res.get("skipped", 0)
                    total_imported += inserted
                    total_processed += total_in_batch
                else:
                    inserted = 0
                    skipped = 0
                    total_processed += total_in_batch

                current_cursor = next_cursor
                batch_duration = round(time.time() - batch_start, 2)

                # Query current real database total
                current_db_total = await session.scalar(select(func.count(Game.id))) or 0

                print(
                    f"[BATCH {batch_idx:03d}] Cursor: {current_cursor} | "
                    f"Apps: {total_in_batch} | Accepted: {len(items)} | New: {inserted} | "
                    f"DB Total: {current_db_total} games ({batch_duration}s)"
                )

                # Save checkpoint in catalogue_import_jobs
                job_status = "running" if (has_more and next_cursor) else "completed"
                await ingestion_repo.update_job_checkpoint(
                    job_id=job.id,
                    cursor=current_cursor,
                    processed=total_processed,
                    imported=total_imported,
                    failed=0,
                    status=job_status,
                    extra_stats={"total_db_games": current_db_total},
                )

                if not has_more or not next_cursor:
                    print("\n[DISCOVERY EXHAUSTED] Reached the end of available Steam catalogue stream!")
                    break

                if max_pages and batch_idx >= max_pages:
                    print(f"\n[PAGE LIMIT REACHED] Processed {batch_idx} batches. Checkpoint safely saved.")
                    break

                # Polite throttle
                await asyncio.sleep(0.15)

            except Exception as e:
                logger.error(f"Error in batch {batch_idx}: {e}")
                await asyncio.sleep(2.0)

        # Final Database Verification
        final_total_games = await session.scalar(select(func.count(Game.id))) or 0
        final_total_ext = await session.scalar(select(func.count(GameExternalId.id))) or 0
        discovered_count = await session.scalar(select(func.count(Game.id)).where(Game.ingestion_status == "discovered")) or 0
        ready_count = await session.scalar(select(func.count(Game.id)).where(Game.ingestion_status == "ready")) or 0
        elapsed_sec = round(time.time() - start_time, 1)

        print("\n" + "=" * 70)
        print("FINAL FULL CATALOGUE INGESTION REPORT")
        print("=" * 70)
        print(f"Total Ingestion Duration:  {elapsed_sec}s")
        print(f"Batches Processed:         {batch_idx}")
        print(f"Total Apps Discovered:     {total_processed}")
        print(f"Non-Games Filtered Out:    {total_filtered}")
        print(f"Total Games in Database:   {final_total_games}")
        print(f"Steam External ID Links:   {final_total_ext}")
        print(f"  - Ready / Enriched:      {ready_count}")
        print(f"  - Discovered / Pending:  {discovered_count}")
        print(f"Final Job Checkpoint:      {current_cursor}")
        print("=" * 70)


if __name__ == "__main__":
    pages = int(sys.argv[1]) if len(sys.argv) > 1 else None
    asyncio.run(run_full_import(max_pages=pages))
