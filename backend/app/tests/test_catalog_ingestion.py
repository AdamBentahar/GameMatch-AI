"""
Tests for Section 46: Massive Automated Game Catalogue Ingestion.
Verifies deterministic tag-to-vector generator, Steam catalog discovery filtering,
deduplication, checkpointing, and Admin Ingestion API endpoints.
"""

import pytest
from app.ingestion.pipeline.feature_vectors import DeterministicVectorGenerator
from app.ingestion.providers.steam_catalog import SteamCatalogProvider
from app.repositories.ingestion_repo import IngestionRepository
from app.services.ingestion_service import IngestionService
from app.schemas.ingestion import DiscoveredGamePayload


def test_deterministic_vector_generator_tags():
    # Test Story RPG Profile
    story_tags = ["Story Rich", "Choices Matter", "Visual Novel", "Lore-Rich", "Singleplayer"]
    story_genres = ["RPG", "Adventure"]
    story_vector = DeterministicVectorGenerator.generate_vector(story_tags, story_genres, hours_to_beat=85)

    assert story_vector["narrative_depth"] >= 0.85
    assert story_vector["session_length"] >= 0.80

    # Test Competitive Tactical FPS Profile
    fps_tags = ["FPS", "Competitive", "Multiplayer", "Fast-Paced", "Arena Shooter"]
    fps_genres = ["Action"]
    fps_vector = DeterministicVectorGenerator.generate_vector(fps_tags, fps_genres, hours_to_beat=0)

    assert fps_vector["combat_depth"] >= 0.75
    assert fps_vector["multiplayer_social"] >= 0.80
    assert fps_vector["pacing"] >= 0.75
    assert fps_vector["narrative_depth"] <= 0.40

    # Test Roguelike Deckbuilder Profile
    rogue_tags = ["Roguelike", "Deckbuilding", "Card Battler", "Difficult", "Turn-Based"]
    rogue_genres = ["Strategy", "Indie"]
    rogue_vector = DeterministicVectorGenerator.generate_vector(rogue_tags, rogue_genres)

    assert rogue_vector["replayability"] >= 0.85
    assert rogue_vector["challenge_difficulty"] >= 0.70
    assert rogue_vector["pacing"] <= 0.50


def test_steam_catalog_filter_junk():
    provider = SteamCatalogProvider()

    # Valid game titles
    assert provider.is_valid_game_title("Baldur's Gate 3") is True
    assert provider.is_valid_game_title("Cyberpunk 2077") is True
    assert provider.is_valid_game_title("Elden Ring") is True
    assert provider.is_valid_game_title("Hades II") is True

    # Junk / Non-game exclusions
    assert provider.is_valid_game_title("Cyberpunk 2077 - Official Soundtrack") is False
    assert provider.is_valid_game_title("Elden Ring - Pre-order Bonus DLC") is False
    assert provider.is_valid_game_title("Rust Dedicated Server") is False
    assert provider.is_valid_game_title("Street Fighter 6 Demo") is False
    assert provider.is_valid_game_title("3DMark Benchmark Suite") is False
    assert provider.is_valid_game_title("Wallpaper Engine Software") is False


@pytest.mark.asyncio
async def test_ingestion_repository_deduplication(db_session):
    repo = IngestionRepository(db_session)

    payload1 = DiscoveredGamePayload(
        provider="steam",
        external_id="1091500",
        title="Cyberpunk 2077",
        external_url="https://store.steampowered.com/app/1091500",
    )

    # First discovery
    game1 = await repo.upsert_discovered_game(payload1)
    assert game1 is not None
    assert game1.title == "Cyberpunk 2077"
    assert game1.ingestion_status == "discovered"

    # Redundant second discovery with same Steam ID (Deduplication)
    game2 = await repo.upsert_discovered_game(payload1)
    assert game2 is not None
    assert game2.id == game1.id


@pytest.mark.asyncio
async def test_ingestion_stats_and_rebuild_vectors(db_session):
    service = IngestionService(db_session)

    stats = await service.get_stats()
    assert stats.total_games >= 1
    assert stats.health_score >= 0.0

    # Rebuild all vectors
    rebuilt = await service.rebuild_all_vectors()
    assert rebuilt >= 1


@pytest.mark.asyncio
async def test_admin_ingestion_api_endpoints(client, test_user):
    # Stats endpoint
    res = await client.get("/api/v1/admin/ingestion/stats")
    assert res.status_code == 200
    data = res.json()
    assert "total_games" in data
    assert "ready_games" in data

    # Rebuild vectors endpoint
    res_vec = await client.post("/api/v1/admin/ingestion/rebuild-vectors")
    assert res_vec.status_code == 200
    assert res_vec.json()["rebuilt_count"] >= 1
