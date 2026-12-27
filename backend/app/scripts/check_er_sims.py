import asyncio
import sys
sys.stdout.reconfigure(encoding='utf-8')
from app.models.base import AsyncSessionLocal
from app.ai.chat_tools import ChatToolExecutor
from app.recommendation.game_similarity import calculate_multidimensional_similarity

async def main():
    async with AsyncSessionLocal() as session:
        executor = ChatToolExecutor(session)
        er = await executor.resolve_game("Elden Ring")
        ms = await executor.resolve_game("Mortal Shell")
        p2 = await executor.resolve_game("Portal 2")
        cel = await executor.resolve_game("Celeste")
        blas = await executor.resolve_game("Blasphemous")

        print("ER vs Mortal Shell:", calculate_multidimensional_similarity(er, ms))
        print("ER vs Blasphemous:", calculate_multidimensional_similarity(er, blas))
        print("ER vs Portal 2:", calculate_multidimensional_similarity(er, p2))
        print("ER vs Celeste:", calculate_multidimensional_similarity(er, cel))

if __name__ == '__main__':
    asyncio.run(main())
