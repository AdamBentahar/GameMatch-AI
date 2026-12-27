"""
STAGE 4: Deterministic Similarity Computation.
Calculates weighted cosine similarity and calibrated match score between a user preference vector and a game feature vector.
Pure mathematical logic: No DB, No HTTP, No Redis, No LLM.
"""

import math
from typing import Dict, Optional, Tuple
from app.config.dimensions import DIMENSION_KEYS, DEFAULT_DIMENSION_WEIGHTS


def compute_weighted_cosine_similarity(
    user_vector: Dict[str, float],
    game_vector: Dict[str, float],
    weights: Optional[Dict[str, float]] = None,
) -> float:
    """
    Computes weighted cosine similarity between two 11-D vectors.
    Returns cosine similarity in range [-1.0, 1.0], bounded to [0.0, 1.0] for non-negative vectors.
    """
    w_map = weights or DEFAULT_DIMENSION_WEIGHTS

    dot_product = 0.0
    norm_u_sq = 0.0
    norm_g_sq = 0.0

    for dim in DIMENSION_KEYS:
        u = float(user_vector.get(dim, 0.5))
        g = float(game_vector.get(dim, 0.5))
        w = float(w_map.get(dim, 1.0))

        dot_product += w * u * g
        norm_u_sq += w * (u ** 2)
        norm_g_sq += w * (g ** 2)

    norm_u = math.sqrt(norm_u_sq)
    norm_g = math.sqrt(norm_g_sq)

    if norm_u == 0.0 or norm_g == 0.0:
        return 0.0

    cosine_sim = dot_product / (norm_u * norm_g)
    return max(0.0, min(1.0, cosine_sim))


def compute_dimension_mismatch_penalty(
    user_vector: Dict[str, float],
    game_vector: Dict[str, float],
    weights: Optional[Dict[str, float]] = None,
) -> float:
    """
    Computes a targeted penalty for sharp polar mismatches on high-weighted dimensions
    (e.g., user horror tolerance = 0.05, game horror = 0.95).
    Returns a penalty factor in range [0.0, 0.35].
    """
    w_map = weights or DEFAULT_DIMENSION_WEIGHTS
    total_penalty = 0.0
    max_possible_penalty = 0.0

    for dim in DIMENSION_KEYS:
        u = float(user_vector.get(dim, 0.5))
        g = float(game_vector.get(dim, 0.5))
        w = float(w_map.get(dim, 1.0))

        delta = abs(u - g)
        # Apply non-linear quadratic penalty for large divergences (delta > 0.5)
        if delta > 0.4:
            dim_pen = ((delta - 0.4) / 0.6) ** 2 * w
            total_penalty += dim_pen

        max_possible_penalty += w

    if max_possible_penalty == 0:
        return 0.0

    normalized_pen = total_penalty / max_possible_penalty
    return min(0.35, normalized_pen)


def compute_dimension_similarity(u: float, g: float) -> float:
    """Computes dimension-level similarity between user preference and game feature in range [0.0, 1.0]."""
    return max(0.0, min(1.0, 1.0 - abs(u - g)))


def calculate_match_score(
    user_vector: Dict[str, float],
    game_vector: Dict[str, float],
    weights: Optional[Dict[str, float]] = None,
) -> float:
    """
    Computes calibrated, explainable match score on a 0-100 scale using dimension-level similarity.

    Algorithm:
    1. Dimension-level similarity: S_d = 1.0 - |user_d - game_d| for all 11 dimensions.
    2. Weighted dimension alignment: sum(w_d * S_d) / sum(w_d).
    3. Directional cosine similarity blend (30% weight) to preserve taste vector angle.
    4. Polar mismatch penalty on sensitive dimensions (e.g. horror, extreme difficulty, forced social).
    5. Calibrated score mapping to produce an authentic, trustworthy distribution:
       - Rare near-perfect match -> 90% - 99%
       - Strong match -> 80% - 89%
       - Solid match -> 70% - 79%
       - Moderate / adjacent match -> 55% - 69%
       - Polar mismatch -> < 50%
    """
    w_map = weights or DEFAULT_DIMENSION_WEIGHTS

    total_dim_sim = 0.0
    total_weights = 0.0

    for dim in DIMENSION_KEYS:
        u = float(user_vector.get(dim, 0.5))
        g = float(game_vector.get(dim, 0.5))
        w = float(w_map.get(dim, 1.0))

        # Dimension-level similarity: 1 - abs(u - g)
        d_sim = compute_dimension_similarity(u, g)
        total_dim_sim += w * d_sim
        total_weights += w

    avg_dim_sim = (total_dim_sim / total_weights) if total_weights > 0 else 0.5
    cosine_sim = compute_weighted_cosine_similarity(user_vector, game_vector, weights)

    # Composite alignment: 70% dimension-level overlap + 30% directional vector cosine
    raw_alignment = (0.70 * avg_dim_sim) + (0.30 * cosine_sim)

    # Polar mismatch penalty for high-contrast divergences
    penalty = compute_dimension_mismatch_penalty(user_vector, game_vector, weights)

    # Check for uncalibrated neutral default vectors (where all dimensions are ~0.5)
    u_is_default_neutral = all(abs(float(user_vector.get(dim, 0.5)) - 0.5) < 0.02 for dim in DIMENSION_KEYS)
    g_is_default_neutral = all(abs(float(game_vector.get(dim, 0.5)) - 0.5) < 0.02 for dim in DIMENSION_KEYS)

    if u_is_default_neutral and g_is_default_neutral:
        # Both user and game are uncalibrated default 0.5 vectors with zero variance.
        # This represents pure neutral alignment / uncertainty, NOT a 99% match.
        return 60.0

    # Calibrated score mapping
    if raw_alignment >= 0.999:
        base_score = 99.0
    elif raw_alignment <= 0.40:
        base_score = max(0.0, (raw_alignment / 0.40) * 35.0)
    else:
        # Map [0.40, 1.0] onto [35.0, 99.0] with smooth polynomial curve
        norm_t = (raw_alignment - 0.40) / 0.60
        base_score = 35.0 + (64.0 * (norm_t ** 1.35))

    # If game or user has an un-enriched flat vector, cap to exploratory tier
    if u_is_default_neutral or g_is_default_neutral:
        base_score = min(68.0, base_score)

    # Apply penalty factor (max 35% reduction)
    final_score = base_score * (1.0 - penalty)
    clamped_score = max(0.0, min(99.0, final_score))
    return round(clamped_score, 1)

