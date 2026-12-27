# GameMatch AI — Architecture & Component Boundaries

This document defines the architectural boundaries, layer separation, and non-negotiable design principles of the GameMatch AI SaaS platform.

---

## 1. The Prime Principle

```
RECOMMENDATION DECISION ≠ AI EXPLANATION
```

The deterministic recommendation engine is the sole source of truth for:
- Recommendation candidates
- Match score calculations ($0 - 100\%$)
- Statistical confidence ($0.0 - 1.0$)
- Dimension rankings, pros, and cons
- Business rule filtering and catalogue diversity

The AI/LLM layer is **strictly downstream**. It receives already-computed structured decisions and generates plain-English narratives.

---

## 2. Monorepo Layer Architecture

```
gamematch-ai/
├── frontend/             # Next.js 15 App Router, React 19, TypeScript, TailwindCSS
│   ├── app/              # Page routes (/dashboard, /games, /compare, /profile, /onboarding)
│   ├── components/       # Reusable UI widgets (ScoreBadge, DimensionRadar, GameCard, StarRating)
│   └── lib/              # API client, Auth Context, TypeScript interfaces
│
├── backend/
│   ├── app/
│   │   ├── api/          # HTTP Routing ONLY (No business logic, no SQL)
│   │   ├── services/     # Business logic orchestration & transactions
│   │   ├── repositories/ # Database persistence ONLY (SQLAlchemy)
│   │   ├── models/       # ORM Data models with UUID PKs & timestamps
│   │   ├── schemas/      # Pydantic request/response/validation schemas
│   │   ├── recommendation/# PURE DETERMINISTIC MATH ENGINE (No DB, No HTTP, No LLM)
│   │   ├── ai/           # Strictly isolated LLM provider and fallback synthesis
│   │   ├── middleware/   # Request IDs, JWT Auth, CORS, Centralized Error Handling
│   │   ├── config/       # Centralized Settings & 11-D Vector Constants
│   │   └── seed/         # Rich Catalog dataset & divergent test personas
│   └── tests/            # Unit, Golden Dataset, Property, Resilience, Integration
│
├── docker/
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 3. Strict Backend Separation Rules

1. **`api/` Layer**:
   - Handles HTTP requests, parameter extraction, and status codes.
   - Delegates immediately to Services.
   - Zero SQL statements, zero direct vector calculation.
2. **`services/` Layer**:
   - Manages business workflow orchestration and database transactions.
   - Invokes pure deterministic algorithms in `recommendation/`.
   - Delegates explanation requests to `ai/`.
3. **`recommendation/` Layer**:
   - **100% PURE MATHEMATICAL FUNCTIONS**.
   - Zero database calls, zero HTTP calls, zero Redis calls, zero LLM calls, zero random state.
   - Fully reproducible, fast, and testable without external infrastructure.
4. **`ai/` Layer**:
   - Receives only structured summary inputs (`AIExplanationContext`).
   - Uses OpenAI-compatible endpoints with strict system prompts asserting score immutability.
   - Validates responses via Pydantic; guarantees smooth fallback to deterministic synthesis on timeout/error.
