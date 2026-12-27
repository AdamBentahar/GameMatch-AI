"""
Comprehensive test script for GameMatch AI Companion scenarios.
"""

import asyncio
import json
import os
import sys

# Add backend to path
sys.path.insert(0, os.path.join(os.getcwd(), "backend"))

from app.models.base import AsyncSessionLocal
from app.models.user import User
from app.models.chat import ChatConversation
from app.ai.companion_service import CompanionService
from sqlalchemy import select

async def run_scenario_tests():
    async with AsyncSessionLocal() as session:
        # 1. Get user
        stmt = select(User).limit(1)
        res = await session.execute(stmt)
        user = res.scalars().first()
        if not user:
            print("No user found, testing with guest")
            user_id = None
        else:
            user_id = user.id
            print(f"Testing with user: {user.display_name} ({user.email})")

        # Create or fetch conversation
        convo_stmt = select(ChatConversation).where(ChatConversation.user_id == user_id).limit(1)
        res = await session.execute(convo_stmt)
        convo = res.scalars().first()
        if not convo and user_id:
            convo = ChatConversation(user_id=user_id, title="Test Exploration")
            session.add(convo)
            await session.commit()
            await session.refresh(convo)

        convo_id = convo.id if convo else "guest_123"

        service = CompanionService(session, user_id=user_id)

        print("\n=======================================================")
        print("SCENARIO 1: 'What should I play if I loved Red Dead Redemption 2?'")
        print("=======================================================")
        response_text_1 = ""
        games_1 = []
        async for event_raw in service.stream_conversation(
            conversation_id=convo_id,
            user_message_content="What should I play if I loved Red Dead Redemption 2?"
        ):
            if event_raw.startswith("data: "):
                data = json.loads(event_raw[6:])
                if data.get("type") == "token":
                    response_text_1 += data.get("content", "")
                elif data.get("type") == "games":
                    games_1 = data.get("games", [])

        print(f"Assistant Response:\n{response_text_1.strip()}\n")
        print(f"Recommended Games Count: {len(games_1)}")
        for g in games_1:
            print(f"  - {g['title']} | Score: {g.get('match_score')}% | Why: {g.get('why_matches')}")

        # Assertions for Scenario 1
        assert "Would You Like Red Dead Redemption 2" not in response_text_1, "RDR2 anchor bug! Should not ask 'Would you like RDR2'"
        assert not any("Red Dead Redemption 2" == g["title"] for g in games_1), "Should NOT recommend RDR2 to someone who loved RDR2"
        assert len(games_1) > 0, "Should recommend games similar to RDR2"
        print(">>> SCENARIO 1 PASSED!")

        print("\n=======================================================")
        print("SCENARIO 2: Follow-up 'Something shorter.'")
        print("=======================================================")
        response_text_2 = ""
        games_2 = []
        async for event_raw in service.stream_conversation(
            conversation_id=convo_id,
            user_message_content="Something shorter."
        ):
            if event_raw.startswith("data: "):
                data = json.loads(event_raw[6:])
                if data.get("type") == "token":
                    response_text_2 += data.get("content", "")
                elif data.get("type") == "games":
                    games_2 = data.get("games", [])

        print(f"Assistant Response:\n{response_text_2.strip()}\n")
        print(f"Recommended Games Count: {len(games_2)}")
        for g in games_2:
            print(f"  - {g['title']} | Score: {g.get('match_score')}% | Playtime: {g.get('playtime_main_hours')}h")

        assert len(games_2) > 0, "Should return shorter recommendations"
        print(">>> SCENARIO 2 PASSED!")

        print("\n=======================================================")
        print("SCENARIO 3: 'Why did you recommend this?'")
        print("=======================================================")
        response_text_3 = ""
        async for event_raw in service.stream_conversation(
            conversation_id=convo_id,
            user_message_content="Why did you recommend this?"
        ):
            if event_raw.startswith("data: "):
                data = json.loads(event_raw[6:])
                if data.get("type") == "token":
                    response_text_3 += data.get("content", "")

        print(f"Assistant Response:\n{response_text_3.strip()}\n")
        assert "Matches Your Taste Profile" in response_text_3 or "Key Alignment Factors" in response_text_3, "Should provide explanation"
        print(">>> SCENARIO 3 PASSED!")

        print("\n=======================================================")
        print("SCENARIO 4: 'What games do I usually like based on my Gaming DNA?'")
        print("=======================================================")
        response_text_4 = ""
        async for event_raw in service.stream_conversation(
            conversation_id=convo_id,
            user_message_content="What games do I usually like based on my Gaming DNA?"
        ):
            if event_raw.startswith("data: "):
                data = json.loads(event_raw[6:])
                if data.get("type") == "token":
                    response_text_4 += data.get("content", "")

        print(f"Assistant Response:\n{response_text_4.strip()}\n")
        assert "Gaming DNA" in response_text_4 or "Confidence" in response_text_4, "Should explain taste profile"
        print(">>> SCENARIO 4 PASSED!")

        print("\n=======================================================")
        print("SCENARIO 5: 'I hate grinding, remember that.'")
        print("=======================================================")
        response_text_5 = ""
        async for event_raw in service.stream_conversation(
            conversation_id=convo_id,
            user_message_content="I hate grinding, remember that."
        ):
            if event_raw.startswith("data: "):
                data = json.loads(event_raw[6:])
                if data.get("type") == "token":
                    response_text_5 += data.get("content", "")

        print(f"Assistant Response:\n{response_text_5.strip()}\n")
        assert "updated your Gaming DNA" in response_text_5, "Should acknowledge updated dislike"
        print(">>> SCENARIO 5 PASSED!")

        print("\n=======================================================")
        print("SCENARIO 6: 'Compare Baldur's Gate 3 and Cyberpunk 2077'")
        print("=======================================================")
        response_text_6 = ""
        async for event_raw in service.stream_conversation(
            conversation_id=convo_id,
            user_message_content="Compare Baldur's Gate 3 and Cyberpunk 2077"
        ):
            if event_raw.startswith("data: "):
                data = json.loads(event_raw[6:])
                if data.get("type") == "token":
                    response_text_6 += data.get("content", "")

        print(f"Assistant Response:\n{response_text_6.strip()}\n")
        assert "Comparison" in response_text_6 or "Metacritic" in response_text_6, "Should produce side-by-side comparison"
        print(">>> SCENARIO 6 PASSED!")

        print("\n=======================================================")
        print("ALL SCENARIOS VERIFIED AND PASSED!")
        print("=======================================================")

if __name__ == "__main__":
    asyncio.run(run_scenario_tests())
