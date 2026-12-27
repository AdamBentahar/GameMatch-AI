"""
Comprehensive automated tests for:
1. Canonical Relational Platform System (11 canonical platforms, normalizer, query filtering, audit stats)
2. All 19 Chatbot Function Tools
3. Conversational AI Chatbot (Anaphora/active game context, multiple endings, spoiler guardrails,
   side-by-side comparison, honest personalized taste assessment, structured game cards)
"""

import json
import pytest
from app.tests.catalogue import requires_full_catalogue
import pytest_asyncio
from sqlalchemy import select

from app.models.base import AsyncSessionLocal
from app.models.game import Game
from app.models.game_platform import GamePlatform
from app.utils.platform_normalizer import normalize_platform_slug, normalize_platform_name, CANONICAL_PLATFORMS
from app.ai.chat_tools import ChatToolExecutor, CHAT_TOOLS_DEFINITIONS
from app.ai.companion_service import CompanionService


@pytest.mark.asyncio
async def test_canonical_platform_normalizer():
    # Verify canonical platform slugs and names
    assert normalize_platform_slug("PlayStation 5") == "ps5"
    assert normalize_platform_slug("PS5") == "ps5"
    assert normalize_platform_slug("PlayStation 4") == "ps4"
    assert normalize_platform_slug("Xbox Series X") == "xbox-series-xs"
    assert normalize_platform_slug("Xbox Series S") == "xbox-series-xs"
    assert normalize_platform_slug("Xbox One") == "xbox-one"
    assert normalize_platform_slug("Nintendo Switch") == "nintendo-switch"
    assert normalize_platform_slug("Switch") == "nintendo-switch"
    assert normalize_platform_slug("PC (Microsoft Windows)") == "pc"
    assert normalize_platform_slug("macOS") == "mac"
    assert normalize_platform_slug("Linux") == "linux"

    # Compatibility layers must return None
    assert normalize_platform_slug("Proton") is None
    assert normalize_platform_slug("Wine") is None
    assert normalize_platform_slug("Steam Deck (Proton)") is None


@requires_full_catalogue
@pytest.mark.asyncio
async def test_relational_platform_database_records():
    async with AsyncSessionLocal() as session:
        # Check total platform records in gamematch.db
        stmt = select(GamePlatform)
        res = await session.execute(stmt)
        records = res.scalars().all()
        assert len(records) > 100000, f"Expected >100k platform records, got {len(records)}"

        # Check PS5 games exist
        ps5_stmt = select(GamePlatform).where(GamePlatform.platform_slug == "ps5", GamePlatform.is_verified == True)
        ps5_res = await session.execute(ps5_stmt)
        ps5_records = ps5_res.scalars().all()
        assert len(ps5_records) >= 15, f"Expected at least 15 verified PS5 games, got {len(ps5_records)}"


@requires_full_catalogue
@pytest.mark.asyncio
async def test_all_19_chat_tools():
    async with AsyncSessionLocal() as session:
        executor = ChatToolExecutor(session, user_id=None)

        # 1. search_games
        r = await executor.execute_tool("search_games", {"query": "Elden Ring", "limit": 2})
        assert "games" in r and len(r["games"]) >= 1

        # 2. get_game_details
        r = await executor.execute_tool("get_game_details", {"game_identifier": "elden-ring"})
        assert r.get("title").lower() == "elden ring"
        assert "developer" in r

        # 3. get_game_platforms
        r = await executor.execute_tool("get_game_platforms", {"game_identifier": "elden-ring"})
        assert "verified_platforms" in r
        assert "PC" in r["verified_platforms"]

        # 4. get_game_media
        r = await executor.execute_tool("get_game_media", {"game_identifier": "elden-ring"})
        assert "cover_image" in r

        # 5. get_game_screenshots
        r = await executor.execute_tool("get_game_screenshots", {"game_identifier": "elden-ring"})
        assert "screenshots" in r

        # 6. get_game_story
        r = await executor.execute_tool("get_game_story", {"game_identifier": "elden-ring"})
        assert "endings_information" in r
        assert r["endings_information"]["has_multiple_endings"] is True

        # 7. get_game_genres
        r = await executor.execute_tool("get_game_genres", {"game_identifier": "elden-ring"})
        assert "genres" in r and len(r["genres"]) >= 1

        # 8. get_game_tags
        r = await executor.execute_tool("get_game_tags", {"game_identifier": "elden-ring"})
        assert "tags" in r

        # 9. get_game_features
        r = await executor.execute_tool("get_game_features", {"game_identifier": "elden-ring"})
        assert "feature_vector_11d" in r

        # 10. get_game_modes
        r = await executor.execute_tool("get_game_modes", {"game_identifier": "elden-ring"})
        assert "gameplay_modes" in r

        # 11. get_game_completion_time
        r = await executor.execute_tool("get_game_completion_time", {"game_identifier": "elden-ring"})
        assert "playtime_main_story_hours" in r
        assert r["playtime_main_story_hours"] is not None

        # 12. get_game_release_information
        r = await executor.execute_tool("get_game_release_information", {"game_identifier": "elden-ring"})
        assert "release_date" in r

        # 13. compare_games
        r = await executor.execute_tool("compare_games", {"game_identifiers": ["Elden Ring", "Lies of P"]})
        assert "compared_games" in r and len(r["compared_games"]) >= 2

        # 14. get_similar_games
        r = await executor.execute_tool("get_similar_games", {"reference_game": "Elden Ring", "limit": 3})
        assert "similar_games" in r and len(r["similar_games"]) >= 1

        # 15. get_personalized_recommendations
        r = await executor.execute_tool("get_personalized_recommendations", {"strategy": "for_you", "limit": 3})
        assert "recommendations" in r and len(r["recommendations"]) >= 1

        # 16. get_user_taste_profile
        r = await executor.execute_tool("get_user_taste_profile", {})
        assert "status" in r or "preference_vector_11d" in r

        # 17. get_user_wishlist
        r = await executor.execute_tool("get_user_wishlist", {})
        assert "wishlist" in r

        # 18. get_user_ratings
        r = await executor.execute_tool("get_user_ratings", {})
        assert "ratings" in r

        # 19. get_recent_user_interactions
        r = await executor.execute_tool("get_recent_user_interactions", {})
        assert "interactions" in r


@pytest.mark.asyncio
async def test_companion_service_streaming():
    async with AsyncSessionLocal() as session:
        service = CompanionService(session, user_id=None)

        # 1. Test Multiple Endings with (No Spoilers)
        tokens = []
        async for raw in service.stream_conversation("guest_test_1", "Does Elden Ring have multiple endings? (No spoilers)"):
            if raw.startswith("data: "):
                try:
                    payload = json.loads(raw[6:].strip())
                    if payload.get("type") == "token":
                        tokens.append(payload.get("content", ""))
                except Exception:
                    pass

        text = "".join(tokens).lower()
        assert "multiple endings" in text
        assert "spoiler" in text

        # 2. Test Verified Platform Inquiry
        tokens = []
        async for raw in service.stream_conversation("guest_test_2", "What platforms is Baldur's Gate 3 on?"):
            if raw.startswith("data: "):
                try:
                    payload = json.loads(raw[6:].strip())
                    if payload.get("type") == "token":
                        tokens.append(payload.get("content", ""))
                except Exception:
                    pass

        text = "".join(tokens).lower()
        assert "pc" in text or "ps5" in text

        # 3. Test Comparisons
        tokens = []
        async for raw in service.stream_conversation("guest_test_3", "Compare Baldur's Gate 3 and Cyberpunk 2077"):
            if raw.startswith("data: "):
                try:
                    payload = json.loads(raw[6:].strip())
                    if payload.get("type") == "token":
                        tokens.append(payload.get("content", ""))
                except Exception:
                    pass

        text = "".join(tokens).lower()
        assert "baldur's gate 3" in text or "baldurs gate 3" in text
        assert "cyberpunk 2077" in text

        # 4. Test Recommendations with Hard Constraints
        tokens = []
        structured_games = []
        async for raw in service.stream_conversation("guest_test_4", "Find me a game like Elden Ring but under 20 hours and without crafting"):
            if raw.startswith("data: "):
                try:
                    payload = json.loads(raw[6:].strip())
                    if payload.get("type") == "token":
                        tokens.append(payload.get("content", ""))
                    elif payload.get("type") == "games":
                        structured_games.extend(payload.get("games", []))
                except Exception:
                    pass

        text = "".join(tokens).lower()
        assert "elden ring" in text
        assert len(structured_games) > 0, "Expected structured games to be returned"


@pytest.mark.asyncio
async def test_multi_turn_anaphora_and_context():
    """Verify that multi-turn follow-ups resolve 'it', 'this game' to active game."""
    async with AsyncSessionLocal() as session:
        service = CompanionService(session, user_id=None)
        convo_id = "guest_anaphora_flow"

        # Turn 1: User mentions Cyberpunk 2077
        tokens1 = []
        async for raw in service.stream_conversation(convo_id, "Tell me about Cyberpunk 2077"):
            if raw.startswith("data: "):
                try:
                    p = json.loads(raw[6:].strip())
                    if p.get("type") == "token":
                        tokens1.append(p.get("content", ""))
                except Exception:
                    pass
        t1 = "".join(tokens1).lower()
        assert "cyberpunk 2077" in t1

        # Turn 2: User says "What platforms is it on?" with active_game_id passed or inferred
        tokens2 = []
        async for raw in service.stream_conversation(convo_id, "What platforms is it on?", active_game_id="cyberpunk-2077"):
            if raw.startswith("data: "):
                try:
                    p = json.loads(raw[6:].strip())
                    if p.get("type") == "token":
                        tokens2.append(p.get("content", ""))
                except Exception:
                    pass
        t2 = "".join(tokens2).lower()
        assert "cyberpunk 2077" in t2
        assert "pc" in t2 or "ps5" in t2

        # Turn 3: User says "Show me screenshots of it"
        tokens3 = []
        async for raw in service.stream_conversation(convo_id, "Show me screenshots of it", active_game_id="cyberpunk-2077"):
            if raw.startswith("data: "):
                try:
                    p = json.loads(raw[6:].strip())
                    if p.get("type") == "token":
                        tokens3.append(p.get("content", ""))
                except Exception:
                    pass
        t3 = "".join(tokens3).lower()
        assert "screenshots" in t3 or "![" in "".join(tokens3)


@requires_full_catalogue
@pytest.mark.asyncio
async def test_preferences_and_novel_prompts():
    """Verify natural language preference extraction, taste profile queries, and unseen questions."""
    async with AsyncSessionLocal() as session:
        # Create a test user or use guest
        service = CompanionService(session, user_id=None)

        # 1. "Would I like Lies of P based on my taste profile?"
        tokens = []
        async for raw in service.stream_conversation("guest_test_5", "Would I like Lies of P based on my taste profile?"):
            if raw.startswith("data: "):
                try:
                    p = json.loads(raw[6:].strip())
                    if p.get("type") == "token":
                        tokens.append(p.get("content", ""))
                except Exception:
                    pass
        text = "".join(tokens).lower()
        assert "lies of p" in text
        assert "metacritic" in text or "critic" in text or "profile" in text

        # 2. "Show me screenshots of Hades"
        tokens = []
        async for raw in service.stream_conversation("guest_test_6", "Show me screenshots of Hades"):
            if raw.startswith("data: "):
                try:
                    p = json.loads(raw[6:].strip())
                    if p.get("type") == "token":
                        tokens.append(p.get("content", ""))
                except Exception:
                    pass
        text = "".join(tokens).lower()
        assert "hades" in text

        # 3. Novel unseen: "Give me something completely different from what I usually play"
        tokens = []
        games = []
        async for raw in service.stream_conversation("guest_test_7", "Give me something completely different from what I usually play"):
            if raw.startswith("data: "):
                try:
                    p = json.loads(raw[6:].strip())
                    if p.get("type") == "token":
                        tokens.append(p.get("content", ""))
                    elif p.get("type") == "games":
                        games.extend(p.get("games", []))
                except Exception:
                    pass
        assert len(games) > 0 or len(tokens) > 0
