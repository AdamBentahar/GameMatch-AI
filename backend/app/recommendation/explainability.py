"""
STAGE 7: Deterministic Explainability & Dimension Breakdown.
Extracts top positive and negative contributing dimensions for a recommendation candidate.
Generates concrete, data-driven explanations from actual scoring contributions.
Pure mathematical logic: No DB, No HTTP, No Redis, No LLM.
"""

from typing import Dict, List, Any, Optional
from app.config.dimensions import DIMENSIONS, DIMENSION_KEYS, DEFAULT_DIMENSION_WEIGHTS


DIMENSION_CONCRETE_LABELS = {
    "combat_depth": {
        "high_match": "Tactical combat matches your combat preference",
        "low_match": "Relaxed gameplay fits your non-combat preference",
        "mismatch_high": "More combat-intensive than you typically prefer",
        "mismatch_low": "Less combat depth than you usually enjoy",
    },
    "narrative_depth": {
        "high_match": "Deep narrative aligns with your storytelling preference",
        "low_match": "Minimal story matches your gameplay-first preference",
        "mismatch_high": "Heavier narrative focus than your usual preference",
        "mismatch_low": "Less story depth than you typically prefer",
    },
    "exploration_freedom": {
        "high_match": "Strong exploration aligns with your discovery preference",
        "low_match": "Focused, linear design fits your structured preference",
        "mismatch_high": "More open-world than your typical preference",
        "mismatch_low": "More linear than you usually prefer",
    },
    "challenge_difficulty": {
        "high_match": "Rewarding difficulty fits your challenge profile",
        "low_match": "Accessible difficulty matches your casual preference",
        "mismatch_high": "Harder than your comfort zone",
        "mismatch_low": "Easier than you typically enjoy",
    },
    "progression_crafting": {
        "high_match": "Deep progression systems match your RPG preference",
        "low_match": "Clean gameplay without crafting fits your style",
        "mismatch_high": "More crafting/grinding than you prefer",
        "mismatch_low": "Less RPG progression than you usually enjoy",
    },
    "multiplayer_social": {
        "high_match": "Social multiplayer aligns with your co-op/PvP preference",
        "low_match": "Solo experience fits your single-player preference",
        "mismatch_high": "More multiplayer-focused than you prefer",
        "mismatch_low": "Less social interaction than you usually want",
    },
    "horror_tolerance": {
        "high_match": "Intense horror atmosphere matches your preference",
        "low_match": "Wholesome atmosphere fits your comfort preference",
        "mismatch_high": "Contains horror elements you typically avoid",
        "mismatch_low": "Less atmospheric tension than you might want",
    },
    "pacing": {
        "high_match": "Fast-paced action aligns with your adrenaline preference",
        "low_match": "Deliberate pacing fits your methodical preference",
        "mismatch_high": "Faster-paced than your typical preference",
        "mismatch_low": "Slower-paced than you usually prefer",
    },
    "session_length": {
        "high_match": "Epic campaign length matches your investment preference",
        "low_match": "Bite-sized experience fits your schedule",
        "mismatch_high": "Longer commitment than you typically prefer",
        "mismatch_low": "Shorter than your usual game preference",
    },
    "replayability": {
        "high_match": "High replayability matches your variety preference",
        "low_match": "Crafted one-time journey fits your preference",
        "mismatch_high": "More roguelike/procedural than you typically enjoy",
        "mismatch_low": "Less replay value than you usually want",
    },
    "art_style_affinity": {
        "high_match": "Cinematic visuals align with your immersion preference",
        "low_match": "Stylized art fits your aesthetic preference",
        "mismatch_high": "More visually realistic than your usual preference",
        "mismatch_low": "More stylized than you typically prefer",
    },
}


def extract_dimension_contributions(
    user_vector: Dict[str, float],
    game_vector: Dict[str, float],
    weights: Optional[Dict[str, float]] = None,
    max_positive: int = 3,
    max_negative: int = 2,
) -> Dict[str, Any]:
    """
    Deterministically computes dimension-by-dimension alignment and extracts:
    - positive_dimensions: Top traits matching user preferences
    - negative_dimensions: Top mismatch/friction traits
    - supporting_features: Concrete, data-driven summary bullet points
    """
    w_map = weights or DEFAULT_DIMENSION_WEIGHTS

    positive_items = []
    negative_items = []

    for dim in DIMENSION_KEYS:
        dim_info = DIMENSIONS.get(dim)
        display_name = dim_info.display_name if dim_info else dim.replace("_", " ").title()
        labels = DIMENSION_CONCRETE_LABELS.get(dim, {})

        u = float(user_vector.get(dim, 0.5))
        g = float(game_vector.get(dim, 0.5))
        w = float(w_map.get(dim, 1.0))

        diff = abs(u - g)

        if diff <= 0.25 and (u >= 0.55 or u <= 0.45):
            score_contrib = (1.0 - diff) * w * (abs(u - 0.5) + abs(g - 0.5))
            if u >= 0.55:
                summary_text = labels.get("high_match", f"Strong alignment in {display_name}")
            else:
                summary_text = labels.get("low_match", f"Matches preference for {dim_info.low_label if dim_info else 'Relaxed'}")

            positive_items.append({
                "dimension": dim,
                "display_name": display_name,
                "user_preference": round(u, 2),
                "game_feature": round(g, 2),
                "weight": round(w, 2),
                "contribution_score": round(score_contrib, 3),
                "is_positive": True,
                "summary": summary_text,
            })
        elif diff >= 0.35:
            score_contrib = diff * w
            if g > u:
                summary_text = labels.get("mismatch_high", f"Higher {display_name} than your typical preference")
            else:
                summary_text = labels.get("mismatch_low", f"Lower {display_name} than you usually prefer")

            negative_items.append({
                "dimension": dim,
                "display_name": display_name,
                "user_preference": round(u, 2),
                "game_feature": round(g, 2),
                "weight": round(w, 2),
                "contribution_score": round(score_contrib, 3),
                "is_positive": False,
                "summary": summary_text,
            })

    positive_items.sort(key=lambda x: x["contribution_score"], reverse=True)
    negative_items.sort(key=lambda x: x["contribution_score"], reverse=True)

    top_pos = positive_items[:max_positive]
    top_neg = negative_items[:max_negative]

    supporting_features = [item["summary"] for item in top_pos]

    return {
        "positive_dimensions": top_pos,
        "negative_dimensions": top_neg,
        "supporting_features": supporting_features,
    }
