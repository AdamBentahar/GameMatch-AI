"""
High-quality deterministic Mock AI Provider for offline development and testing.
Synthesizes natural language explanations strictly from pre-computed structured dimensions.
"""

from typing import List
from app.ai.provider import AIProvider
from app.schemas.ai import AIExplanationContext, AIExplanationPayload


class MockAIProvider(AIProvider):
    async def generate_explanation(self, context: AIExplanationContext) -> AIExplanationPayload:
        """
        Synthesizes a realistic, high-quality explanation from structured inputs.
        """
        pos_names = [d.get("display_name", "") for d in context.positive_dimensions if d.get("display_name")]
        neg_names = [d.get("display_name", "") for d in context.negative_dimensions if d.get("display_name")]

        pos_str = ", ".join(pos_names[:2]) if pos_names else "overall gameplay design"

        # Summary narrative
        if context.final_score >= 85:
            summary = (
                f"We strongly recommend {context.game_title} with a {context.final_score:.0f}% match. "
                f"Your gaming profile shows high affinity for {pos_str}, which are standout strengths of this title."
            )
        elif context.final_score >= 70:
            summary = (
                f"{context.game_title} matches your gaming profile at {context.final_score:.0f}%. "
                f"It delivers key mechanics you enjoy in {pos_str} with balanced overall execution."
            )
        else:
            summary = (
                f"{context.game_title} is a moderate match ({context.final_score:.0f}%). "
                f"While it offers elements of {pos_str}, certain design aspects may feel different from your typical preferences."
            )

        # Why match bullet points
        why_match: List[str] = []
        for d in context.positive_dimensions:
            display = d.get("display_name", "Mechanics")
            user_val = d.get("user_preference", 0.5)
            game_val = d.get("game_feature", 0.5)
            why_match.append(
                f"Your preference for {display} ({user_val * 100:.0f}%) directly aligns with {context.game_title}'s rich execution ({game_val * 100:.0f}%)."
            )

        if not why_match:
            why_match.append(f"Offers immersive gameplay that complements your favorite genres ({', '.join(context.game_genres[:2])}).")

        # Potential mismatch bullet points
        potential_mismatch: List[str] = []
        for d in context.negative_dimensions:
            display = d.get("display_name", "Attribute")
            u = d.get("user_preference", 0.5)
            g = d.get("game_feature", 0.5)
            if g > u:
                potential_mismatch.append(f"Contains higher {display} than your usual preference ({g * 100:.0f}% vs your {u * 100:.0f}%).")
            else:
                potential_mismatch.append(f"Features less {display} than your ideal target.")

        return AIExplanationPayload(
            summary=summary,
            why_match=why_match,
            potential_mismatch=potential_mismatch,
            spoiler_free=True,
            model_used="deterministic-mock-v1",
            cached=False,
        )
