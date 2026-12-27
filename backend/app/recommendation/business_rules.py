"""
STAGE 6: Deterministic Business Rules Engine.
Applies domain rules, content filters, platform filtering, ownership exclusions, and catalogue diversity.
Pure mathematical logic: No DB, No HTTP, No Redis, No LLM.
"""

from __future__ import annotations
from typing import List, Dict, Any, Set, Optional, Tuple


class GameCandidate:
    def __init__(
        self,
        game_id: str,
        title: str,
        feature_vector: Dict[str, float],
        platforms: List[str],
        genres: List[str],
        tags: List[str],
        content_rating: str = "T",
        base_price: float = 0.0,
        raw_data: Optional[Dict[str, Any]] = None,
    ):
        self.game_id = game_id
        self.title = title
        self.feature_vector = feature_vector
        self.platforms = platforms
        self.genres = genres
        self.tags = tags
        self.content_rating = content_rating
        self.base_price = base_price
        self.raw_data = raw_data or {}


class RecommendationFilterContext:
    def __init__(
        self,
        excluded_game_ids: Optional[Set[str]] = None,
        platform_filter: Optional[List[str]] = None,
        max_content_rating: Optional[str] = None,  # "E", "E10+", "T", "M", "AO"
        max_price: Optional[float] = None,
        genre_filter: Optional[List[str]] = None,
        max_per_primary_genre: int = 4,  # Diversity rule: max games per primary genre in top list
    ):
        self.excluded_game_ids = excluded_game_ids or set()
        self.platform_filter = [p.lower() for p in (platform_filter or [])]
        self.max_content_rating = max_content_rating
        self.max_price = max_price
        self.genre_filter = [g.lower() for g in (genre_filter or [])]
        self.max_per_primary_genre = max_per_primary_genre


# Content rating hierarchy for filtering
CONTENT_RATING_HIERARCHY = {
    "E": 1,
    "E10+": 2,
    "T": 3,
    "M": 4,
    "AO": 5,
}


def evaluate_game_business_rules(
    game: GameCandidate,
    context: RecommendationFilterContext,
) -> Tuple_RuleResult:
    """
    Evaluates business rules for a single candidate.
    Returns (is_eligible: bool, flags: List[str]).
    """
    flags = []

    # 1. Exclude already owned / rated games
    if game.game_id in context.excluded_game_ids:
        return False, ["already_rated_or_owned"]

    # 2. Platform filter
    if context.platform_filter:
        game_platforms = [p.lower() for p in game.platforms]
        if not any(req_p in game_platforms for req_p in context.platform_filter):
            return False, ["platform_unavailable"]

    # 3. Content rating maturity constraint
    if context.max_content_rating:
        max_rank = CONTENT_RATING_HIERARCHY.get(context.max_content_rating.upper(), 5)
        game_rank = CONTENT_RATING_HIERARCHY.get(game.content_rating.upper(), 3)
        if game_rank > max_rank:
            return False, ["content_rating_exceeded"]

    # 4. Price filter
    if context.max_price is not None and game.base_price > context.max_price:
        return False, ["price_exceeded"]

    # 5. Genre filter
    if context.genre_filter:
        game_genres = [g.lower() for g in game.genres]
        if not any(req_g in game_genres for req_g in context.genre_filter):
            return False, ["genre_mismatch"]

    return True, flags


# Tuple typing helper
Tuple_RuleResult = tuple[bool, List[str]]


def apply_diversity_reranking(
    scored_candidates: List[Dict[str, Any]],
    max_per_genre: int = 2,
    max_per_developer: int = 2,
    max_per_franchise: int = 1,
) -> List[Dict[str, Any]]:
    """
    Prevents monopolization of recommendations by a single primary genre, franchise, or developer.
    Applies Maximal Marginal Diversity while maintaining deterministic, explainable ranking.
    """
    genre_counts: Dict[str, int] = {}
    developer_counts: Dict[str, int] = {}
    franchise_counts: Dict[str, int] = {}

    selected: List[Dict[str, Any]] = []
    deprioritized: List[Dict[str, Any]] = []

    for item in scored_candidates:
        cand = item["game"]
        game_obj = cand.raw_data.get("game_obj") if cand.raw_data else None

        primary_genre = (cand.genres[0].strip().lower() if cand.genres else "general")
        developer = (getattr(game_obj, "developer", "") or "").strip().lower()
        
        # Determine franchise / series from title keywords (e.g. "persona", "witcher", "fallout", "elder scrolls")
        title_lower = cand.title.lower()
        franchise = None
        for franchise_key in ["persona", "witcher", "fallout", "elder scrolls", "final fantasy", "dark souls", "assassin's creed", "dragon age", "mass effect", "monster hunter"]:
            if franchise_key in title_lower:
                franchise = franchise_key
                break

        g_count = genre_counts.get(primary_genre, 0)
        d_count = developer_counts.get(developer, 0) if developer else 0
        f_count = franchise_counts.get(franchise, 0) if franchise else 0

        # Check diversity limits for top recommendations
        if (
            g_count < max_per_genre and
            (not developer or d_count < max_per_developer) and
            (not franchise or f_count < max_per_franchise)
        ):
            genre_counts[primary_genre] = g_count + 1
            if developer:
                developer_counts[developer] = d_count + 1
            if franchise:
                franchise_counts[franchise] = f_count + 1
            selected.append(item)
        else:
            deprioritized.append(item)

    # Append deprioritized candidates at the end so all candidates remain available
    return selected + deprioritized

