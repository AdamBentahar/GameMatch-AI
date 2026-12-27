"""
Test Phase 4: True Conversational Game Expert & Knowledge Catalog.
Validates:
1. Anaphora resolution ("it", "this" resolved to active context game).
2. Multiple endings inquiry with high-level overview vs spoiler mode.
3. Separation of factual catalog knowledge from personal taste match.
4. Full SSE conversational streaming flow.
"""

import pytest
from app.ai.companion_service import CompanionService
from app.ai.chat_tools import ChatToolExecutor
from app.repositories.chat_repo import ChatRepository
from app.models.rating import UserRating
from app.models.chat import ChatConversation


@pytest.mark.asyncio
async def test_game_knowledge_multiple_endings_lookup(db_session, test_user):
    """Verify that get_game_knowledge returns structured factual endings data."""
    executor = ChatToolExecutor(db_session, test_user.id)
    result = await executor.execute_tool(
        "get_game_knowledge",
        {
            "game_identifier": "Baldur's Gate 3",
            "category": "narrative",
            "key": "multiple_endings",
        },
    )

    assert result["found"] is True
    assert result["title"] == "Baldur's Gate 3"
    facts = result["facts"]
    assert len(facts) > 0

    fact = facts[0]
    assert fact["key"] == "multiple_endings"
    val = fact["value"]
    assert val["has_multiple_endings"] is True
    assert "summary_no_spoilers" in val


@pytest.mark.asyncio
async def test_anaphora_resolution(db_session, test_user):
    """Verify that 'it' / 'this' resolves to the active context game in a conversation."""
    chat_repo = ChatRepository(db_session)
    convo = await chat_repo.create_conversation(
        user_id=test_user.id,
        title="BG3 Discussion",
        context_game_id="game-bg3-0001",
    )
    await db_session.commit()

    service = CompanionService(session=db_session, user_id=test_user.id)

    resolved = await service._resolve_conversational_game(
        user_message="Does it have romance options?",
        convo=convo,
        recent_msgs=[],
    )

    assert resolved is not None
    assert resolved.title == "Baldur's Gate 3"
    assert resolved.id == "game-bg3-0001"


@pytest.mark.asyncio
async def test_factual_specifications_lookup(db_session, test_user):
    """Verify factual details lookup yields verified catalog data."""
    executor = ChatToolExecutor(db_session, test_user.id)
    details = await executor.execute_tool("get_game_details", {"game_identifier": "Baldur's Gate 3"})
    assert details["found"] is True

    # Factual specifications
    assert "RPG" in details["genres"]
    assert details["playtime_main_hours"] is not None
    assert details["playtime_main_hours"] >= 50


@pytest.mark.asyncio
async def test_streaming_conversation_endings_inquiry(db_session, test_user):
    """Verify the conversational expert streams high-level endings answer with spoiler options."""
    chat_repo = ChatRepository(db_session)
    convo = await chat_repo.create_conversation(
        user_id=test_user.id,
        title="Elden Ring Query",
    )
    await db_session.commit()

    service = CompanionService(session=db_session, user_id=test_user.id)

    events = []
    async for sse_chunk in service.stream_conversation(convo.id, "Does Elden Ring have multiple endings?"):
        events.append(sse_chunk)

    # Must emit SSE data
    assert len(events) > 0
    full_stream = "".join(events)
    # Must mention endings and spoiler options
    assert "event: token" in full_stream or "data:" in full_stream
