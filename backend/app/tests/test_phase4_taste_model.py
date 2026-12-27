"""
Test Phase 4: Multi-Layer Player Taste Model.
Validates:
1. Multi-layer taxonomies (genres, themes, gameplay, narrative, experience, social).
2. Positive vs negative preference segregation.
3. Preference strength calculation (HIGH / MEDIUM / LOW).
4. Bayesian / asymptotic confidence accumulation.
5. Conversational signal extraction and explicit user corrections.
6. Temporary session preferences overlay.
"""

import pytest
from app.recommendation.taste_profile_engine import TasteProfileEngine
from app.models.game import Game
from app.models.rating import UserRating


@pytest.mark.asyncio
async def test_multi_layer_taste_profile_generation(db_session, test_user):
    """Verify that user ratings generate multi-layer positive and negative taste models."""
    engine = TasteProfileEngine(db_session)

    # User rates BG3 (5.0) and Doom Eternal (1.5)
    r1 = UserRating(
        user_id=test_user.id,
        game_id="game-bg3-0001",
        overall_rating=5.0,
        review_text="Absolute masterpiece with deep story, player choice, and tactical combat.",
    )
    r2 = UserRating(
        user_id=test_user.id,
        game_id="game-doometernal-0015",
        overall_rating=1.5,
        review_text="Too fast, relentless, and no story or dialogue.",
    )
    db_session.add_all([r1, r2])
    await db_session.commit()

    profile = await engine.compute_and_update_profile(test_user.id)
    result = profile.to_dict()

    assert "multi_layer_profile" in result
    assert "positive_preferences" in result
    assert "negative_preferences" in result
    assert "explanation" in result

    pos = result["positive_preferences"]
    neg = result["negative_preferences"]

    # Positive preferences should include RPG and narrative elements from BG3
    assert any("RPG" in k or "Strategy" in k for k in pos.keys())
    first_key = [k for k in pos.keys() if "RPG" in k][0]
    assert pos[first_key]["strength"] in ["HIGH", "MEDIUM"]
    assert pos[first_key]["confidence"] > 0.0

    # Negative preferences should capture shooter / fast elements from Doom Eternal (1.5★)
    assert len(neg) > 0 or len(result["explanation"]["you_tend_to_avoid"]) > 0

    # Explanation highlights and avoidances should exist
    explanation = result["explanation"]
    assert len(explanation["you_seem_to_enjoy"]) > 0
    assert result["total_signals_count"] >= 2


@pytest.mark.asyncio
async def test_bayesian_confidence_growth(db_session, test_user):
    """Verify that confidence scales asymptotically with evidence."""
    engine = TasteProfileEngine(db_session)

    # Rate 1 game
    r1 = UserRating(
        user_id=test_user.id,
        game_id="game-bg3-0001",
        overall_rating=5.0,
    )
    db_session.add(r1)
    await db_session.commit()

    res1 = await engine.compute_and_update_profile(test_user.id)
    rpg_key = [k for k in res1.positive_preferences.keys() if "RPG" in k][0]
    conf1 = res1.positive_preferences[rpg_key]["confidence"]

    # Add another 5.0 RPG rating (Disco Elysium)
    r2 = UserRating(
        user_id=test_user.id,
        game_id="game-disco-0004",
        overall_rating=5.0,
    )
    db_session.add(r2)
    await db_session.commit()

    res2 = await engine.compute_and_update_profile(test_user.id)
    conf2 = res2.positive_preferences[rpg_key]["confidence"]

    # More evidence must increase confidence toward 1.0
    assert conf2 > conf1
    assert conf2 <= 1.0


@pytest.mark.asyncio
async def test_conversational_signal_extraction(db_session, test_user):
    """Verify that natural language signals update taste profile."""
    engine = TasteProfileEngine(db_session)

    # User says: "I usually hate crafting"
    res = await engine.ingest_natural_language_signal(
        user_id=test_user.id,
        dimension_or_category="crafting",
        direction="negative",
        strength=0.90,
        category="gameplay",
        raw_text="I usually hate crafting",
    )

    assert res["success"] is True
    profile = await engine.compute_and_update_profile(test_user.id)
    neg = profile.negative_preferences
    assert any("crafting" in k for k in neg.keys())


@pytest.mark.asyncio
async def test_explicit_user_correction(db_session, test_user):
    """Verify handling when a user explicitly contradicts an existing taste assumption."""
    engine = TasteProfileEngine(db_session)

    # Initial rating gives positive RPG
    r1 = UserRating(
        user_id=test_user.id,
        game_id="game-bg3-0001",
        overall_rating=5.0,
    )
    db_session.add(r1)
    await db_session.commit()

    # Verify RPG is positive
    prof1 = await engine.compute_and_update_profile(test_user.id)
    assert any("RPG" in k for k in prof1.positive_preferences.keys())

    # User explicitly corrects: "Actually no, I hate RPGs"
    await engine.ingest_natural_language_signal(
        user_id=test_user.id,
        dimension_or_category="RPG",
        direction="negative",
        strength=0.95,
        is_correction=True,
        category="genres",
        raw_text="Actually no, I hate RPGs",
    )

    # Verify RPG is now recorded in negative preferences
    prof2 = await engine.compute_and_update_profile(test_user.id)
    assert any("RPG" in k for k in prof2.negative_preferences.keys())


@pytest.mark.asyncio
async def test_session_preference_overlay(db_session, test_user):
    """Verify temporary session intent overlay (e.g., short game < 20 hours)."""
    engine = TasteProfileEngine(db_session)

    session_data = {
        "max_length_hours": 15,
        "single_player_only": True,
        "current_mood": "relaxing",
    }
    await engine.set_session_preferences(test_user.id, session_data)

    profile = await engine.compute_and_update_profile(test_user.id)
    assert profile.session_preferences["max_length_hours"] == 15
    assert profile.session_preferences["single_player_only"] is True
    assert profile.session_preferences["current_mood"] == "relaxing"
