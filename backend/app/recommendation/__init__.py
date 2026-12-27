"""
Recommendation Module.
Pure deterministic mathematical calculations.
"""

from app.recommendation.vector_builder import RatedGameInput, build_user_preference_vector
from app.recommendation.similarity import (
    compute_weighted_cosine_similarity,
    compute_dimension_mismatch_penalty,
    calculate_match_score,
)
from app.recommendation.confidence import (
    compute_recommendation_confidence,
    get_confidence_label,
)
from app.recommendation.business_rules import (
    GameCandidate,
    RecommendationFilterContext,
    evaluate_game_business_rules,
    apply_diversity_reranking,
)
from app.recommendation.explainability import extract_dimension_contributions
from app.recommendation.engine import (
    DeterministicRecommendationOutput,
    DeterministicRecommendationResult,
    run_deterministic_recommendation_pipeline,
)

__all__ = [
    "RatedGameInput",
    "build_user_preference_vector",
    "compute_weighted_cosine_similarity",
    "compute_dimension_mismatch_penalty",
    "calculate_match_score",
    "compute_recommendation_confidence",
    "get_confidence_label",
    "GameCandidate",
    "RecommendationFilterContext",
    "evaluate_game_business_rules",
    "apply_diversity_reranking",
    "extract_dimension_contributions",
    "DeterministicRecommendationOutput",
    "DeterministicRecommendationResult",
    "run_deterministic_recommendation_pipeline",
]
