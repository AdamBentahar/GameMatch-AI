"""
Game Comparison Service.
Enables side-by-side comparison of 2-4 games across all 11 dimensions, price, platforms, and user match scores.
"""

from typing import List, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.game_repo import GameRepository
from app.repositories.user_repo import UserRepository
from app.repositories.rating_repo import RatingRepository
from app.schemas.game import GameResponse
from app.schemas.compare import GameCompareItem, CompareResponse
from app.recommendation.vector_builder import RatedGameInput
from app.recommendation.engine import run_deterministic_recommendation_pipeline
from app.recommendation.business_rules import GameCandidate, RecommendationFilterContext
from app.config.dimensions import DIMENSIONS, DIMENSION_KEYS
from app.middleware.error_handler import APIError


class CompareService:
    def __init__(self, session: AsyncSession):
        self.game_repo = GameRepository(session)
        self.user_repo = UserRepository(session)
        self.rating_repo = RatingRepository(session)

    async def compare_games(self, game_ids: List[str], user_id: Optional[str] = None) -> CompareResponse:
        if len(game_ids) < 2 or len(game_ids) > 4:
            raise APIError(
                code="INVALID_COMPARISON_COUNT",
                message="You must select between 2 and 4 games to compare.",
                status_code=400,
            )

        games = await self.game_repo.get_by_ids(game_ids)
        if len(games) < len(game_ids):
            raise APIError(
                code="GAME_NOT_FOUND",
                message="One or more selected games were not found.",
                status_code=404,
            )

        user_match_scores: Dict[str, float] = {}
        user_confidences: Dict[str, float] = {}

        if user_id:
            user = await self.user_repo.get_by_id(user_id)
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

            candidates = [
                GameCandidate(
                    game_id=g.id,
                    title=g.title,
                    feature_vector=g.feature_vector,
                    platforms=g.platforms,
                    genres=g.genres,
                    tags=g.tags,
                    content_rating=g.content_rating,
                    base_price=g.base_price,
                )
                for g in games
            ]

            pipeline_res = run_deterministic_recommendation_pipeline(
                ratings=rated_inputs,
                candidates=candidates,
                filter_context=RecommendationFilterContext(excluded_game_ids=set()),
                custom_weights=user.custom_dimension_weights if user else None,
                limit=len(games),
            )

            for rec in pipeline_res.recommendations:
                user_match_scores[rec.game_id] = rec.score
                user_confidences[rec.game_id] = rec.confidence

        # Build comparison matrix
        dimension_comparison: Dict[str, Dict[str, float]] = {}
        for dim in DIMENSION_KEYS:
            dimension_comparison[dim] = {}
            for g in games:
                val = float(g.feature_vector.get(dim, 0.5))
                dimension_comparison[dim][g.id] = round(val, 2)

        # Build items
        compare_items: List[GameCompareItem] = []
        all_genres_set = set(games[0].genres) if games[0].genres else set()

        for g in games:
            all_genres_set &= set(g.genres)
            strengths = []
            drawbacks = []

            for dim in DIMENSION_KEYS:
                val = float(g.feature_vector.get(dim, 0.5))
                d_info = DIMENSIONS.get(dim)
                d_name = d_info.display_name if d_info else dim
                if val >= 0.75:
                    strengths.append(f"Exceptional {d_name} ({val*100:.0f}%)")
                elif val <= 0.25:
                    drawbacks.append(f"Minimal {d_name} ({val*100:.0f}%)")

            item = GameCompareItem(
                game=GameResponse.model_validate(g),
                match_score=user_match_scores.get(g.id),
                confidence=user_confidences.get(g.id),
                strengths=strengths[:3],
                potential_drawbacks=drawbacks[:2],
                dimension_scores={dim: round(float(g.feature_vector.get(dim, 0.5)), 2) for dim in DIMENSION_KEYS},
            )
            compare_items.append(item)

        # Detect divergent dimensions
        divergent = []
        for dim, scores_by_game in dimension_comparison.items():
            vals = list(scores_by_game.values())
            if max(vals) - min(vals) >= 0.4:
                d_info = DIMENSIONS.get(dim)
                divergent.append(d_info.display_name if d_info else dim)

        summary_text = (
            f"Comparing {len(games)} titles. Primary contrasts lie in "
            f"{', '.join(divergent[:3]) if divergent else 'balanced gameplay pacing and design'}."
        )

        return CompareResponse(
            games=compare_items,
            common_genres=list(all_genres_set),
            divergent_dimensions=divergent,
            dimension_comparison=dimension_comparison,
            summary=summary_text,
        )
