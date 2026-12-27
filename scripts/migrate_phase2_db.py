"""
Database Schema Migration for GameMatch AI Phase 2.
Adds columns for enriched metadata, data quality scores, priority queue,
user positive/negative taste vectors, confidence, and user_interactions table.
"""

import sys
import os
import asyncio

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))

from app.models.base import engine, Base
from sqlalchemy import text


async def migrate():
    print("[MIGRATION] Synchronizing database tables and columns...")
    async with engine.begin() as conn:
        # Create user_interactions and any other newly added tables
        await conn.run_sync(Base.metadata.create_all)

        # Games table columns
        game_cols = [
            ("original_title", "VARCHAR(255)"),
            ("short_description", "TEXT"),
            ("storyline", "TEXT"),
            ("subgenres", "JSON DEFAULT '[]'"),
            ("gameplay_modes", "JSON DEFAULT '[]'"),
            ("player_count", "VARCHAR(50)"),
            ("game_engine", "VARCHAR(100)"),
            ("franchises", "JSON DEFAULT '[]'"),
            ("series", "JSON DEFAULT '[]'"),
            ("categories", "JSON DEFAULT '[]'"),
            ("website", "VARCHAR(500)"),
            ("store_links", "JSON DEFAULT '{}'"),
            ("popularity_score", "FLOAT DEFAULT 0.0"),
            ("playtime_main_hours", "FLOAT"),
            ("playtime_completionist_hours", "FLOAT"),
            ("metadata_completeness", "FLOAT DEFAULT 0.0"),
            ("media_completeness", "FLOAT DEFAULT 0.0"),
            ("feature_completeness", "FLOAT DEFAULT 0.0"),
            ("quality_score", "FLOAT DEFAULT 0.0"),
            ("enrichment_priority", "INTEGER DEFAULT 0"),
            ("last_enriched_at", "DATETIME"),
        ]

        for col, col_type in game_cols:
            try:
                await conn.execute(text(f"ALTER TABLE games ADD COLUMN {col} {col_type}"))
                print(f"  + Added column games.{col}")
            except Exception:
                pass  # Column already exists

        # Users table columns
        user_cols = [
            ("positive_taste_vector", "JSON"),
            ("negative_taste_vector", "JSON"),
            ("dimension_confidence", "JSON"),
            ("taste_quiz_answers", "JSON"),
        ]

        for col, col_type in user_cols:
            try:
                await conn.execute(text(f"ALTER TABLE users ADD COLUMN {col} {col_type}"))
                print(f"  + Added column users.{col}")
            except Exception:
                pass  # Column already exists

    print("[MIGRATION] Migration completed successfully!")


if __name__ == "__main__":
    asyncio.run(migrate())
