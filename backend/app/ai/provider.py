"""
Abstract AI Provider Interface.
"""

from abc import ABC, abstractmethod
from app.schemas.ai import AIExplanationContext, AIExplanationPayload


class AIProvider(ABC):
    @abstractmethod
    async def generate_explanation(self, context: AIExplanationContext) -> AIExplanationPayload:
        """
        Generates a natural-language explanation for a pre-computed recommendation.
        Must NEVER recalculate or alter score/ranking.
        """
        pass
