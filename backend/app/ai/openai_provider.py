"""
OpenAI-Compatible LLM Explanation Provider.
Strictly constrained to generate natural language explanations for pre-computed recommendations.
"""

import json
import logging
import httpx
from app.ai.provider import AIProvider
from app.config.settings import settings
from app.schemas.ai import AIExplanationContext, AIExplanationPayload

logger = logging.getLogger(__name__)


SYSTEM_PROMPT = """You are the GameMatch AI explanation layer.
The recommendation decision has ALREADY been made by our deterministic mathematical engine.
Your sole job is to generate a helpful, engaging, and clear natural-language explanation of WHY the system produced this recommendation.

CRITICAL NON-NEGOTIABLE CONSTRAINTS:
1. You MUST NOT change, question, recalculate, or contradict the supplied score or confidence.
2. You MUST NOT invent new scoring numbers or suggest another game instead.
3. You MUST focus purely on the provided positive and negative dimensions and game traits.
4. Keep the explanation strictly spoiler-free unless explicitly stated.
5. Return ONLY a valid JSON object matching the requested schema.

Schema:
{
    "summary": "1-2 engaging sentences explaining the recommendation context and match score.",
    "why_match": ["bullet 1 explaining primary strength alignment", "bullet 2 explaining secondary alignment"],
    "potential_mismatch": ["bullet 1 explaining potential friction or caveat (if any, else empty)"],
    "spoiler_free": true
}
"""


class OpenAIProvider(AIProvider):
    def __init__(self, api_key: str, api_base: str = "https://api.openai.com/v1", model: str = "gpt-4o-mini"):
        self.api_key = api_key
        self.api_base = api_base.rstrip("/")
        self.model = model

    async def generate_explanation(self, context: AIExplanationContext) -> AIExplanationPayload:
        pos_list = [
            f"{d.get('display_name')}: User affinity {d.get('user_preference', 0.5):.2f}, Game feature {d.get('game_feature', 0.5):.2f}"
            for d in context.positive_dimensions
        ]
        neg_list = [
            f"{d.get('display_name')}: User affinity {d.get('user_preference', 0.5):.2f}, Game feature {d.get('game_feature', 0.5):.2f}"
            for d in context.negative_dimensions
        ]

        user_content = f"""Game: {context.game_title}
Genres: {', '.join(context.game_genres)}
Platforms: {', '.join(context.game_platforms)}
Synopsis: {context.game_description[:300]}...

Pre-computed Deterministic Decision:
- Match Score: {context.final_score}%
- Confidence: {context.confidence_label} ({context.confidence})
- Top Positive Alignments: {'; '.join(pos_list) if pos_list else 'Balanced fit'}
- Potential Mismatch / Friction: {'; '.join(neg_list) if neg_list else 'None noted'}
- User Tone Preference: {context.tone_preference}
- Spoilers Allowed: {context.include_spoilers}

Explain this {context.final_score}% match to the user."""

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            "response_format": {"type": "json_object"},
            "temperature": settings.AI_TEMPERATURE,
        }

        async with httpx.AsyncClient(timeout=settings.AI_TIMEOUT_SECONDS) as client:
            response = await client.post(
                f"{self.api_base}/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            raw_text = data["choices"][0]["message"]["content"]

            parsed = json.loads(raw_text)
            return AIExplanationPayload(
                summary=parsed["summary"],
                why_match=parsed.get("why_match", []),
                potential_mismatch=parsed.get("potential_mismatch", []),
                spoiler_free=parsed.get("spoiler_free", True),
                model_used=self.model,
                cached=False,
            )
