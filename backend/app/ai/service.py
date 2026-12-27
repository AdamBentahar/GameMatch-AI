"""
AIService Orchestrator.
Manages semantic caching, provider dispatching, strict Pydantic validation, and guaranteed deterministic fallback.
"""

import logging
import hashlib
from typing import Dict, Optional, Any
from app.ai.provider import AIProvider
from app.ai.mock_provider import MockAIProvider
from app.ai.openai_provider import OpenAIProvider
from app.config.settings import settings
from app.schemas.ai import AIExplanationContext, AIExplanationPayload

logger = logging.getLogger(__name__)


class AIService:
    def __init__(self, provider: Optional[AIProvider] = None):
        self._provider = provider or self._init_default_provider()
        self._fallback_provider = MockAIProvider()
        self._cache: Dict[str, AIExplanationPayload] = {}

    def _init_default_provider(self) -> AIProvider:
        if settings.AI_PROVIDER == "openai" and settings.OPENAI_API_KEY:
            return OpenAIProvider(
                api_key=settings.OPENAI_API_KEY,
                api_base=settings.OPENAI_API_BASE or "https://api.openai.com/v1",
                model=settings.AI_MODEL,
            )
        return MockAIProvider()

    def generate_cache_key(
        self,
        game_id: str,
        score: float,
        vector_version: str,
        tone: str = "balanced",
        include_spoilers: bool = False,
    ) -> str:
        """
        Generates semantic cache key based on decision parameters, not request ID.
        """
        # Bucket score into 5-point bins so minor score fluctuations share cached insight
        score_bucket = int(score // 5) * 5
        raw_key = f"exp:{game_id}:{score_bucket}:{vector_version}:{tone}:{include_spoilers}"
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:32]

    async def get_explanation(
        self,
        context: AIExplanationContext,
        game_id: str,
        vector_version: str = "1.0.0",
    ) -> AIExplanationPayload:
        """
        Retrieves or generates an explanation.
        Guarantees non-failure by gracefully falling back to deterministic synthesis.
        """
        cache_key = self.generate_cache_key(
            game_id=game_id,
            score=context.final_score,
            vector_version=vector_version,
            tone=context.tone_preference,
            include_spoilers=context.include_spoilers,
        )

        # 1. Check in-memory semantic cache
        if cache_key in self._cache:
            cached_item = self._cache[cache_key].model_copy()
            cached_item.cached = True
            return cached_item

        # 2. Attempt primary AI provider execution
        try:
            explanation = await self._provider.generate_explanation(context)
            # Validate output adheres to schema
            if not isinstance(explanation, AIExplanationPayload):
                explanation = AIExplanationPayload.model_validate(explanation)

            self._cache[cache_key] = explanation
            return explanation

        except Exception as ex:
            logger.warning(
                f"Primary AI provider failed: {ex}. Engaging deterministic fallback explanation."
            )
            # 3. Guaranteed Fallback to deterministic provider
            fallback_explanation = await self._fallback_provider.generate_explanation(context)
            self._cache[cache_key] = fallback_explanation
            return fallback_explanation


# Singleton instance
ai_service = AIService()
