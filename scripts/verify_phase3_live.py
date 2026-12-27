"""
Verification script for Phase 3 Live Endpoints.
Tests:
1. Google auth / dev token endpoint (/api/v1/auth/google)
2. Conversation creation (/api/v1/chat/conversations)
3. Streaming message with SSE events (/api/v1/chat/conversations/{id}/messages)
4. Game card feedback recording (/api/v1/chat/feedback)
"""

import httpx
import json
import asyncio

API_BASE = "http://127.0.0.1:8000/api/v1"

async def main():
    print("=== Testing Phase 3 Live Endpoints ===")
    async with httpx.AsyncClient(timeout=30.0) as client:
        # 1. Test Google Auth
        google_payload = {
            "credential": "dev_google_token_:sub_test_live_001:live_tester@gamematch.ai:Live Tester:https://pic.url"
        }
        auth_resp = await client.post(f"{API_BASE}/auth/google", json=google_payload)
        print(f"1. Google Auth Status: {auth_resp.status_code}")
        assert auth_resp.status_code == 200, auth_resp.text
        auth_data = auth_resp.json()
        token = auth_data["access_token"]
        user = auth_data["user"]
        print(f"   Logged in as: {user['display_name']} ({user['email']})")

        headers = {"Authorization": f"Bearer {token}"}

        # 2. Test Create Conversation
        convo_resp = await client.post(
            f"{API_BASE}/chat/conversations",
            headers=headers,
            json={"title": "Test RPG Discovery"}
        )
        print(f"2. Create Conversation Status: {convo_resp.status_code}")
        assert convo_resp.status_code == 201, convo_resp.text
        convo = convo_resp.json()
        convo_id = convo["id"]
        print(f"   Created Conversation ID: {convo_id}")

        # 3. Test Streaming SSE message
        print("3. Testing Streaming Message endpoint...")
        received_tokens = []
        received_tools = []
        received_games = []

        async with client.stream(
            "POST",
            f"{API_BASE}/chat/conversations/{convo_id}/messages",
            headers=headers,
            json={"content": "Find me a short story-driven RPG under 15 hours"}
        ) as stream_resp:
            print(f"   Streaming Response Status: {stream_resp.status_code}")
            assert stream_resp.status_code == 200

            async for line in stream_resp.aiter_lines():
                if line.startswith("data: "):
                    raw_data = line[6:].strip()
                    try:
                        event = json.loads(raw_data)
                        ev_type = event.get("type")
                        if ev_type == "token":
                            received_tokens.append(event.get("content", ""))
                        elif ev_type == "tool_start":
                            received_tools.append(event.get("tool"))
                            print(f"   [Tool Start] -> {event.get('tool')}")
                        elif ev_type == "games":
                            received_games.extend(event.get("games", []))
                            print(f"   [Games Returned] -> {len(event.get('games', []))} real game cards")
                        elif ev_type == "done":
                            print(f"   [Done Event] -> Finished message streaming")
                    except Exception as e:
                        pass

        full_text = "".join(received_tokens)
        print(f"   Assistant Response (length {len(full_text)}): {full_text[:120]}...")
        assert len(received_tools) > 0, "Expected at least one tool execution"
        assert len(received_games) > 0, "Expected game cards to be returned"

        # 4. Test In-Chat Feedback
        first_game = received_games[0]
        feedback_resp = await client.post(
            f"{API_BASE}/chat/feedback",
            headers=headers,
            json={"game_id": first_game["id"], "feedback_type": "like"}
        )
        print(f"4. Feedback Recording Status: {feedback_resp.status_code}")
        assert feedback_resp.status_code == 200, feedback_resp.text
        print(f"   Feedback Result: {feedback_resp.json()}")

        print("\n=== Phase 3 Live Endpoints Verified Successfully! ===")

if __name__ == "__main__":
    asyncio.run(main())
