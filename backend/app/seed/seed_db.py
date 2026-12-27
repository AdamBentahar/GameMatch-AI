"""
Database Initialization and Seed Script.
Populates realistic catalog games and 3 distinct test personas (Story/RPG, Competitive/Tactical, Cozy/Casual).
"""

import asyncio
from datetime import datetime, timezone
from sqlalchemy import select
from app.models.base import Base, engine, AsyncSessionLocal
from app.models.user import User
from app.models.game import Game
from app.models.game_knowledge import GameKnowledge
from app.models.rating import UserRating
from app.seed.games_catalog import GAMES_CATALOG
from app.seed.knowledge_catalog import KNOWLEDGE_ENTRIES, SEMANTIC_PROFILES
from app.services.rating_service import RatingService
from app.utils.security import hash_password


TEST_USERS = [
    {
        "id": "user-story-001",
        "email": "storylover@gamematch.ai",
        "password": "password123",
        "display_name": "Elena (Story & RPG Enthusiast)",
        "ratings": [
            {"game_id": "game-bg3-0001", "rating": 5.0, "dim_ratings": {"narrative_depth": 5.0, "combat_depth": 4.5}},
            {"game_id": "game-witcher3-0002", "rating": 5.0, "dim_ratings": {"narrative_depth": 5.0, "exploration_freedom": 5.0}},
            {"game_id": "game-disco-0004", "rating": 5.0, "dim_ratings": {"narrative_depth": 5.0}},
            {"game_id": "game-cp2077-0003", "rating": 4.5, "dim_ratings": {"narrative_depth": 4.5}},
            {"game_id": "game-apex-0011", "rating": 1.5, "dim_ratings": {"multiplayer_social": 1.5}},
        ],
    },
    {
        "id": "user-competitive-002",
        "email": "hardcore@gamematch.ai",
        "password": "password123",
        "display_name": "Marcus (Hardcore Competitor)",
        "ratings": [
            {"game_id": "game-apex-0011", "rating": 5.0, "dim_ratings": {"combat_depth": 5.0, "pacing": 5.0}},
            {"game_id": "game-sf6-0012", "rating": 5.0, "dim_ratings": {"combat_depth": 5.0, "challenge_difficulty": 5.0}},
            {"game_id": "game-doometernal-0015", "rating": 5.0, "dim_ratings": {"pacing": 5.0, "combat_depth": 5.0}},
            {"game_id": "game-eldenring-0005", "rating": 4.5, "dim_ratings": {"challenge_difficulty": 5.0}},
            {"game_id": "game-stardew-0009", "rating": 1.0, "dim_ratings": {"challenge_difficulty": 1.0}},
        ],
    },
    {
        "id": "user-cozy-003",
        "email": "cozygamer@gamematch.ai",
        "password": "password123",
        "display_name": "Chloe (Cozy & Casual Gamer)",
        "ratings": [
            {"game_id": "game-stardew-0009", "rating": 5.0, "dim_ratings": {"progression_crafting": 5.0, "horror_tolerance": 1.0}},
            {"game_id": "game-davediver-0010", "rating": 5.0, "dim_ratings": {"exploration_freedom": 4.0}},
            {"game_id": "game-outerwilds-0006", "rating": 4.5, "dim_ratings": {"exploration_freedom": 5.0}},
            {"game_id": "game-doometernal-0015", "rating": 1.0, "dim_ratings": {"horror_tolerance": 1.0, "challenge_difficulty": 1.0}},
            {"game_id": "game-re4-0013", "rating": 1.0, "dim_ratings": {"horror_tolerance": 1.0}},
        ],
    },
]


async def seed_database():
    print("Connecting to database and creating tables...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        from sqlalchemy import text
        game_cols = [
            ("ingestion_status", "VARCHAR(50) DEFAULT 'ready'"),
            ("original_title", "VARCHAR(255)"),
            ("short_description", "TEXT"),
            ("storyline", "TEXT"),
            ("subgenres", "JSON DEFAULT '[]'"),
            ("gameplay_modes", "JSON DEFAULT '[]'"),
            ("player_count", "VARCHAR(50)"),
            ("game_engine", "VARCHAR(100)"),
            ("franchises", "JSON DEFAULT '[]'"),
            ("series", "JSON DEFAULT '[]'"),
            ("categories", "JSON DEFAULT '[]'"),
            ("website", "VARCHAR(500)"),
            ("store_links", "JSON DEFAULT '{}'"),
            ("popularity_score", "FLOAT DEFAULT 0.0"),
            ("playtime_main_hours", "FLOAT"),
            ("playtime_completionist_hours", "FLOAT"),
            ("metadata_completeness", "FLOAT DEFAULT 0.0"),
            ("media_completeness", "FLOAT DEFAULT 0.0"),
            ("feature_completeness", "FLOAT DEFAULT 0.0"),
            ("quality_score", "FLOAT DEFAULT 0.0"),
            ("enrichment_priority", "INTEGER DEFAULT 0"),
            ("last_enriched_at", "DATETIME"),
            ("semantic_profile", "JSON DEFAULT '{}'"),
            ("game_features", "JSON DEFAULT '{}'"),
        ]
        for col, col_type in game_cols:
            try:
                await conn.execute(text(f"ALTER TABLE games ADD COLUMN {col} {col_type}"))
            except Exception:
                pass

        user_cols = [
            ("positive_taste_vector", "JSON"),
            ("negative_taste_vector", "JSON"),
            ("dimension_confidence", "JSON"),
            ("taste_quiz_answers", "JSON"),
            ("avatar_url", "VARCHAR(500)"),
            ("last_login_at", "DATETIME"),
            ("multi_layer_profile", "JSON DEFAULT '{}'"),
            ("session_preferences", "JSON DEFAULT '{}'"),
            ("taste_evidence", "JSON DEFAULT '[]'"),
        ]
        for col, col_type in user_cols:
            try:
                await conn.execute(text(f"ALTER TABLE users ADD COLUMN {col} {col_type}"))
            except Exception:
                pass

        convo_cols = [
            ("active_game_id", "VARCHAR(36)"),
            ("spoiler_preference", "VARCHAR(20) DEFAULT 'no_spoilers'"),
            ("session_intent", "JSON DEFAULT '{}'"),
        ]
        for col, col_type in convo_cols:
            try:
                await conn.execute(text(f"ALTER TABLE chat_conversations ADD COLUMN {col} {col_type}"))
            except Exception:
                pass

    async with AsyncSessionLocal() as session:

        # 1. Seed Games & Media
        print(f"Seeding {len(GAMES_CATALOG)} catalog games and media galleries...")
        from app.models.media import GameMedia
        from app.schemas.media import NormalizedMediaItem
        from app.repositories.media_repo import MediaRepository

        media_repo = MediaRepository(session)

        for g_data in GAMES_CATALOG:
            stmt = select(Game).where(
                (Game.id == g_data["id"]) | 
                (Game.slug == g_data["slug"]) | 
                (Game.external_id == g_data.get("external_id"))
            )
            res = await session.execute(stmt)
            existing = res.scalars().first()


            release_dt = None
            if g_data.get("release_date"):
                release_dt = datetime.fromisoformat(g_data["release_date"].replace("Z", "+00:00"))

            if not existing:
                game = Game(
                    id=g_data["id"],
                    external_id=g_data.get("external_id"),
                    title=g_data["title"],
                    slug=g_data["slug"],
                    tagline=g_data.get("tagline"),
                    description=g_data["description"],
                    cover_image=g_data["cover_image"],
                    banner_image=g_data.get("banner_image"),
                    developer=g_data.get("developer"),
                    publisher=g_data.get("publisher"),
                    release_date=release_dt,
                    base_price=g_data.get("base_price", 0.0),
                    currency="USD",
                    critic_score=g_data.get("critic_score"),
                    user_score=g_data.get("user_score"),
                    content_rating=g_data.get("content_rating", "T"),
                    platforms=g_data.get("platforms", []),
                    genres=g_data.get("genres", []),
                    tags=g_data.get("tags", []),
                    feature_vector=g_data["feature_vector"],
                    game_metadata=g_data.get("game_metadata", {}),
                    semantic_profile=SEMANTIC_PROFILES.get(g_data["id"], {}),
                    ingestion_status="ready",
                )
                session.add(game)
                await session.flush()
                game_id = game.id
            else:
                existing.external_id = g_data.get("external_id")
                existing.title = g_data["title"]
                existing.cover_image = g_data["cover_image"]
                existing.banner_image = g_data.get("banner_image")
                existing.critic_score = g_data.get("critic_score") or existing.critic_score
                existing.platforms = g_data.get("platforms") or existing.platforms
                existing.genres = g_data.get("genres") or existing.genres
                existing.tags = g_data.get("tags") or existing.tags
                existing.feature_vector = g_data["feature_vector"]
                existing.game_metadata = g_data.get("game_metadata", {})
                if g_data["id"] in SEMANTIC_PROFILES:
                    existing.semantic_profile = SEMANTIC_PROFILES[g_data["id"]]
                existing.ingestion_status = "ready"
                game_id = existing.id


            # Seed External Identity Link
            if g_data.get("external_id"):
                from app.models.ingestion import GameExternalId
                stmt_ext = select(GameExternalId).where(
                    GameExternalId.game_id == game_id,
                    GameExternalId.provider == "steam"
                )
                res_ext = await session.execute(stmt_ext)
                if not res_ext.scalars().first():
                    ext_link = GameExternalId(
                        game_id=game_id,
                        provider="steam",
                        external_id=g_data["external_id"],
                        external_url=f"https://store.steampowered.com/app/{g_data['external_id']}",
                        last_synced_at=datetime.now(timezone.utc),
                    )
                    session.add(ext_link)

            # Seed Media Gallery
            media_items_to_add: List[NormalizedMediaItem] = []

            # 1. Primary Cover
            if g_data.get("cover_image"):
                media_items_to_add.append(
                    NormalizedMediaItem(
                        media_type="cover",
                        url=g_data["cover_image"],
                        thumbnail_url=g_data["cover_image"],
                        provider="steam",
                        is_primary=True,
                        sort_order=0,
                    )
                )

            # 2. Background Hero Banner
            if g_data.get("banner_image"):
                media_items_to_add.append(
                    NormalizedMediaItem(
                        media_type="background",
                        url=g_data["banner_image"],
                        thumbnail_url=g_data["banner_image"],
                        provider="steam",
                        is_primary=False,
                        sort_order=0,
                    )
                )

            # 3. Screenshots
            screenshots_list = g_data.get("game_metadata", {}).get("screenshots", [])
            for s_idx, s_url in enumerate(screenshots_list):
                media_items_to_add.append(
                    NormalizedMediaItem(
                        media_type="screenshot",
                        url=s_url,
                        thumbnail_url=s_url,
                        width=1920,
                        height=1080,
                        provider="steam",
                        is_primary=False,
                        sort_order=s_idx + 1,
                    )
                )

            if media_items_to_add:
                await media_repo.batch_upsert_media(game_id, media_items_to_add)

        # Seed Game Knowledge Entries
        print(f"Seeding {len(KNOWLEDGE_ENTRIES)} structured game knowledge entries...")
        for k_data in KNOWLEDGE_ENTRIES:
            stmt_k = select(GameKnowledge).where(
                GameKnowledge.game_id == k_data["game_id"],
                GameKnowledge.category == k_data["category"],
                GameKnowledge.key == k_data["key"],
            )
            res_k = await session.execute(stmt_k)
            existing_k = res_k.scalars().first()
            if not existing_k:
                gk = GameKnowledge(
                    game_id=k_data["game_id"],
                    category=k_data["category"],
                    key=k_data["key"],
                    value=k_data["value"],
                    confidence=k_data.get("confidence", 1.0),
                    source="curated_expert",
                    spoiler_level=k_data.get("spoiler_level", "none"),
                    summary=k_data.get("summary"),
                )
                session.add(gk)
            else:
                existing_k.value = k_data["value"]
                existing_k.confidence = k_data.get("confidence", 1.0)
                existing_k.spoiler_level = k_data.get("spoiler_level", "none")
                existing_k.summary = k_data.get("summary")

        await session.commit()
        print("Games, media galleries, and structured knowledge seeded successfully.")


        # 2. Seed Test Users and Ratings
        print("Seeding test users and calibration ratings...")
        for u_data in TEST_USERS:
            stmt = select(User).where(User.email == u_data["email"])
            res = await session.execute(stmt)
            existing_user = res.scalars().first()

            if not existing_user:
                user = User(
                    id=u_data["id"],
                    email=u_data["email"],
                    password_hash=hash_password(u_data["password"]),
                    display_name=u_data["display_name"],
                    subscription_tier="pro",
                    onboarding_completed=True,
                )
                session.add(user)
                await session.flush()
                user_id = user.id
            else:
                user_id = existing_user.id

            # Seed Ratings
            for r_data in u_data["ratings"]:
                stmt = select(UserRating).where(
                    UserRating.user_id == user_id,
                    UserRating.game_id == r_data["game_id"]
                )
                r_res = await session.execute(stmt)
                if not r_res.scalars().first():
                    r = UserRating(
                        user_id=user_id,
                        game_id=r_data["game_id"],
                        overall_rating=r_data["rating"],
                        dimension_ratings=r_data.get("dim_ratings"),
                    )
                    session.add(r)

            await session.commit()

            # Recompute preference vectors for seeded users
            rating_service = RatingService(session)
            vector = await rating_service.recompute_user_preference_vector(user_id)
            print(f"Computed preference vector for {u_data['email']}: Narrative={vector.get('narrative_depth')}, Combat={vector.get('combat_depth')}, Horror={vector.get('horror_tolerance')}")

        print("Database seeding completed successfully!")


if __name__ == "__main__":
    asyncio.run(seed_database())
