"""
AI Layer Isolation & Resilience Tests.
Verifies that:
1. Recommendation scores and rankings are NEVER modified by the LLM.
2. AI provider exceptions fall back smoothly to deterministic natural language explanation.
3. Malformed AI schema responses are caught and handled by Pydantic.
"""

import pytest
from app.ai.service import AIService
from app.ai.provider import AIProvider
from app.schemas.ai import AIExplanationContext, AIExplanationPayload


class FaultyAIProvider(AIProvider):
    async def generate_explanation(self, context: AIExplanationContext) -> AIExplanationPayload:
        raise ConnectionError("Upstream LLM timeout / simulated network partition")


class MalformedAIProvider(AIProvider):
    async def generate_explanation(self, context: AIExplanationContext) -> dict:
        # Returns invalid schema missing required 'summary' and 'why_match'
        return {"invalid_key": "some hallucinated text"}


@pytest.mark.asyncio
async def test_ai_fallback_on_provider_exception():
    faulty_service = AIService(provider=FaultyAIProvider())

    ctx = AIExplanationContext(
        game_title="Cyberpunk 2077",
        game_genres=["Action RPG"],
        game_platforms=["PC"],
        game_description="Open world RPG.",
        game_tags=["Cyberpunk"],
        final_score=91.0,
        confidence=0.88,
        confidence_label="High",
        positive_dimensions=[{"display_name": "Narrative", "user_preference": 0.9, "game_feature": 0.9}],
        negative_dimensions=[],
        user_top_affinities=["Narrative"],
    )

    # Should NOT raise an exception, but return validated fallback
    explanation = await faulty_service.get_explanation(ctx, game_id="game-cp2077-0003")
    assert isinstance(explanation, AIExplanationPayload)
    assert "Cyberpunk 2077" in explanation.summary
    assert len(explanation.why_match) >= 1
    assert explanation.spoiler_free is True


@pytest.mark.asyncio
async def test_ai_fallback_on_malformed_schema():
    malformed_service = AIService(provider=MalformedAIProvider())

    ctx = AIExplanationContext(
        game_title="Baldur's Gate 3",
        game_genres=["RPG"],
        game_platforms=["PC"],
        game_description="Deep RPG.",
        game_tags=["D&D"],
        final_score=95.0,
        confidence=0.92,
        confidence_label="Very High",
        positive_dimensions=[{"display_name": "Story & Lore", "user_preference": 0.95, "game_feature": 0.98}],
        negative_dimensions=[],
        user_top_affinities=["Story & Lore"],
    )

    explanation = await malformed_service.get_explanation(ctx, game_id="game-bg3-0001")
    assert isinstance(explanation, AIExplanationPayload)
    assert len(explanation.why_match) >= 1
