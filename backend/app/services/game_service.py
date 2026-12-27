"""
Game Catalog Service.
Handles game retrieval, search, filtering, and trending games.
"""

from typing import Optional, List, Tuple, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.game_repo import GameRepository
from app.schemas.game import GameResponse, GameSearchFilter, PaginatedGamesResponse
from app.middleware.error_handler import APIError


class GameService:
    def __init__(self, session: AsyncSession):
        self.game_repo = GameRepository(session)

    async def get_by_id_or_slug(self, identifier: str) -> GameResponse:
        # Try ID first
        game = await self.game_repo.get_by_id(identifier)
        if not game:
            game = await self.game_repo.get_by_slug(identifier)

        if not game:
            raise APIError(
                code="GAME_NOT_FOUND",
                message=f"Game with identifier '{identifier}' was not found.",
                status_code=404,
            )

        # On-demand enrichment if game is in discovered state
        if game.ingestion_status in ["discovered", "metadata_pending"]:
            try:
                from app.services.ingestion_service import IngestionService
                ingestion_svc = IngestionService(self.session)
                enriched = await ingestion_svc.enrich_single_game(game.id)
                if enriched:
                    game = enriched
            except Exception as e:
                # Non-blocking on-demand enrichment failure fallback
                pass

        return GameResponse.model_validate(game)


    async def search_games(self, filters: GameSearchFilter) -> PaginatedGamesResponse:
        games, total = await self.game_repo.search_and_filter(
            query=filters.q,
            genres=filters.genres,
            platforms=filters.platforms,
            max_price=filters.max_price,
            min_critic_score=filters.min_critic_score,
            sort_by=filters.sort_by,
            page=filters.page,
            page_size=filters.page_size,
        )

        total_pages = (total + filters.page_size - 1) // filters.page_size if total > 0 else 1

        return PaginatedGamesResponse(
            items=[GameResponse.model_validate(g) for g in games],
            total=total,
            page=filters.page,
            page_size=filters.page_size,
            total_pages=total_pages,
        )

    async def get_trending(self, limit: int = 8) -> List[GameResponse]:
        games = await self.game_repo.get_trending(limit=limit)
        return [GameResponse.model_validate(g) for g in games]

    async def get_platform_stats(self) -> Dict[str, Any]:
        return await self.game_repo.get_platform_stats()
