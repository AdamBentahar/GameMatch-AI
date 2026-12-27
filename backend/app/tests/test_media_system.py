"""
Tests for Game Media & Screenshot System.
Verifies provider normalization, deduplication, primary cover tagging, and API endpoints.
"""

import pytest
from app.models.game import Game
from app.models.media import GameMedia
from app.repositories.media_repo import MediaRepository
from app.schemas.media import NormalizedMediaItem, NormalizedGameMedia
from app.media.local_provider import LocalMediaProvider
from app.media.igdb_provider import IGDBMediaProvider
from app.media.rawg_provider import RAWGMediaProvider
from app.services.media_service import GameMediaService


@pytest.mark.asyncio
async def test_local_media_provider_normalization(sample_games_catalog):
    provider = LocalMediaProvider(catalog=sample_games_catalog)
    res = await provider.fetch_game_media("Baldur's Gate 3")

    assert res is not None
    assert res.cover is not None
    assert res.cover.media_type == "cover"
    assert res.cover.is_primary is True
    assert len(res.screenshots) > 0
    assert res.screenshots[0].media_type == "screenshot"
    assert res.screenshots[0].width == 1920
    assert res.screenshots[0].height == 1080


@pytest.mark.asyncio
async def test_igdb_provider_url_building():
    provider = IGDBMediaProvider(client_id=None, client_secret=None)
    url_1080p = provider._build_igdb_url("sc12345", size="t_1080p")
    url_cover = provider._build_igdb_url("co67890", size="t_cover_big")
    url_thumb = provider._build_igdb_url("sc12345", size="t_thumb")

    assert "https://images.igdb.com/igdb/image/upload/t_1080p/sc12345.jpg" == url_1080p
    assert "https://images.igdb.com/igdb/image/upload/t_cover_big/co67890.jpg" == url_cover
    assert "https://images.igdb.com/igdb/image/upload/t_thumb/sc12345.jpg" == url_thumb


@pytest.mark.asyncio
async def test_media_repository_deduplication(db_session, test_game):
    repo = MediaRepository(db_session)

    items = [
        NormalizedMediaItem(
            media_type="cover",
            url="https://example.com/cover1.jpg",
            thumbnail_url="https://example.com/cover1_thumb.jpg",
            is_primary=True,
            sort_order=0,
        ),
        NormalizedMediaItem(
            media_type="screenshot",
            url="https://example.com/screen1.jpg",
            width=1920,
            height=1080,
            sort_order=1,
        ),
        NormalizedMediaItem(
            media_type="screenshot",
            url="https://example.com/screen1.jpg",  # Duplicate URL
            width=1920,
            height=1080,
            sort_order=2,
        ),
    ]

    saved = await repo.batch_upsert_media(test_game.id, items)

    # Exactly 2 distinct entities should be saved (deduplicated)
    assert len(saved) == 2
    primary = await repo.get_primary_cover(test_game.id)
    assert primary is not None
    assert primary.url == "https://example.com/cover1.jpg"

    # Running batch_upsert again with same items should not add duplicates (Idempotent)
    saved_again = await repo.batch_upsert_media(test_game.id, items)
    assert len(saved_again) == 2


@pytest.mark.asyncio
async def test_game_media_service_gallery_and_sync(db_session, test_game):
    service = GameMediaService(db_session)

    gallery = await service.get_game_media_gallery(test_game.id)
    assert gallery is not None
    assert gallery.game_id == test_game.id
    assert gallery.cover is not None
    assert gallery.cover.media_type == "cover"

    # Test sync with force=True
    synced_gallery = await service.sync_game_media(test_game.id, force=True)
    assert synced_gallery.total_items >= 1
