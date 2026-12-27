"""
Enrichment Orchestrator.
Orchestrates multi-provider fallback enrichment (Steam -> RAWG -> IGDB)
without duplicating games, merges genuine provider data, stores authentic screenshots,
and computes quality scores and deterministic 11-D feature vectors.
"""

import logging
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.game import Game
from app.models.ingestion import GameExternalId
from app.models.media import GameMedia
from app.repositories.media_repo import MediaRepository
from app.ingestion.providers.base import GameMetadataProvider
from app.ingestion.providers.steam_metadata import SteamMetadataProvider
from app.ingestion.providers.rawg_metadata import RAWGMetadataProvider
from app.ingestion.providers.igdb_metadata import IGDBMetadataProvider
from app.ingestion.pipeline.feature_vectors import DeterministicVectorGenerator
from app.schemas.metadata import NormalizedGameRecord
from app.schemas.media import NormalizedMediaItem

logger = logging.getLogger(__name__)


class EnrichmentOrchestrator:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.media_repo = MediaRepository(session)
        self.providers: List[GameMetadataProvider] = [
            SteamMetadataProvider(),
            RAWGMetadataProvider(),
            IGDBMetadataProvider(),
        ]

    async def get_existing_external_ids(self, game_id: str) -> Dict[str, str]:
        """
        Retrieves all linked external identities for this game (e.g. {'steam': '1086940'}).
        """
        stmt = select(GameExternalId).where(GameExternalId.game_id == game_id)
        result = await self.session.execute(stmt)
        ext_rows = result.scalars().all()
        return {r.provider: r.external_id for r in ext_rows}

    async def record_external_id(
        self,
        game_id: str,
        provider: str,
        external_id: str,
        external_url: Optional[str] = None
    ) -> None:
        """
        Idempotently links an external provider identity to a game record.
        """
        stmt = select(GameExternalId).where(
            GameExternalId.provider == provider,
            GameExternalId.external_id == str(external_id)
        )
        res = await self.session.execute(stmt)
        existing = res.scalars().first()
        if not existing:
            new_ext = GameExternalId(
                game_id=game_id,
                provider=provider,
                external_id=str(external_id),
                external_url=external_url,
                last_synced_at=datetime.now(timezone.utc),
            )
            self.session.add(new_ext)
            try:
                await self.session.flush()
            except Exception:
                await self.session.rollback()

    async def enrich_game(self, game: Game) -> Game:
        """
        Executes multi-provider fallback enrichment:
        Provider A -> if missing fields -> Provider B -> if still missing -> Provider C
        """
        external_ids = await self.get_existing_external_ids(game.id)
        steam_id = external_ids.get("steam") or game.external_id or game.game_metadata.get("steam_appid")
        rawg_id = external_ids.get("rawg")
        igdb_id = external_ids.get("igdb")

        merged_record = NormalizedGameRecord(
            title=game.title,
            short_description=game.short_description or game.description,
            full_description=game.description,
            storyline=game.storyline,
            genres=list(game.genres or []),
            tags=list(game.tags or []),
            platforms=list(game.platforms or []),
            gameplay_modes=list(game.gameplay_modes or []),
            developers=[game.developer] if game.developer else [],
            publishers=[game.publisher] if game.publisher else [],
            release_date=game.release_date,
            base_price=game.base_price,
            currency=game.currency,
            critic_score=game.critic_score,
            user_score=game.user_score,
            content_rating=game.content_rating,
            cover_image=game.cover_image,
            banner_image=game.banner_image,
            popularity_score=game.popularity_score or 0.0,
            playtime_main_hours=game.playtime_main_hours,
            playtime_completionist_hours=game.playtime_completionist_hours,
        )

        all_screenshots: List[NormalizedMediaItem] = []

        # 1. Provider A: Steam
        steam_provider = self.providers[0]
        if steam_id or game.title:
            try:
                steam_data = await steam_provider.fetch_game_metadata(external_id=steam_id, title=game.title)
                if steam_data:
                    if steam_data.external_ids.get("steam"):
                        await self.record_external_id(
                            game.id, "steam", steam_data.external_ids["steam"],
                            f"https://store.steampowered.com/app/{steam_data.external_ids['steam']}"
                        )
                    self._merge_into(merged_record, steam_data)
                    if steam_data.screenshots:
                        all_screenshots.extend(steam_data.screenshots)
            except Exception as e:
                logger.warning(f"Steam enrichment error for {game.title}: {e}")

        # 2. Provider B: RAWG (if still missing fields or < 5 screenshots)
        rawg_provider = self.providers[1]
        needs_rawg = (
            not merged_record.storyline
            or not merged_record.playtime_main_hours
            or len(all_screenshots) < 5
            or not merged_record.developers
        )

        if needs_rawg and rawg_provider.is_configured():
            try:
                rawg_data = await rawg_provider.fetch_game_metadata(external_id=rawg_id, title=game.title)
                if rawg_data:
                    if rawg_data.external_ids.get("rawg"):
                        await self.record_external_id(
                            game.id, "rawg", rawg_data.external_ids["rawg"],
                            f"https://rawg.io/games/{rawg_data.external_ids['rawg']}"
                        )
                    self._merge_into(merged_record, rawg_data)
                    if rawg_data.screenshots:
                        all_screenshots.extend(rawg_data.screenshots)
            except Exception as e:
                logger.warning(f"RAWG enrichment error for {game.title}: {e}")

        # 3. Provider C: IGDB (if still missing fields or < 5 screenshots)
        igdb_provider = self.providers[2]
        needs_igdb = (
            not merged_record.storyline
            or not merged_record.game_engine
            or not merged_record.franchises
            or len(all_screenshots) < 5
        )

        if needs_igdb and igdb_provider.is_configured():
            try:
                igdb_data = await igdb_provider.fetch_game_metadata(external_id=igdb_id, title=game.title)
                if igdb_data:
                    if igdb_data.external_ids.get("igdb"):
                        await self.record_external_id(
                            game.id, "igdb", igdb_data.external_ids["igdb"],
                            f"https://www.igdb.com/games/{igdb_data.external_ids['igdb']}"
                        )
                    self._merge_into(merged_record, igdb_data)
                    if igdb_data.screenshots:
                        all_screenshots.extend(igdb_data.screenshots)
            except Exception as e:
                logger.warning(f"IGDB enrichment error for {game.title}: {e}")

        # Apply merged fields back to the Game entity
        if merged_record.title:
            game.title = merged_record.title
        if merged_record.original_title:
            game.original_title = merged_record.original_title
        if merged_record.short_description:
            game.short_description = merged_record.short_description
            if not game.description or len(game.description) < len(merged_record.short_description):
                game.description = merged_record.short_description
        if merged_record.full_description and len(merged_record.full_description) > len(game.description or ""):
            game.description = merged_record.full_description
        if merged_record.storyline:
            game.storyline = merged_record.storyline

        if merged_record.genres:
            game.genres = list(dict.fromkeys(merged_record.genres))
        if merged_record.tags:
            game.tags = list(dict.fromkeys(merged_record.tags))
        if merged_record.platforms:
            game.platforms = list(dict.fromkeys(merged_record.platforms))
        if merged_record.gameplay_modes:
            game.gameplay_modes = list(dict.fromkeys(merged_record.gameplay_modes))

        if merged_record.developers:
            game.developer = merged_record.developers[0]
        if merged_record.publishers:
            game.publisher = merged_record.publishers[0]
        if merged_record.release_date:
            game.release_date = merged_record.release_date

        if merged_record.base_price is not None:
            game.base_price = merged_record.base_price
        if merged_record.currency:
            game.currency = merged_record.currency
        if merged_record.critic_score:
            game.critic_score = merged_record.critic_score
        if merged_record.user_score:
            game.user_score = merged_record.user_score
        if merged_record.content_rating:
            game.content_rating = merged_record.content_rating

        if merged_record.cover_image:
            game.cover_image = merged_record.cover_image
        if merged_record.banner_image:
            game.banner_image = merged_record.banner_image
        if merged_record.website:
            game.website = merged_record.website
        if merged_record.store_links:
            current_links = dict(game.store_links or {})
            current_links.update(merged_record.store_links)
            game.store_links = current_links

        if merged_record.franchises:
            game.franchises = list(dict.fromkeys(merged_record.franchises))
        if merged_record.game_engine:
            game.game_engine = merged_record.game_engine
        if merged_record.playtime_main_hours:
            game.playtime_main_hours = merged_record.playtime_main_hours
        if merged_record.playtime_completionist_hours:
            game.playtime_completionist_hours = merged_record.playtime_completionist_hours
        if merged_record.popularity_score:
            game.popularity_score = merged_record.popularity_score

        # Deduplicate screenshots by URL and save authentic media gallery
        unique_screens: List[NormalizedMediaItem] = []
        seen_urls = set()
        for sc in all_screenshots:
            if sc.url and sc.url not in seen_urls and "unsplash" not in sc.url:
                seen_urls.add(sc.url)
                sc.sort_order = len(unique_screens) + 1
                unique_screens.append(sc)

        media_to_save: List[NormalizedMediaItem] = []
        if game.cover_image and "unsplash" not in game.cover_image:
            media_to_save.append(
                NormalizedMediaItem(
                    media_type="cover",
                    url=game.cover_image,
                    thumbnail_url=game.cover_image,
                    provider="steam" if "steam" in game.cover_image else "provider",
                    is_primary=True,
                    sort_order=0,
                )
            )
        if game.banner_image and "unsplash" not in game.banner_image:
            media_to_save.append(
                NormalizedMediaItem(
                    media_type="background",
                    url=game.banner_image,
                    thumbnail_url=game.banner_image,
                    provider="steam" if "steam" in game.banner_image else "provider",
                    is_primary=False,
                    sort_order=0,
                )
            )

        # Save up to 10 authentic screenshots
        media_to_save.extend(unique_screens[:10])
        if media_to_save:
            await self.media_repo.batch_upsert_media(game.id, media_to_save)

        # Compute 11-D Feature Vector
        feature_vector = DeterministicVectorGenerator.generate_vector(
            tags=game.tags,
            genres=game.genres,
            categories=game.categories or game.gameplay_modes,
            hours_to_beat=game.playtime_main_hours,
        )
        game.feature_vector = feature_vector

        # Calculate Data Completeness & Quality Score (0 to 100)
        quality = DeterministicVectorGenerator.calculate_data_completeness(
            title=game.title,
            description=game.description,
            developer=game.developer,
            publisher=game.publisher,
            release_date=game.release_date,
            platforms=game.platforms,
            genres=game.genres,
            tags=game.tags,
            gameplay_modes=game.gameplay_modes,
            content_rating=game.content_rating,
            cover_image=game.cover_image,
            banner_image=game.banner_image,
            screenshot_count=len(unique_screens),
            feature_vector=game.feature_vector,
        )

        game.metadata_completeness = quality["metadata_completeness"]
        game.media_completeness = quality["media_completeness"]
        game.feature_completeness = quality["feature_completeness"]
        game.quality_score = quality["quality_score"]

        # Update lifecycle status
        game.ingestion_status = "ready"
        game.last_enriched_at = datetime.now(timezone.utc)

        await self.session.commit()
        await self.session.refresh(game)
        return game

    def _merge_into(self, target: NormalizedGameRecord, source: NormalizedGameRecord) -> None:
        """
        Merges missing or richer fields from source into target without overwriting existing data.
        """
        if not target.original_title and source.original_title:
            target.original_title = source.original_title
        if not target.short_description and source.short_description:
            target.short_description = source.short_description
        if not target.full_description and source.full_description:
            target.full_description = source.full_description
        if not target.storyline and source.storyline:
            target.storyline = source.storyline

        if source.genres:
            target.genres = list(dict.fromkeys(target.genres + source.genres))
        if source.subgenres:
            target.subgenres = list(dict.fromkeys(target.subgenres + source.subgenres))
        if source.tags:
            target.tags = list(dict.fromkeys(target.tags + source.tags))
        if source.platforms:
            target.platforms = list(dict.fromkeys(target.platforms + source.platforms))
        if source.gameplay_modes:
            target.gameplay_modes = list(dict.fromkeys(target.gameplay_modes + source.gameplay_modes))

        if not target.developers and source.developers:
            target.developers = source.developers
        if not target.publishers and source.publishers:
            target.publishers = source.publishers
        if not target.release_date and source.release_date:
            target.release_date = source.release_date

        if not target.critic_score and source.critic_score:
            target.critic_score = source.critic_score
        if not target.user_score and source.user_score:
            target.user_score = source.user_score
        if not target.content_rating and source.content_rating:
            target.content_rating = source.content_rating

        if not target.cover_image and source.cover_image:
            target.cover_image = source.cover_image
        if not target.banner_image and source.banner_image:
            target.banner_image = source.banner_image

        if not target.game_engine and source.game_engine:
            target.game_engine = source.game_engine
        if not target.franchises and source.franchises:
            target.franchises = source.franchises
        if not target.playtime_main_hours and source.playtime_main_hours:
            target.playtime_main_hours = source.playtime_main_hours
        if not target.playtime_completionist_hours and source.playtime_completionist_hours:
            target.playtime_completionist_hours = source.playtime_completionist_hours

        if not target.website and source.website:
            target.website = source.website
        if source.store_links:
            target.store_links.update(source.store_links)
