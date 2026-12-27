"""
Deterministic Game-to-Game Similarity Computation.
Calculates multidimensional similarity between two games considering:
1. 11-D feature vector cosine similarity (50% weight)
2. Tag and genre Jaccard overlap (25% weight)
3. Gameplay mechanics, modes, and duration alignment (25% weight)
Pure mathematical logic: zero LLM dependency.
"""

import math
from typing import Dict, List, Set, Any, Optional
from app.config.dimensions import DIMENSION_KEYS, DEFAULT_DIMENSION_WEIGHTS
from app.recommendation.similarity import compute_weighted_cosine_similarity


def compute_jaccard_similarity(set_a: Set[str], set_b: Set[str]) -> float:
    if not set_a or not set_b:
        return 0.0
    intersection = len(set_a.intersection(set_b))
    union = len(set_a.union(set_b))
    return float(intersection) / float(union) if union > 0 else 0.0


def calculate_game_to_game_similarity(
    game_a_vector: Dict[str, float],
    game_a_genres: List[str],
    game_a_tags: List[str],
    game_b_vector: Dict[str, float],
    game_b_genres: List[str],
    game_b_tags: List[str],
    game_a_modes: Optional[List[str]] = None,
    game_b_modes: Optional[List[str]] = None,
) -> float:
    """
    Computes calibrated game-to-game similarity in range [0.0, 1.0].
    """
    # 1. Feature Vector Cosine Similarity
    vector_sim = compute_weighted_cosine_similarity(
        user_vector=game_a_vector,
        game_vector=game_b_vector,
        weights=DEFAULT_DIMENSION_WEIGHTS,
    )

    # 2. Tag & Genre Jaccard Overlap
    genres_a = {g.strip().lower() for g in game_a_genres if g}
    genres_b = {g.strip().lower() for g in game_b_genres if g}
    genre_overlap = compute_jaccard_similarity(genres_a, genres_b)

    tags_a = {t.strip().lower() for t in game_a_tags if t}
    tags_b = {t.strip().lower() for t in game_b_tags if t}
    tag_overlap = compute_jaccard_similarity(tags_a, tags_b)
    descriptor_overlap = 0.5 * genre_overlap + 0.5 * tag_overlap

    # 3. Gameplay Modes & Mechanical Alignment
    modes_a = {m.strip().lower() for m in (game_a_modes or []) if m}
    modes_b = {m.strip().lower() for m in (game_b_modes or []) if m}
    modes_overlap = compute_jaccard_similarity(modes_a, modes_b) if (modes_a and modes_b) else 0.5

    # Composite weighted similarity
    composite = (0.50 * vector_sim) + (0.30 * descriptor_overlap) + (0.20 * modes_overlap)
    return max(0.0, min(1.0, composite))


def calculate_multidimensional_similarity(game_a: Any, game_b: Any) -> float:
    """Convenience wrapper accepting Game model instances."""
    return round(calculate_game_to_game_similarity(
        game_a_vector=getattr(game_a, "feature_vector", {}) or {},
        game_a_genres=getattr(game_a, "genres", []) or [],
        game_a_tags=getattr(game_a, "tags", []) or [],
        game_b_vector=getattr(game_b, "feature_vector", {}) or {},
        game_b_genres=getattr(game_b, "genres", []) or [],
        game_b_tags=getattr(game_b, "tags", []) or [],
        game_a_modes=getattr(game_a, "gameplay_modes", None),
        game_b_modes=getattr(game_b, "gameplay_modes", None),
    ), 3)
