import asyncio
import sys
sys.stdout.reconfigure(encoding='utf-8')
from app.models.base import AsyncSessionLocal
from app.ai.chat_tools import ChatToolExecutor

async def main():
    async with AsyncSessionLocal() as session:
        executor = ChatToolExecutor(session)
        res = await executor.execute_tool(
            "get_similar_games",
            {
                "reference_game": "Elden Ring",
                "max_length_hours": 20.0,
                "exclude_mechanics": ["crafting"],
                "limit": 10,
            }
        )
        print("Reference Game:", res.get("reference_game", {}).get("title"))
        for g in res.get("similar_games", []):
            print(f"- {g['title']} | Score: {g['match_score']} | Sim: {g.get('similarity_score')}% | Playtime: {g.get('playtime_main_hours')}h")

if __name__ == '__main__':
    asyncio.run(main())
