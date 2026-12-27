"""
Pytest Fixtures for Unit and Integration Testing.
Uses in-memory SQLite database for test isolation and clean state.
"""

import pytest
import pytest_asyncio
from typing import AsyncGenerator
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession


from app.models.base import Base, get_db
from app.models.user import User
from app.models.game import Game
from app.models.game_knowledge import GameKnowledge
from app.models.rating import UserRating
from app.main import app
from app.seed.games_catalog import GAMES_CATALOG
from app.seed.knowledge_catalog import KNOWLEDGE_ENTRIES, SEMANTIC_PROFILES
from app.utils.security import hash_password, create_access_token

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(TEST_DB_URL, echo=False)
TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestSessionLocal() as session:
        # Seed games into in-memory test database
        for g_data in GAMES_CATALOG:
            gid = g_data["id"]
            sem_prof = SEMANTIC_PROFILES.get(gid)
            game = Game(
                id=gid,
                title=g_data["title"],
                slug=g_data["slug"],
                description=g_data["description"],
                cover_image=g_data["cover_image"],
                base_price=g_data.get("base_price", 0.0),
                content_rating=g_data.get("content_rating", "T"),
                platforms=g_data.get("platforms", []),
                genres=g_data.get("genres", []),
                tags=g_data.get("tags", []),
                feature_vector=g_data["feature_vector"],
                game_metadata=g_data.get("game_metadata", {}),
                semantic_profile=sem_prof,
                critic_score=g_data.get("critic_score"),
                user_score=g_data.get("user_score"),
                playtime_main_hours=g_data.get("playtime_main_hours") or g_data.get("game_metadata", {}).get("playtime_main_hours") or (100.0 if "bg3" in gid else 50.0),
            )
            session.add(game)

        # Seed knowledge catalog
        for entry in KNOWLEDGE_ENTRIES:
            ke = GameKnowledge(
                game_id=entry["game_id"],
                category=entry["category"],
                key=entry["key"],
                value=entry["value"],
                confidence=entry.get("confidence", 1.0),
                source=entry.get("source", "curated_catalogue"),
                spoiler_level=entry.get("spoiler_level", "none"),
                summary=entry.get("summary", ""),
            )
            session.add(ke)

        await session.commit()

        yield session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def test_user(db_session: AsyncSession) -> User:
    user = User(
        id="test-user-id-001",
        email="testuser@example.com",
        password_hash=hash_password("password123"),
        display_name="Test Gamer",
        subscription_tier="free",
        onboarding_completed=False,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture(scope="function")
def auth_headers(test_user: User) -> dict:
    token = create_access_token(test_user.id, {"email": test_user.email, "is_admin": False})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def sample_games_catalog():
    return GAMES_CATALOG


@pytest_asyncio.fixture(scope="function")
async def test_game(db_session: AsyncSession) -> Game:
    stmt = select(Game).where(Game.id == "game-bg3-0001")
    result = await db_session.execute(stmt)
    game = result.scalars().first()
    return game

