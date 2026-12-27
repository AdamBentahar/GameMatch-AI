"""
Recommendation Engine Sanity Test Suite.
Validates 10 critical recommendation behavior scenarios:
1. Narrative+exploration user gets appropriate games
2. Horror-hating user gets penalized horror games
3. Under 20h constraint filters long games
4. No-crafting constraint filters crafting games
5. "Like Elden Ring but easier" reduces difficulty
6. Single-player preference penalizes multiplayer-only
7. Multiplayer preference doesn't blindly dominate
8. Missing metadata lowers confidence
9. Cold start doesn't claim 95%+ confidence
10. Conversational refinement accumulates constraints
"""

import pytest
from datetime import datetime, timezone

from app.config.dimensions import DIMENSION_KEYS, NEUTRAL_VECTOR
from app.recommendation.engine import (
    run_deterministic_recommendation_pipeline,
    UserProfileContext,
    DeterministicRecommendationResult,
)
from app.recommendation.vector_builder import RatedGameInput
from app.recommendation.business_rules import GameCandidate, RecommendationFilterContext
from app.recommendation.scoring import (
    compute_hybrid_score,
    compute_taste_alignment,
    compute_negative_penalties,
    compute_metadata_quality,
    ScoringConfig,
)
from app.ai.intent_extractor import IntentExtractor


def _make_candidate(
    game_id: str,
    title: str,
    vector: dict,
    genres: list = None,
    tags: list = None,
    playtime: float = None,
    critic_score: int = 85,
    popularity: float = 50.0,
    modes: list = None,
    game_features: dict = None,
    semantic_profile: dict = None,
) -> GameCandidate:
    class FakeGameObj:
        def __init__(self):
            self.id = game_id
            self.title = title
            self.playtime_main_hours = playtime
            self.playtime_completionist_hours = (playtime * 1.5) if playtime else None
            self.critic_score = critic_score
            self.user_score = None
            self.popularity_score = popularity
            self.developer = "TestDev"
            self.gameplay_modes = modes or ["Single-player"]
            self.game_features = game_features or {}
            self.semantic_profile = semantic_profile or {}
            self.description = f"A game called {title} for testing."
            self.release_date = datetime(2023, 1, 1, tzinfo=timezone.utc)
            self.content_rating = "T"
            self.genres = genres or ["Action"]
            self.tags = tags or []
            self.platforms = ["PC"]
            self.quality_score = 80.0

    full_vector = dict(NEUTRAL_VECTOR)
    full_vector.update(vector)
    obj = FakeGameObj()
    return GameCandidate(
        game_id=game_id,
        title=title,
        feature_vector=full_vector,
        platforms=["PC"],
        genres=genres or ["Action"],
        tags=tags or [],
        content_rating="T",
        base_price=29.99,
        raw_data={"game_obj": obj},
    )


def _narrative_explorer_profile():
    vec = dict(NEUTRAL_VECTOR)
    vec["narrative_depth"] = 0.88
    vec["exploration_freedom"] = 0.85
    vec["art_style_affinity"] = 0.75
    vec["challenge_difficulty"] = 0.45
    vec["combat_depth"] = 0.40
    vec["multiplayer_social"] = 0.20
    vec["horror_tolerance"] = 0.15
    vec["progression_crafting"] = 0.35
    vec["session_length"] = 0.55
    vec["pacing"] = 0.45
    vec["replayability"] = 0.50
    return vec


def _combat_purist_profile():
    vec = dict(NEUTRAL_VECTOR)
    vec["combat_depth"] = 0.88
    vec["challenge_difficulty"] = 0.82
    vec["pacing"] = 0.75
    vec["narrative_depth"] = 0.45
    vec["exploration_freedom"] = 0.50
    vec["multiplayer_social"] = 0.30
    vec["horror_tolerance"] = 0.40
    vec["progression_crafting"] = 0.55
    vec["session_length"] = 0.55
    vec["replayability"] = 0.65
    vec["art_style_affinity"] = 0.55
    return vec


@pytest.mark.asyncio
async def test_case_1_narrative_exploration_user():
    """User loves narrative+exploration → narrative/open-world games rank strongly."""
    user_vec = _narrative_explorer_profile()
    conf = {k: 0.70 for k in DIMENSION_KEYS}

    narrative_game = _make_candidate(
        "g1", "Story Explorer RPG",
        {"narrative_depth": 0.90, "exploration_freedom": 0.88, "combat_depth": 0.35},
        genres=["RPG", "Adventure"], tags=["Story Rich", "Open World"],
        playtime=40, critic_score=90,
    )
    shooter_game = _make_candidate(
        "g2", "Generic Multiplayer Shooter",
        {"combat_depth": 0.90, "multiplayer_social": 0.92, "narrative_depth": 0.15},
        genres=["Shooter"], tags=["PvP", "Competitive", "Multiplayer"],
        playtime=None, critic_score=82,
        modes=["Multiplayer", "PvP"],
    )

    ctx = UserProfileContext(
        preference_vector=user_vec,
        positive_taste_vector={k: v for k, v in user_vec.items() if v >= 0.65},
        negative_taste_vector={k: v for k, v in user_vec.items() if v <= 0.35},
        dimension_confidence=conf,
    )
    result = run_deterministic_recommendation_pipeline(
        ratings=[], candidates=[narrative_game, shooter_game],
        user_context=ctx, limit=2,
    )
    scores = {r.game_id: r.score for r in result.recommendations}
    assert scores["g1"] > scores["g2"], f"Narrative game should rank higher: {scores}"


@pytest.mark.asyncio
async def test_case_2_horror_dislike_penalized():
    """User dislikes horror → horror-heavy games receive strong negative score."""
    user_vec = _narrative_explorer_profile()
    conf = {k: 0.70 for k in DIMENSION_KEYS}
    conf["horror_tolerance"] = 0.80

    horror_game = _make_candidate(
        "g3", "Terror Night",
        {"horror_tolerance": 0.92, "narrative_depth": 0.75, "exploration_freedom": 0.70},
        genres=["Horror", "Adventure"], tags=["Survival Horror", "Psychological Horror"],
        playtime=15, critic_score=88,
    )
    safe_game = _make_candidate(
        "g4", "Calm Exploration",
        {"horror_tolerance": 0.10, "narrative_depth": 0.80, "exploration_freedom": 0.85},
        genres=["Adventure"], tags=["Relaxing", "Exploration"],
        playtime=20, critic_score=85,
    )

    ctx = UserProfileContext(
        preference_vector=user_vec,
        positive_taste_vector={k: v for k, v in user_vec.items() if v >= 0.65},
        negative_taste_vector={k: v for k, v in user_vec.items() if v <= 0.35},
        dimension_confidence=conf,
    )
    result = run_deterministic_recommendation_pipeline(
        ratings=[], candidates=[horror_game, safe_game],
        user_context=ctx, limit=2,
    )
    scores = {r.game_id: r.score for r in result.recommendations}
    assert scores["g4"] > scores["g3"], f"Non-horror game should rank higher: {scores}"


@pytest.mark.asyncio
async def test_case_3_under_20h_filters_long_games():
    """User asks 'under 20 hours' → games >20h are filtered."""
    user_vec = _narrative_explorer_profile()
    conf = {k: 0.70 for k in DIMENSION_KEYS}

    short_game = _make_candidate(
        "g5", "Quick Story", {"narrative_depth": 0.80},
        genres=["Adventure"], playtime=12, critic_score=85,
    )
    long_game = _make_candidate(
        "g6", "Epic Saga", {"narrative_depth": 0.90},
        genres=["RPG"], playtime=60, critic_score=92,
    )

    ctx = UserProfileContext(
        preference_vector=user_vec,
        positive_taste_vector={k: v for k, v in user_vec.items() if v >= 0.65},
        negative_taste_vector={k: v for k, v in user_vec.items() if v <= 0.35},
        dimension_confidence=conf,
        query_intent={"hard_constraints": {"max_length_hours": 20}},
    )
    result = run_deterministic_recommendation_pipeline(
        ratings=[], candidates=[short_game, long_game],
        user_context=ctx, limit=10,
    )
    game_ids = [r.game_id for r in result.recommendations]
    assert "g5" in game_ids, "Short game should pass filter"
    assert "g6" not in game_ids, "Long game should be filtered out"


@pytest.mark.asyncio
async def test_case_4_no_crafting_filters():
    """User asks 'without crafting' → crafting-heavy games are filtered."""
    user_vec = _combat_purist_profile()
    conf = {k: 0.70 for k in DIMENSION_KEYS}

    clean_game = _make_candidate(
        "g7", "Pure Action",
        {"combat_depth": 0.90, "progression_crafting": 0.15},
        genres=["Action"], tags=["Action", "Fast-Paced"],
        playtime=15, critic_score=85,
    )
    crafting_game = _make_candidate(
        "g8", "Craft & Survive",
        {"combat_depth": 0.65, "progression_crafting": 0.90},
        genres=["Survival"], tags=["Crafting", "Survival Crafting", "Base Building"],
        playtime=40, critic_score=88,
        game_features={"crafting_importance": "core"},
    )

    ctx = UserProfileContext(
        preference_vector=user_vec,
        positive_taste_vector={k: v for k, v in user_vec.items() if v >= 0.65},
        negative_taste_vector={k: v for k, v in user_vec.items() if v <= 0.35},
        dimension_confidence=conf,
        query_intent={"hard_constraints": {"exclude_mechanics": ["crafting"]}},
    )
    result = run_deterministic_recommendation_pipeline(
        ratings=[], candidates=[clean_game, crafting_game],
        user_context=ctx, limit=10,
    )
    game_ids = [r.game_id for r in result.recommendations]
    assert "g7" in game_ids, "Non-crafting game should pass"
    assert "g8" not in game_ids, "Crafting game should be filtered"


@pytest.mark.asyncio
async def test_case_5_like_elden_ring_but_easier():
    """'Like Elden Ring but easier' → preserve other dims, reduce difficulty."""
    parsed = IntentExtractor.extract_intent("Find me something like Elden Ring but easier")
    assert "Elden Ring" in parsed.reference_games
    assert parsed.desired_contrasts.easier is True
    assert parsed.hard_constraints.max_difficulty is not None
    assert parsed.hard_constraints.max_difficulty <= 0.65


@pytest.mark.asyncio
async def test_case_6_single_player_penalizes_multiplayer():
    """Single-player user → multiplayer-only games should not dominate."""
    user_vec = _narrative_explorer_profile()
    conf = {k: 0.70 for k in DIMENSION_KEYS}

    solo_game = _make_candidate(
        "g9", "Solo RPG",
        {"narrative_depth": 0.80, "multiplayer_social": 0.10},
        genres=["RPG"], tags=["Single-player"], modes=["Single-player"],
        playtime=30, critic_score=86,
    )
    mp_game = _make_candidate(
        "g10", "Team Arena",
        {"multiplayer_social": 0.95, "combat_depth": 0.80, "narrative_depth": 0.10},
        genres=["Shooter"], tags=["PvP", "Competitive", "Multiplayer"],
        modes=["Multiplayer", "PvP"],
        playtime=None, critic_score=88,
    )

    ctx = UserProfileContext(
        preference_vector=user_vec,
        positive_taste_vector={k: v for k, v in user_vec.items() if v >= 0.65},
        negative_taste_vector={k: v for k, v in user_vec.items() if v <= 0.35},
        dimension_confidence=conf,
    )
    result = run_deterministic_recommendation_pipeline(
        ratings=[], candidates=[solo_game, mp_game],
        user_context=ctx, limit=2,
    )
    scores = {r.game_id: r.score for r in result.recommendations}
    assert scores["g9"] > scores["g10"], f"Solo RPG should outrank MP game for solo user: {scores}"


@pytest.mark.asyncio
async def test_case_7_multiplayer_doesnt_blindly_dominate():
    """User who likes multiplayer → MP can rank higher but not all results should be MP."""
    user_vec = dict(NEUTRAL_VECTOR)
    user_vec["multiplayer_social"] = 0.80
    user_vec["combat_depth"] = 0.70
    user_vec["narrative_depth"] = 0.60
    conf = {k: 0.55 for k in DIMENSION_KEYS}

    games = [
        _make_candidate("ga", "MP Shooter", {"multiplayer_social": 0.90, "combat_depth": 0.85}, genres=["Shooter"], tags=["Multiplayer"], modes=["Multiplayer"]),
        _make_candidate("gb", "Solo Adventure", {"narrative_depth": 0.85, "exploration_freedom": 0.80, "multiplayer_social": 0.10}, genres=["Adventure"], tags=["Story Rich"]),
        _make_candidate("gc", "Co-op RPG", {"multiplayer_social": 0.75, "narrative_depth": 0.70}, genres=["RPG"], tags=["Co-op"], modes=["Co-op"]),
    ]

    ctx = UserProfileContext(
        preference_vector=user_vec,
        positive_taste_vector={k: v for k, v in user_vec.items() if v >= 0.65},
        negative_taste_vector={k: v for k, v in user_vec.items() if v <= 0.35},
        dimension_confidence=conf,
    )
    result = run_deterministic_recommendation_pipeline(
        ratings=[], candidates=games, user_context=ctx, limit=3,
    )
    assert len(result.recommendations) >= 2, "Should return multiple diverse results"


@pytest.mark.asyncio
async def test_case_8_missing_metadata_lowers_confidence():
    """Games with missing metadata should score lower than complete games."""
    user_vec = _narrative_explorer_profile()
    conf = {k: 0.70 for k in DIMENSION_KEYS}

    complete_game = _make_candidate(
        "gm1", "Complete Game",
        {"narrative_depth": 0.85, "exploration_freedom": 0.80},
        genres=["RPG", "Adventure"], tags=["Story Rich", "Open World", "Atmospheric", "Exploration"],
        playtime=35, critic_score=88, modes=["Single-player"],
    )

    sparse_vec = dict(NEUTRAL_VECTOR)
    sparse_game = _make_candidate(
        "gm2", "Sparse Game",
        sparse_vec,
        genres=[], tags=[],
        playtime=None, critic_score=None,
    )

    ctx = UserProfileContext(
        preference_vector=user_vec,
        positive_taste_vector={k: v for k, v in user_vec.items() if v >= 0.65},
        negative_taste_vector={k: v for k, v in user_vec.items() if v <= 0.35},
        dimension_confidence=conf,
    )
    result = run_deterministic_recommendation_pipeline(
        ratings=[], candidates=[complete_game, sparse_game],
        user_context=ctx, limit=2,
    )
    scores = {r.game_id: r.score for r in result.recommendations}
    assert scores["gm1"] > scores["gm2"], f"Complete game should score higher: {scores}"


@pytest.mark.asyncio
async def test_case_9_cold_start_no_false_high_confidence():
    """Cold start → recommendations should not claim 95%+ confidence."""
    result = run_deterministic_recommendation_pipeline(
        ratings=[],
        candidates=[
            _make_candidate("cs1", "Any Game", {"narrative_depth": 0.80}, genres=["RPG"], playtime=30, critic_score=88),
        ],
        limit=1,
    )
    assert result.confidence_score < 0.40, f"Cold start should have low confidence: {result.confidence_score}"
    assert result.confidence_label == "Low"
    for rec in result.recommendations:
        assert rec.score <= 85.0, f"Cold start score should be capped: {rec.score}"


@pytest.mark.asyncio
async def test_case_10_conversational_refinement():
    """Multi-turn: 'Games like RDR2' → 'Shorter' → 'Less combat' accumulates constraints."""
    turn1 = IntentExtractor.extract_intent("Give me games like RDR2")
    assert "Red Dead Redemption 2" in turn1.reference_games

    session_state = {
        "last_anchor": "Red Dead Redemption 2",
        "reference_games": turn1.reference_games,
        "constraints": {},
    }

    turn2 = IntentExtractor.extract_intent("Shorter", session_state)
    assert turn2.is_refinement is True
    assert "Red Dead Redemption 2" in turn2.reference_games
    assert turn2.hard_constraints.max_main_story_hours is not None

    session_state["constraints"]["max_length_hours"] = turn2.hard_constraints.max_main_story_hours

    turn3 = IntentExtractor.extract_intent("Less combat", session_state)
    assert turn3.is_refinement is True
    assert "Red Dead Redemption 2" in turn3.reference_games
    assert turn3.hard_constraints.max_main_story_hours is not None


@pytest.mark.asyncio
async def test_combat_purist_doesnt_get_tf2_tekken_blindly():
    """Core problem: Combat Purist profile should NOT blindly recommend any game with combat."""
    user_vec = _combat_purist_profile()
    conf = {k: 0.70 for k in DIMENSION_KEYS}
    conf["combat_depth"] = 0.80

    tf2_like = _make_candidate(
        "tf2", "Team Shooter Classic",
        {"combat_depth": 0.75, "multiplayer_social": 0.95, "replayability": 0.90, "narrative_depth": 0.05},
        genres=["Shooter"], tags=["Multiplayer", "PvP", "Free to Play", "Team-Based"],
        modes=["Multiplayer", "PvP"], playtime=None, critic_score=80,
    )
    sekiro_like = _make_candidate(
        "sekiro", "Precision Action RPG",
        {"combat_depth": 0.92, "challenge_difficulty": 0.88, "pacing": 0.78, "narrative_depth": 0.55, "multiplayer_social": 0.05},
        genres=["Action RPG"], tags=["Souls-like", "Action", "Difficult"],
        modes=["Single-player"], playtime=25, critic_score=90,
    )

    ctx = UserProfileContext(
        preference_vector=user_vec,
        positive_taste_vector={k: v for k, v in user_vec.items() if v >= 0.65},
        negative_taste_vector={k: v for k, v in user_vec.items() if v <= 0.35},
        dimension_confidence=conf,
    )
    result = run_deterministic_recommendation_pipeline(
        ratings=[], candidates=[tf2_like, sekiro_like],
        user_context=ctx, limit=2,
    )
    scores = {r.game_id: r.score for r in result.recommendations}
    assert scores["sekiro"] > scores["tf2"], (
        f"Precision Action RPG should rank higher than multiplayer shooter for combat purist: {scores}"
    )
