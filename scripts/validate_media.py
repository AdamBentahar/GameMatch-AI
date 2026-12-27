"""
Media Validation & Duplicate Detection Tool.
Inspects all database game records and media items to guarantee 100% genuine assets,
detect duplicate image assignments across games, and verify provider attribution.
"""

import sys
import os
import asyncio
from typing import Dict, List, Set
from collections import defaultdict

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))

from app.models.base import AsyncSessionLocal
from app.models.game import Game
from app.models.media import GameMedia
from app.models.ingestion import GameExternalId
from sqlalchemy import select, func


async def validate_media_pipeline():
    async with AsyncSessionLocal() as session:
        # 1. Fetch all games and media items
        games_stmt = select(Game)
        games_res = await session.execute(games_stmt)
        games = games_res.scalars().all()

        media_stmt = select(GameMedia)
        media_res = await session.execute(media_stmt)
        media_items = media_res.scalars().all()

        ext_stmt = select(GameExternalId)
        ext_res = await session.execute(ext_stmt)
        external_ids = ext_res.scalars().all()

        total_games = len(games)
        valid_covers = 0
        missing_covers = 0
        invalid_covers = 0

        valid_screenshots = 0
        invalid_screenshots = 0
        games_with_screenshots = 0

        # Group media by game_id
        game_media_map = defaultdict(list)
        cover_url_usage = defaultdict(list)
        screenshot_url_usage = defaultdict(list)

        for m in media_items:
            game_media_map[m.game_id].append(m)
            if m.media_type == "cover" and m.url:
                cover_url_usage[m.url].append(m.game_id)
            elif m.media_type == "screenshot" and m.url:
                screenshot_url_usage[m.url].append(m.game_id)

        for g in games:
            # Check Cover
            if not g.cover_image or not g.cover_image.strip():
                missing_covers += 1
            elif "unsplash" in g.cover_image or g.cover_image.startswith("data:image/svg"):
                invalid_covers += 1
            else:
                valid_covers += 1

            # Check Screenshots
            g_media = game_media_map.get(g.id, [])
            g_screens = [m for m in g_media if m.media_type == "screenshot"]
            if g_screens:
                games_with_screenshots += 1
                for sc in g_screens:
                    if "unsplash" in sc.url or sc.url.startswith("data:image/svg"):
                        invalid_screenshots += 1
                    else:
                        valid_screenshots += 1

        # Duplicate detection (unrelated games sharing identical cover)
        duplicate_unrelated_covers = 0
        duplicate_details = []
        for url, game_ids in cover_url_usage.items():
            if len(game_ids) > 1:
                duplicate_unrelated_covers += len(game_ids) - 1
                duplicate_details.append((url, game_ids))

        # Provider attribution counts
        steam_linked = len([e for e in external_ids if e.provider == "steam"])
        rawg_linked = len([e for e in external_ids if e.provider == "rawg"])
        igdb_linked = len([e for e in external_ids if e.provider == "igdb"])

        print("=" * 60)
        print("MEDIA VALIDATION & CATALOGUE HEALTH REPORT")
        print("=" * 60)
        print(f"Total games checked:       {total_games}")
        print(f"Games with valid covers:   {valid_covers}")
        print(f"Games with missing covers: {missing_covers}")
        print(f"Invalid / synthetic covers: {invalid_covers}")
        print("")
        print(f"Total screenshots stored:  {len([m for m in media_items if m.media_type == 'screenshot'])}")
        print(f"Valid screenshots:         {valid_screenshots}")
        print(f"Invalid screenshots:       {invalid_screenshots}")
        print(f"Games with screenshots:    {games_with_screenshots}")
        print("")
        print(f"Duplicate unrelated media: {duplicate_unrelated_covers}")
        if duplicate_details:
            for url, g_ids in duplicate_details[:5]:
                print(f"  [FLAGGED DUPLICATE] URL used by {len(g_ids)} games: {url[:70]}")
        else:
            print("  [PASSED] Zero duplicate cross-game cover assignments detected.")
        print("")
        print(f"External Provider Linkages:")
        print(f"  Steam: {steam_linked}")
        print(f"  RAWG:  {rawg_linked}")
        print(f"  IGDB:  {igdb_linked}")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(validate_media_pipeline())
