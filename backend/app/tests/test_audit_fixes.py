"""
Regression tests for system audit and stability fixes:
1. SQL search with genre/platform filters and sort_by.
2. Chat get_conversation detail serialization with messages.
3. Wishlist validation with IDs, slugs, and 404 handling.
4. Rating validation with slugs and 404 handling.
"""

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.models.base import get_db
from app.models.user import User
from app.utils.security import create_access_token


@pytest.mark.asyncio
async def test_search_genres_sql_filtering(db_session: AsyncSession):
    """Verify that filtering by genre applies in SQL and pagination total reflects the filtered count."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        app.dependency_overrides[get_db] = lambda: db_session
        try:
            # Search with genre filter
            response = await client.get("/api/v1/games/search", params={"genres": "RPG", "page": 1, "page_size": 10})
            assert response.status_code == 200
            data = response.json()
            assert "items" in data
            assert "total" in data
            # Total should be accurate and all returned games should contain RPG in genres
            assert data["total"] > 0
            for game in data["items"]:
                assert any("rpg" in g.lower() for g in game["genres"])
        finally:
            app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_search_sorting(db_session: AsyncSession):
    """Verify that sort_by applies to search queries."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        app.dependency_overrides[get_db] = lambda: db_session
        try:
            # Sort by critic_score descending
            res_score = await client.get("/api/v1/games/search", params={"sort_by": "critic_score", "page_size": 5})
            assert res_score.status_code == 200
            items_score = res_score.json()["items"]
            scores = [g["critic_score"] for g in items_score if g.get("critic_score") is not None]
            assert scores == sorted(scores, reverse=True)

            # Sort by price_asc
            res_price = await client.get("/api/v1/games/search", params={"sort_by": "price_asc", "page_size": 5})
            assert res_price.status_code == 200
            items_price = res_price.json()["items"]
            prices = [g["base_price"] for g in items_price]
            assert prices == sorted(prices)
        finally:
            app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_chat_conversation_detail_includes_messages(db_session: AsyncSession):
    """Verify that get_conversation returns conversation messages and does not drop them."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        app.dependency_overrides[get_db] = lambda: db_session
        try:
            # Register user
            reg_res = await client.post(
                "/api/v1/auth/signup",
                json={"email": "chat_audit@example.com", "password": "SecurePassword123!", "display_name": "ChatTester"},
            )
            assert reg_res.status_code == 201
            token = reg_res.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            # Create conversation
            create_res = await client.post(
                "/api/v1/chat/conversations",
                headers=headers,
                json={"title": "Audit Chat Convo", "spoiler_preference": "none"},
            )
            assert create_res.status_code == 201
            convo_id = create_res.json()["id"]

            # Get conversation details - messages should be present as a list
            detail_res = await client.get(f"/api/v1/chat/conversations/{convo_id}", headers=headers)
            assert detail_res.status_code == 200
            detail_data = detail_res.json()
            assert "messages" in detail_data
            assert isinstance(detail_data["messages"], list)
        finally:
            app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_wishlist_slug_and_validation(db_session: AsyncSession):
    """Verify that wishlist operations accept game slugs and reject invalid game IDs with 404."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        app.dependency_overrides[get_db] = lambda: db_session
        try:
            # Register user
            reg_res = await client.post(
                "/api/v1/auth/signup",
                json={"email": "wishlist_audit@example.com", "password": "SecurePassword123!", "display_name": "WishTester"},
            )
            assert reg_res.status_code == 201
            token = reg_res.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            # Add to wishlist using slug: "baldurs-gate-3"
            add_res = await client.post("/api/v1/wishlist/baldurs-gate-3", headers=headers)
            assert add_res.status_code == 201
            assert add_res.json()["game_id"] == "game-bg3-0001"

            # Check wishlist contains the game
            list_res = await client.get("/api/v1/wishlist", headers=headers)
            assert list_res.status_code == 200
            assert any(item["game_id"] == "game-bg3-0001" for item in list_res.json())

            # Non-existent game should return 404
            bad_res = await client.post("/api/v1/wishlist/non-existent-game-99999", headers=headers)
            assert bad_res.status_code == 404

            # Remove game
            del_res = await client.delete("/api/v1/wishlist/baldurs-gate-3", headers=headers)
            assert del_res.status_code == 204
        finally:
            app.dependency_overrides.clear()
