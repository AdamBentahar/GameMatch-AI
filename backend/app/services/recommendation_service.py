"""
Recommendation Service.
Orchestrates candidate retrieval, invokes pure deterministic recommendation pipeline, manages history persistence, and delegates explanation generation to AIService.
"""

from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Set
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.repositories.user_repo import UserRepository
from app.repositories.game_repo import GameRepository
from app.repositories.rating_repo import RatingRepository
from app.repositories.recommendation_repo import RecommendationRepository
from app.schemas.recommendation import (
    RecommendationItem,
    RecommendationListResponse,
    DimensionContribution,
)
from app.schemas.game import GameResponse
from app.schemas.ai import AIExplanationContext, AIExplanationPayload
from app.recommendation.engine import (
    run_deterministic_recommendation_pipeline,
    UserProfileContext,
)
from app.recommendation.vector_builder import RatedGameInput
from app.recommendation.business_rules import GameCandidate, RecommendationFilterContext
from app.ingestion.pipeline.enrichment_queue import enrichment_queue, PRIORITY_HIGH
from app.models.wishlist import Wishlist
from app.models.interaction import UserInteraction
from app.ai.service import ai_service
from app.config.settings import settings
from app.middleware.error_handler import APIError



class RecommendationService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.user_repo = UserRepository(session)
        self.game_repo = GameRepository(session)
        self.rating_repo = RatingRepository(session)
        self.rec_repo = RecommendationRepository(session)

    async def get_personalized_recommendations(
        self,
        user_id: str,
        strategy: str = "for_you",
        seed_game_id: Optional[str] = None,
        platform_filter: Optional[List[str]] = None,
        genre_filter: Optional[List[str]] = None,
        max_content_rating: Optional[str] = None,
        max_price: Optional[float] = None,
        exclude_seen: bool = True,
        exclude_owned: bool = True,
        limit: int = 20,
        query_intent: Optional[Dict[str, Any]] = None,
    ) -> RecommendationListResponse:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise APIError(code="USER_NOT_FOUND", message="User not found.", status_code=404)

        # 1. Fetch user ratings and wishlist
        user_ratings = await self.rating_repo.get_all_for_user(user_id)
        rated_game_ids = {r.game_id for r in user_ratings} if exclude_owned else set()

        wishlist_stmt = select(Wishlist.game_id).where(Wishlist.user_id == user_id)
        wishlist_res = await self.session.execute(wishlist_stmt)
        wishlist_ids = set(wishlist_res.scalars().all())

        # Interacted / dismissed games (to optionally exclude or penalize)
        dismissed_stmt = select(UserInteraction.game_id).where(
            UserInteraction.user_id == user_id,
            UserInteraction.interaction_type.in_(["not_interested", "rec_dismiss"])
        )
        dismissed_res = await self.session.execute(dismissed_stmt)
        dismissed_ids = set(dismissed_res.scalars().all())

        excluded_ids = set(rated_game_ids)
        if exclude_seen:
            excluded_ids.update(dismissed_ids)

        rated_inputs: List[RatedGameInput] = [
            RatedGameInput(
                game_id=r.game_id,
                overall_rating=r.overall_rating,
                feature_vector=r.game.feature_vector if r.game else {},
                dimension_ratings=r.dimension_ratings,
                created_at=r.created_at,
            )
            for r in user_ratings
            if r.game and r.game.feature_vector
        ]

        # Liked games (4-5 stars) for game-to-game similarity anchors
        liked_candidates: List[GameCandidate] = []
        for r in user_ratings:
            if r.overall_rating >= 4.0 and r.game and r.game.feature_vector:
                liked_candidates.append(
                    GameCandidate(
                        game_id=r.game.id,
                        title=r.game.title,
                        feature_vector=r.game.feature_vector,
                        platforms=r.game.platforms,
                        genres=r.game.genres,
                        tags=r.game.tags,
                    )
                )

        # 2. Fast candidate retrieval from candidate pool (<50ms vs 12s full scan)
        candidate_pool = await self.game_repo.get_candidate_pool(strategy=strategy, limit=1200)
        game_candidates: List[GameCandidate] = [
            GameCandidate(
                game_id=g.id,
                title=g.title,
                feature_vector=g.feature_vector,
                platforms=g.platforms,
                genres=g.genres,
                tags=g.tags,
                content_rating=g.content_rating,
                base_price=g.base_price,
                raw_data={"game_obj": g},
            )
            for g in candidate_pool
            if g.id not in excluded_ids
        ]

        # 3. Setup Filter Context
        filter_ctx = RecommendationFilterContext(
            excluded_game_ids=excluded_ids,
            platform_filter=platform_filter,
            genre_filter=genre_filter,
            max_content_rating=max_content_rating,
            max_price=max_price,
            max_per_primary_genre=4,
        )

        # 4. Construct User Profile Context with Taste Profile
        user_ctx = UserProfileContext(
            preference_vector=user.preference_vector or {},
            positive_taste_vector=user.positive_taste_vector,
            negative_taste_vector=user.negative_taste_vector,
            dimension_confidence=user.dimension_confidence,
            ratings=rated_inputs,
            liked_games=liked_candidates,
            seed_game_id=seed_game_id,
            wishlist_ids=wishlist_ids,
            interacted_game_ids=dismissed_ids,
            strategy=strategy,
            multi_layer_profile=user.multi_layer_profile,
            session_preferences=user.session_preferences,
            query_intent=query_intent,
        )

        # 5. Execute DETERMINISTIC HYBRID PIPELINE
        pipeline_result = run_deterministic_recommendation_pipeline(
            ratings=rated_inputs,
            candidates=game_candidates,
            filter_context=filter_ctx,
            custom_weights=user.custom_dimension_weights,
            limit=limit,
            user_context=user_ctx,
        )

        # 6. Build Response items & Enqueue background enrichment for top recommendations
        items: List[RecommendationItem] = []
        for rec in pipeline_result.recommendations:
            game_obj = rec.game.raw_data.get("game_obj")
            if not game_obj:
                continue

            # If game in top recommendation has incomplete data, enqueue high-priority enrichment
            if getattr(game_obj, "quality_score", 0.0) < 70.0:
                enrichment_queue.enqueue(game_obj.id, priority=PRIORITY_HIGH)

            pos_dims = [
                DimensionContribution(
                    dimension=d["dimension"],
                    display_name=d["display_name"],
                    user_preference=d["user_preference"],
                    game_feature=d["game_feature"],
                    weight=d["weight"],
                    contribution_score=d["contribution_score"],
                    is_positive=d["is_positive"],
                    summary=d["summary"],
                )
                for d in rec.positive_dimensions
            ]

            neg_dims = [
                DimensionContribution(
                    dimension=d["dimension"],
                    display_name=d["display_name"],
                    user_preference=d["user_preference"],
                    game_feature=d["game_feature"],
                    weight=d["weight"],
                    contribution_score=d["contribution_score"],
                    is_positive=d["is_positive"],
                    summary=d["summary"],
                )
                for d in rec.negative_dimensions
            ]

            rec_item = RecommendationItem(
                game_id=rec.game_id,
                game=GameResponse.model_validate(game_obj),
                score=rec.score,
                confidence=rec.confidence,
                confidence_label=rec.confidence_label,
                positive_dimensions=pos_dims,
                negative_dimensions=neg_dims,
                supporting_features=rec.supporting_features,
                business_rule_flags=rec.business_rule_flags,
                vector_version=rec.vector_version,
                recommendation_reason=rec.recommendation_reason,
                matched_dimensions=rec.matched_dimensions,
                similar_to=rec.similar_to,
                strategy=rec.strategy,
                potential_mismatches=rec.potential_mismatches,
            )
            items.append(rec_item)

        return RecommendationListResponse(
            items=items,
            total=len(items),
            user_ratings_count=len(rated_inputs),
            user_confidence_score=pipeline_result.confidence_score,
            generated_at=datetime.now(timezone.utc),
            vector_version=pipeline_result.vector_version,
            strategy=strategy,
        )


    async def get_game_recommendation_and_explanation(
        self,
        user_id: str,
        game_id: str,
        include_spoilers: bool = False,
        tone: str = "balanced",
    ) -> Dict[str, Any]:
        """
        Computes the deterministic match score for a specific game and retrieves/generates its AI explanation.
        """
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise APIError(code="USER_NOT_FOUND", message="User not found", status_code=404)

        game = await self.game_repo.get_by_id(game_id)
        if not game:
            raise APIError(code="GAME_NOT_FOUND", message="Game not found", status_code=404)

        user_ratings = await self.rating_repo.get_all_for_user(user_id)
        rated_inputs = [
            RatedGameInput(
                game_id=r.game_id,
                overall_rating=r.overall_rating,
                feature_vector=r.game.feature_vector if r.game else {},
                dimension_ratings=r.dimension_ratings,
                created_at=r.created_at,
            )
            for r in user_ratings
            if r.game and r.game.feature_vector
        ]

        candidate = GameCandidate(
            game_id=game.id,
            title=game.title,
            feature_vector=game.feature_vector,
            platforms=game.platforms,
            genres=game.genres,
            tags=game.tags,
            content_rating=game.content_rating,
            base_price=game.base_price,
            raw_data={"game_obj": game},
        )

        # Run pipeline with only this candidate (without excluding it if rated)
        pipeline_res = run_deterministic_recommendation_pipeline(
            ratings=rated_inputs,
            candidates=[candidate],
            filter_context=RecommendationFilterContext(excluded_game_ids=set()),
            custom_weights=user.custom_dimension_weights,
            limit=1,
        )

        if not pipeline_res.recommendations:
            raise APIError(code="EVALUATION_ERROR", message="Failed to calculate match score", status_code=500)

        rec = pipeline_res.recommendations[0]

        # Prepare AI Explanation Context (Strictly Isolated)
        ai_context = AIExplanationContext(
            game_title=game.title,
            game_genres=game.genres,
            game_platforms=game.platforms,
            game_description=game.description,
            game_tags=game.tags,
            final_score=rec.score,
            confidence=rec.confidence,
            confidence_label=rec.confidence_label,
            positive_dimensions=rec.positive_dimensions,
            negative_dimensions=rec.negative_dimensions,
            user_top_affinities=[d["display_name"] for d in rec.positive_dimensions],
            include_spoilers=include_spoilers,
            tone_preference=tone,
        )

        # Delegate to AIService
        explanation_payload = await ai_service.get_explanation(
            context=ai_context,
            game_id=game.id,
            vector_version=rec.vector_version,
        )

        return {
            "game": GameResponse.model_validate(game),
            "score": rec.score,
            "confidence": rec.confidence,
            "confidence_label": rec.confidence_label,
            "positive_dimensions": rec.positive_dimensions,
            "negative_dimensions": rec.negative_dimensions,
            "supporting_features": rec.supporting_features,
            "explanation": explanation_payload.model_dump(),
        }

    async def submit_recommendation_feedback(
        self,
        recommendation_id: str,
        user_id: str,
        feedback: str
    ) -> bool:
        rec = await self.rec_repo.update_feedback(recommendation_id, user_id, feedback)
        
        # Log interaction signal
        int_type = "not_interested" if feedback in ["not_interested", "hide"] else "rec_click"
        weight = settings.INTERACTION_WEIGHTS.get(int_type, -1.5 if int_type == "not_interested" else 1.0)
        
        interaction = UserInteraction(
            user_id=user_id,
            game_id=rec.game_id if rec else None,
            interaction_type=int_type,
            signal_weight=weight,
            properties={"recommendation_id": recommendation_id, "feedback": feedback},
        )
        self.session.add(interaction)
        await self.session.commit()

        # Refine taste profile
        from app.recommendation.taste_profile_engine import TasteProfileEngine
        engine = TasteProfileEngine(self.session)
        await engine.compute_and_update_profile(user_id)

        return True
