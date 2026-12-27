# GameMatch AI — Database Architecture & ERD

---

## 1. Database Schema Overview

```
 +-----------------------------------------------------------------------------------+
 |                                   users                                           |
 |-----------------------------------------------------------------------------------|
 | id: UUID PK                                                                       |
 | email: VARCHAR UNIQUE                                                             |
 | password_hash: VARCHAR                                                            |
 | display_name: VARCHAR                                                             |
 | subscription_tier: VARCHAR ('free', 'pro')                                        |
 | preference_vector: JSONB { "combat_depth": 0.88, ... }                            |
 | custom_dimension_weights: JSONB { "combat_depth": 1.2, ... }                      |
 | onboarding_completed: BOOLEAN                                                     |
 | created_at: TIMESTAMPTZ                                                           |
 | updated_at: TIMESTAMPTZ                                                           |
 +-------------------------+-----------------------------------+---------------------+
                           |                                   |
              1-to-Many    |                      1-to-Many    |
                           v                                   v
 +----------------------------------+       +----------------------------------------+
 |          user_ratings            |       |         recommendation_history         |
 |----------------------------------|       |----------------------------------------|
 | id: UUID PK                      |       | id: UUID PK                            |
 | user_id: UUID FK -> users.id     |       | user_id: UUID FK -> users.id           |
 | game_id: UUID FK -> games.id     |       | game_id: UUID FK -> games.id           |
 | overall_rating: FLOAT (1.0 - 5.0)|       | score: FLOAT (0.0 - 100.0)             |
 | dimension_ratings: JSONB         |       | confidence: FLOAT (0.0 - 1.0)          |
 | review_text: TEXT                |       | vector_version: VARCHAR                |
 | created_at: TIMESTAMPTZ          |       | positive_dimensions: JSONB             |
 | updated_at: TIMESTAMPTZ          |       | negative_dimensions: JSONB             |
 +------------------+---------------+       | explanation_cache_key: VARCHAR         |
                    |                       | cached_explanation: JSONB              |
                    | Many-to-1             | user_feedback: VARCHAR                 |
                    |                       | created_at: TIMESTAMPTZ                |
                    |                       +-------------------+--------------------+
                    |                                           |
                    |                                           | Many-to-1
                    v                                           v
 +-----------------------------------------------------------------------------------+
 |                                   games                                           |
 |-----------------------------------------------------------------------------------|
 | id: UUID PK                                                                       |
 | external_id: VARCHAR NULLABLE                                                     |
 | title: VARCHAR                                                                    |
 | slug: VARCHAR UNIQUE                                                              |
 | tagline: VARCHAR                                                                  |
 | description: TEXT                                                                 |
 | cover_image: VARCHAR                                                              |
 | banner_image: VARCHAR NULLABLE                                                    |
 | developer: VARCHAR                                                                |
 | publisher: VARCHAR                                                                |
 | release_date: TIMESTAMPTZ                                                         |
 | base_price: FLOAT                                                                 |
 | currency: VARCHAR ('USD')                                                         |
 | critic_score: INTEGER                                                             |
 | user_score: FLOAT                                                                 |
 | content_rating: VARCHAR ('E', 'E10+', 'T', 'M', 'AO')                             |
 | platforms: JSONB ["PC", "PS5", "Xbox Series X", "Nintendo Switch"]                |
 | genres: JSONB ["Action RPG", "Open World"]                                        |
 | tags: JSONB ["Cyberpunk", "Story Rich"]                                           |
 | feature_vector: JSONB { "combat_depth": 0.82, ... }                               |
 | game_metadata: JSONB { "archetype": "Action RPG", "hours_to_beat": 60 }          |
 | created_at: TIMESTAMPTZ                                                           |
 | updated_at: TIMESTAMPTZ                                                           |
 +-----------------------------------------------------------------------------------+
```
