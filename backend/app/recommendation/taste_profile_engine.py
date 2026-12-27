"""
Taste Profile Learning Engine (Phase 4).
Builds a sophisticated multi-layer player taste model fusing:
1. 11-Dimensional Preference Vector (calibrated & confidence-weighted)
2. Multi-Layer Preferences across:
   - Genres (RPG, Action, Roguelike, Strategy, Simulation, Puzzle, etc.)
   - Themes (dark, cozy, sci-fi, fantasy, post-apocalyptic, psychological, etc.)
   - Gameplay (melee, ranged, stealth, turn-based, character builds, crafting, loot, exploration, puzzles, etc.)
   - Narrative (story-heavy, character-driven, branching, multiple endings, choices matter, lore-heavy)
   - Experience (short, long, replayable, relaxing, intense, atmospheric, difficult, casual)
   - Social (solo, co-op, competitive multiplayer, PvP, PvE)
3. Explicit Positive Taste vs Negative Taste representations
4. Preference Strength (HIGH, MEDIUM, LOW), Confidence, and Evidence Tracking
5. Temporal Separation: LONG_TERM_PROFILE vs CURRENT_SESSION_PREFERENCES
6. Conversational Preference Learning, Contradiction Resolution, and Explicit User Corrections
7. Bayesian / Asymptotic Confidence Scaling (C = 1 - e^(-n / k))
8. Statistically Grounded Profile Explanations with transparent data citations
"""

import math
import logging
from typing import Dict, List, Optional, Tuple, Any, Set
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.config.dimensions import DIMENSION_KEYS, DIMENSIONS, NEUTRAL_VECTOR
from app.config.settings import settings
from app.models.user import User
from app.models.rating import UserRating
from app.models.interaction import UserInteraction
from app.models.game import Game
from app.recommendation.vector_builder import compute_recency_weight

logger = logging.getLogger(__name__)

# Standard Taxonomies for Multi-Layer Taste Modeling
KNOWN_GENRES = [
    "RPG", "Action", "Adventure", "Strategy", "Horror", "Roguelike",
    "Simulation", "Puzzle", "Platformer", "Shooter", "Indie", "Casual"
]

THEME_KEYWORDS = {
    "dark": ["dark", "grim", "gothic", "bleak", "decay", "lovecraftian", "horror"],
    "cozy": ["cozy", "relaxing", "wholesome", "cute", "peaceful", "pastoral", "farming"],
    "sci-fi": ["sci-fi", "cyberpunk", "space", "futuristic", "transhumanism", "alien"],
    "fantasy": ["fantasy", "magic", "medieval", "dragons", "mythology", "sword"],
    "post-apocalyptic": ["post-apocalyptic", "wasteland", "survival", "ruins", "zombie"],
    "psychological": ["psychological", "mind", "insanity", "existential", "hallucination", "memory"],
    "historical": ["historical", "ancient", "war", "period", "samurai"],
    "comedy": ["comedy", "funny", "humor", "parody", "satirical", "absurd"],
    "mysterious": ["mystery", "investigation", "detective", "secrets", "enigmatic"],
}

GAMEPLAY_KEYWORDS = {
    "melee combat": ["melee", "sword", "hack and slash", "souls-like", "combat", "slashing"],
    "ranged combat": ["shooter", "fps", "ranged", "archery", "guns"],
    "stealth": ["stealth", "sneaking", "assassin", "shadows"],
    "turn-based": ["turn-based", "tactical rpg", "grid", "dice"],
    "real-time": ["real-time", "fast-paced", "kinetic", "adrenaline"],
    "character builds": ["rpg", "skill tree", "stats", "customization", "build"],
    "loot": ["loot", "dungeon crawler", "equipment", "drops", "gear"],
    "crafting": ["crafting", "recipe", "forging", "alchemy", "base building"],
    "exploration": ["open world", "exploration", "secrets", "metroidvania", "pathfinder"],
    "puzzles": ["puzzle", "logic", "mystery", "brain", "problem solving"],
    "platforming": ["platformer", "jumping", "precision", "2d"],
    "dialogue choices": ["choices matter", "dialogue", "conversation", "branching"],
    "resource management": ["survival", "inventory", "management", "economy", "stamina"],
}

NARRATIVE_KEYWORDS = {
    "story-heavy": ["story rich", "narrative", "cinematic", "lore"],
    "character-driven": ["companions", "emotional", "relationships", "party"],
    "environmental storytelling": ["environmental", "cryptic", "atmosphere", "lore"],
    "linear story": ["linear", "focused narrative", "cinematic"],
    "branching story": ["multiple endings", "choices matter", "branching", "consequences"],
    "multiple endings": ["multiple endings", "alternate endings", "divergent"],
    "player choice": ["player choice", "moral decisions", "consequence"],
    "mystery": ["mystery", "investigation", "detective", "unravel"],
    "emotional": ["emotional", "melancholic", "touching", "heartfelt"],
    "lore-heavy": ["deep lore", "worldbuilding", "mythology", "history"],
}

EXPERIENCE_KEYWORDS = {
    "short games": ["short", "bite-sized", "compact", "interactive fiction"],
    "long games": ["epic", "long", "open world", "100 hours", "sprawling"],
    "replayable games": ["roguelike", "procedural", "endless", "replay value"],
    "relaxing": ["relaxing", "cozy", "casual", "chill"],
    "intense": ["intense", "adrenaline", "fast", "unforgiving"],
    "atmospheric": ["atmospheric", "immersive", "moody", "breathtaking"],
    "difficult": ["difficult", "challenging", "hardcore", "souls-like", "punishing"],
    "casual": ["casual", "accessible", "easy"],
    "experimental": ["experimental", "avant-garde", "unique", "innovative"],
}

SOCIAL_KEYWORDS = {
    "solo": ["single-player", "singleplayer", "solo"],
    "co-op": ["co-op", "cooperative", "local co-op", "online co-op"],
    "competitive multiplayer": ["pvp", "multiplayer", "competitive", "ranked", "esports"],
    "local multiplayer": ["local multiplayer", "split screen", "couch"],
}


class UserProfileTaste:
    def __init__(
        self,
        preference_vector: Dict[str, float],
        positive_taste_vector: Dict[str, float],
        negative_taste_vector: Dict[str, float],
        dimension_confidence: Dict[str, float],
        overall_confidence: float,
        confidence_label: str,
        total_signals_count: int,
        multi_layer_profile: Optional[Dict[str, Any]] = None,
        positive_preferences: Optional[Dict[str, Any]] = None,
        negative_preferences: Optional[Dict[str, Any]] = None,
        session_preferences: Optional[Dict[str, Any]] = None,
        explanation: Optional[Dict[str, Any]] = None,
    ):
        self.preference_vector = preference_vector
        self.positive_taste_vector = positive_taste_vector
        self.negative_taste_vector = negative_taste_vector
        self.dimension_confidence = dimension_confidence
        self.overall_confidence = overall_confidence
        self.confidence_label = confidence_label
        self.total_signals_count = total_signals_count
        self.multi_layer_profile = multi_layer_profile or {}
        self.positive_preferences = positive_preferences or {}
        self.negative_preferences = negative_preferences or {}
        self.session_preferences = session_preferences or {}
        self.explanation = explanation or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "preference_vector": self.preference_vector,
            "positive_taste_vector": self.positive_taste_vector,
            "negative_taste_vector": self.negative_taste_vector,
            "dimension_confidence": self.dimension_confidence,
            "overall_confidence": self.overall_confidence,
            "confidence_label": self.confidence_label,
            "total_signals_count": self.total_signals_count,
            "multi_layer_profile": self.multi_layer_profile,
            "positive_preferences": self.positive_preferences,
            "negative_preferences": self.negative_preferences,
            "session_preferences": self.session_preferences,
            "explanation": self.explanation,
        }


class TasteProfileEngine:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.weights_config = settings.INTERACTION_WEIGHTS

    async def compute_and_update_profile(self, user_id: str) -> UserProfileTaste:
        """
        Computes the complete multi-layer taste profile and updates the User record in database.
        """
        user = await self.session.get(User, user_id)
        if not user:
            raise ValueError(f"User {user_id} not found")

        # 1. Start from base anchor (from quiz if available, otherwise prior preference_vector or neutral)
        accumulated_scores: Dict[str, float] = {}
        accumulated_weights: Dict[str, float] = {}
        dim_observation_counts: Dict[str, int] = {k: 0 for k in DIMENSION_KEYS}

        base_vec = user.preference_vector or NEUTRAL_VECTOR
        base_confidence = user.dimension_confidence or {k: 0.30 for k in DIMENSION_KEYS}

        for dim in DIMENSION_KEYS:
            prior_w = 2.0 if user.onboarding_completed else 1.0
            accumulated_scores[dim] = float(base_vec.get(dim, 0.5)) * prior_w
            accumulated_weights[dim] = prior_w

        # Multi-layer aggregators: category -> key -> { positive_score, negative_score, count, evidence }
        layer_aggregators: Dict[str, Dict[str, Dict[str, Any]]] = {
            "genres": {},
            "themes": {},
            "gameplay": {},
            "narrative": {},
            "experience": {},
            "social": {},
        }

        # Tracking evidence citations
        evidence_citations: List[Dict[str, Any]] = []

        # 2. Ingest Explicit Ratings
        ratings_stmt = select(UserRating).where(UserRating.user_id == user_id)
        ratings_res = await self.session.execute(ratings_stmt)
        ratings = ratings_res.scalars().all()

        total_signals = len(ratings)

        for r in ratings:
            game = await self.session.get(Game, r.game_id)
            if not game or not game.feature_vector:
                continue

            recency = compute_recency_weight(r.created_at)
            rating_delta = (r.overall_rating - settings.NEUTRAL_RATING_THRESHOLD) / 2.0
            rating_magnitude = abs(rating_delta)
            w_key = f"rating_{int(round(r.overall_rating))}"
            base_w = abs(self.weights_config.get(w_key, 1.5)) * recency

            # 11-D vector updates
            for dim in DIMENSION_KEYS:
                game_val = float(game.feature_vector.get(dim, 0.5))
                if rating_delta > 0:
                    target_val = 0.5 + rating_delta * (game_val - 0.5) * 1.5
                    effective_val = max(0.05, min(0.98, target_val))
                    w = base_w * (0.5 + abs(game_val - 0.5))
                    accumulated_scores[dim] += effective_val * w
                    accumulated_weights[dim] += w
                    dim_observation_counts[dim] += 1
                elif rating_delta < 0:
                    target_val = 0.5 - rating_magnitude * (game_val - 0.5) * 1.5
                    effective_val = max(0.05, min(0.98, target_val))
                    w = base_w * (0.5 + abs(game_val - 0.5))
                    accumulated_scores[dim] += effective_val * w
                    accumulated_weights[dim] += w
                    dim_observation_counts[dim] += 1

            # Multi-layer feature ingestion
            self._aggregate_game_into_layers(
                game=game,
                is_positive=(r.overall_rating >= 3.5),
                weight=base_w * max(0.5, rating_magnitude),
                source_label=f"Rated {game.title} {r.overall_rating:.1f}★",
                layer_aggregators=layer_aggregators,
            )

            if r.overall_rating >= 4.0:
                evidence_citations.append({
                    "type": "rating",
                    "title": game.title,
                    "summary": f"Rated {game.title} {r.overall_rating:.1f} stars",
                })

        # 3. Ingest Interactions
        events_stmt = (
            select(UserInteraction)
            .where(UserInteraction.user_id == user_id)
            .order_by(UserInteraction.created_at.desc())
            .limit(200)
        )
        events_res = await self.session.execute(events_stmt)
        events = events_res.scalars().all()
        total_signals += len(events)

        for ev in events:
            if not ev.game_id:
                continue

            game = await self.session.get(Game, ev.game_id)
            if not game or not game.feature_vector:
                continue

            recency = compute_recency_weight(ev.created_at)
            type_weight = self.weights_config.get(ev.interaction_type, ev.signal_weight)
            magnitude = abs(type_weight) * recency
            if magnitude < 0.05:
                continue

            is_positive = type_weight > 0

            for dim in DIMENSION_KEYS:
                game_val = float(game.feature_vector.get(dim, 0.5))
                if is_positive:
                    effective_val = 0.5 + 0.6 * (game_val - 0.5)
                    effective_val = max(0.05, min(0.98, effective_val))
                    w = magnitude * (0.6 + abs(game_val - 0.5))
                    accumulated_scores[dim] += effective_val * w
                    accumulated_weights[dim] += w
                    dim_observation_counts[dim] += 1
                else:
                    effective_val = 0.5 - 0.7 * (game_val - 0.5)
                    effective_val = max(0.05, min(0.98, effective_val))
                    w = magnitude * (0.8 + abs(game_val - 0.5))
                    accumulated_scores[dim] += effective_val * w
                    accumulated_weights[dim] += w
                    dim_observation_counts[dim] += 1

            self._aggregate_game_into_layers(
                game=game,
                is_positive=is_positive,
                weight=magnitude,
                source_label=f"Action '{ev.interaction_type}' on {game.title}",
                layer_aggregators=layer_aggregators,
            )

            if ev.interaction_type in ["favorite", "wishlist_add"]:
                evidence_citations.append({
                    "type": "wishlist",
                    "title": game.title,
                    "summary": f"Saved {game.title} to favorites/wishlist",
                })

        # 4. Ingest Natural Language / Conversational Evidence
        # Structured evidence records stored in user.taste_evidence
        raw_evidence = user.taste_evidence or []
        for ev_rec in raw_evidence:
            dim_key = ev_rec.get("dimension")
            direction = ev_rec.get("direction", "positive")
            strength_val = float(ev_rec.get("strength", 0.8))
            conf_val = float(ev_rec.get("confidence", 0.9))
            is_correction = ev_rec.get("is_correction", False)

            weight_mult = 3.5 if is_correction else 2.0
            eff_weight = strength_val * conf_val * weight_mult

            # If it directly maps to an 11-D dimension
            if dim_key in DIMENSION_KEYS:
                target_val = 0.85 if direction == "positive" else 0.15
                accumulated_scores[dim_key] += target_val * eff_weight
                accumulated_weights[dim_key] += eff_weight
                dim_observation_counts[dim_key] += 3

            # Also record into appropriate category layer
            category = ev_rec.get("category", "gameplay")
            sub_key = ev_rec.get("feature", dim_key)
            if category in layer_aggregators and sub_key:
                if sub_key not in layer_aggregators[category]:
                    layer_aggregators[category][sub_key] = {
                        "pos_score": 0.0, "neg_score": 0.0, "weight": 0.0, "evidence": []
                    }
                entry = layer_aggregators[category][sub_key]
                if is_correction:
                    if direction == "negative":
                        entry["pos_score"] = 0.0
                        entry["weight"] = entry["neg_score"]
                    else:
                        entry["neg_score"] = 0.0
                        entry["weight"] = entry["pos_score"]

                if direction == "positive":
                    entry["pos_score"] += eff_weight
                else:
                    entry["neg_score"] += eff_weight
                entry["weight"] += eff_weight
                entry["evidence"].append(f"In chat: '{ev_rec.get('source_text', dim_key)}'")

            evidence_citations.append({
                "type": "conversation",
                "title": dim_key,
                "summary": f"User stated in chat: '{ev_rec.get('source_text', dim_key)}'",
            })

        # 5. Build Final 11-D Vectors
        final_preference: Dict[str, float] = {}
        positive_11d_vector: Dict[str, float] = {}
        negative_11d_vector: Dict[str, float] = {}
        dimension_confidence: Dict[str, float] = {}

        for dim in DIMENSION_KEYS:
            score = accumulated_scores[dim] / max(0.1, accumulated_weights[dim])
            norm_val = round(max(0.05, min(0.98, score)), 2)
            final_preference[dim] = norm_val

            if norm_val >= 0.65:
                positive_11d_vector[dim] = norm_val
            elif norm_val <= 0.35:
                negative_11d_vector[dim] = norm_val

            obs_count = dim_observation_counts[dim]
            prior_conf = float(base_confidence.get(dim, 0.30))
            # Asymptotic confidence formula: 1 - e^(-obs / 4.0)
            obs_confidence = 1.0 - math.exp(-obs_count / 4.0)
            merged_conf = 0.4 * prior_conf + 0.6 * obs_confidence
            dimension_confidence[dim] = round(max(0.15, min(0.99, merged_conf)), 2)

        # 6. Build Multi-Layer Profile Representation
        multi_layer_profile: Dict[str, Dict[str, Any]] = {}
        structured_positives: Dict[str, Any] = {}
        structured_negatives: Dict[str, Any] = {}

        for cat_name, entries in layer_aggregators.items():
            multi_layer_profile[cat_name] = {}
            for item_key, agg in entries.items():
                total_w = agg["weight"]
                if total_w < 0.3:
                    continue

                pos_ratio = agg["pos_score"] / max(0.01, total_w)
                neg_ratio = agg["neg_score"] / max(0.01, total_w)

                # Confidence scales asymptotically with total observations
                item_conf = round(1.0 - math.exp(-total_w / 3.0), 2)
                item_score = round(max(0.05, min(0.98, (agg["pos_score"] + 0.5) / (total_w + 1.0))), 2)

                # Assign strength
                if total_w >= 3.0 or pos_ratio >= 0.85 or neg_ratio >= 0.85:
                    strength = "HIGH"
                elif total_w >= 1.5:
                    strength = "MEDIUM"
                else:
                    strength = "LOW"

                record = {
                    "preference_score": item_score,
                    "confidence": item_conf,
                    "strength": strength,
                    "evidence_count": len(agg["evidence"]),
                    "last_updated": datetime.now(timezone.utc).isoformat(),
                }
                multi_layer_profile[cat_name][item_key] = record

                # Segregate into positive vs negative taste layers
                if item_score >= 0.62 and item_conf >= 0.35:
                    structured_positives[f"{cat_name}.{item_key}"] = {
                        **record,
                        "label": item_key.title(),
                        "category": cat_name,
                    }
                elif item_score <= 0.38 and item_conf >= 0.35:
                    structured_negatives[f"{cat_name}.{item_key}"] = {
                        **record,
                        "label": item_key.title(),
                        "category": cat_name,
                    }

        # 7. Overall Confidence
        avg_conf = sum(dimension_confidence.values()) / max(1, len(dimension_confidence))
        if total_signals == 0 and not user.onboarding_completed:
            avg_conf = 0.15
        overall_confidence = round(max(0.10, min(0.99, avg_conf)), 2)

        if overall_confidence < 0.40:
            conf_label = "Low"
        elif overall_confidence < 0.70:
            conf_label = "Moderate"
        elif overall_confidence < 0.88:
            conf_label = "High"
        else:
            conf_label = "Very High"

        # 8. Generate Statistically Grounded Profile Explanation
        explanation = self._generate_profile_explanation(
            preference_vector=final_preference,
            positive_11d=positive_11d_vector,
            negative_11d=negative_11d_vector,
            multi_layer_profile=multi_layer_profile,
            citations=evidence_citations,
        )

        # 9. Persist to User record
        user.preference_vector = final_preference
        user.positive_taste_vector = positive_11d_vector
        user.negative_taste_vector = negative_11d_vector
        user.dimension_confidence = dimension_confidence
        user.multi_layer_profile = multi_layer_profile

        await self.session.commit()
        await self.session.refresh(user)

        return UserProfileTaste(
            preference_vector=final_preference,
            positive_taste_vector=positive_11d_vector,
            negative_taste_vector=negative_11d_vector,
            dimension_confidence=dimension_confidence,
            overall_confidence=overall_confidence,
            confidence_label=conf_label,
            total_signals_count=total_signals,
            multi_layer_profile=multi_layer_profile,
            positive_preferences=structured_positives,
            negative_preferences=structured_negatives,
            session_preferences=user.session_preferences or {},
            explanation=explanation,
        )

    def _aggregate_game_into_layers(
        self,
        game: Game,
        is_positive: bool,
        weight: float,
        source_label: str,
        layer_aggregators: Dict[str, Dict[str, Dict[str, Any]]],
    ):
        """Extracts genres, themes, mechanics, and experience signals from a game."""
        # A. Genres
        for g in (game.genres or []):
            self._record_layer_signal(layer_aggregators["genres"], g, is_positive, weight, source_label)

        # B. Tags & Themes
        tags_lower = [t.lower() for t in (game.tags or [])]
        for theme_name, kws in THEME_KEYWORDS.items():
            if any(kw in tags_lower or kw in game.description.lower() for kw in kws):
                self._record_layer_signal(layer_aggregators["themes"], theme_name, is_positive, weight, source_label)

        # C. Gameplay
        for mech_name, kws in GAMEPLAY_KEYWORDS.items():
            if any(kw in tags_lower or kw in (game.short_description or "").lower() for kw in kws):
                self._record_layer_signal(layer_aggregators["gameplay"], mech_name, is_positive, weight, source_label)

        # Semantic profile mechanics if available
        if game.semantic_profile:
            sem = game.semantic_profile
            if "crafting" in sem and sem["crafting"] in ["none", "zero"]:
                self._record_layer_signal(layer_aggregators["gameplay"], "crafting", not is_positive, weight, source_label)
            elif "crafting" in sem and sem["crafting"] not in ["none", "zero"]:
                self._record_layer_signal(layer_aggregators["gameplay"], "crafting", is_positive, weight, source_label)

        # D. Narrative
        for narr_name, kws in NARRATIVE_KEYWORDS.items():
            if any(kw in tags_lower for kw in kws):
                self._record_layer_signal(layer_aggregators["narrative"], narr_name, is_positive, weight, source_label)

        # E. Experience (Length & Difficulty)
        if game.playtime_main_hours:
            if game.playtime_main_hours <= 15:
                self._record_layer_signal(layer_aggregators["experience"], "short games", is_positive, weight, source_label)
            elif game.playtime_main_hours >= 45:
                self._record_layer_signal(layer_aggregators["experience"], "long games", is_positive, weight, source_label)

        # F. Social
        modes = [m.lower() for m in (game.gameplay_modes or [])]
        if "single-player" in modes or "singleplayer" in tags_lower:
            self._record_layer_signal(layer_aggregators["social"], "solo", is_positive, weight, source_label)
        if any("co-op" in m for m in modes) or "co-op" in tags_lower:
            self._record_layer_signal(layer_aggregators["social"], "co-op", is_positive, weight, source_label)
        if any("pvp" in m for m in modes) or "pvp" in tags_lower:
            self._record_layer_signal(layer_aggregators["social"], "competitive multiplayer", is_positive, weight, source_label)

    def _record_layer_signal(
        self,
        target_dict: Dict[str, Dict[str, Any]],
        key: str,
        is_positive: bool,
        weight: float,
        evidence: str,
    ):
        if key not in target_dict:
            target_dict[key] = {
                "pos_score": 0.0,
                "neg_score": 0.0,
                "weight": 0.0,
                "evidence": [],
            }
        entry = target_dict[key]
        if is_positive:
            entry["pos_score"] += weight
        else:
            entry["neg_score"] += weight
        entry["weight"] += weight
        if evidence not in entry["evidence"]:
            entry["evidence"].append(evidence)

    def _generate_profile_explanation(
        self,
        preference_vector: Dict[str, float],
        positive_11d: Dict[str, float],
        negative_11d: Dict[str, float],
        multi_layer_profile: Dict[str, Dict[str, Any]],
        citations: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Synthesizes a transparent, evidence-backed summary of the user's taste:
        'You seem to enjoy... You tend to avoid... Typical game length... Difficulty...'
        """
        # Top positive traits
        top_enjoy: List[str] = []
        for dim, score in sorted(positive_11d.items(), key=lambda x: x[1], reverse=True)[:3]:
            name = DIMENSIONS.get(dim).display_name if dim in DIMENSIONS else dim
            top_enjoy.append(f"{name} ({score * 100:.0f}%)")

        for cat in ["gameplay", "themes", "narrative"]:
            items = multi_layer_profile.get(cat, {})
            pos_sorted = sorted(
                [k for k, v in items.items() if v["preference_score"] >= 0.65],
                key=lambda k: items[k]["confidence"],
                reverse=True
            )
            for it in pos_sorted[:2]:
                if it.title() not in top_enjoy:
                    top_enjoy.append(it.title())

        # Top avoided traits
        top_avoid: List[str] = []
        for dim, score in sorted(negative_11d.items(), key=lambda x: x[1])[:2]:
            name = DIMENSIONS.get(dim).display_name if dim in DIMENSIONS else dim
            top_avoid.append(f"{name} (Only {score * 100:.0f}%)")

        for cat in ["gameplay", "themes", "social"]:
            items = multi_layer_profile.get(cat, {})
            neg_sorted = sorted(
                [k for k, v in items.items() if v["preference_score"] <= 0.35],
                key=lambda k: items[k]["confidence"],
                reverse=True
            )
            for it in neg_sorted[:2]:
                if it.title() not in top_avoid:
                    top_avoid.append(it.title())

        # Typical length
        session_val = preference_vector.get("session_length", 0.5)
        if session_val <= 0.35:
            typical_length = "Short & bite-sized (< 15 hours)"
        elif session_val <= 0.65:
            typical_length = "Medium campaigns (20 - 45 hours)"
        else:
            typical_length = "Epic, sprawling campaigns (50 - 100+ hours)"

        # Challenge level
        diff_val = preference_vector.get("challenge_difficulty", 0.5)
        if diff_val <= 0.35:
            difficulty_pref = "Casual / Accessible"
        elif diff_val <= 0.65:
            difficulty_pref = "Medium / Balanced Challenge"
        else:
            difficulty_pref = "Hardcore / High Mastery Required"

        # Unique citations
        unique_citations = []
        seen_titles = set()
        for c in reversed(citations):
            if c["title"] not in seen_titles:
                seen_titles.add(c["title"])
                unique_citations.append(c["summary"])
            if len(unique_citations) >= 4:
                break

        return {
            "you_seem_to_enjoy": top_enjoy[:5],
            "you_tend_to_avoid": top_avoid[:4] if top_avoid else ["No strong dislikes recorded yet"],
            "typical_game_length": typical_length,
            "difficulty_preference": difficulty_pref,
            "why_gamematch_knows_this": unique_citations,
        }

    async def ingest_natural_language_signal(
        self,
        user_id: str,
        dimension_or_category: str,
        direction: str,
        strength: float = 0.85,
        confidence: float = 0.90,
        source: str = "conversation",
        is_correction: bool = False,
        raw_text: str = "",
        category: str = "gameplay",
    ) -> Dict[str, Any]:
        """
        Records an explicit preference or correction extracted from chat dialogue.
        e.g. "I usually hate crafting", "Give me more games with strong characters",
        "Actually no, I love long games".
        """
        user = await self.session.get(User, user_id)
        if not user:
            return {"error": f"User {user_id} not found"}

        evidence_list = list(user.taste_evidence or [])

        # If user explicitly corrects ("Actually no..."), penalize/decay prior contradictory evidence
        if is_correction:
            opp_dir = "negative" if direction == "positive" else "positive"
            for ev in evidence_list:
                if ev.get("dimension") == dimension_or_category and ev.get("direction") == opp_dir:
                    ev["strength"] = float(ev.get("strength", 0.8)) * 0.25  # Suppress prior contradiction

        record = {
            "dimension": dimension_or_category,
            "category": category,
            "feature": dimension_or_category,
            "direction": direction,
            "strength": strength,
            "confidence": confidence,
            "source": source,
            "is_correction": is_correction,
            "source_text": raw_text or f"I { 'like' if direction == 'positive' else 'dislike' } {dimension_or_category}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        evidence_list.append(record)
        user.taste_evidence = evidence_list

        await self.session.commit()

        # Trigger recomputation of full taste profile
        profile = await self.compute_and_update_profile(user_id)
        return {
            "success": True,
            "logged_signal": record,
            "new_profile_summary": profile.explanation,
        }

    async def set_session_preferences(
        self,
        user_id: str,
        session_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Sets temporary session preferences (e.g. max_length_hours, intensity, difficulty)
        without permanently modifying the user's long-term profile.
        """
        user = await self.session.get(User, user_id)
        if not user:
            return {"error": f"User {user_id} not found"}

        current_session = dict(user.session_preferences or {})
        current_session.update(session_data)
        current_session["updated_at"] = datetime.now(timezone.utc).isoformat()
        user.session_preferences = current_session

        await self.session.commit()
        return {"success": True, "session_preferences": current_session}

    async def clear_session_preferences(self, user_id: str) -> Dict[str, Any]:
        """Resets temporary session preferences back to long-term baseline."""
        user = await self.session.get(User, user_id)
        if not user:
            return {"error": f"User {user_id} not found"}

        user.session_preferences = {}
        await self.session.commit()
        return {"success": True}
