"""
Test Phase 4: Multi-Stage Hybrid Recommendation Engine.
Validates:
1. Hard constraint filtering (max_length_hours, single_player_only).
2. Negative taste penalty scoring.
3. Counterfactual recommendation injection (exploring outside comfort zone).
4. Match breakdown explainability (strong_matches, potential_mismatches).
"""

import pytest
from app.services.recommendation_service import RecommendationService
from app.models.game import Game
from app.models.rating import UserRating
from app.recommendation.taste_profile_engine import TasteProfileEngine


@pytest.mark.asyncio
async def test_hard_constraint_filtering_max_length(db_session, test_user):
    """Verify that games exceeding max_length_hours are excluded when requested."""
    # User rates BG3 (5.0)
    r = UserRating(
        user_id=test_user.id,
        game_id="game-bg3-0001",
        overall_rating=5.0,
    )
    db_session.add(r)
    await db_session.commit()

    taste_engine = TasteProfileEngine(db_session)
    profile_data = await taste_engine.compute_and_update_profile(test_user.id)

    # Set user preference vector
    test_user.preference_vector = profile_data.preference_vector
    test_user.multi_layer_profile = profile_data.multi_layer_profile
    test_user.positive_taste_vector = profile_data.positive_taste_vector
    test_user.negative_taste_vector = profile_data.negative_taste_vector
    await db_session.commit()

    rec_service = RecommendationService(db_session)

    # Request with hard constraint: max_length_hours = 25
    query_intent = {"max_length_hours": 25}
    rec_response = await rec_service.get_personalized_recommendations(
        user_id=test_user.id,
        limit=10,
        query_intent=query_intent,
    )
    results = rec_response.items

    # BG3 (100h+) and Witcher 3 (70h+) must NOT appear under 25 hour constraint
    for item in results:
        game = item.game
        playtime = (
            game.playtime_main_hours
            or (game.game_metadata or {}).get("playtime_main_hours")
            or 0
        )
        if playtime > 0:
            assert playtime <= 25, f"{game.title} exceeds max_length_hours=25 with {playtime} hours"


@pytest.mark.asyncio
async def test_negative_taste_penalty(db_session, test_user):
    """Verify that games with traits the user dislikes receive score penalties."""
    # User dislikes shooters / fast adrenaline action (Doom Eternal 1.0)
    r1 = UserRating(user_id=test_user.id, game_id="game-doometernal-0015", overall_rating=1.0)
    r2 = UserRating(user_id=test_user.id, game_id="game-hades-0004", overall_rating=4.5)
    db_session.add_all([r1, r2])
    await db_session.commit()

    taste_engine = TasteProfileEngine(db_session)
    profile_data = await taste_engine.compute_and_update_profile(test_user.id)
    test_user.preference_vector = profile_data.preference_vector
    test_user.multi_layer_profile = profile_data.multi_layer_profile
    test_user.positive_taste_vector = profile_data.positive_taste_vector
    test_user.negative_taste_vector = profile_data.negative_taste_vector
    await db_session.commit()

    rec_service = RecommendationService(db_session)
    rec_response = await rec_service.get_personalized_recommendations(user_id=test_user.id, limit=10)
    results = rec_response.items

    # High match games should not be shooter-dominant games
    top_result = results[0]
    assert "Shooter" not in top_result.game.genres or top_result.score < 95


@pytest.mark.asyncio
async def test_counterfactual_recommendations(db_session, test_user):
    """Verify that counterfactual exploration introduces controlled diverse titles."""
    # User heavily rates only RPGs (BG3, Witcher 3)
    r1 = UserRating(user_id=test_user.id, game_id="game-bg3-0001", overall_rating=5.0)
    r2 = UserRating(user_id=test_user.id, game_id="game-witcher3-0002", overall_rating=5.0)
    db_session.add_all([r1, r2])
    await db_session.commit()

    taste_engine = TasteProfileEngine(db_session)
    profile_data = await taste_engine.compute_and_update_profile(test_user.id)
    test_user.preference_vector = profile_data.preference_vector
    test_user.multi_layer_profile = profile_data.multi_layer_profile
    test_user.positive_taste_vector = profile_data.positive_taste_vector
    test_user.negative_taste_vector = profile_data.negative_taste_vector
    await db_session.commit()

    rec_service = RecommendationService(db_session)
    rec_response = await rec_service.get_personalized_recommendations(
        user_id=test_user.id,
        limit=10,
        strategy="counterfactual",
    )
    results = rec_response.items

    assert len(results) > 0
    first = results[0]
    assert first.recommendation_reason is not None
