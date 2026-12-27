"""
Golden Dataset & Deterministic Reproducibility Tests.
Verifies that distinct user personas (Story Lover, Hardcore Competitive, Cozy Gamer)
deterministically produce their expected top matches from the catalog.
"""

from app.seed.games_catalog import GAMES_CATALOG
from app.recommendation.engine import run_deterministic_recommendation_pipeline
from app.recommendation.vector_builder import RatedGameInput
from app.recommendation.business_rules import GameCandidate, RecommendationFilterContext


def get_catalog_candidates() -> list:
    return [
        GameCandidate(
            game_id=g["id"],
            title=g["title"],
            feature_vector=g["feature_vector"],
            platforms=g["platforms"],
            genres=g["genres"],
            tags=g["tags"],
            content_rating=g.get("content_rating", "T"),
            base_price=g.get("base_price", 0.0),
            raw_data={"game": g},
        )
        for g in GAMES_CATALOG
    ]


def test_story_lover_golden_ranking():
    # User A loves deep narrative RPGs (rates BG3, Witcher 3, Disco Elysium 5.0)
    story_ratings = [
        RatedGameInput("game-bg3-0001", 5.0, {"narrative_depth": 0.98, "combat_depth": 0.88}),
        RatedGameInput("game-witcher3-0002", 5.0, {"narrative_depth": 0.96, "exploration_freedom": 0.92}),
        RatedGameInput("game-disco-0004", 5.0, {"narrative_depth": 0.99}),
        RatedGameInput("game-apex-0011", 1.0, {"multiplayer_social": 0.99, "narrative_depth": 0.25}),
    ]

    candidates = get_catalog_candidates()
    # Exclude already rated games
    rated_ids = {r.game_id for r in story_ratings}
    ctx = RecommendationFilterContext(excluded_game_ids=rated_ids)

    result = run_deterministic_recommendation_pipeline(
        ratings=story_ratings,
        candidates=candidates,
        filter_context=ctx,
        limit=5,
    )

    top_recommended_titles = [rec.game.title for rec in result.recommendations]
    # Cyberpunk 2077, Alan Wake 2, or Outer Wilds (narrative-rich) should rank at the top
    assert any("Cyberpunk" in t or "Alan Wake" in t or "Outer Wilds" in t for t in top_recommended_titles[:3])
    # Apex Legends should NOT be recommended
    assert "Apex Legends" not in top_recommended_titles


def test_hardcore_competitive_golden_ranking():
    # User B loves fast combat and high execution (Apex, SF6, DOOM Eternal 5.0)
    competitive_ratings = [
        RatedGameInput("game-apex-0011", 5.0, {"combat_depth": 0.92, "pacing": 0.95, "multiplayer_social": 0.99}),
        RatedGameInput("game-sf6-0012", 5.0, {"combat_depth": 0.98, "challenge_difficulty": 0.94}),
        RatedGameInput("game-doometernal-0015", 5.0, {"combat_depth": 0.92, "pacing": 0.99}),
        RatedGameInput("game-stardew-0009", 1.0, {"combat_depth": 0.30, "pacing": 0.25}),
    ]

    candidates = get_catalog_candidates()
    rated_ids = {r.game_id for r in competitive_ratings}
    ctx = RecommendationFilterContext(excluded_game_ids=rated_ids)

    result = run_deterministic_recommendation_pipeline(
        ratings=competitive_ratings,
        candidates=candidates,
        filter_context=ctx,
        limit=5,
    )

    top_titles = [rec.game.title for rec in result.recommendations]
    # Elden Ring, Hades, or Hollow Knight should be near the top
    assert any("Elden Ring" in t or "Hades" in t or "Hollow Knight" in t or "Resident Evil" in t or "Sekiro" in t for t in top_titles[:5])


def test_cozy_gamer_golden_ranking():
    # User C loves relaxing, crafting, wholesome games with low combat difficulty
    cozy_ratings = [
        RatedGameInput("game-stardew-0009", 5.0, {"progression_crafting": 0.95, "horror_tolerance": 0.05, "pacing": 0.25, "combat_depth": 0.15, "challenge_difficulty": 0.10}),
        RatedGameInput("game-davediver-0010", 5.0, {"progression_crafting": 0.85, "pacing": 0.45, "combat_depth": 0.25}),
        RatedGameInput("game-doometernal-0015", 1.0, {"horror_tolerance": 0.85, "pacing": 0.99, "combat_depth": 0.95, "challenge_difficulty": 0.95}),
        RatedGameInput("game-re4-0013", 1.0, {"horror_tolerance": 0.95, "combat_depth": 0.90, "challenge_difficulty": 0.85}),
    ]

    candidates = get_catalog_candidates()
    rated_ids = {r.game_id for r in cozy_ratings}
    ctx = RecommendationFilterContext(excluded_game_ids=rated_ids)

    result = run_deterministic_recommendation_pipeline(
        ratings=cozy_ratings,
        candidates=candidates,
        filter_context=ctx,
        limit=5,
    )

    top_titles = [rec.game.title for rec in result.recommendations]
    # Civilization VI, Outer Wilds, or Portal 2 should score near top
    assert any("Civilization" in t or "Outer Wilds" in t or "Portal" in t for t in top_titles[:3])
    # Violent horror games like RE4 or DOOM must not be in top picks
    assert "Resident Evil 4" not in top_titles[:3]
    assert "DOOM Eternal" not in top_titles[:3]

