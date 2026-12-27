# GameMatch AI

A game recommender where **the maths decides and the AI only explains**.

[![tests](https://github.com/AdamBentahar/GameMatch-AI/actions/workflows/tests.yml/badge.svg)](https://github.com/AdamBentahar/GameMatch-AI/actions/workflows/tests.yml)

![Personal feed with match scores and taste profile](docs/images/dashboard.png)

## The idea

Ask a chatbot for a game and you get a different answer each time, with no way to check it. Here, a deterministic engine computes every score. The language model receives the finished result and puts it into words. It cannot choose, rank or change a score, and a [test](backend/app/tests/test_ai_resilience.py) enforces that.

```mermaid
flowchart LR
    R[Your ratings] --> U[Taste vector<br/>11 dimensions]
    G[Games] --> S[Weighted<br/>cosine similarity]
    U --> S
    S --> C[Confidence score]
    C --> B[Rules: owned, platform,<br/>rating, diversity]
    B --> O[Ranked games]
    O -.-> L[LLM explains<br/>the result]
```

The 11 dimensions include combat, story, exploration, difficulty, pacing and session length. Recent ratings count more, and the confidence score says how much evidence is behind a match. The formulas are in the [engine specification](docs/recommendation-engine.md).

![Taste profile](docs/images/taste-profile.png)

## Run it

```bash
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r backend/requirements.txt
export PYTHONPATH=backend                            # PowerShell: $env:PYTHONPATH="backend"
python backend/app/seed/seed_db.py
uvicorn app.main:app --app-dir backend --port 8000
```

```bash
cd frontend && npm install && npm run dev            # http://localhost:3000
```

The login page offers three demo players with opposite tastes, so you can compare their feeds. No API key is needed: without one, explanations come from templates.

## Tests

`83 passed, 4 skipped` (27 December 2026). They cover the vector maths, confidence, business rules, a golden dataset and the API. The skipped tests need the full Steam catalogue, which is too large to store here; `scripts/import_full_catalogue.py` builds it.

## Stack

FastAPI, SQLAlchemy, SQLite or PostgreSQL, Next.js 15, TypeScript, Tailwind.

More: [architecture](docs/architecture.md) · [API](docs/api.md) · [AI layer](docs/ai-layer.md) · [database](docs/database.md)

## Limits

- The repository ships with 20 hand-described games. Recommendation quality has not been measured with real users.
- An earlier React prototype is kept on the [`react-prototype`](https://github.com/AdamBentahar/GameMatch-AI/tree/react-prototype) branch.

---
Built by [Adam Bentahar](https://github.com/AdamBentahar), industrial engineering student at ESITH, with AI coding tools.
