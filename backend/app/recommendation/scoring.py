"""
Centralized Hybrid Recommendation Scoring Service.
Replaces raw cosine similarity with a multi-signal hybrid score.

FINAL_SCORE =
    taste_alignment          (weighted 11-D dimension similarity)
  + preference_alignment     (genre/tag/mechanic preference match)
  + query_alignment          (how well game satisfies current query intent)
  + constraint_satisfaction  (soft constraint adherence bonus)
  + quality_signal           (critic score, user score)
  + feedback_signal          (historical user interactions)
  + novelty_bonus            (controlled exploration / serendipity)
  - negative_penalties       (dealbreaker penalties)
  - metadata_uncertainty     (incomplete data penalty)

All weights are centralized and configurable via ScoringConfig.
"""

import math
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import dataclass, field

from app.config.dimensions import DIMENSION_KEYS, DIMENSIONS, DEFAULT_DIMENSION_WEIGHTS


@dataclass
class ScoringConfig:
    w_taste_alignment: float = 0.32
    w_preference_alignment: float = 0.15
    w_query_alignment: float = 0.18
    w_constraint_fit: float = 0.10
    w_quality_signal: float = 0.08
    w_feedback_signal: float = 0.07
    w_novelty: float = 0.05
    w_anchor_similarity: float = 0.05

    negative_penalty_multiplier: float = 1.0
    metadata_uncertainty_multiplier: float = 1.0

    min_score: float = 5.0
    max_score: float = 98.0

    cold_start_quality_boost: float = 0.12
    cold_start_taste_dampen: float = 0.60

    @classmethod
    def for_strategy(cls, strategy: str, user_confidence: float) -> "ScoringConfig":
        cfg = cls()

        is_cold = user_confidence < 0.40

        if is_cold:
            cfg.w_taste_alignment = cfg.w_taste_alignment * cfg.cold_start_taste_dampen
            cfg.w_quality_signal = cfg.w_quality_signal + cfg.cold_start_quality_boost
            cfg.w_novelty = cfg.w_novelty + 0.04

        if strategy == "hidden_gems":
            cfg.w_quality_signal = 0.14
            cfg.w_novelty = 0.12
            cfg.w_taste_alignment = 0.28
        elif strategy == "deep_stories":
            cfg.w_taste_alignment = 0.25
            cfg.w_preference_alignment = 0.22
        elif strategy == "short_games":
            cfg.w_constraint_fit = 0.18
            cfg.w_taste_alignment = 0.28
        elif strategy == "challenge":
            cfg.w_taste_alignment = 0.30
            cfg.w_preference_alignment = 0.18
        elif strategy == "discover_different":
            cfg.w_novelty = 0.18
            cfg.w_taste_alignment = 0.22
            cfg.w_preference_alignment = 0.12
        elif strategy == "because_liked":
            cfg.w_anchor_similarity = 0.25
            cfg.w_taste_alignment = 0.22
            cfg.w_preference_alignment = 0.12

        return cfg


@dataclass
class ScoringBreakdown:
    taste_alignment_raw: float = 0.0
    taste_alignment_weighted: float = 0.0
    preference_alignment_raw: float = 0.0
    preference_alignment_weighted: float = 0.0
    query_alignment_raw: float = 0.0
    query_alignment_weighted: float = 0.0
    constraint_fit_raw: float = 0.0
    constraint_fit_weighted: float = 0.0
    quality_signal_raw: float = 0.0
    quality_signal_weighted: float = 0.0
    feedback_signal_raw: float = 0.0
    feedback_signal_weighted: float = 0.0
    novelty_raw: float = 0.0
    novelty_weighted: float = 0.0
    anchor_similarity_raw: float = 0.0
    anchor_similarity_weighted: float = 0.0
    negative_penalty: float = 0.0
    metadata_uncertainty_penalty: float = 0.0
    dimension_penalties: Dict[str, float] = field(default_factory=dict)
    dealbreaker_penalties: List[str] = field(default_factory=list)
    raw_composite: float = 0.0
    final_score: float = 0.0
    confidence_modifier: float = 1.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "taste_alignment": {"raw": round(self.taste_alignment_raw, 3), "weighted": round(self.taste_alignment_weighted, 3)},
            "preference_alignment": {"raw": round(self.preference_alignment_raw, 3), "weighted": round(self.preference_alignment_weighted, 3)},
            "query_alignment": {"raw": round(self.query_alignment_raw, 3), "weighted": round(self.query_alignment_weighted, 3)},
            "constraint_fit": {"raw": round(self.constraint_fit_raw, 3), "weighted": round(self.constraint_fit_weighted, 3)},
            "quality_signal": {"raw": round(self.quality_signal_raw, 3), "weighted": round(self.quality_signal_weighted, 3)},
            "feedback_signal": {"raw": round(self.feedback_signal_raw, 3), "weighted": round(self.feedback_signal_weighted, 3)},
            "novelty": {"raw": round(self.novelty_raw, 3), "weighted": round(self.novelty_weighted, 3)},
            "anchor_similarity": {"raw": round(self.anchor_similarity_raw, 3), "weighted": round(self.anchor_similarity_weighted, 3)},
            "negative_penalty": round(self.negative_penalty, 3),
            "metadata_uncertainty_penalty": round(self.metadata_uncertainty_penalty, 3),
            "dimension_penalties": {k: round(v, 3) for k, v in self.dimension_penalties.items()},
            "dealbreaker_penalties": self.dealbreaker_penalties,
            "raw_composite": round(self.raw_composite, 3),
            "final_score": round(self.final_score, 1),
            "confidence_modifier": round(self.confidence_modifier, 3),
        }


def compute_taste_alignment(
    user_vector: Dict[str, float],
    game_vector: Dict[str, float],
    dim_confidence: Dict[str, float],
    weights: Dict[str, float],
) -> float:
    total_sim = 0.0
    total_w = 0.0

    for dim in DIMENSION_KEYS:
        u = float(user_vector.get(dim, 0.5))
        g = float(game_vector.get(dim, 0.5))
        w = float(weights.get(dim, 1.0))
        conf = float(dim_confidence.get(dim, 0.5))

        effective_w = w * (0.4 + 0.8 * conf)

        dim_sim = 1.0 - abs(u - g)

        if abs(u - 0.5) < 0.08:
            dim_sim *= 0.5

        total_sim += effective_w * dim_sim
        total_w += effective_w

    if total_w == 0:
        return 0.5

    return total_sim / total_w


def compute_preference_alignment(
    game_genres: List[str],
    game_tags: List[str],
    game_modes: List[str],
    positive_taste: Dict[str, float],
    negative_taste: Dict[str, float],
    multi_layer_profile: Dict[str, Any],
    strategy: str = "for_you",
) -> Tuple[float, float]:
    score = 0.0
    max_possible = 0.0
    penalty = 0.0

    genres_lower = {g.strip().lower() for g in game_genres if g}
    tags_lower = {t.strip().lower() for t in game_tags if t}
    modes_lower = {m.strip().lower() for m in game_modes if m}

    genre_prefs = multi_layer_profile.get("genres", {})
    for gname, gdata in genre_prefs.items():
        p_score = float(gdata.get("preference_score", 0.5))
        conf = float(gdata.get("confidence", 0.3))
        if conf < 0.25:
            continue
        if gname.strip().lower() in genres_lower:
            if p_score >= 0.60:
                score += p_score * conf
            elif p_score <= 0.35:
                penalty += (0.50 - p_score) * conf
        max_possible += conf

    theme_prefs = multi_layer_profile.get("themes", {})
    for tname, tdata in theme_prefs.items():
        p_score = float(tdata.get("preference_score", 0.5))
        conf = float(tdata.get("confidence", 0.3))
        if conf < 0.25:
            continue
        t_key = tname.strip().lower()
        if any(t_key in tag or tag in t_key for tag in tags_lower):
            if p_score >= 0.60:
                score += p_score * conf * 0.7
            elif p_score <= 0.35:
                penalty += (0.50 - p_score) * conf * 0.7

    gameplay_prefs = multi_layer_profile.get("gameplay", {})
    for mname, mdata in gameplay_prefs.items():
        p_score = float(mdata.get("preference_score", 0.5))
        conf = float(mdata.get("confidence", 0.3))
        if conf < 0.25:
            continue
        m_key = mname.strip().lower()
        if any(m_key in tag or tag in m_key for tag in tags_lower):
            if p_score >= 0.60:
                score += p_score * conf * 0.5
            elif p_score <= 0.35:
                penalty += (0.50 - p_score) * conf * 0.5

    social_prefs = multi_layer_profile.get("social", {})
    for sname, sdata in social_prefs.items():
        p_score = float(sdata.get("preference_score", 0.5))
        conf = float(sdata.get("confidence", 0.3))
        if conf < 0.25:
            continue
        s_key = sname.strip().lower()
        if any(s_key in m or m in s_key for m in modes_lower):
            if p_score >= 0.60:
                score += p_score * conf * 0.6
            elif p_score <= 0.35:
                penalty += (0.50 - p_score) * conf * 0.6

    if strategy == "deep_stories":
        narr_prefs = multi_layer_profile.get("narrative", {})
        for nname, ndata in narr_prefs.items():
            p_score = float(ndata.get("preference_score", 0.5))
            conf = float(ndata.get("confidence", 0.3))
            n_key = nname.strip().lower()
            if any(n_key in tag or tag in n_key for tag in tags_lower):
                if p_score >= 0.60:
                    score += p_score * conf * 0.8

    norm = max(1.0, max_possible) if max_possible > 0 else 1.0
    normalized_score = min(1.0, score / norm)
    normalized_penalty = min(0.5, penalty / norm)

    return normalized_score, normalized_penalty


def compute_query_alignment(
    game_vector: Dict[str, float],
    game_tags: List[str],
    game_genres: List[str],
    game_modes: List[str],
    soft_preferences: Dict[str, Any],
    positive_prefs: List[str],
    negative_prefs: List[str],
) -> float:
    if not soft_preferences and not positive_prefs and not negative_prefs:
        return 0.5

    score = 0.5
    signals = 0

    for k, v in soft_preferences.items():
        if k in DIMENSION_KEYS:
            game_val = float(game_vector.get(k, 0.5))
            if isinstance(v, str):
                target = 0.85 if v == "HIGH" else (0.25 if v == "LOW" else 0.5)
            else:
                target = float(v)
            alignment = 1.0 - abs(game_val - target)
            score += alignment * 0.3
            signals += 1

    tags_lower = {t.strip().lower() for t in game_tags if t}
    genres_lower = {g.strip().lower() for g in game_genres if g}
    all_descriptors = tags_lower | genres_lower

    for pp in positive_prefs:
        pp_lower = pp.strip().lower()
        if any(pp_lower in d or d in pp_lower for d in all_descriptors):
            score += 0.15
            signals += 1

    for np in negative_prefs:
        np_lower = np.strip().lower()
        if any(np_lower in d or d in np_lower for d in all_descriptors):
            score -= 0.20
            signals += 1

    if signals == 0:
        return 0.5

    return max(0.0, min(1.0, score / max(1, signals * 0.3 + 0.5)))


def compute_constraint_satisfaction(
    game_obj: Any,
    game_vector: Dict[str, float],
    game_tags: List[str],
    query_intent: Dict[str, Any],
    strategy: str,
) -> float:
    if not query_intent:
        if strategy == "short_games":
            session_len = float(game_vector.get("session_length", 0.5))
            return max(0.0, 1.0 - session_len)
        elif strategy == "deep_stories":
            narr = float(game_vector.get("narrative_depth", 0.5))
            return narr
        elif strategy == "challenge":
            diff = float(game_vector.get("challenge_difficulty", 0.5))
            combat = float(game_vector.get("combat_depth", 0.5))
            return 0.6 * diff + 0.4 * combat
        return 0.5

    total = 0.0
    count = 0

    soft = query_intent.get("soft_preferences", {})
    for k, v in soft.items():
        if k in DIMENSION_KEYS:
            game_val = float(game_vector.get(k, 0.5))
            if isinstance(v, str):
                target = 0.85 if v == "HIGH" else (0.25 if v == "LOW" else 0.5)
            else:
                target = float(v)
            total += 1.0 - abs(game_val - target)
            count += 1

    if strategy == "short_games":
        session_len = float(game_vector.get("session_length", 0.5))
        total += max(0.0, 1.0 - session_len)
        count += 1
    elif strategy == "deep_stories":
        narr = float(game_vector.get("narrative_depth", 0.5))
        total += narr
        count += 1
    elif strategy == "challenge":
        diff = float(game_vector.get("challenge_difficulty", 0.5))
        combat = float(game_vector.get("combat_depth", 0.5))
        total += 0.6 * diff + 0.4 * combat
        count += 1

    return total / max(1, count) if count > 0 else 0.5


def compute_quality_signal(game_obj: Any) -> float:
    if game_obj is None:
        return 0.45

    critic = float(getattr(game_obj, "critic_score", None) or 0)
    user_score_val = float(getattr(game_obj, "user_score", None) or 0)

    if critic <= 0 and user_score_val <= 0:
        return 0.45

    score = 0.0
    if critic > 0:
        score = (critic - 50.0) / 50.0
        score = max(0.0, min(1.0, score))

    if user_score_val > 0:
        user_norm = user_score_val / 10.0 if user_score_val > 1.0 else user_score_val
        if critic > 0:
            score = 0.7 * score + 0.3 * user_norm
        else:
            score = user_norm

    return max(0.0, min(1.0, score))


def compute_feedback_signal(
    game_id: str,
    wishlist_ids: Set[str],
    interacted_ids: Set[str],
    liked_game_ids: Set[str],
) -> float:
    score = 0.5

    if game_id in wishlist_ids:
        score += 0.15
    if game_id in liked_game_ids:
        score += 0.20
    if game_id in interacted_ids:
        score -= 0.10

    return max(0.0, min(1.0, score))


def compute_novelty(
    game_vector: Dict[str, float],
    user_vector: Dict[str, float],
    game_obj: Any,
    strategy: str,
) -> float:
    if strategy == "hidden_gems":
        pop = float(getattr(game_obj, "popularity_score", 50.0) or 50.0)
        pop_novelty = max(0.0, 1.0 - (pop / 100.0))

        critic = float(getattr(game_obj, "critic_score", 70) or 70)
        quality_factor = max(0.0, (critic - 65.0) / 35.0)

        return 0.6 * pop_novelty + 0.4 * quality_factor

    if strategy == "discover_different":
        diff_count = sum(
            1 for d in DIMENSION_KEYS
            if abs(float(user_vector.get(d, 0.5)) - float(game_vector.get(d, 0.5))) >= 0.30
        )
        if 2 <= diff_count <= 4:
            return 0.75
        elif diff_count >= 5:
            return 0.50
        else:
            return 0.25

    pop = float(getattr(game_obj, "popularity_score", 50.0) or 50.0)
    return max(0.0, min(1.0, 0.5 + (1.0 - pop / 100.0) * 0.3))


def compute_metadata_quality(game_obj: Any, game_vector: Dict[str, float]) -> float:
    if game_obj is None:
        if game_vector:
            non_default = sum(1 for v in game_vector.values() if abs(float(v) - 0.5) >= 0.03)
            return 0.4 if non_default >= 3 else 0.3
        return 0.3

    completeness = 0.0
    total_checks = 0

    total_checks += 1
    if getattr(game_obj, "genres", None):
        completeness += 1.0

    total_checks += 1
    if getattr(game_obj, "tags", None) and len(game_obj.tags) >= 3:
        completeness += 1.0
    elif getattr(game_obj, "tags", None):
        completeness += 0.5

    total_checks += 1
    if getattr(game_obj, "platforms", None):
        completeness += 1.0

    total_checks += 1
    if getattr(game_obj, "description", None) and len(game_obj.description) > 50:
        completeness += 1.0
    elif getattr(game_obj, "description", None):
        completeness += 0.5

    total_checks += 1
    if getattr(game_obj, "playtime_main_hours", None) is not None:
        completeness += 1.0

    total_checks += 1
    if getattr(game_obj, "critic_score", None) is not None:
        completeness += 1.0

    total_checks += 1
    if getattr(game_obj, "gameplay_modes", None):
        completeness += 1.0

    total_checks += 1
    if game_vector:
        non_default = sum(1 for v in game_vector.values() if abs(float(v) - 0.5) >= 0.03)
        if non_default >= 6:
            completeness += 1.0
        elif non_default >= 3:
            completeness += 0.5

    total_checks += 1
    if getattr(game_obj, "release_date", None) is not None:
        completeness += 1.0

    total_checks += 1
    if getattr(game_obj, "content_rating", None) and game_obj.content_rating != "T":
        completeness += 1.0
    elif getattr(game_obj, "content_rating", None):
        completeness += 0.5

    return completeness / max(1, total_checks)


def compute_negative_penalties(
    user_vector: Dict[str, float],
    negative_taste: Dict[str, float],
    game_vector: Dict[str, float],
    game_tags: List[str],
    game_genres: List[str],
    game_obj: Any,
    dim_confidence: Dict[str, float],
) -> Tuple[float, Dict[str, float], List[str]]:
    total_penalty = 0.0
    dim_penalties: Dict[str, float] = {}
    dealbreakers: List[str] = []

    tags_lower = [t.lower() for t in (game_tags or [])]
    genres_lower = [g.lower() for g in (game_genres or [])]

    for dim, neg_val in negative_taste.items():
        cand_val = float(game_vector.get(dim, 0.5))
        conf = float(dim_confidence.get(dim, 0.5))
        if neg_val <= 0.35 and cand_val >= 0.55:
            divergence = (cand_val - 0.40) * (0.45 - neg_val) * 4.0
            penalty = divergence * conf * 18.0
            total_penalty += penalty
            dim_name = DIMENSIONS[dim].display_name if dim in DIMENSIONS else dim
            dim_penalties[dim] = penalty
            if penalty >= 3.0:
                dealbreakers.append(f"Higher {dim_name} than preferred ({cand_val:.0%} vs your {neg_val:.0%})")

    user_horror = float(user_vector.get("horror_tolerance", 0.5))
    if user_horror <= 0.30:
        cand_horror = float(game_vector.get("horror_tolerance", 0.5))
        conf = float(dim_confidence.get("horror_tolerance", 0.5))
        if cand_horror >= 0.55 or any("horror" in t for t in tags_lower + genres_lower):
            penalty = 28.0 * conf
            total_penalty += penalty
            dim_penalties["horror_dealbreaker"] = penalty
            dealbreakers.append("Contains horror elements you typically avoid")

    user_craft = float(user_vector.get("progression_crafting", 0.5))
    if user_craft <= 0.30:
        cand_craft = float(game_vector.get("progression_crafting", 0.5))
        conf = float(dim_confidence.get("progression_crafting", 0.5))
        features = (getattr(game_obj, "game_features", {}) or {}) if game_obj else {}
        sem = (getattr(game_obj, "semantic_profile", {}) or {}) if game_obj else {}
        is_crafting_heavy = (
            cand_craft >= 0.65
            or "crafting" in tags_lower
            or features.get("crafting_importance") in ["core", "moderate", "heavy"]
            or (sem.get("crafting") not in [None, "none", "zero"])
        )
        if is_crafting_heavy:
            penalty = 22.0 * conf
            total_penalty += penalty
            dim_penalties["crafting_dealbreaker"] = penalty
            dealbreakers.append("Heavy crafting/grinding systems you dislike")

    user_multi = float(user_vector.get("multiplayer_social", 0.5))
    if user_multi <= 0.30:
        cand_multi = float(game_vector.get("multiplayer_social", 0.5))
        conf = float(dim_confidence.get("multiplayer_social", 0.5))
        if cand_multi >= 0.68 or any(t in ["pvp", "competitive", "mmo", "battle royale"] for t in tags_lower):
            penalty = 24.0 * conf
            total_penalty += penalty
            dim_penalties["multiplayer_dealbreaker"] = penalty
            dealbreakers.append("Multiplayer-focused when you prefer solo experiences")

    user_diff = float(user_vector.get("challenge_difficulty", 0.5))
    if user_diff <= 0.35:
        cand_diff = float(game_vector.get("challenge_difficulty", 0.5))
        conf = float(dim_confidence.get("challenge_difficulty", 0.5))
        if cand_diff >= 0.70 or "souls-like" in tags_lower:
            penalty = 26.0 * conf
            total_penalty += penalty
            dim_penalties["difficulty_dealbreaker"] = penalty
            dealbreakers.append("Punishing difficulty beyond your comfort zone")

    user_len = float(user_vector.get("session_length", 0.5))
    if user_len <= 0.35:
        cand_len = float(game_vector.get("session_length", 0.5))
        playtime = getattr(game_obj, "playtime_main_hours", None) if game_obj else None
        if cand_len >= 0.75 or (playtime and playtime > 50.0):
            conf = float(dim_confidence.get("session_length", 0.5))
            penalty = 20.0 * conf
            total_penalty += penalty
            dim_penalties["length_dealbreaker"] = penalty
            dealbreakers.append("Much longer than your typical preference")

    return total_penalty, dim_penalties, dealbreakers


def compute_hybrid_score(
    user_vector: Dict[str, float],
    positive_taste: Dict[str, float],
    negative_taste: Dict[str, float],
    dim_confidence: Dict[str, float],
    game_vector: Dict[str, float],
    game_genres: List[str],
    game_tags: List[str],
    game_modes: List[str],
    game_obj: Any,
    game_id: str,
    multi_layer_profile: Dict[str, Any],
    query_intent: Dict[str, Any],
    soft_preferences: Dict[str, Any],
    positive_prefs: List[str],
    negative_prefs: List[str],
    wishlist_ids: Set[str],
    interacted_ids: Set[str],
    liked_game_ids: Set[str],
    anchor_similarity: float,
    strategy: str,
    user_confidence: float,
    weights: Dict[str, float],
    config: Optional[ScoringConfig] = None,
) -> Tuple[float, ScoringBreakdown]:
    cfg = config or ScoringConfig.for_strategy(strategy, user_confidence)
    bd = ScoringBreakdown()

    taste = compute_taste_alignment(user_vector, game_vector, dim_confidence, weights)
    bd.taste_alignment_raw = taste
    bd.taste_alignment_weighted = taste * cfg.w_taste_alignment

    pref_score, pref_penalty = compute_preference_alignment(
        game_genres, game_tags, game_modes,
        positive_taste, negative_taste,
        multi_layer_profile, strategy,
    )
    bd.preference_alignment_raw = pref_score
    bd.preference_alignment_weighted = pref_score * cfg.w_preference_alignment

    query_align = compute_query_alignment(
        game_vector, game_tags, game_genres, game_modes,
        soft_preferences, positive_prefs, negative_prefs,
    )
    bd.query_alignment_raw = query_align
    bd.query_alignment_weighted = query_align * cfg.w_query_alignment

    constraint = compute_constraint_satisfaction(
        game_obj, game_vector, game_tags, query_intent, strategy,
    )
    bd.constraint_fit_raw = constraint
    bd.constraint_fit_weighted = constraint * cfg.w_constraint_fit

    quality = compute_quality_signal(game_obj)
    bd.quality_signal_raw = quality
    bd.quality_signal_weighted = quality * cfg.w_quality_signal

    feedback = compute_feedback_signal(game_id, wishlist_ids, interacted_ids, liked_game_ids)
    bd.feedback_signal_raw = feedback
    bd.feedback_signal_weighted = feedback * cfg.w_feedback_signal

    novelty = compute_novelty(game_vector, user_vector, game_obj, strategy)
    bd.novelty_raw = novelty
    bd.novelty_weighted = novelty * cfg.w_novelty

    bd.anchor_similarity_raw = anchor_similarity
    bd.anchor_similarity_weighted = anchor_similarity * cfg.w_anchor_similarity

    raw_composite = (
        bd.taste_alignment_weighted
        + bd.preference_alignment_weighted
        + bd.query_alignment_weighted
        + bd.constraint_fit_weighted
        + bd.quality_signal_weighted
        + bd.feedback_signal_weighted
        + bd.novelty_weighted
        + bd.anchor_similarity_weighted
    )

    neg_penalty, dim_penalties, dealbreaker_labels = compute_negative_penalties(
        user_vector, negative_taste, game_vector,
        game_tags, game_genres, game_obj, dim_confidence,
    )
    neg_penalty += pref_penalty * 15.0

    metadata_quality = compute_metadata_quality(game_obj, game_vector)
    metadata_penalty = max(0.0, (0.6 - metadata_quality)) * 12.0 * cfg.metadata_uncertainty_multiplier

    u_is_neutral = all(abs(float(user_vector.get(d, 0.5)) - 0.5) < 0.02 for d in DIMENSION_KEYS)
    g_is_neutral = all(abs(float(game_vector.get(d, 0.5)) - 0.5) < 0.02 for d in DIMENSION_KEYS)
    if u_is_neutral and g_is_neutral:
        raw_composite *= 0.65

    if u_is_neutral or g_is_neutral:
        bd.confidence_modifier = 0.75
    elif user_confidence < 0.40:
        bd.confidence_modifier = 0.85
    else:
        bd.confidence_modifier = 1.0

    scaled_score = raw_composite * 98.0 * bd.confidence_modifier

    final = scaled_score - (neg_penalty * cfg.negative_penalty_multiplier) - metadata_penalty

    bd.negative_penalty = neg_penalty * cfg.negative_penalty_multiplier
    bd.metadata_uncertainty_penalty = metadata_penalty
    bd.dimension_penalties = dim_penalties
    bd.dealbreaker_penalties = dealbreaker_labels
    bd.raw_composite = raw_composite

    clamped = max(cfg.min_score, min(cfg.max_score, final))
    bd.final_score = round(clamped, 1)

    return bd.final_score, bd
