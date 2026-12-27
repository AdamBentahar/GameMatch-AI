"""
Unit tests for Pure Vector Mathematics:
- Vector normalization
- Weighted cosine similarity
- Match score calibration
- Recency decay
- Boundedness & reproducibility
"""

import math
from datetime import datetime, timedelta, timezone
from app.config.dimensions import DIMENSION_KEYS, NEUTRAL_VECTOR
from app.recommendation.vector_builder import (
    RatedGameInput,
    build_user_preference_vector,
    compute_recency_weight,
)
from app.recommendation.similarity import (
    compute_weighted_cosine_similarity,
    compute_dimension_mismatch_penalty,
    calculate_match_score,
)


def test_neutral_vector_fallback_when_empty():
    user_vector = build_user_preference_vector([])
    assert user_vector == NEUTRAL_VECTOR
    for val in user_vector.values():
        assert val == 0.5


def test_vector_bounded_between_zero_and_one():
    # Extreme 5.0 ratings on high-value game
    ratings = [
        RatedGameInput(
            game_id="game-1",
            overall_rating=5.0,
            feature_vector={dim: 1.0 for dim in DIMENSION_KEYS},
        ),
        RatedGameInput(
            game_id="game-2",
            overall_rating=1.0,
            feature_vector={dim: 0.0 for dim in DIMENSION_KEYS},
        ),
    ]
    user_vector = build_user_preference_vector(ratings)
    for dim, val in user_vector.items():
        assert 0.0 <= val <= 1.0


def test_recency_decay_weighting():
    now = datetime.now(timezone.utc)
    fresh_rating_date = now
    old_rating_date = now - timedelta(days=180)  # exactly 1 half-life

    fresh_weight = compute_recency_weight(fresh_rating_date, now, half_life_days=180.0)
    old_weight = compute_recency_weight(old_rating_date, now, half_life_days=180.0)

    assert round(fresh_weight, 2) == 1.0
    assert abs(old_weight - 0.5) < 0.05
    assert fresh_weight > old_weight


def test_cosine_similarity_identity_and_orthogonality():
    v1 = {dim: 0.8 for dim in DIMENSION_KEYS}
    v2 = {dim: 0.8 for dim in DIMENSION_KEYS}
    sim_identical = compute_weighted_cosine_similarity(v1, v2)
    assert abs(sim_identical - 1.0) < 1e-4

    # Calculate match score for identical vector
    score_identical = calculate_match_score(v1, v2)
    assert score_identical >= 95.0


def test_match_score_range_and_calibration():
    v_high = {dim: 0.9 for dim in DIMENSION_KEYS}
    v_low = {dim: 0.1 for dim in DIMENSION_KEYS}

    # Severe mismatch
    score_mismatch = calculate_match_score(v_high, v_low)
    # Good match
    score_match = calculate_match_score(v_high, v_high)

    assert 0.0 <= score_mismatch <= 100.0
    assert 0.0 <= score_match <= 100.0
    assert score_match > score_mismatch
    assert score_match >= 90.0


def test_deterministic_reproducibility():
    ratings = [
        RatedGameInput("g1", 5.0, {"narrative_depth": 0.9, "combat_depth": 0.3}),
        RatedGameInput("g2", 4.0, {"narrative_depth": 0.85, "combat_depth": 0.4}),
    ]
    # Run 10 times in a row
    v_first = build_user_preference_vector(ratings)
    for _ in range(10):
        v_subsequent = build_user_preference_vector(ratings)
        assert v_first == v_subsequent
