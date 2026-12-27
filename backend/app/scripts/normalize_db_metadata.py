"""
Database Metadata & Platform Normalization Script.
Cleans raw HTML entities, malformed characters, and normalizes platforms
across the SQLite database without destroying existing relationships.
"""

import sys
import os
import asyncio
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(backend_dir))

from sqlalchemy import select, update
from app.models.base import AsyncSessionLocal
from app.models.game import Game
from app.utils.text_sanitizer import sanitize_title, sanitize_text
from app.utils.platform_normalizer import normalize_platform_list


async def normalize_database():
    print("Starting database metadata normalization...")
    async with AsyncSessionLocal() as session:
        # Process in chunks
        batch_size = 500
        offset = 0
        total_cleaned = 0

        while True:
            stmt = select(Game).offset(offset).limit(batch_size)
            result = await session.execute(stmt)
            games = result.scalars().all()
            if not games:
                break

            changed_in_batch = 0
            for g in games:
                has_changed = False
                
                clean_t = sanitize_title(g.title)
                if clean_t != g.title:
                    g.title = clean_t
                    has_changed = True

                if g.description:
                    clean_d = sanitize_text(g.description)
                    if clean_d != g.description:
                        g.description = clean_d
                        has_changed = True

                if g.tagline:
                    clean_tag = sanitize_text(g.tagline)
                    if clean_tag != g.tagline:
                        g.tagline = clean_tag
                        has_changed = True

                # Canonicalize platforms
                if g.platforms:
                    clean_p = normalize_platform_list(g.platforms)
                    if clean_p != g.platforms:
                        g.platforms = clean_p
                        has_changed = True

                if has_changed:
                    changed_in_batch += 1

            if changed_in_batch > 0:
                await session.commit()
                total_cleaned += changed_in_batch
                print(f"Processed batch offset {offset}: updated {changed_in_batch} games.")

            offset += batch_size
            if offset % 5000 == 0:
                print(f"Scanned {offset} games so far... Total updated: {total_cleaned}")

        print(f"Finished normalization! Successfully updated {total_cleaned} games.")


if __name__ == "__main__":
    asyncio.run(normalize_database())
