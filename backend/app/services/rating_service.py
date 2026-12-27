"""
Rating Service.
Coordinates rating persistence, trigger of deterministic preference vector recalculation, and taste profile generation.
"""

from typing import List, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.rating_repo import RatingRepository
from app.repositories.user_repo import UserRepository
from app.repositories.game_repo import GameRepository
from app.schemas.rating import (
    RatingCreateRequest,
    RatingBatchCreateRequest,
    RatingResponse,
    RatingWithGameResponse,
)
from app.schemas.user import TasteProfileResponse, TasteProfileDimension
from app.recommendation.vector_builder import RatedGameInput, build_user_preference_vector
from app.recommendation.confidence import compute_recommendation_confidence
from app.recommendation.taste_profile_engine import TasteProfileEngine
from app.config.dimensions import DIMENSIONS, DIMENSION_KEYS
from app.config.settings import settings
from app.middleware.error_handler import APIError


class RatingService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.rating_repo = RatingRepository(session)
        self.user_repo = UserRepository(session)
        self.game_repo = GameRepository(session)

    async def submit_rating(self, user_id: str, data: RatingCreateRequest) -> RatingResponse:
        # Verify game exists (by ID or slug)
        game = await self.game_repo.get_by_id(data.game_id)
        if not game:
            game = await self.game_repo.get_by_slug(data.game_id)
        if not game:
            raise APIError(
                code="GAME_NOT_FOUND",
                message=f"Game with ID or slug '{data.game_id}' does not exist.",
                status_code=404,
            )

        rating = await self.rating_repo.upsert_rating(
            user_id=user_id,
            game_id=game.id,
            overall_rating=data.overall_rating,
            dimension_ratings=data.dimension_ratings,
            review_text=data.review_text,
            playtime_hours=data.playtime_hours,
        )

        # Recompute user preference vector deterministically
        await self.recompute_user_preference_vector(user_id)

        return RatingResponse.model_validate(rating)

    async def submit_batch_ratings(self, user_id: str, data: RatingBatchCreateRequest) -> List[RatingResponse]:
        results = []
        for item in data.ratings:
            rating = await self.rating_repo.upsert_rating(
                user_id=user_id,
                game_id=item.game_id,
                overall_rating=item.overall_rating,
                dimension_ratings=item.dimension_ratings,
                review_text=item.review_text,
                playtime_hours=item.playtime_hours,
            )
            results.append(rating)

        # Recompute vector after batch
        await self.recompute_user_preference_vector(user_id)

        return [RatingResponse.model_validate(r) for r in results]

    async def get_user_ratings(self, user_id: str) -> List[RatingWithGameResponse]:
        ratings = await self.rating_repo.get_all_for_user(user_id)
        result = []
        for r in ratings:
            res = RatingWithGameResponse(
                id=r.id,
                user_id=r.user_id,
                game_id=r.game_id,
                overall_rating=r.overall_rating,
                dimension_ratings=r.dimension_ratings,
                review_text=r.review_text,
                playtime_hours=r.playtime_hours,
                created_at=r.created_at,
                updated_at=r.updated_at,
                game_title=r.game.title if r.game else "Unknown Game",
                game_slug=r.game.slug if r.game else "",
                game_cover_image=r.game.cover_image if r.game else "",
            )
            result.append(res)
        return result

    async def delete_rating(self, user_id: str, game_id: str) -> bool:
        game = await self.game_repo.get_by_id(game_id)
        if not game:
            game = await self.game_repo.get_by_slug(game_id)
        target_id = game.id if game else game_id
        deleted = await self.rating_repo.delete_rating(user_id, target_id)
        if deleted:
            await self.recompute_user_preference_vector(user_id)
        return deleted

    async def recompute_user_preference_vector(self, user_id: str) -> Dict[str, float]:
        taste_engine = TasteProfileEngine(self.session)
        profile_taste = await taste_engine.compute_and_update_profile(user_id)
        return profile_taste.preference_vector

    async def get_taste_profile(self, user_id: str) -> TasteProfileResponse:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise APIError(code="USER_NOT_FOUND", message="User not found", status_code=404)

        taste_engine = TasteProfileEngine(self.session)
        profile_taste = await taste_engine.compute_and_update_profile(user_id)

        ratings = await self.rating_repo.get_all_for_user(user_id)
        user_vector = profile_taste.preference_vector

        # Build dimension breakdown for visual radar
        dimensions: List[TasteProfileDimension] = []
        sorted_dims = []

        for dim_key in DIMENSION_KEYS:
            d_info = DIMENSIONS.get(dim_key)
            val = float(user_vector.get(dim_key, 0.5))
            custom_w = float(user.custom_dimension_weights.get(dim_key, d_info.default_weight if d_info else 1.0)) if user.custom_dimension_weights else (d_info.default_weight if d_info else 1.0)

            dim_obj = TasteProfileDimension(
                dimension_key=dim_key,
                display_name=d_info.display_name if d_info else dim_key.title(),
                score=round(val, 2),
                weight=round(custom_w, 2),
                description=d_info.description if d_info else "",
                low_label=d_info.low_label if d_info else "Low",
                high_label=d_info.high_label if d_info else "High",
            )
            dimensions.append(dim_obj)
            sorted_dims.append((dim_key, val, d_info.display_name if d_info else dim_key))

        sorted_dims.sort(key=lambda x: x[1], reverse=True)
        strongest = [f"{name} ({val*100:.0f}%)" for _, val, name in sorted_dims[:3] if val >= 0.55]
        weakest = [f"{name} ({val*100:.0f}%)" for _, val, name in sorted_dims[-2:] if val <= 0.45]

        # Determine Archetype deterministically
        top_dim = sorted_dims[0][0] if sorted_dims else "narrative_depth"
        archetype_map = {
            "narrative_depth": ("Story & Lore Enthusiast", "You prioritize deep worldbuilding, rich narratives, and emotional story arcs above all."),
            "combat_depth": ("Combat Purist & Tactician", "You seek intricate combat mechanics, high mastery ceilings, and tactical responsiveness."),
            "exploration_freedom": ("Emergent Pathfinder", "You love getting lost in vast worlds with uncharted secrets and emergent discoveries."),
            "challenge_difficulty": ("Hardcore Conqueror", "You thrive on punishing mechanics, precise execution, and overcoming tough challenges."),
            "progression_crafting": ("Master Architect & Crafter", "You enjoy deep skill trees, base building, progression loops, and resource crafting."),
            "multiplayer_social": ("Community Vanguard", "You thrive in cooperative raids, competitive arenas, and social team experiences."),
            "horror_tolerance": ("Atmospheric Thrill Seeker", "You are drawn to intense suspense, psychological horror, and dark survival atmospheres."),
            "pacing": ("High-Adrenaline Rusher", "You love lightning-fast kinetic gameplay with zero downtime and constant action."),
            "session_length": ("Epic Campaigner", "You enjoy sprawling 100-hour masterworks that you can deeply invest your time in."),
            "replayability": ("Infinite Roguelike Explorer", "You appreciate endless procedural runs, synergies, and diverse build experimentation."),
            "art_style_affinity": ("Cinematic Aesthete", "You appreciate cutting-edge photorealistic graphics and breathtaking visual design."),
        }
        arch_title, arch_desc = archetype_map.get(top_dim, ("Balanced Discoverer", "You enjoy a versatile balance of gameplay styles."))

        return TasteProfileResponse(
            user_id=user.id,
            onboarding_completed=user.onboarding_completed,
            total_ratings_count=len(ratings),
            confidence_level=profile_taste.confidence_label,
            primary_archetype=arch_title,
            archetype_description=arch_desc,
            dimensions=dimensions,
            strongest_affinities=strongest,
            weakest_affinities=weakest,
            multi_layer_profile=profile_taste.multi_layer_profile,
            positive_preferences=profile_taste.positive_preferences,
            negative_preferences=profile_taste.negative_preferences,
            session_preferences=profile_taste.session_preferences,
            explanation=profile_taste.explanation,
        )
