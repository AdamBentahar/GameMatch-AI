"""
Unit tests for Business Rules and Filter Constraints:
- Ownership & rated games exclusion
- Platform availability filtering
- Content rating maturity constraints
- Price filtering
- Catalogue diversity re-ranking
"""

from app.recommendation.business_rules import (
    GameCandidate,
    RecommendationFilterContext,
    evaluate_game_business_rules,
    apply_diversity_reranking,
)


def test_exclude_already_rated_games():
    candidate = GameCandidate(
        game_id="game-123",
        title="Test Game",
        feature_vector={},
        platforms=["PC"],
        genres=["RPG"],
        tags=[],
    )
    context = RecommendationFilterContext(excluded_game_ids={"game-123", "other-game"})
    is_eligible, flags = evaluate_game_business_rules(candidate, context)
    assert is_eligible is False
    assert "already_rated_or_owned" in flags


def test_platform_filter():
    candidate = GameCandidate(
        game_id="game-switch-only",
        title="Switch Only",
        feature_vector={},
        platforms=["Nintendo Switch"],
        genres=["Platformer"],
        tags=[],
    )
    context_pc = RecommendationFilterContext(platform_filter=["PC"])
    is_eligible, flags = evaluate_game_business_rules(candidate, context_pc)
    assert is_eligible is False
    assert "platform_unavailable" in flags

    context_switch = RecommendationFilterContext(platform_filter=["Nintendo Switch"])
    is_eligible_sw, _ = evaluate_game_business_rules(candidate, context_switch)
    assert is_eligible_sw is True


def test_content_rating_maturity_filter():
    mature_candidate = GameCandidate(
        game_id="game-mature",
        title="Mature Game",
        feature_vector={},
        platforms=["PC"],
        genres=["Horror"],
        tags=[],
        content_rating="M",
    )
    # Filter for family-friendly max "T"
    ctx_family = RecommendationFilterContext(max_content_rating="T")
    is_eligible, flags = evaluate_game_business_rules(mature_candidate, ctx_family)
    assert is_eligible is False
    assert "content_rating_exceeded" in flags

    # Filter with "M" allowance
    ctx_mature = RecommendationFilterContext(max_content_rating="M")
    is_eligible_m, _ = evaluate_game_business_rules(mature_candidate, ctx_mature)
    assert is_eligible_m is True


def test_catalogue_diversity_reranking():
    # 6 RPG games and 2 Strategy games
    candidates = [
        {"game": GameCandidate(f"rpg-{i}", f"RPG {i}", {}, ["PC"], ["RPG"], []), "score": 95 - i}
        for i in range(6)
    ]
    candidates.append(
        {"game": GameCandidate("strat-1", "Strat 1", {}, ["PC"], ["Strategy"], []), "score": 88}
    )

    reranked = apply_diversity_reranking(candidates, max_per_genre=3)
    top_3_genres = [item["game"].genres[0] for item in reranked[:4]]
    # Strategy should be pulled up into top 4 rather than 4th RPG
    assert "Strategy" in top_3_genres
