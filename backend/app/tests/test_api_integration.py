"""
API Integration Tests.
Verifies complete vertical slice:
Signup -> Login -> Onboarding Ratings -> Taste Profile -> Recommendations -> Explain -> Compare -> Wishlist
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient):
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["dimensions_count"] == 11


@pytest.mark.asyncio
async def test_auth_and_profile_flow(client: AsyncClient):
    # 1. Signup
    signup_res = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": "freshgamer@gamematch.ai",
            "password": "strongpassword123",
            "display_name": "Fresh Discoverer",
        },
    )
    assert signup_res.status_code == 201
    auth_data = signup_res.json()
    token = auth_data["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Get Me
    me_res = await client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["email"] == "freshgamer@gamematch.ai"

    # 3. Login
    login_res = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "freshgamer@gamematch.ai",
            "password": "strongpassword123",
        },
    )
    assert login_res.status_code == 200
    assert "access_token" in login_res.json()


@pytest.mark.asyncio
async def test_games_search_and_filter(client: AsyncClient):
    # Search for Cyberpunk
    res = await client.get("/api/v1/games/search?q=Cyberpunk")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 1
    assert any("Cyberpunk" in g["title"] for g in data["items"])

    # Trending games
    trend_res = await client.get("/api/v1/games/trending?limit=4")
    assert trend_res.status_code == 200
    assert len(trend_res.json()) <= 4


@pytest.mark.asyncio
async def test_ratings_and_recommendations_flow(client: AsyncClient):
    # Create user and get token
    signup = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": "rater@gamematch.ai",
            "password": "password123",
            "display_name": "Active Rater",
        },
    )
    headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}

    # Submit batch rating (Onboarding cold-start simulation)
    batch_res = await client.post(
        "/api/v1/ratings/batch",
        headers=headers,
        json={
            "ratings": [
                {"game_id": "game-bg3-0001", "overall_rating": 5.0, "dimension_ratings": {"narrative_depth": 5.0}},
                {"game_id": "game-witcher3-0002", "overall_rating": 5.0},
                {"game_id": "game-disco-0004", "overall_rating": 4.5},
            ]
        },
    )
    assert batch_res.status_code == 201
    assert len(batch_res.json()) == 3

    # Check Taste Profile
    profile_res = await client.get("/api/v1/profile/taste-profile", headers=headers)
    assert profile_res.status_code == 200
    p_data = profile_res.json()
    assert p_data["total_ratings_count"] == 3
    assert len(p_data["dimensions"]) == 11
    assert p_data["primary_archetype"] is not None

    # Get Recommendations
    rec_res = await client.get("/api/v1/recommendations?limit=5", headers=headers)
    assert rec_res.status_code == 200
    rec_data = rec_res.json()
    assert rec_data["total"] > 0
    first_rec = rec_data["items"][0]
    assert "score" in first_rec
    assert "confidence" in first_rec
    assert "positive_dimensions" in first_rec
    assert 0.0 <= first_rec["score"] <= 100.0

    # Get Explanation for top recommended game
    explain_res = await client.get(
        f"/api/v1/recommendations/{first_rec['game_id']}/explain",
        headers=headers,
    )
    assert explain_res.status_code == 200
    exp_data = explain_res.json()
    assert "explanation" in exp_data
    assert "summary" in exp_data["explanation"]
    assert len(exp_data["explanation"]["why_match"]) >= 1


@pytest.mark.asyncio
async def test_compare_and_wishlist_flow(client: AsyncClient):
    # Signup
    signup = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": "comparer@gamematch.ai",
            "password": "password123",
            "display_name": "Game Comparer",
        },
    )
    headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}

    # Compare 2 games
    compare_res = await client.post(
        "/api/v1/compare",
        headers=headers,
        json={"game_ids": ["game-bg3-0001", "game-eldenring-0005"]},
    )
    assert compare_res.status_code == 200
    c_data = compare_res.json()
    assert len(c_data["games"]) == 2
    assert "dimension_comparison" in c_data

    # Wishlist Add
    wl_add = await client.post("/api/v1/wishlist/game-bg3-0001", headers=headers)
    assert wl_add.status_code == 201

    # Wishlist Get
    wl_get = await client.get("/api/v1/wishlist", headers=headers)
    assert wl_get.status_code == 200
    assert len(wl_get.json()) >= 1

    # Wishlist Remove
    wl_del = await client.delete("/api/v1/wishlist/game-bg3-0001", headers=headers)
    assert wl_del.status_code == 204
