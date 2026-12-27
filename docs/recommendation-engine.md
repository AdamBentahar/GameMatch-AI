# Deterministic Recommendation Engine Specification

The recommendation engine is a pure, content-based vector space mathematical model operating on an 11-dimensional normalized space $[0.0, 1.0]^{11}$.

---

## 1. The 11 Core Vector Dimensions

| Dimension Key | Display Name | Low Label (0.0) | High Label (1.0) | Default Weight |
| :--- | :--- | :--- | :--- | :--- |
| `combat_depth` | Combat Depth | Relaxed / Non-Combat | Complex / Tactical | 1.0 |
| `narrative_depth` | Narrative & Story | Minimal Story / Pure Play | Deep Narrative & Lore | 1.2 |
| `exploration_freedom` | Exploration Freedom | Linear / Structured | Open World / Emergent | 1.1 |
| `challenge_difficulty` | Challenge & Difficulty | Casual / Accessible | Hardcore / Unforgiving | 1.0 |
| `progression_crafting` | Progression & Crafting | Static Abilities / Action | Deep RPG & Crafting | 1.0 |
| `multiplayer_social` | Multiplayer & Social | Pure Single-Player | Competitive / Co-op MMO | 1.0 |
| `horror_tolerance` | Horror & Tension | Wholesome / Light | Intense Horror & Dread | 0.9 |
| `pacing` | Pacing & Flow | Deliberate / Methodical | Fast-Paced / High Adrenaline | 0.9 |
| `session_length` | Session Length | Bite-Sized / Quick Rounds | Epic 80h+ Campaigns | 0.8 |
| `replayability` | Replayability & Variety | One-and-Done Journey | Endless Roguelike / Sandbox | 0.9 |
| `art_style_affinity` | Art Style & Immersion | Stylized / Retro / Cozy | Photorealistic / Cinematic | 0.8 |

---

## 2. 7-Stage Pipeline

```mermaid
graph TD
    A[Stage 1: User Ratings Ingestion] --> B[Stage 2: Preference Vector Builder]
    B --> C[Stage 3: Game Feature Vectors]
    C --> D[Stage 4: Weighted Cosine Similarity]
    D --> E[Stage 5: Multi-Factor Confidence Scoring]
    E --> F[Stage 6: Business Rules & Diversity]
    F --> G[Stage 7: Deterministic Output & Explainability]
```

### Stage 2: User Preference Vector Builder
Given user ratings $R = \{(g_k, r_k, t_k)\}_{k=1}^N$ with rating $r_k \in [1.0, 5.0]$:
1. **Neutral Baseline Anchor**: Starts at $\vec{v}_0 = [0.5, \dots, 0.5]$ with prior weight $w_0 = 1.0$.
2. **Rating Delta**: $\Delta r_k = \frac{r_k - 3.0}{2.0} \in [-1.0, +1.0]$.
3. **Recency Decay**: $w_t(t_k) = \max\left(0.25, \left(\frac{1}{2}\right)^{\Delta t / 180}\right)$.
4. **Dimension Accumulation**:
   - If $\Delta r_k > 0$, pulls preference toward game feature: $\vec{u}_i \leftarrow \vec{u}_i + w \cdot \text{clip}(0.5 + 1.5 \Delta r_k (g_{ik} - 0.5))$.
   - If $\Delta r_k < 0$, pushes away from game feature: $\vec{u}_i \leftarrow \vec{u}_i + w \cdot \text{clip}(0.5 - 1.5 |\Delta r_k| (g_{ik} - 0.5))$.

### Stage 4: Similarity Computation & Calibration
1. **Weighted Cosine Similarity**:
   $$\text{sim}(\vec{u}, \vec{g}) = \frac{\sum_i W_i u_i g_i}{\sqrt{\sum_i W_i u_i^2} \cdot \sqrt{\sum_i W_i g_i^2}}$$
2. **Dimension Mismatch Penalty**: Penalizes large divergences ($|u_i - g_i| > 0.4$) quadratically on high-weight dimensions.
3. **Calibrated Score Mapping**: Converts cosine similarity $[0.5, 1.0]$ onto intuitive $0 - 100\%$ score scale with smooth polynomial easing.

### Stage 5: Multi-Factor Confidence Scoring
Confidence $C \in [0.10, 0.99]$ scales with:
- **Sample Size ($N$)**: $S_N = 1 - e^{-N / 3.8}$
- **Recency Distribution ($S_R$)**: $0.65 + 0.35 \times \text{avg}(w_t)$
- **Rating Consistency Variance ($S_V$)**: Evaluates preference signal strength vs pure neutral noise.

### Stage 6: Business Rules & Catalogue Diversity
- Exclude already owned / rated games.
- Filter by user-requested platforms (PC, PS5, Xbox, Switch).
- Content rating maturity constraints (e.g. maximum "T").
- Catalogue diversity soft-capping (limits top recommendations from being all the same primary genre).
