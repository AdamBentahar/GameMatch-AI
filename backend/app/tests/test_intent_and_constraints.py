"""
Automated Test Suite for IntentExtractor, Hard Constraint Filtering, and Conversational Memory.
Validates the benchmark query:
"Find me a game like Elden Ring but under 20 hours and without crafting"
Ensures Witcher 3 and Hollow Knight are strictly excluded, and Souls-likes meeting constraints are recommended.
"""

import pytest
from app.tests.catalogue import requires_full_catalogue
import json
from sqlalchemy import select

from app.models.base import AsyncSessionLocal
from app.ai.intent_extractor import IntentExtractor, ParsedUserIntent
from app.ai.chat_tools import ChatToolExecutor
from app.ai.companion_service import CompanionService


def test_intent_extractor_benchmark_query():
    """Validates intent extraction for the benchmark prompt."""
    query = "Find me a game like Elden Ring but under 20 hours and without crafting"
    intent = IntentExtractor.extract_intent(query)

    assert "Elden Ring" in intent.reference_games
    assert intent.hard_constraints.max_main_story_hours == 20.0
    assert "crafting" in intent.hard_constraints.exclude_mechanics
    assert intent.desired_contrasts.no_crafting is True


def test_intent_extractor_conversational_refinements():
    """Validates conversational memory and constraint inheritance across multi-turn follow-ups."""
    # Turn 1: Initial query
    t1_intent = IntentExtractor.extract_intent("Find me something like Elden Ring")
    assert "Elden Ring" in t1_intent.reference_games

    # Prior session saved after Turn 1
    session_memory = {
        "last_anchor": "Elden Ring",
        "last_strategy": "similar",
        "constraints": {
            "max_length_hours": None,
            "exclude_mechanics": [],
            "platforms": None,
        }
    }

    # Turn 2: Follow-up refinement "shorter"
    t2_intent = IntentExtractor.extract_intent("shorter", prior_session=session_memory)
    assert t2_intent.is_refinement is True
    assert "Elden Ring" in t2_intent.reference_games
    assert t2_intent.hard_constraints.max_main_story_hours == 22.0
    assert t2_intent.desired_contrasts.shorter is True

    # Update session memory
    session_memory["constraints"]["max_length_hours"] = 20.0

    # Turn 3: Follow-up refinement "and no crafting"
    t3_intent = IntentExtractor.extract_intent("and no crafting", prior_session=session_memory)
    assert t3_intent.is_refinement is True
    assert "Elden Ring" in t3_intent.reference_games
    # Inherited playtime limit from prior turn
    assert t3_intent.hard_constraints.max_main_story_hours == 20.0
    # Added new negation constraint
    assert "crafting" in t3_intent.hard_constraints.exclude_mechanics


def test_intent_extractor_platforms_multiplayer_and_price():
    """Validates diverse user constraints including platforms, multiplayer party size, and price limits."""
    query1 = "Recommend me a relaxing PC game under $20"
    intent1 = IntentExtractor.extract_intent(query1)
    assert "PC" in intent1.hard_constraints.platforms
    assert intent1.hard_constraints.max_price == 20.0
    assert intent1.desired_contrasts.more_relaxing is True

    query2 = "I want a co-op game to play with 2 friends"
    intent2 = IntentExtractor.extract_intent(query2)
    assert intent2.hard_constraints.multiplayer_only is True
    assert intent2.hard_constraints.party_size == 3


@requires_full_catalogue
@pytest.mark.asyncio
async def test_get_similar_games_strict_hard_filtering():
    """
    Validates that ChatToolExecutor._get_similar_games enforces hard constraints BEFORE ranking.
    Witcher 3 (52h, crafting: True) and Hollow Knight (28h) MUST NEVER appear.
    Only games <= 20h with no crafting can be returned.
    """
    async with AsyncSessionLocal() as session:
        executor = ChatToolExecutor(session)

        result = await executor.execute_tool(
            "get_similar_games",
            {
                "reference_game": "Elden Ring",
                "max_length_hours": 20.0,
                "exclude_mechanics": ["crafting"],
                "limit": 5,
            }
        )

        assert "similar_games" in result, f"Expected similar_games in result, got {result}"
        similar = result["similar_games"]
        assert len(similar) > 0, "Expected candidate games returned"

        for game in similar:
            title = game["title"]
            playtime = game.get("playtime_main_hours")
            # 1. Hard constraint check: Playtime <= 20h
            assert playtime is not None, f"Playtime must be known for {title}"
            assert playtime <= 20.0, f"Game '{title}' has playtime {playtime}h > 20h (Hard constraint violated!)"

            # 2. Hard constraint check: Excluded Witcher 3 and Hollow Knight
            assert "witcher" not in title.lower(), f"Witcher 3 found in recommendations despite crafting exclusion & 52h playtime: {title}"
            assert "hollow knight" not in title.lower(), f"Hollow Knight found in recommendations despite 28h playtime > 20h: {title}"
            assert "elden ring" not in title.lower(), f"Elden Ring reference game should not be recommended to itself: {title}"

            # 3. Constraints satisfied & Trade-offs verification
            assert len(game.get("constraints_satisfied", [])) > 0, f"Game '{title}' missing constraints_satisfied badges"
            assert len(game.get("trade_offs", [])) > 0, f"Game '{title}' missing trade_offs description"

        # Check that prominent short souls-likes are present
        returned_titles = [g["title"].lower() for g in similar]
        short_souls_candidates = ["mortal shell", "blasphemous", "titan souls", "thymesia", "sifu", "ghostrunner", "dead cells"]
        found_matches = [cand for cand in short_souls_candidates if any(cand in rt for rt in returned_titles)]
        assert len(found_matches) >= 2, f"Expected short souls-likes (e.g. Mortal Shell, Blasphemous, Titan Souls, Thymesia), got {returned_titles}"


@pytest.mark.asyncio
async def test_companion_service_streaming_with_applied_filters():
    """Validates that CompanionService streams the structured understanding header and filter pills."""
    async with AsyncSessionLocal() as session:
        companion = CompanionService(session)

        events = []
        async for sse_chunk in companion.stream_conversation(
            conversation_id="guest_test_intent",
            user_message_content="Find me a game like Elden Ring but under 20 hours and without crafting",
        ):
            if sse_chunk.startswith("data: "):
                try:
                    payload = json.loads(sse_chunk[6:].strip())
                    events.append(payload)
                except Exception:
                    pass

        # 1. Verify get_similar_games tool was executed
        tool_starts = [e for e in events if e.get("type") == "tool_start"]
        assert any(ts.get("tool") == "get_similar_games" for ts in tool_starts), "Expected get_similar_games tool execution"

        # 2. Verify structured games payload was yielded
        games_events = [e for e in events if e.get("type") == "games"]
        assert len(games_events) > 0, "Expected games SSE event"
        yielded_games = games_events[-1].get("games", [])
        for yg in yielded_games:
            assert yg.get("playtime_main_hours") is not None and yg["playtime_main_hours"] <= 20.0
            assert "witcher" not in yg["title"].lower()
            assert "hollow knight" not in yg["title"].lower()

        # 3. Verify token text includes structured header with request & applied filters
        full_text = "".join([e.get("content", "") for e in events if e.get("type") == "token"])
        assert "YOUR REQUEST" in full_text
        assert "APPLIED FILTERS" in full_text
        assert "Elden Ring" in full_text
        assert "Under 20h" in full_text or "under 20" in full_text.lower()
