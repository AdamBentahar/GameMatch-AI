"""
Game Media Service.
Orchestrates multi-provider media synchronization, normalization, deduplication, and gallery assembly.
"""

import logging
from typing import Optional, List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.game_repo import GameRepository
from app.repositories.media_repo import MediaRepository
from app.media.provider import GameMediaProvider
from app.media.igdb_provider import IGDBMediaProvider
from app.media.rawg_provider import RAWGMediaProvider
from app.media.local_provider import LocalMediaProvider
from app.schemas.media import (
    GameMediaResponse,
    GameMediaGalleryResponse,
    NormalizedGameMedia,
    NormalizedMediaItem,
)
from app.config.settings import settings
from app.seed.games_catalog import GAMES_CATALOG
from app.middleware.error_handler import APIError

logger = logging.getLogger(__name__)


class GameMediaService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.game_repo = GameRepository(session)
        self.media_repo = MediaRepository(session)
        self._providers: List[GameMediaProvider] = [
            IGDBMediaProvider(
                client_id=settings.IGDB_CLIENT_ID,
                client_secret=settings.IGDB_CLIENT_SECRET,
            ),
            RAWGMediaProvider(api_key=settings.RAWG_API_KEY),
            LocalMediaProvider(catalog=GAMES_CATALOG),
        ]

    async def get_game_media_gallery(self, game_id: str) -> GameMediaGalleryResponse:
        game = await self.game_repo.get_by_id(game_id)
        if not game:
            game = await self.game_repo.get_by_slug(game_id)

        if not game:
            raise APIError(
                code="GAME_NOT_FOUND",
                message=f"Game with identifier '{game_id}' was not found.",
                status_code=404,
            )

        media_items = await self.media_repo.get_by_game_id(game.id)

        # If no media exists yet in database, automatically sync from providers
        if not media_items:
            return await self.sync_game_media(game.id)

        cover_item: Optional[GameMediaResponse] = None
        bg_item: Optional[GameMediaResponse] = None
        screenshots: List[GameMediaResponse] = []
        artworks: List[GameMediaResponse] = []
        trailers: List[GameMediaResponse] = []

        for item in media_items:
            schema_item = GameMediaResponse.model_validate(item)
            if item.media_type == "cover" and (item.is_primary or not cover_item):
                cover_item = schema_item
            elif item.media_type == "background":
                bg_item = schema_item
            elif item.media_type == "screenshot":
                screenshots.append(schema_item)
            elif item.media_type == "artwork":
                artworks.append(schema_item)
            elif item.media_type == "trailer":
                trailers.append(schema_item)

        # If no explicit background found, use top artwork or screenshot
        if not bg_item:
            if artworks:
                bg_item = artworks[0]
            elif screenshots:
                bg_item = screenshots[0]

        return GameMediaGalleryResponse(
            game_id=game.id,
            game_title=game.title,
            cover=cover_item,
            background=bg_item,
            screenshots=screenshots,
            artworks=artworks,
            trailers=trailers,
            total_items=len(media_items),
        )

    async def sync_game_media(self, game_id: str, force: bool = False) -> GameMediaGalleryResponse:
        """
        Idempotently synchronizes media assets from providers for a given game.
        """
        game = await self.game_repo.get_by_id(game_id)
        if not game:
            game = await self.game_repo.get_by_slug(game_id)

        if not game:
            raise APIError(
                code="GAME_NOT_FOUND",
                message=f"Game with identifier '{game_id}' was not found.",
                status_code=404,
            )

        if force:
            await self.media_repo.delete_by_game_id(game.id)

        normalized_result: Optional[NormalizedGameMedia] = None

        # Query providers in configured priority order
        for provider in self._providers:
            try:
                res = await provider.fetch_game_media(title=game.title, external_id=game.external_id)
                if res and (res.cover or res.screenshots or res.artworks):
                    normalized_result = res
                    logger.info(f"Successfully fetched media for '{game.title}' from provider '{provider.provider_name}'")
                    break
            except Exception as e:
                logger.warning(f"Media provider '{provider.provider_name}' failed for '{game.title}': {e}")

        # Assemble list of normalized media items to persist
        items_to_persist: List[NormalizedMediaItem] = []

        if normalized_result:
            if normalized_result.cover:
                items_to_persist.append(normalized_result.cover)
            if normalized_result.background:
                items_to_persist.append(normalized_result.background)
            for sc in normalized_result.screenshots:
                items_to_persist.append(sc)
            for art in normalized_result.artworks:
                items_to_persist.append(art)
            for tr in normalized_result.trailers:
                items_to_persist.append(tr)

        # If provider returned nothing, create default entries from game.cover_image / banner_image
        if not items_to_persist:
            if game.cover_image:
                items_to_persist.append(
                    NormalizedMediaItem(
                        media_type="cover",
                        url=game.cover_image,
                        thumbnail_url=game.cover_image,
                        provider="fallback",
                        is_primary=True,
                        sort_order=0,
                    )
                )
            if game.banner_image:
                items_to_persist.append(
                    NormalizedMediaItem(
                        media_type="background",
                        url=game.banner_image,
                        thumbnail_url=game.banner_image,
                        provider="fallback",
                        is_primary=False,
                        sort_order=0,
                    )
                )

        # Batch upsert into database
        persisted_entities = await self.media_repo.batch_upsert_media(game.id, items_to_persist)

        # Group and construct response
        cover_item: Optional[GameMediaResponse] = None
        bg_item: Optional[GameMediaResponse] = None
        screenshots: List[GameMediaResponse] = []
        artworks: List[GameMediaResponse] = []
        trailers: List[GameMediaResponse] = []

        for item in persisted_entities:
            schema_item = GameMediaResponse.model_validate(item)
            if item.media_type == "cover" and (item.is_primary or not cover_item):
                cover_item = schema_item
            elif item.media_type == "background":
                bg_item = schema_item
            elif item.media_type == "screenshot":
                screenshots.append(schema_item)
            elif item.media_type == "artwork":
                artworks.append(schema_item)
            elif item.media_type == "trailer":
                trailers.append(schema_item)

        if not bg_item and screenshots:
            bg_item = screenshots[0]

        return GameMediaGalleryResponse(
            game_id=game.id,
            game_title=game.title,
            cover=cover_item,
            background=bg_item,
            screenshots=screenshots,
            artworks=artworks,
            trailers=trailers,
            total_items=len(persisted_entities),
        )
