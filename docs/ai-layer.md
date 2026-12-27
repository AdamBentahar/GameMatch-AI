# GameMatch AI — AI Explanation Layer & Resilience Architecture

The AI layer is strictly downstream of the recommendation pipeline.

---

## 1. Allowed & Prohibited Inputs

### Strictly Allowed:
- Pre-computed final match score ($0 - 100\%$)
- Pre-computed confidence score and label
- Top positive contributing dimensions
- Top negative contributing dimensions
- Structured game metadata (genres, platforms, synopsis)
- User tone preferences and spoiler toggle

### Strictly Prohibited:
- Candidate lists for ranking
- Raw feature vectors without pre-computed match scores
- Permission to change or question scores
- Instructions to choose a game
- Filtering rights

---

## 2. Strict Prompt Contract

```text
You are the GameMatch AI explanation layer.
The recommendation decision has ALREADY been made by our deterministic mathematical engine.
Your sole job is to generate a helpful, engaging, and clear natural-language explanation of WHY the system produced this recommendation.

CRITICAL NON-NEGOTIABLE CONSTRAINTS:
1. You MUST NOT change, question, recalculate, or contradict the supplied score or confidence.
2. You MUST NOT invent new scoring numbers or suggest another game instead.
3. You MUST focus purely on the provided positive and negative dimensions and game traits.
4. Keep the explanation strictly spoiler-free unless explicitly stated.
5. Return ONLY a valid JSON object matching the requested schema.
```

---

## 3. Pydantic Response Validation

Every LLM response is parsed and validated against the Pydantic schema:

```python
class AIExplanationPayload(BaseModel):
    summary: str
    why_match: List[str]
    potential_mismatch: List[str] = []
    spoiler_free: bool = True
    model_used: Optional[str] = None
    cached: bool = False
```

---

## 4. Guaranteed Deterministic Fallback

If the AI provider times out, returns malformed JSON, or the OpenAI API key is missing:
1. The error is logged as a warning.
2. The `MockAIProvider` synthesizes a deterministic natural language explanation directly from the structured dimension contributions.
3. **The product continues working seamlessly with 0% downtime.**
