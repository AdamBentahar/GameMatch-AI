"""
Phase 3 Tests: Google Authentication & AI Game Companion.
Verifies:
1. Server-side Google token verification and account linking.
2. Multi-provider UserIdentity table persistence.
3. Chat tool execution against real catalogue data and recommendation engine.
4. CompanionService streaming SSE generation and conversation memory.
5. In-chat recommendation feedback recording.
"""

import pytest
import json
from app.utils.google_auth import verify_google_id_token
from app.services.auth_service import AuthService
from app.repositories.user_repo import UserRepository
from app.repositories.chat_repo import ChatRepository
from app.ai.chat_tools import ChatToolExecutor
from app.ai.companion_service import CompanionService
from app.models.user import User
from app.models.game import Game


@pytest.mark.asyncio
async def test_google_token_verification_and_account_creation(db_session):
    # 1. Verify developer test token
    verified = await verify_google_id_token("dev_google_token_:sub_google_98765:alex@gamematch.ai:Alex River:https://pic.url")
    assert verified["sub"] == "sub_google_98765"
    assert verified["email"] == "alex@gamematch.ai"
    assert verified["name"] == "Alex River"
    assert verified["email_verified"] is True

    # 2. Authenticate through AuthService
    auth_service = AuthService(db_session)
    token_res = await auth_service.authenticate_google("dev_google_token_:sub_google_98765:alex@gamematch.ai:Alex River:https://pic.url")
    assert token_res.access_token is not None
    assert token_res.user.email == "alex@gamematch.ai"
    assert token_res.user.display_name == "Alex River"

    # 3. Verify UserIdentity linked in database
    user_repo = UserRepository(db_session)
    linked_user = await user_repo.get_by_identity("google", "sub_google_98765")
    assert linked_user is not None
    assert linked_user.id == token_res.user.id

    # 4. Authenticate again with same Google sub (should return existing user without duplicating)
    token_res_2 = await auth_service.authenticate_google("dev_google_token_:sub_google_98765:alex@gamematch.ai:Alex River:https://pic.url")
    assert token_res_2.user.id == token_res.user.id


@pytest.mark.asyncio
async def test_chat_tools_execution(db_session):
    # Create test user
    user_repo = UserRepository(db_session)
    user = await user_repo.create(
        email="gamer@gamematch.ai",
        display_name="Pro Gamer",
    )
    user.preference_vector = {
        "combat_depth": 0.8,
        "narrative_depth": 0.9,
        "difficulty_punishment": 0.3,
        "exploration_freedom": 0.7,
    }
    user.positive_taste_vector = {"narrative_depth": 0.9, "combat_depth": 0.8}
    user.negative_taste_vector = {"difficulty_punishment": 0.3}
    await db_session.commit()

    executor = ChatToolExecutor(db_session, user_id=user.id)

    # 1. Test search_games
    search_res = await executor.execute_tool("search_games", {"query": "Cyberpunk", "limit": 3})
    assert "games" in search_res
    assert isinstance(search_res["games"], list)

    # 2. Test get_user_taste_profile
    profile_res = await executor.execute_tool("get_user_taste_profile", {})
    assert profile_res["logged_in"] is True
    assert profile_res["display_name"] == "Pro Gamer"
    assert "narrative_depth" in profile_res["positive_taste_dimensions"]

    # 3. Test get_personalized_recommendations
    rec_res = await executor.execute_tool("get_personalized_recommendations", {"strategy": "for_you", "limit": 3})
    assert "recommendations" in rec_res
    assert len(rec_res["recommendations"]) > 0

    # 4. Test compare_games
    compare_res = await executor.execute_tool("compare_games", {"game_identifiers": ["Elden Ring", "Cyberpunk 2077"]})
    assert "compared_games" in compare_res

    # 5. Test record_recommendation_feedback
    first_game_id = rec_res["recommendations"][0]["id"]
    feedback_res = await executor.execute_tool("record_recommendation_feedback", {"game_id": first_game_id, "feedback_type": "like"})
    assert feedback_res["success"] is True


@pytest.mark.asyncio
async def test_companion_service_streaming_and_conversation_memory(db_session):
    # Setup test user and conversation
    user_repo = UserRepository(db_session)
    user = await user_repo.create(email="tester@gamematch.ai", display_name="Test Explorer")
    chat_repo = ChatRepository(db_session)
    convo = await chat_repo.create_conversation(user_id=user.id, title="Test Exploration")
    await db_session.commit()

    service = CompanionService(db_session, user_id=user.id)

    # Stream conversation turns
    events = []
    async for raw_sse in service.stream_conversation(
        conversation_id=convo.id,
        user_message_content="Find me a short story-driven RPG",
    ):
        if raw_sse.startswith("data: "):
            payload = json.loads(raw_sse[6:].strip())
            events.append(payload)

    event_types = [e.get("type") for e in events]
    assert "tool_start" in event_types
    assert "tool_done" in event_types
    assert "token" in event_types
    assert "done" in event_types

    # Verify message was persisted to conversation
    messages = await chat_repo.get_messages(convo.id)
    assert len(messages) == 2  # user + assistant
    assert messages[0].role == "user"
    assert messages[1].role == "assistant"
    assert len(messages[1].content) > 0
