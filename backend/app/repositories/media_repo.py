"""
GameMedia Database Repository.
Strict database access for rich media assets and screenshots.
"""

from typing import Optional, List, Dict, Any
from sqlalchemy import select, delete, desc, and_
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.media import GameMedia
from app.schemas.media import NormalizedMediaItem


class MediaRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_game_id(
        self,
        game_id: str,
        media_type: Optional[str] = None
    ) -> List[GameMedia]:
        stmt = select(GameMedia).where(GameMedia.game_id == game_id)
        if media_type:
            stmt = stmt.where(GameMedia.media_type == media_type)
        stmt = stmt.order_by(GameMedia.sort_order, GameMedia.created_at)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_primary_cover(self, game_id: str) -> Optional[GameMedia]:
        stmt = select(GameMedia).where(
            GameMedia.game_id == game_id,
            GameMedia.media_type == "cover",
            GameMedia.is_primary == True,  # noqa: E712
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def batch_upsert_media(
        self,
        game_id: str,
        items: List[NormalizedMediaItem],
    ) -> List[GameMedia]:
        """
        Idempotently inserts or updates media items for a game.
        Prevents duplicate URLs.
        """
        existing_items = await self.get_by_game_id(game_id)
        existing_urls = {item.url for item in existing_items}

        new_entities: List[GameMedia] = []
        for idx, item in enumerate(items):
            if item.url in existing_urls:
                continue

            media = GameMedia(
                game_id=game_id,
                media_type=item.media_type,
                url=item.url,
                thumbnail_url=item.thumbnail_url or item.url,
                width=item.width,
                height=item.height,
                provider=item.provider,
                external_id=item.external_id,
                sort_order=item.sort_order if item.sort_order is not None else idx,
                is_primary=item.is_primary,
            )
            self.session.add(media)
            new_entities.append(media)
            existing_urls.add(item.url)

        await self.session.flush()
        return await self.get_by_game_id(game_id)

    async def delete_by_game_id(self, game_id: str) -> int:
        stmt = delete(GameMedia).where(GameMedia.game_id == game_id)
        result = await self.session.execute(stmt)
        return result.rowcount
