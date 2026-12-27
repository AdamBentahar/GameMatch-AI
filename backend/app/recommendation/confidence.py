"""
STAGE 5: Deterministic Statistical Confidence Scoring.
Calculates recommendation confidence based on:
1. Rating sample size (N)
2. Rating recency distribution
3. User rating consistency / variance across dimensions
Pure mathematical logic: No DB, No HTTP, No Redis, No LLM.
"""

import math
from datetime import datetime, timezone
from typing import List, Tuple, Optional
from app.recommendation.vector_builder import RatedGameInput, compute_recency_weight


def compute_sample_size_confidence(rating_count: int, k: float = 3.8) -> float:
    """
    Computes asymptotic confidence from sample size N: C = 1 - e^(-N / k).
    N=1 -> 0.23, N=3 -> 0.55, N=5 -> 0.73, N=8 -> 0.88, N=12 -> 0.96.
    """
    if rating_count <= 0:
        return 0.0
    return 1.0 - math.exp(-rating_count / k)


def compute_recency_confidence_factor(
    ratings: List[RatedGameInput],
    reference_time: Optional[datetime] = None,
    half_life_days: float = 180.0
) -> float:
    """
    Returns an aggregate recency multiplier [0.65, 1.0].
    """
    if not ratings:
        return 0.5
    weights = [
        compute_recency_weight(r.created_at, reference_time, half_life_days)
        for r in ratings
    ]
    avg_weight = sum(weights) / len(weights)
    # Scaled to maintain baseline confidence even for older ratings
    return 0.65 + 0.35 * avg_weight


def compute_rating_consistency_factor(ratings: List[RatedGameInput]) -> float:
    """
    Assesses rating consistency and signal-to-noise ratio.
    If all ratings are strictly neutral 3.0, the signal is weaker.
    If ratings show clear preferences (1s, 2s, 4s, 5s), confidence increases.
    Returns factor [0.70, 1.0].
    """
    if len(ratings) < 2:
        return 0.85

    deviations = [abs(r.overall_rating - 3.0) for r in ratings]
    avg_dev = sum(deviations) / len(deviations)

    # If user rates everything exactly 3.0, avg_dev is 0.0 -> factor is 0.75
    # If user rates strongly (e.g. 5.0 and 1.0), avg_dev is ~2.0 -> factor is 1.0
    scaled = 0.75 + 0.25 * min(1.0, avg_dev / 1.5)
    return round(scaled, 3)


def get_confidence_label(confidence_score: float) -> str:
    """
    Returns human-friendly confidence bucket string.
    """
    if confidence_score < 0.40:
        return "Low"
    elif confidence_score < 0.70:
        return "Moderate"
    elif confidence_score < 0.88:
        return "High"
    else:
        return "Very High"


def compute_recommendation_confidence(
    ratings: List[RatedGameInput],
    reference_time: Optional[datetime] = None,
    half_life_days: float = 180.0,
) -> Tuple[float, str]:
    """
    Computes overall deterministic confidence (0.0 to 1.0) and confidence label.
    """
    if not ratings:
        return 0.15, "Low"

    n_factor = compute_sample_size_confidence(len(ratings))
    r_factor = compute_recency_confidence_factor(ratings, reference_time, half_life_days)
    c_factor = compute_rating_consistency_factor(ratings)

    raw_confidence = n_factor * r_factor * c_factor
    final_confidence = round(max(0.1, min(0.99, raw_confidence)), 2)
    label = get_confidence_label(final_confidence)

    return final_confidence, label
