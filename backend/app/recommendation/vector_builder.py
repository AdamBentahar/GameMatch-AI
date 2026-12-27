"""
STAGE 2: Deterministic User Preference Vector Builder.
Transforms a collection of user game ratings into an 11-dimensional normalized preference vector.
Pure mathematical logic: No DB, No HTTP, No Redis, No LLM.
"""

import math
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from app.config.dimensions import DIMENSION_KEYS, NEUTRAL_VECTOR


class RatedGameInput:
    def __init__(
        self,
        game_id: str,
        overall_rating: float,  # 1.0 to 5.0
        feature_vector: Dict[str, float],  # { "combat_depth": 0.8, ... }
        dimension_ratings: Optional[Dict[str, float]] = None,  # optional per-dim 1.0 - 5.0
        created_at: Optional[datetime] = None,
    ):
        self.game_id = game_id
        self.overall_rating = max(1.0, min(5.0, overall_rating))
        self.feature_vector = {k: max(0.0, min(1.0, float(feature_vector.get(k, 0.5)))) for k in DIMENSION_KEYS}
        self.dimension_ratings = dimension_ratings or {}
        self.created_at = created_at or datetime.now(timezone.utc)


def compute_recency_weight(
    created_at: datetime,
    reference_time: Optional[datetime] = None,
    half_life_days: float = 180.0
) -> float:
    """
    Computes exponential decay weight based on rating recency.
    Weight is 1.0 for immediate ratings and decays towards 0.2 min over time.
    """
    now = reference_time or datetime.now(timezone.utc)
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    delta_days = max(0.0, (now - created_at).total_seconds() / 86400.0)
    decay = math.pow(0.5, delta_days / half_life_days)
    # Clamp minimum weight so older ratings never completely disappear
    return max(0.25, min(1.0, decay))


def build_user_preference_vector(
    ratings: List[RatedGameInput],
    reference_time: Optional[datetime] = None,
    half_life_days: float = 180.0,
    neutral_threshold: float = 3.0,
) -> Dict[str, float]:
    """
    Deterministically computes the 11-D preference vector from user ratings.

    Mathematical concept:
    - Neutral rating is 3.0.
    - Rating > 3.0 (e.g. 5.0 -> delta +1.0) pulls user preference towards the game's feature values.
    - Rating < 3.0 (e.g. 1.0 -> delta -1.0) pushes user preference away from the game's high feature values.
    - Explicit dimension ratings directly inform specific dimension pulls.
    """
    if not ratings:
        return NEUTRAL_VECTOR.copy()

    accumulated_weights: Dict[str, float] = {k: 0.0 for k in DIMENSION_KEYS}
    accumulated_scores: Dict[str, float] = {k: 0.0 for k in DIMENSION_KEYS}

    # Baseline anchor: Start with a slight prior towards neutral (0.5) with weight 1.0
    prior_weight = 1.0
    for dim in DIMENSION_KEYS:
        accumulated_scores[dim] += 0.5 * prior_weight
        accumulated_weights[dim] += prior_weight

    for r in ratings:
        recency = compute_recency_weight(r.created_at, reference_time, half_life_days)
        # delta in [-1.0, +1.0]
        rating_delta = (r.overall_rating - neutral_threshold) / 2.0
        rating_magnitude = abs(rating_delta)

        for dim in DIMENSION_KEYS:
            game_val = r.feature_vector.get(dim, 0.5)

            # Check if user gave an explicit dimension rating
            if dim in r.dimension_ratings and r.dimension_ratings[dim] is not None:
                dim_rating = max(1.0, min(5.0, r.dimension_ratings[dim]))
                dim_target = (dim_rating - 1.0) / 4.0  # map 1..5 to 0.0..1.0
                dim_weight = 2.0 * recency
                accumulated_scores[dim] += dim_target * dim_weight
                accumulated_weights[dim] += dim_weight
            else:
                # Overall rating influence
                # If positive (rating > 3): user likes this game's attributes
                if rating_delta > 0:
                    # Pull towards game's feature value proportionally to rating strength
                    effective_val = 0.5 + rating_delta * (game_val - 0.5) * 1.5
                    effective_val = max(0.0, min(1.0, effective_val))
                    w = rating_magnitude * recency * 1.5
                    accumulated_scores[dim] += effective_val * w
                    accumulated_weights[dim] += w
                elif rating_delta < 0:
                    # If negative (rating < 3): user disliked this game
                    # Invert the pull: high game features should push user preference down
                    effective_val = 0.5 - rating_magnitude * (game_val - 0.5) * 1.5
                    effective_val = max(0.0, min(1.0, effective_val))
                    w = rating_magnitude * recency * 1.5
                    accumulated_scores[dim] += effective_val * w
                    accumulated_weights[dim] += w

    # Normalize final preferences to [0.0, 1.0]
    result: Dict[str, float] = {}
    for dim in DIMENSION_KEYS:
        total_w = accumulated_weights[dim]
        score = accumulated_scores[dim] / total_w if total_w > 0 else 0.5
        result[dim] = round(max(0.0, min(1.0, score)), 4)

    return result
