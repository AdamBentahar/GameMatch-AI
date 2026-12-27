"""
HYBRID MULTI-STAGE RECOMMENDATION ENGINE (PHASE 5).
Mathematical, transparent, reproducible, and explainable.
Executes the full 10-stage discovery pipeline:

1. User Profile & Structured Query Intent
2. Candidate Pool Generation
3. Hard Constraint Filtering (strict drop of non-compliant games)
4. Hybrid Multi-Signal Scoring (taste + preference + query + quality + feedback + novelty)
5. Personal Positive/Negative Taste Scoring with confidence weighting
6. Game-to-Game Similarity Anchoring
7. Counterfactual Controlled Exploration (deliberately challenges normal preferences)
8. Anti-Clustering Diversity Re-ranking (MMR-based)
9. Calibrated Match Score & Confidence Modulation
10. Attribute-Level Explanations with debug breakdown
"""

from typing import List, Dict, Any, Optional, Set, Tuple
from datetime import datetime, timezone
import math

from app.config.settings import settings
from app.config.dimensions import DIMENSION_KEYS, DIMENSIONS, DEFAULT_DIMENSION_WEIGHTS, NEUTRAL_VECTOR
from app.recommendation.vector_builder import (
    RatedGameInput,
    build_user_preference_vector,
)
from app.recommendation.similarity import (
    calculate_match_score,
    compute_weighted_cosine_similarity,
    compute_dimension_mismatch_penalty,
)
from app.recommendation.confidence import compute_recommendation_confidence
from app.recommendation.business_rules import (
    GameCandidate,
    RecommendationFilterContext,
    evaluate_game_business_rules,
    apply_diversity_reranking,
)
from app.recommendation.explainability import extract_dimension_contributions
from app.recommendation.game_similarity import calculate_game_to_game_similarity
from app.recommendation.scoring import (
    ScoringConfig,
    ScoringBreakdown,
    compute_hybrid_score,
    compute_metadata_quality,
)


class UserProfileContext:
    def __init__(
        self,
        preference_vector: Dict[str, float],
        positive_taste_vector: Optional[Dict[str, float]] = None,
        negative_taste_vector: Optional[Dict[str, float]] = None,
        dimension_confidence: Optional[Dict[str, float]] = None,
        ratings: Optional[List[RatedGameInput]] = None,
        liked_games: Optional[List[GameCandidate]] = None,
        seed_game_id: Optional[str] = None,
        wishlist_ids: Optional[Set[str]] = None,
        interacted_game_ids: Optional[Set[str]] = None,
        strategy: str = "for_you",
        multi_layer_profile: Optional[Dict[str, Any]] = None,
        session_preferences: Optional[Dict[str, Any]] = None,
        query_intent: Optional[Dict[str, Any]] = None,
    ):
        self.preference_vector = preference_vector or NEUTRAL_VECTOR.copy()
        self.positive_taste_vector = positive_taste_vector or {}
        self.negative_taste_vector = negative_taste_vector or {}
        self.dimension_confidence = dimension_confidence or {k: 0.50 for k in DIMENSION_KEYS}
        self.ratings = ratings or []
        self.liked_games = liked_games or []
        self.seed_game_id = seed_game_id
        self.wishlist_ids = wishlist_ids or set()
        self.interacted_game_ids = interacted_game_ids or set()
        self.strategy = strategy.lower()
        self.multi_layer_profile = multi_layer_profile or {}
        self.session_preferences = session_preferences or {}
        self.query_intent = query_intent or {}


class DeterministicRecommendationOutput:
    def __init__(
        self,
        game_id: str,
        game_candidate: GameCandidate,
        score: float,
        confidence: float,
        confidence_label: str,
        positive_dimensions: List[Dict[str, Any]],
        negative_dimensions: List[Dict[str, Any]],
        supporting_features: List[str],
        business_rule_flags: List[str],
        vector_version: str,
        recommendation_reason: Optional[str] = None,
        matched_dimensions: Optional[List[str]] = None,
        similar_to: Optional[str] = None,
        strategy: str = "for_you",
        potential_mismatches: Optional[List[str]] = None,
        is_counterfactual: bool = False,
        counterfactual_note: Optional[str] = None,
        match_breakdown: Optional[Dict[str, Any]] = None,
        scoring_debug: Optional[Dict[str, Any]] = None,
    ):
        self.game_id = game_id
        self.game = game_candidate
        self.score = score
        self.confidence = confidence
        self.confidence_label = confidence_label
        self.positive_dimensions = positive_dimensions
        self.negative_dimensions = negative_dimensions
        self.supporting_features = supporting_features
        self.business_rule_flags = business_rule_flags
        self.vector_version = vector_version
        self.recommendation_reason = recommendation_reason or (
            supporting_features[0] if supporting_features else f"{score}% Taste Match"
        )
        self.matched_dimensions = matched_dimensions or [d["dimension"] for d in positive_dimensions]
        self.similar_to = similar_to
        self.strategy = strategy
        self.potential_mismatches = potential_mismatches or [d["summary"] for d in negative_dimensions]
        self.is_counterfactual = is_counterfactual
        self.counterfactual_note = counterfactual_note
        self.match_breakdown = match_breakdown or {}
        self.scoring_debug = scoring_debug or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "game_id": self.game_id,
            "score": self.score,
            "confidence": self.confidence,
            "confidence_label": self.confidence_label,
            "positive_dimensions": self.positive_dimensions,
            "negative_dimensions": self.negative_dimensions,
            "supporting_features": self.supporting_features,
            "business_rule_flags": self.business_rule_flags,
            "vector_version": self.vector_version,
            "recommendation_reason": self.recommendation_reason,
            "matched_dimensions": self.matched_dimensions,
            "similar_to": self.similar_to,
            "strategy": self.strategy,
            "potential_mismatches": self.potential_mismatches,
            "is_counterfactual": self.is_counterfactual,
            "counterfactual_note": self.counterfactual_note,
            "match_breakdown": self.match_breakdown,
            "scoring_debug": self.scoring_debug,
        }


class DeterministicRecommendationResult:
    def __init__(
        self,
        user_preference_vector: Dict[str, float],
        confidence_score: float,
        confidence_label: str,
        recommendations: List[DeterministicRecommendationOutput],
        vector_version: str,
        strategy: str = "for_you",
        session_intent_applied: Optional[Dict[str, Any]] = None,
    ):
        self.user_preference_vector = user_preference_vector
        self.confidence_score = confidence_score
        self.confidence_label = confidence_label
        self.recommendations = recommendations
        self.vector_version = vector_version
        self.strategy = strategy
        self.session_intent_applied = session_intent_applied or {}


def run_deterministic_recommendation_pipeline(
    ratings: List[RatedGameInput],
    candidates: List[GameCandidate],
    filter_context: Optional[RecommendationFilterContext] = None,
    custom_weights: Optional[Dict[str, float]] = None,
    reference_time: Optional[datetime] = None,
    vector_version: Optional[str] = None,
    limit: int = 20,
    user_context: Optional[UserProfileContext] = None,
) -> DeterministicRecommendationResult:
    """
    Executes the complete 10-stage discovery pipeline with hybrid multi-signal scoring.
    """
    v_version = vector_version or settings.VECTOR_SCHEMA_VERSION
    ctx = filter_context or RecommendationFilterContext()

    # Stage 1: Build Base User Vector & Overlay Session Intent
    if user_context and user_context.preference_vector:
        base_user_vector = dict(user_context.preference_vector)
        positive_vector = dict(user_context.positive_taste_vector or {})
        negative_vector = dict(user_context.negative_taste_vector or {})
        dim_confidence = dict(user_context.dimension_confidence or {k: 0.50 for k in DIMENSION_KEYS})
        strategy = user_context.strategy
    else:
        base_user_vector = build_user_preference_vector(
            ratings=ratings,
            reference_time=reference_time,
            half_life_days=settings.RECENCY_HALF_LIFE_DAYS,
            neutral_threshold=settings.NEUTRAL_RATING_THRESHOLD,
        )
        positive_vector = {k: v for k, v in base_user_vector.items() if v >= 0.65}
        negative_vector = {k: v for k, v in base_user_vector.items() if v <= 0.35}
        dim_confidence = {k: 0.50 for k in DIMENSION_KEYS}
        strategy = "for_you"

    effective_user_vector = dict(base_user_vector)
    session_prefs = (user_context.session_preferences if user_context else {}) or {}
    query_intent = (user_context.query_intent if user_context else {}) or {}
    hard_constraints = dict(query_intent.get("hard_constraints", {}))
    for ck in ["max_length_hours", "single_player_only", "multiplayer_only", "exclude_mechanics", "max_price"]:
        if ck in query_intent and ck not in hard_constraints:
            hard_constraints[ck] = query_intent[ck]
    soft_prefs = query_intent.get("soft_preferences", {})
    positive_prefs = query_intent.get("positive_preferences", [])
    negative_prefs = query_intent.get("negative_preferences", [])

    if session_prefs.get("intensity") == "LOW" or session_prefs.get("relaxing"):
        effective_user_vector["challenge_difficulty"] = min(0.35, effective_user_vector.get("challenge_difficulty", 0.5))
        effective_user_vector["pacing"] = min(0.40, effective_user_vector.get("pacing", 0.5))
    if session_prefs.get("difficulty") == "LOW":
        effective_user_vector["challenge_difficulty"] = min(0.30, effective_user_vector.get("challenge_difficulty", 0.5))
    if session_prefs.get("multiplayer"):
        effective_user_vector["multiplayer_social"] = max(0.85, effective_user_vector.get("multiplayer_social", 0.5))
    if session_prefs.get("story"):
        effective_user_vector["narrative_depth"] = max(0.85, effective_user_vector.get("narrative_depth", 0.5))

    for k, v in soft_prefs.items():
        if k in DIMENSION_KEYS:
            if v == "HIGH" or (isinstance(v, (int, float)) and v > 0.7):
                effective_user_vector[k] = max(0.85, float(effective_user_vector.get(k, 0.5)))
            elif v == "LOW" or (isinstance(v, (int, float)) and v < 0.3):
                effective_user_vector[k] = min(0.25, float(effective_user_vector.get(k, 0.5)))

    # Compute overall confidence
    if user_context and user_context.dimension_confidence:
        avg_c = sum(user_context.dimension_confidence.values()) / max(1, len(user_context.dimension_confidence))
        confidence_score = round(max(0.15, min(0.99, avg_c)), 2)
    else:
        confidence_score, _ = compute_recommendation_confidence(
            ratings=ratings,
            reference_time=reference_time,
            half_life_days=settings.RECENCY_HALF_LIFE_DAYS,
        )

    if confidence_score < 0.40:
        confidence_label = "Low"
    elif confidence_score < 0.70:
        confidence_label = "Moderate"
    elif confidence_score < 0.88:
        confidence_label = "High"
    else:
        confidence_label = "Very High"

    effective_weights: Dict[str, float] = {}
    for dim in DIMENSION_KEYS:
        base_w = (custom_weights or DEFAULT_DIMENSION_WEIGHTS).get(dim, 1.0)
        conf_multiplier = 0.5 + 0.8 * float(dim_confidence.get(dim, 0.5))
        effective_weights[dim] = round(base_w * conf_multiplier, 2)

    seed_game: Optional[GameCandidate] = None
    ref_games = query_intent.get("reference_games", [])
    target_ref_id = ref_games[0] if ref_games else (user_context.seed_game_id if user_context else None)

    if target_ref_id:
        for c in candidates:
            if c.game_id == target_ref_id or c.title.lower() == str(target_ref_id).lower():
                seed_game = c
                break

    if strategy == "because_liked" and not seed_game and ratings:
        sorted_ratings = sorted(ratings, key=lambda r: r.overall_rating, reverse=True)
        top_game_id = sorted_ratings[0].game_id
        for c in candidates:
            if c.game_id == top_game_id:
                seed_game = c
                break

    # Stage 2 & 3: Hard Filtering
    eligible_candidates: List[GameCandidate] = []
    max_len_constraint = hard_constraints.get("max_length_hours") or session_prefs.get("max_length_hours")
    single_player_only = hard_constraints.get("single_player_only", False)
    multiplayer_only = hard_constraints.get("multiplayer_only", False)
    excluded_mechanics = [m.lower() for m in hard_constraints.get("exclude_mechanics", [])]

    for candidate in candidates:
        is_eligible, rule_flags = evaluate_game_business_rules(candidate, ctx)
        if not is_eligible:
            continue

        game_obj = candidate.raw_data.get("game_obj")

        if max_len_constraint:
            playtime = None
            if game_obj and hasattr(game_obj, "playtime_main_hours") and game_obj.playtime_main_hours is not None:
                playtime = game_obj.playtime_main_hours
            else:
                cand_session = float(candidate.feature_vector.get("session_length", 0.5))
                if cand_session >= 0.55:
                    playtime = 50.0
                elif cand_session <= 0.35:
                    playtime = 12.0

            if playtime is not None and playtime > float(max_len_constraint):
                continue

        if single_player_only:
            modes = [m.lower() for m in (getattr(game_obj, "gameplay_modes", []) or [])]
            social_val = float(candidate.feature_vector.get("multiplayer_social", 0.5))
            if social_val >= 0.85 and "single-player" not in modes:
                continue

        if multiplayer_only:
            social_val = float(candidate.feature_vector.get("multiplayer_social", 0.5))
            if social_val < 0.40:
                continue

        if excluded_mechanics:
            features = getattr(game_obj, "game_features", {}) or {}
            sem = getattr(game_obj, "semantic_profile", {}) or {}
            tags_lower = [t.lower() for t in (candidate.tags or [])]
            if "crafting" in excluded_mechanics:
                if features.get("crafting") is True or features.get("crafting_importance") in ["core", "moderate", "heavy"]:
                    continue
                if sem.get("crafting") not in [None, "none", "zero"]:
                    continue
                if any(t in ["crafting", "survival crafting", "base building", "resource management"] for t in tags_lower):
                    continue
            if "horror" in excluded_mechanics:
                if features.get("horror_elements") is True or float(candidate.feature_vector.get("horror_tolerance", 0.5)) >= 0.65:
                    continue
                if any(t in ["horror", "survival horror", "psychological horror"] for t in tags_lower):
                    continue

        if strategy == "short_games":
            cand_len = float(candidate.feature_vector.get("session_length", 0.5))
            if cand_len > 0.45:
                continue
        elif strategy == "deep_stories":
            cand_narr = float(candidate.feature_vector.get("narrative_depth", 0.5))
            if cand_narr < 0.65:
                continue
        elif strategy == "challenge":
            cand_diff = float(candidate.feature_vector.get("challenge_difficulty", 0.5))
            cand_combat = float(candidate.feature_vector.get("combat_depth", 0.5))
            if cand_diff < 0.60 or cand_combat < 0.55:
                continue
        elif strategy == "hidden_gems":
            pop = float(getattr(game_obj, "popularity_score", 0.0) or 0.0)
            if pop > 35.0:
                continue

        eligible_candidates.append(candidate)

    # Stage 4-6: Hybrid Multi-Signal Scoring
    scoring_config = ScoringConfig.for_strategy(strategy, confidence_score)
    multi_layer_profile = (user_context.multi_layer_profile if user_context else {}) or {}
    wishlist_ids = (user_context.wishlist_ids if user_context else set()) or set()
    interacted_ids = (user_context.interacted_game_ids if user_context else set()) or set()
    liked_game_ids = {lg.game_id for lg in (user_context.liked_games if user_context else [])}

    scored_items: List[Dict[str, Any]] = []

    for candidate in eligible_candidates:
        game_obj = candidate.raw_data.get("game_obj")
        game_modes = list(getattr(game_obj, "gameplay_modes", []) or []) if game_obj else []

        anchor_sim = 0.0
        anchor_game_title: Optional[str] = None

        if (strategy == "because_liked" or ref_games) and seed_game:
            g2g_sim = calculate_game_to_game_similarity(
                game_a_vector=seed_game.feature_vector,
                game_a_genres=seed_game.genres,
                game_a_tags=seed_game.tags,
                game_b_vector=candidate.feature_vector,
                game_b_genres=candidate.genres,
                game_b_tags=candidate.tags,
            )
            anchor_sim = g2g_sim
            anchor_game_title = seed_game.title
        elif user_context and user_context.liked_games:
            best_g2g = 0.0
            for liked in user_context.liked_games[:3]:
                sim = calculate_game_to_game_similarity(
                    game_a_vector=liked.feature_vector,
                    game_a_genres=liked.genres,
                    game_a_tags=liked.tags,
                    game_b_vector=candidate.feature_vector,
                    game_b_genres=candidate.genres,
                    game_b_tags=candidate.tags,
                )
                if sim > best_g2g:
                    best_g2g = sim
                    anchor_game_title = liked.title

            if best_g2g >= 0.60:
                anchor_sim = best_g2g * 0.6

        final_score, breakdown = compute_hybrid_score(
            user_vector=effective_user_vector,
            positive_taste=positive_vector,
            negative_taste=negative_vector,
            dim_confidence=dim_confidence,
            game_vector=candidate.feature_vector,
            game_genres=candidate.genres,
            game_tags=candidate.tags,
            game_modes=game_modes,
            game_obj=game_obj,
            game_id=candidate.game_id,
            multi_layer_profile=multi_layer_profile,
            query_intent=query_intent,
            soft_preferences=soft_prefs,
            positive_prefs=positive_prefs,
            negative_prefs=negative_prefs,
            wishlist_ids=wishlist_ids,
            interacted_ids=interacted_ids,
            liked_game_ids=liked_game_ids,
            anchor_similarity=anchor_sim,
            strategy=strategy,
            user_confidence=confidence_score,
            weights=effective_weights,
            config=scoring_config,
        )

        # Stage 7: Check Counterfactual Candidate potential
        is_counterfactual = False
        counterfactual_note = None
        if strategy in ["for_you", "discover_different"]:
            user_top_dim = max(effective_user_vector.items(), key=lambda x: x[1])[0]
            user_top_score = effective_user_vector[user_top_dim]
            if user_top_score >= 0.80:
                cand_narr = float(candidate.feature_vector.get("narrative_depth", 0.5))
                if user_top_dim == "narrative_depth" and "Strategy" in candidate.genres and cand_narr >= 0.75:
                    is_counterfactual = True
                    counterfactual_note = (
                        f"You usually focus on narrative RPGs, but this title combines exceptional character storytelling "
                        f"with strategic depth that might delightfully challenge your usual choices."
                    )

        # Stage 9: Statistical Match Breakdown & Explainability
        explanation = extract_dimension_contributions(
            user_vector=effective_user_vector,
            game_vector=candidate.feature_vector,
            weights=effective_weights,
        )

        strong_matches_breakdown = {}
        for d in explanation["positive_dimensions"][:3]:
            user_val = d["user_preference"]
            game_val = d["game_feature"]
            dim_match_pct = max(10, int(100 - abs(user_val - game_val) * 100))
            strong_matches_breakdown[d["display_name"]] = f"{dim_match_pct}%"

        potential_mismatches_breakdown = {}
        for d in explanation["negative_dimensions"][:2]:
            user_val = d["user_preference"]
            game_val = d["game_feature"]
            dim_match_pct = max(10, int(100 - abs(user_val - game_val) * 100))
            potential_mismatches_breakdown[d["display_name"]] = f"{dim_match_pct}%"

        if breakdown.dealbreaker_penalties:
            for db_label in breakdown.dealbreaker_penalties:
                if db_label not in [d.get("summary", "") for d in explanation["negative_dimensions"]]:
                    potential_mismatches_breakdown[db_label] = "Dealbreaker"

        pos_labels = [d["display_name"] for d in explanation["positive_dimensions"][:2]]
        pos_text = " and ".join(pos_labels) if pos_labels else "your gameplay preferences"

        if is_counterfactual and counterfactual_note:
            reason = counterfactual_note
        elif strategy == "because_liked" and anchor_game_title:
            reason = f"Recommended because it shares mechanics and tone with {anchor_game_title}."
        elif anchor_game_title and final_score >= 75.0:
            reason = f"Matches your taste in {pos_text}; Similar to {anchor_game_title}."
        elif strategy == "hidden_gems":
            reason = f"Under-the-radar gem matching your taste in {pos_text}."
        elif strategy == "deep_stories":
            reason = f"High narrative depth aligned with your storytelling preferences."
        elif strategy == "short_games":
            reason = f"Bite-sized campaign matching your preferences in {pos_text}."
        elif strategy == "challenge":
            reason = f"Tactical combat depth and rewarding difficulty tailored to your skill."
        elif strategy == "discover_different":
            reason = f"Curated discovery: Fresh take introducing new dimensions beyond your normal feed."
        else:
            reason = f"Strong alignment in {pos_text}."

        scored_items.append({
            "game": candidate,
            "score": final_score,
            "flags": rule_flags,
            "explanation": explanation,
            "reason": reason,
            "similar_to": anchor_game_title,
            "strategy": strategy,
            "is_counterfactual": is_counterfactual,
            "counterfactual_note": counterfactual_note,
            "match_breakdown": {
                "match_percentage": int(round(final_score)),
                "strong_matches": strong_matches_breakdown,
                "potential_mismatches": potential_mismatches_breakdown,
            },
            "scoring_debug": breakdown.to_dict(),
        })

    scored_items.sort(key=lambda x: (x["score"], x["game"].game_id), reverse=True)

    # Stage 8: MMR-based Diversity Re-ranking
    diversified = _apply_mmr_diversity_reranking(scored_items, effective_user_vector, ctx.max_per_primary_genre)

    cf_candidates = [it for it in scored_items if it.get("is_counterfactual")]
    top_items = list(diversified[:limit])

    if cf_candidates and len(top_items) >= 4 and not any(it.get("is_counterfactual") for it in top_items):
        top_items.insert(3, cf_candidates[0])
        top_items = top_items[:limit]

    # Stage 10: Calibrate final scores based on confidence
    recommendations: List[DeterministicRecommendationOutput] = []
    for item in top_items:
        cand = item["game"]

        display_score = item["score"]
        if confidence_label == "Low" and display_score > 85.0:
            display_score = min(85.0, display_score)
        elif confidence_label == "Moderate" and display_score > 92.0:
            display_score = min(92.0, display_score)

        rec = DeterministicRecommendationOutput(
            game_id=cand.game_id,
            game_candidate=cand,
            score=round(display_score, 1),
            confidence=confidence_score,
            confidence_label=confidence_label,
            positive_dimensions=item["explanation"]["positive_dimensions"],
            negative_dimensions=item["explanation"]["negative_dimensions"],
            supporting_features=item["explanation"]["supporting_features"],
            business_rule_flags=item["flags"],
            vector_version=v_version,
            recommendation_reason=item["reason"],
            matched_dimensions=[d["dimension"] for d in item["explanation"]["positive_dimensions"]],
            similar_to=item["similar_to"],
            strategy=item["strategy"],
            potential_mismatches=[d["summary"] for d in item["explanation"]["negative_dimensions"]],
            is_counterfactual=item.get("is_counterfactual", False),
            counterfactual_note=item.get("counterfactual_note"),
            match_breakdown=item.get("match_breakdown", {}),
            scoring_debug=item.get("scoring_debug", {}),
        )
        recommendations.append(rec)

    return DeterministicRecommendationResult(
        user_preference_vector=effective_user_vector,
        confidence_score=confidence_score,
        confidence_label=confidence_label,
        recommendations=recommendations,
        vector_version=v_version,
        strategy=strategy,
        session_intent_applied={
            "session_preferences": session_prefs,
            "hard_constraints": hard_constraints,
            "soft_preferences": soft_prefs,
        },
    )


def _apply_mmr_diversity_reranking(
    scored_items: List[Dict[str, Any]],
    user_vector: Dict[str, float],
    max_per_genre: int = 3,
) -> List[Dict[str, Any]]:
    if not scored_items:
        return scored_items

    genre_counts: Dict[str, int] = {}
    developer_counts: Dict[str, int] = {}
    franchise_counts: Dict[str, int] = {}
    selected: List[Dict[str, Any]] = []
    remaining = list(scored_items)

    lambda_mmr = 0.7

    while remaining and len(selected) < len(scored_items):
        best_idx = -1
        best_mmr_score = -999.0

        for i, item in enumerate(remaining):
            relevance = item["score"]

            max_sim_to_selected = 0.0
            if selected:
                cand_vec = item["game"].feature_vector
                for sel in selected:
                    sel_vec = sel["game"].feature_vector
                    sim = sum(
                        (1.0 - abs(float(cand_vec.get(d, 0.5)) - float(sel_vec.get(d, 0.5))))
                        for d in DIMENSION_KEYS
                    ) / len(DIMENSION_KEYS)
                    max_sim_to_selected = max(max_sim_to_selected, sim)

            mmr = lambda_mmr * relevance - (1.0 - lambda_mmr) * (max_sim_to_selected * 98.0)

            cand = item["game"]
            game_obj = cand.raw_data.get("game_obj") if cand.raw_data else None
            primary_genre = (cand.genres[0].strip().lower() if cand.genres else "general")
            developer = (getattr(game_obj, "developer", "") or "").strip().lower()

            title_lower = cand.title.lower()
            franchise = None
            for franchise_key in ["persona", "witcher", "fallout", "elder scrolls", "final fantasy",
                                  "dark souls", "assassin's creed", "dragon age", "mass effect", "monster hunter"]:
                if franchise_key in title_lower:
                    franchise = franchise_key
                    break

            g_count = genre_counts.get(primary_genre, 0)
            d_count = developer_counts.get(developer, 0) if developer else 0
            f_count = franchise_counts.get(franchise, 0) if franchise else 0

            if g_count >= max_per_genre:
                mmr -= 15.0
            if developer and d_count >= 2:
                mmr -= 10.0
            if franchise and f_count >= 1:
                mmr -= 12.0

            if mmr > best_mmr_score:
                best_mmr_score = mmr
                best_idx = i

        if best_idx < 0:
            break

        chosen = remaining.pop(best_idx)
        selected.append(chosen)

        cand = chosen["game"]
        game_obj = cand.raw_data.get("game_obj") if cand.raw_data else None
        primary_genre = (cand.genres[0].strip().lower() if cand.genres else "general")
        developer = (getattr(game_obj, "developer", "") or "").strip().lower()
        title_lower = cand.title.lower()
        franchise = None
        for franchise_key in ["persona", "witcher", "fallout", "elder scrolls", "final fantasy",
                              "dark souls", "assassin's creed", "dragon age", "mass effect", "monster hunter"]:
            if franchise_key in title_lower:
                franchise = franchise_key
                break

        genre_counts[primary_genre] = genre_counts.get(primary_genre, 0) + 1
        if developer:
            developer_counts[developer] = developer_counts.get(developer, 0) + 1
        if franchise:
            franchise_counts[franchise] = franchise_counts.get(franchise, 0) + 1

    return selected
