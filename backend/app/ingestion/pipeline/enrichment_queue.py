"""
Asynchronous Priority Enrichment Queue.
Prioritizes real-time user-driven enrichment:
HIGH (2): Currently viewed game, recommended games, search results, wishlist.
MEDIUM (1): Frequently searched catalogue games.
LOW (0): Obscure catalogue discovery games.
Runs in the background without blocking HTTP requests or catalogue ingestion.
"""

import asyncio
import logging
from typing import Set, Tuple, Optional
from datetime import datetime, timezone

from app.models.base import AsyncSessionLocal
from app.models.game import Game
from app.ingestion.pipeline.enrichment_orchestrator import EnrichmentOrchestrator

logger = logging.getLogger(__name__)

PRIORITY_HIGH = 0     # In asyncio.PriorityQueue, lowest number = highest priority
PRIORITY_MEDIUM = 1
PRIORITY_LOW = 2


class EnrichmentQueue:
    def __init__(self, max_concurrency: int = 2):
        self._queue: asyncio.PriorityQueue[Tuple[int, float, str]] = asyncio.PriorityQueue()
        self._in_queue: Set[str] = set()
        self._is_running = False
        self._worker_task: Optional[asyncio.Task] = None
        self.max_concurrency = max_concurrency

    def start(self):
        if not self._is_running:
            self._is_running = True
            self._worker_task = asyncio.create_task(self._worker_loop())
            logger.info("[ENRICHMENT QUEUE] Worker loop started.")

    def stop(self):
        self._is_running = False
        if self._worker_task and not self._worker_task.done():
            self._worker_task.cancel()
            logger.info("[ENRICHMENT QUEUE] Worker loop stopped.")

    def enqueue(self, game_id: str, priority: int = PRIORITY_MEDIUM) -> bool:
        """
        Enqueues a game for asynchronous enrichment.
        Non-blocking. Returns True if queued, False if already in queue.
        """
        if game_id in self._in_queue:
            return False

        self._in_queue.add(game_id)
        # PriorityQueue sorts tuples: (priority, timestamp, game_id)
        now_ts = datetime.now(timezone.utc).timestamp()
        self._queue.put_nowait((priority, now_ts, game_id))
        logger.debug(f"[ENRICHMENT QUEUE] Enqueued game {game_id} with priority {priority}")
        return True

    def get_queue_size(self) -> int:
        return self._queue.qsize()

    async def _worker_loop(self):
        while self._is_running:
            try:
                priority, ts, game_id = await self._queue.get()
                self._in_queue.discard(game_id)

                try:
                    await self._process_game(game_id)
                except Exception as e:
                    logger.warning(f"[ENRICHMENT QUEUE] Failed enriching game {game_id}: {e}")
                finally:
                    self._queue.task_done()

                # Gentle pacing between provider requests
                await asyncio.sleep(0.1)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"[ENRICHMENT QUEUE] Unexpected worker error: {e}")
                await asyncio.sleep(1.0)

    async def _process_game(self, game_id: str):
        async with AsyncSessionLocal() as session:
            game = await session.get(Game, game_id)
            if not game:
                return

            # If already recently enriched and high quality, skip
            if game.quality_score >= 80.0 and game.last_enriched_at:
                return

            orchestrator = EnrichmentOrchestrator(session)
            await orchestrator.enrich_game(game)
            logger.info(f"[ENRICHMENT QUEUE] Successfully enriched '{game.title}' (Quality Score: {game.quality_score}%)")


# Singleton instance
enrichment_queue = EnrichmentQueue()
