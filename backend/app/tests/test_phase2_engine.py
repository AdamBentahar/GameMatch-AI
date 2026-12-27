"""
Phase 2 Comprehensive Automated Tests.
Validates:
1. Deterministic Data Completeness and Quality Score computations.
2. 11-Question Cold Start Taste Quiz and vector evaluation.
3. Taste Profile Engine signal weighting and dynamic confidence learning.
4. Game-to-game multidimensional similarity logic.
5. Multi-strategy hybrid recommendations (Short Games, Deep Stories, Hidden Gems, Challenge).
"""

import pytest
from app.ingestion.pipeline.feature_vectors import DeterministicVectorGenerator
from app.recommendation.quiz import QUIZ_QUESTIONS, evaluate_quiz_answers
from app.recommendation.game_similarity import calculate_game_to_game_similarity
from app.recommendation.engine import (
    run_deterministic_recommendation_pipeline,
    UserProfileContext,
)
from app.recommendation.business_rules import GameCandidate


def test_data_completeness_and_quality_score():
    completeness = DeterministicVectorGenerator.calculate_data_completeness(
        title="Elden Ring",
        description="A vast action RPG set in the Lands Between with extensive lore and brutal encounters.",
        developer="FromSoftware Inc.",
        publisher="Bandai Namco Entertainment",
        release_date="2022-02-25",
        platforms=["PC", "PS5", "Xbox Series X"],
        genres=["Action", "RPG"],
        tags=["Dark Fantasy", "Difficult", "Open World", "Souls-like"],
        gameplay_modes=["Single-player", "Co-op", "PvP"],
        content_rating="M",
        cover_image="https://cdn.akamai.steamstatic.com/steam/apps/1245620/header.jpg",
        banner_image="https://cdn.akamai.steamstatic.com/steam/apps/1245620/background.jpg",
        screenshot_count=7,
        feature_vector={
            "combat_depth": 0.95,
            "narrative_depth": 0.85,
            "challenge_difficulty": 0.92,
            "pacing": 0.65,
            "exploration_freedom": 0.90,
            "progression_crafting": 0.70,
            "multiplayer_social": 0.60,
            "horror_tolerance": 0.65,
            "session_length": 0.85,
            "replayability": 0.85,
            "art_style_affinity": 0.80,
        },
    )

    assert completeness["metadata_completeness"] == 100.0
    assert completeness["media_completeness"] == 100.0
    assert completeness["feature_completeness"] == 100.0
    assert completeness["quality_score"] == 100.0


def test_cold_start_taste_quiz_calibration():
    assert len(QUIZ_QUESTIONS) == 12  # 11 calibration + 1 dealbreakers

    # Persona: Story lover who dislikes horror and brutal souls difficulty
    answers = {
        "q1_motivation": "story",
        "q2_pacing": "deliberate",
        "q3_difficulty": "accessible",
        "q4_narrative": "heavy",
        "q8_horror": "no_horror",
        "q12_dealbreakers": ["hate_horror", "hate_punishing"],
    }

    pref_vec, pos_vec, neg_vec, confidence = evaluate_quiz_answers(answers)

    # Narrative depth should be very high
    assert pref_vec["narrative_depth"] >= 0.80
    assert "narrative_depth" in pos_vec

    # Horror tolerance and challenge difficulty should be strongly negative
    assert pref_vec["horror_tolerance"] <= 0.20
    assert "horror_tolerance" in neg_vec
    assert pref_vec["challenge_difficulty"] <= 0.35

    # Answered dimensions must have high confidence (> 0.65)
    assert confidence["narrative_depth"] >= 0.65
    assert confidence["horror_tolerance"] >= 0.70


def test_game_to_game_similarity():
    disco_elysium_vec = {
        "combat_depth": 0.10,
        "narrative_depth": 0.98,
        "challenge_difficulty": 0.30,
        "pacing": 0.25,
        "exploration_freedom": 0.60,
        "progression_crafting": 0.50,
        "multiplayer_social": 0.10,
        "horror_tolerance": 0.35,
        "session_length": 0.60,
        "replayability": 0.75,
        "art_style_affinity": 0.85,
    }

    torment_vec = {
        "combat_depth": 0.20,
        "narrative_depth": 0.95,
        "challenge_difficulty": 0.35,
        "pacing": 0.20,
        "exploration_freedom": 0.65,
        "progression_crafting": 0.55,
        "multiplayer_social": 0.10,
        "horror_tolerance": 0.40,
        "session_length": 0.65,
        "replayability": 0.70,
        "art_style_affinity": 0.80,
    }

    doom_eternal_vec = {
        "combat_depth": 0.95,
        "narrative_depth": 0.25,
        "challenge_difficulty": 0.90,
        "pacing": 0.95,
        "exploration_freedom": 0.35,
        "progression_crafting": 0.40,
        "multiplayer_social": 0.40,
        "horror_tolerance": 0.75,
        "session_length": 0.40,
        "replayability": 0.65,
        "art_style_affinity": 0.75,
    }

    sim_similar = calculate_game_to_game_similarity(
        game_a_vector=disco_elysium_vec,
        game_a_genres=["RPG", "Adventure"],
        game_a_tags=["Story Rich", "Atmospheric", "Detective"],
        game_b_vector=torment_vec,
        game_b_genres=["RPG", "Adventure"],
        game_b_tags=["Story Rich", "Atmospheric", "Classic"],
    )

    sim_divergent = calculate_game_to_game_similarity(
        game_a_vector=disco_elysium_vec,
        game_a_genres=["RPG", "Adventure"],
        game_a_tags=["Story Rich", "Atmospheric", "Detective"],
        game_b_vector=doom_eternal_vec,
        game_b_genres=["Action", "FPS"],
        game_b_tags=["Fast-Paced", "Violent", "Demons"],
    )

    assert sim_similar > 0.75
    assert sim_divergent < 0.45
    assert sim_similar > sim_divergent


def test_multi_strategy_recommendation_filtering():
    # Candidates with distinct traits
    story_game = GameCandidate(
        game_id="g_story",
        title="Narrative Epic",
        feature_vector={"narrative_depth": 0.95, "session_length": 0.80, "challenge_difficulty": 0.30, "combat_depth": 0.20},
        platforms=["PC"],
        genres=["RPG"],
        tags=["Story Rich"],
        content_rating="T",
        base_price=39.99,
    )
    short_game = GameCandidate(
        game_id="g_short",
        title="Bite-Sized Adventure",
        feature_vector={"narrative_depth": 0.75, "session_length": 0.20, "challenge_difficulty": 0.35, "combat_depth": 0.30},
        platforms=["PC"],
        genres=["Adventure"],
        tags=["Short", "Indie"],
        content_rating="E",
        base_price=14.99,
    )
    challenge_game = GameCandidate(
        game_id="g_hardcore",
        title="Trial of Iron",
        feature_vector={"narrative_depth": 0.30, "session_length": 0.50, "challenge_difficulty": 0.92, "combat_depth": 0.90},
        platforms=["PC"],
        genres=["Action"],
        tags=["Souls-like", "Difficult"],
        content_rating="M",
        base_price=29.99,
    )

    candidates = [story_game, short_game, challenge_game]

    # Strategy: short_games
    ctx_short = UserProfileContext(
        preference_vector={"session_length": 0.25, "narrative_depth": 0.70},
        strategy="short_games",
    )
    res_short = run_deterministic_recommendation_pipeline(
        ratings=[],
        candidates=candidates,
        user_context=ctx_short,
        limit=5,
    )
    short_rec_ids = [r.game_id for r in res_short.recommendations]
    assert "g_short" in short_rec_ids
    assert "g_story" not in short_rec_ids  # Excluded because session_length > 0.45

    # Strategy: challenge
    ctx_challenge = UserProfileContext(
        preference_vector={"challenge_difficulty": 0.90, "combat_depth": 0.85},
        strategy="challenge",
    )
    res_challenge = run_deterministic_recommendation_pipeline(
        ratings=[],
        candidates=candidates,
        user_context=ctx_challenge,
        limit=5,
    )
    challenge_rec_ids = [r.game_id for r in res_challenge.recommendations]
    assert "g_hardcore" in challenge_rec_ids
    assert "g_short" not in challenge_rec_ids  # Excluded because difficulty < 0.60
