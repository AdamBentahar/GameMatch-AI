import asyncio
from sqlalchemy import select
from app.models.base import AsyncSessionLocal
from app.models.game import Game

async def f():
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    async with AsyncSessionLocal() as s:
        res = await s.execute(select(Game.id, Game.title, Game.playtime_main_hours).where(Game.title.ilike('%remnant%')))
        for r in res.all():
            print('Remnant:', r)
        res2 = await s.execute(select(Game.id, Game.title, Game.playtime_main_hours).where(Game.title.ilike('%mortal shell%')))
        for r in res2.all():
            print('Mortal Shell:', r)
        res3 = await s.execute(select(Game.id, Game.title, Game.playtime_main_hours).where(Game.title.ilike('%blasphemous%')))
        for r in res3.all():
            print('Blasphemous:', r)
        res4 = await s.execute(select(Game.id, Game.title, Game.playtime_main_hours).where(Game.title.ilike('%titan souls%')))
        for r in res4.all():
            print('Titan Souls:', r)
        res5 = await s.execute(select(Game.id, Game.title, Game.playtime_main_hours).where(Game.title.ilike('%thymesia%')))
        for r in res5.all():
            print('Thymesia:', r)

if __name__ == '__main__':
    asyncio.run(f())
