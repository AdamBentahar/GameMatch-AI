"""
Deterministic Feature Vector Generator.
Transforms Steam tags, genres, gameplay mechanics, and attributes into normalized 11-D vectors.
Zero external LLM dependency. 100% deterministic and reproducible.
"""

from typing import List, Dict, Any, Set, Optional
from app.config.dimensions import DIMENSION_KEYS


# Comprehensive Tag & Genre Attribution Weights
DIMENSION_AFFINITY_RULES: Dict[str, Dict[str, float]] = {
    # 1. Combat Depth
    "combat_depth": {
        "fighting": 0.45,
        "souls-like": 0.45,
        "hack and slash": 0.40,
        "action rpg": 0.35,
        "tactical": 0.35,
        "fps": 0.35,
        "first-person shooter": 0.35,
        "third-person shooter": 0.35,
        "turn-based combat": 0.35,
        "spectacle fighter": 0.40,
        "competitive": 0.30,
        "character action": 0.35,
        "beat 'em up": 0.35,
        "walking simulator": -0.45,
        "visual novel": -0.45,
        "point & click": -0.40,
        "puzzle": -0.30,
        "hidden object": -0.45,
        "cozy": -0.30,
        "casual": -0.25,
        "relaxing": -0.25,
    },
    # 2. Narrative Depth
    "narrative_depth": {
        "story rich": 0.45,
        "choices matter": 0.45,
        "visual novel": 0.45,
        "lore-rich": 0.40,
        "multiple endings": 0.40,
        "rpg": 0.30,
        "interactive fiction": 0.40,
        "cinematic": 0.35,
        "narration": 0.35,
        "atmospheric": 0.25,
        "detective": 0.35,
        "arcade": -0.35,
        "multiplayer only": -0.40,
        "sports": -0.45,
        "battle royale": -0.40,
        "pure action": -0.30,
        "match 3": -0.45,
        "fps": -0.15,
        "arena shooter": -0.25,
        "competitive": -0.15,
    },

    # 3. Exploration Freedom
    "exploration_freedom": {
        "open world": 0.48,
        "metroidvania": 0.42,
        "space exploration": 0.45,
        "sandbox": 0.40,
        "exploration": 0.45,
        "underwater": 0.35,
        "nonlinear": 0.35,
        "procedural generation": 0.25,
        "immersive sim": 0.35,
        "linear": -0.40,
        "on rails": -0.45,
        "arena shooter": -0.35,
        "2d fighter": -0.40,
        "puzzle": -0.20,
    },
    # 4. Challenge & Difficulty
    "challenge_difficulty": {
        "difficult": 0.45,
        "souls-like": 0.45,
        "precision platformer": 0.45,
        "unforgiving": 0.45,
        "bullet hell": 0.40,
        "permadeath": 0.40,
        "hardcore": 0.40,
        "tactical rpg": 0.25,
        "esports": 0.35,
        "casual": -0.40,
        "relaxing": -0.40,
        "cozy": -0.40,
        "easy": -0.45,
        "walking simulator": -0.35,
        "family friendly": -0.30,
    },
    # 5. Progression & Crafting
    "progression_crafting": {
        "crafting": 0.48,
        "base building": 0.45,
        "automation": 0.48,
        "rpg": 0.35,
        "character customization": 0.35,
        "skill tree": 0.40,
        "inventory management": 0.35,
        "farming sim": 0.40,
        "resource management": 0.40,
        "loot": 0.35,
        "arcade": -0.40,
        "walking simulator": -0.45,
        "pure action": -0.30,
        "story rich short": -0.30,
    },
    # 6. Multiplayer & Social
    "multiplayer_social": {
        "multiplayer": 0.48,
        "co-op": 0.45,
        "online co-op": 0.45,
        "pvp": 0.45,
        "mmo": 0.48,
        "mmorpg": 0.48,
        "battle royale": 0.48,
        "team-based": 0.40,
        "competitive": 0.35,
        "singleplayer": -0.45,
        "single-player": -0.45,
        "solo": -0.40,
    },
    # 7. Horror & Tension
    "horror_tolerance": {
        "psychological horror": 0.50,
        "survival horror": 0.50,
        "horror": 0.48,
        "gore": 0.40,
        "zombies": 0.35,
        "dark fantasy": 0.25,
        "dread": 0.45,
        "creepy": 0.35,
        "wholesome": -0.48,
        "cozy": -0.48,
        "cute": -0.45,
        "colorful": -0.40,
        "family friendly": -0.45,
    },
    # 8. Pacing
    "pacing": {
        "fast-paced": 0.45,
        "arena shooter": 0.45,
        "hack and slash": 0.40,
        "action": 0.30,
        "speedrun": 0.40,
        "bullet hell": 0.40,
        "turn-based": -0.42,
        "turn-based strategy": -0.45,
        "4x": -0.45,
        "tactical": -0.30,
        "walking simulator": -0.40,
        "grand strategy": -0.45,
        "slow paced": -0.45,
    },
    # 9. Session Length
    "session_length": {
        "4x": 0.45,
        "grand strategy": 0.48,
        "mmo": 0.45,
        "open world rpg": 0.45,
        "rpg": 0.35,
        "automation": 0.45,
        "base building": 0.40,
        "short": -0.45,
        "arcade": -0.40,
        "casual": -0.35,
        "bite-sized": -0.45,
        "puzzle": -0.25,
    },
    # 10. Replayability
    "replayability": {
        "roguelike": 0.48,
        "roguelite": 0.48,
        "action roguelike": 0.48,
        "deckbuilder": 0.45,
        "deckbuilding": 0.45,
        "sandbox": 0.42,
        "procedural generation": 0.40,
        "4x": 0.45,
        "multiplayer": 0.35,
        "linear": -0.35,
        "one-shot": -0.45,
        "short story": -0.40,
    },
    # 11. Art Style Affinity
    "art_style_affinity": {
        "photorealistic": 0.48,
        "realistic": 0.45,
        "cinematic": 0.42,
        "high graphics": 0.40,
        "3d": 0.25,
        "pixel graphics": -0.45,
        "2d": -0.35,
        "retro": -0.40,
        "hand-drawn": -0.30,
        "stylized": -0.35,
        "low-poly": -0.35,
    },
}


class DeterministicVectorGenerator:
    """
    Computes an 11-dimensional feature vector for any game based on its tags,
    genres, and mechanical categories.
    """

    @classmethod
    def generate_vector(
        cls,
        tags: List[str],
        genres: List[str],
        categories: Optional[List[str]] = None,
        hours_to_beat: Optional[float] = None,
    ) -> Dict[str, float]:
        # Normalize all descriptor tokens
        all_tokens: Set[str] = set()
        for t in tags:
            all_tokens.add(t.strip().lower())
        for g in genres:
            all_tokens.add(g.strip().lower())
        if categories:
            for c in categories:
                all_tokens.add(c.strip().lower())

        vector: Dict[str, float] = {}

        for dim in DIMENSION_KEYS:
            # Baseline anchor for uncalibrated dimensions
            value = 0.50
            rules = DIMENSION_AFFINITY_RULES.get(dim, {})

            positive_shifts = 0.0
            negative_shifts = 0.0

            for token in all_tokens:
                if token in rules:
                    shift = rules[token]
                    if shift > 0:
                        positive_shifts += shift
                    else:
                        negative_shifts += abs(shift)

            # Dampen compounding shifts to prevent saturation overshoot
            net_delta = (positive_shifts * 0.85) - (negative_shifts * 0.85)
            value = value + net_delta

            # Special cases: Hours to beat heuristics for session length
            if dim == "session_length" and hours_to_beat is not None:
                if hours_to_beat >= 80:
                    value = max(value, 0.90)
                elif hours_to_beat <= 15:
                    value = min(value, 0.40)

            # Clamp between [0.05, 0.98] to preserve statistical vector integrity
            clamped_value = max(0.05, min(0.98, value))
            vector[dim] = round(clamped_value, 2)

        return vector

    @classmethod
    def calculate_data_completeness(
        cls,
        title: Optional[str] = None,
        description: Optional[str] = None,
        developer: Optional[str] = None,
        publisher: Optional[str] = None,
        release_date: Any = None,
        platforms: Optional[List[str]] = None,
        genres: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        gameplay_modes: Optional[List[str]] = None,
        content_rating: Optional[str] = None,
        cover_image: Optional[str] = None,
        banner_image: Optional[str] = None,
        screenshot_count: int = 0,
        feature_vector: Optional[Dict[str, float]] = None,
    ) -> Dict[str, float]:
        """
        Computes granular data completeness percentages (0.0 to 100.0)
        for metadata, media, feature vectors, and overall composite quality.
        """
        # 1. Metadata completeness
        meta_score = 0.0
        if title and title.strip():
            meta_score += 15.0
        if description and len(description.strip()) >= 50:
            meta_score += 15.0
        elif description and description.strip():
            meta_score += 5.0
        if genres and len(genres) > 0:
            meta_score += 15.0
        if tags and len(tags) >= 3:
            meta_score += 15.0
        elif tags and len(tags) > 0:
            meta_score += 8.0
        if (developer and developer.strip() and developer != "Unknown") or (publisher and publisher.strip()):
            meta_score += 10.0
        if release_date:
            meta_score += 10.0
        if platforms and len(platforms) > 0:
            meta_score += 10.0
        if gameplay_modes and len(gameplay_modes) > 0:
            meta_score += 5.0
        if content_rating and content_rating.strip():
            meta_score += 5.0

        meta_pct = round(min(100.0, meta_score), 1)

        # 2. Media completeness
        media_score = 0.0
        if cover_image and cover_image.strip() and "unsplash" not in cover_image:
            media_score += 30.0
        if banner_image and banner_image.strip() and "unsplash" not in banner_image:
            media_score += 20.0
        if screenshot_count >= 5:
            media_score += 50.0
        elif screenshot_count >= 3:
            media_score += 35.0
        elif screenshot_count >= 1:
            media_score += 20.0

        media_pct = round(min(100.0, media_score), 1)

        # 3. Feature vector completeness
        vec_score = 0.0
        if feature_vector and isinstance(feature_vector, dict):
            present_dims = [dim for dim in DIMENSION_KEYS if dim in feature_vector]
            dim_ratio = len(present_dims) / max(1, len(DIMENSION_KEYS))
            vec_score += dim_ratio * 50.0

            if dim_ratio == 1.0:
                vals = [float(feature_vector[d]) for d in present_dims]
                # Variance check (ensure not all exact default 0.50)
                mean_val = sum(vals) / len(vals)
                variance = sum((v - mean_val) ** 2 for v in vals) / len(vals)
                if variance >= 0.005:
                    vec_score += 50.0
                else:
                    vec_score += 25.0

        vec_pct = round(min(100.0, vec_score), 1)

        # 4. Overall quality score
        composite_quality = round(
            (0.40 * meta_pct) + (0.30 * media_pct) + (0.30 * vec_pct),
            1
        )

        return {
            "metadata_completeness": meta_pct,
            "media_completeness": media_pct,
            "feature_completeness": vec_pct,
            "quality_score": composite_quality,
        }

