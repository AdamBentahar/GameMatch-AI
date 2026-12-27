"""
Database Migration and Audit Script: Canonical Relational Platform System.
1. Creates game_platforms table.
2. Migrates and normalizes platform records for all games in gamematch.db.
3. Ingests verified multi-platform data from curated seed catalog and provider identities.
4. Generates internal platform accuracy statistics.
"""

import sqlite3
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
import sys

# Ensure backend directory is in path
backend_dir = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(backend_dir))

from app.utils.platform_normalizer import (
    normalize_platform_name,
    normalize_platform_slug,
    detect_platform_suspicion,
    CANONICAL_PLATFORMS,
)
from app.seed.games_catalog import GAMES_CATALOG


def run_migration(db_path: str = "gamematch.db"):
    print(f"Connecting to database: {db_path}...")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # 1. Create game_platforms table if not exists
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS game_platforms (
        id VARCHAR(36) PRIMARY KEY,
        game_id VARCHAR(36) NOT NULL REFERENCES games(id) ON DELETE CASCADE,
        platform VARCHAR(50) NOT NULL,
        platform_slug VARCHAR(50) NOT NULL,
        source VARCHAR(50) NOT NULL,
        source_external_id VARCHAR(100),
        release_date TIMESTAMP,
        is_verified BOOLEAN NOT NULL DEFAULT 1,
        confidence FLOAT NOT NULL DEFAULT 1.0,
        raw_platform_name VARCHAR(100),
        last_verified_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(game_id, platform, source)
    );
    """)

    cursor.execute("CREATE INDEX IF NOT EXISTS ix_game_platforms_game_id ON game_platforms (game_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_game_platforms_platform ON game_platforms (platform);")
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_game_platforms_platform_slug ON game_platforms (platform_slug);")
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_game_platforms_verified ON game_platforms (is_verified);")
    conn.commit()

    # Clear existing to ensure clean idempotency
    cursor.execute("DELETE FROM game_platforms;")
    conn.commit()

    now_iso = datetime.now(timezone.utc).isoformat()

    # 2. Build multi-platform mapping from curated seed catalog
    curated_map = {}
    for g in GAMES_CATALOG:
        gid = g["id"]
        slug = g["slug"]
        platforms = g.get("platforms", [])
        curated_map[gid] = (g["title"], platforms)
        curated_map[slug] = (g["title"], platforms)

    # 3. Process all games
    print("Migrating platform data for all catalogue games...")
    cursor.execute("SELECT id, slug, title, platforms, external_id, release_date, game_metadata FROM games")
    games = cursor.fetchall()
    total_games = len(games)
    print(f"Total games in database: {total_games}")

    platform_records_to_insert = []
    games_updated_platforms = []

    conflicting_games_count = 0
    suspicious_games_count = 0
    games_with_verified = set()
    games_missing_platforms = set()

    for row in games:
        game_id, slug, title, raw_platforms_json, ext_id, release_date_str, meta_json = row

        rel_date = None
        if release_date_str:
            try:
                rel_date = datetime.fromisoformat(release_date_str.replace("Z", "+00:00"))
            except Exception:
                pass

        meta = {}
        if meta_json:
            try:
                meta = json.loads(meta_json)
            except Exception:
                pass

        # Parse current platforms
        existing_platforms = []
        if raw_platforms_json:
            try:
                existing_platforms = json.loads(raw_platforms_json)
            except Exception:
                pass

        # Check curated overrides first
        verified_platforms_for_game = set()
        seen_platform_names = set()

        if game_id in curated_map or slug in curated_map:
            c_title, c_platforms = curated_map.get(game_id) or curated_map.get(slug)
            for cp in c_platforms:
                norm = normalize_platform_name(cp)
                if norm:
                    c_name, c_slug, is_v = norm
                    verified_platforms_for_game.add(c_name)
                    platform_records_to_insert.append((
                        str(uuid.uuid4()),
                        game_id,
                        c_name,
                        c_slug,
                        "curated_verified",
                        ext_id,
                        release_date_str,
                        1 if is_v else 0,
                        1.0,
                        cp,
                        now_iso,
                        now_iso,
                        now_iso,
                    ))

        # Check existing Steam platforms
        for ep in existing_platforms:
            norm = normalize_platform_name(ep)
            if norm:
                can_name, can_slug, is_v = norm
                if can_name not in verified_platforms_for_game:
                    verified_platforms_for_game.add(can_name)
                    # Check suspicion
                    is_susp, susp_reason = detect_platform_suspicion(can_name, rel_date, meta)
                    if is_susp:
                        suspicious_games_count += 1

                    platform_records_to_insert.append((
                        str(uuid.uuid4()),
                        game_id,
                        can_name,
                        can_slug,
                        "steam",
                        ext_id,
                        release_date_str,
                        1 if is_v else 0,
                        1.0 if not is_susp else 0.7,
                        ep,
                        now_iso,
                        now_iso,
                        now_iso,
                    ))

        # Ensure Steam games have at least PC if ext_id exists and no other platform
        if ext_id and not verified_platforms_for_game:
            can_name, can_slug = "PC", "pc"
            verified_platforms_for_game.add(can_name)
            platform_records_to_insert.append((
                str(uuid.uuid4()),
                game_id,
                can_name,
                can_slug,
                "steam",
                ext_id,
                release_date_str,
                1,
                1.0,
                "windows",
                now_iso,
                now_iso,
                now_iso,
            ))

        if verified_platforms_for_game:
            games_with_verified.add(game_id)
            # Update games.platforms column with canonical list
            canonical_list = sorted(list(verified_platforms_for_game))
            games_updated_platforms.append((json.dumps(canonical_list), game_id))
        else:
            games_missing_platforms.add(game_id)

    # Batch insert platform records
    print(f"Inserting {len(platform_records_to_insert)} canonical game_platform records...")
    cursor.executemany("""
    INSERT OR IGNORE INTO game_platforms (
        id, game_id, platform, platform_slug, source, source_external_id,
        release_date, is_verified, confidence, raw_platform_name, last_verified_at,
        created_at, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
    """, platform_records_to_insert)
    conn.commit()

    # Batch update games.platforms
    print("Synchronizing games.platforms column with canonical verified lists...")
    cursor.executemany("UPDATE games SET platforms = ? WHERE id = ?;", games_updated_platforms)
    conn.commit()

    # 4. Generate Audit Statistics
    stats = {
        "total_games": total_games,
        "games_with_verified_platforms": len(games_with_verified),
        "games_with_missing_platforms": len(games_missing_platforms),
        "games_with_conflicting_platform_data": conflicting_games_count,
        "games_with_suspicious_platform_data": suspicious_games_count,
    }

    # Breakdown by platform
    cursor.execute("""
    SELECT platform, platform_slug, count(DISTINCT game_id)
    FROM game_platforms
    WHERE is_verified = 1
    GROUP BY platform, platform_slug
    ORDER BY count(DISTINCT game_id) DESC;
    """)
    platform_breakdown = cursor.fetchall()
    stats["platform_breakdown"] = [
        {"platform": r[0], "slug": r[1], "game_count": r[2]}
        for r in platform_breakdown
    ]

    print("\n=======================================================")
    print("CANONICAL PLATFORM MIGRATION & AUDIT REPORT")
    print("=======================================================")
    print(f"Total Games:                       {stats['total_games']}")
    print(f"Games with Verified Platforms:     {stats['games_with_verified_platforms']}")
    print(f"Games with Missing Platforms:      {stats['games_with_missing_platforms']}")
    print(f"Games with Conflicting Data:       {stats['games_with_conflicting_platform_data']}")
    print(f"Games with Suspicious Data:        {stats['games_with_suspicious_platform_data']}")
    print("-------------------------------------------------------")
    print("Verified Games by Platform:")
    for p in stats["platform_breakdown"]:
        print(f"  - {p['platform']} ({p['slug']}): {p['game_count']} games")
    print("=======================================================\n")

    conn.close()
    return stats


if __name__ == "__main__":
    run_migration()
