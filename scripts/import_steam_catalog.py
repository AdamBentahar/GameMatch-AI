"""
Mass Automated Steam Catalogue Ingestion Script.
Imports real games with authentic Steam covers, screenshots, metadata, and deterministic 11-D vectors.
Supports bulk ingestion to 1,000+ games.
"""

import sys
import os
import asyncio
import logging
import httpx
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))

from app.models.base import AsyncSessionLocal, Base, engine
from app.models.game import Game
from app.models.media import GameMedia
from app.models.ingestion import CatalogueImportJob, GameExternalId
from app.ingestion.providers.steam_catalog import SteamCatalogProvider
from app.ingestion.providers.steam_details import SteamDetailsProvider
from app.ingestion.pipeline.feature_vectors import DeterministicVectorGenerator
from app.schemas.media import NormalizedMediaItem
from app.repositories.media_repo import MediaRepository
from app.repositories.ingestion_repo import IngestionRepository, generate_slug_from_title
from sqlalchemy import select, func

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("SteamImporter")

# Curated high-popularity Steam App IDs to guarantee a rich, top-tier catalog of famous games
POPULAR_STEAM_APP_IDS = [
    # Masterpieces / Top Tier RPGs & Action
    "1086940",  # Baldur's Gate 3
    "1245620",  # Elden Ring
    "292030",   # The Witcher 3: Wild Hunt
    "1091500",  # Cyberpunk 2077
    "1145360",  # Hades
    "1888140",  # Hades II
    "504230",   # Celeste
    "2050650",  # Resident Evil 4
    "632470",   # Disco Elysium
    "753640",   # Outer Wilds
    "646570",   # Slay the Spire
    "413150",   # Stardew Valley
    "1868140",  # Dave the Diver
    "1172470",  # Apex Legends
    "1364780",  # Street Fighter 6
    "782330",   # DOOM Eternal
    "1551360",  # Forza Horizon 5
    "289070",   # Civilization VI
    "367520",   # Hollow Knight
    "582010",   # Monster Hunter: World
    "620",      # Portal 2
    "400",      # Portal
    "220",      # Half-Life 2
    "570",      # Dota 2
    "730",      # Counter-Strike 2
    "252490",   # Rust
    "271590",   # Grand Theft Auto V
    "1174180",  # Red Dead Redemption 2
    "105600",   # Terraria
    "250900",   # The Binding of Isaac: Rebirth
    "374320",   # DARK SOULS III
    "814380",   # Sekiro: Shadows Die Twice
    "489830",   # The Elder Scrolls V: Skyrim Special Edition
    "377160",   # Fallout 4
    "230410",   # Warframe
    "359550",   # Tom Clancy's Rainbow Six Siege
    "553850",   # HELLDIVERS 2
    "883710",   # Resident Evil 2
    "1196590",  # Resident Evil Village
    "1446780",  # MONSTER HUNTER RISE
    "1778820",  # TEKKEN 8
    "2246340",  # Shin Megami Tensei V: Vengeance
    "2322010",  # God of War Ragnarok
    "1593500",  # God of War
    "1817070",  # Marvel’s Spider-Man Remastered
    "1817190",  # Marvel’s Spider-Man: Miles Morales
    "990080",   # Hogwarts Legacy
    "1326470",  # Sons Of The Forest
    "1623730",  # Palworld
    "2195250",  # EA SPORTS FC 24
    "1240440",  # Halo Infinite
    "2124490",  # SILENT HILL 2
    "2358720",  # Black Myth: Wukong
    "1938090",  # Call of Duty
    "1222670",  # The Sims 4
    "2399830",  # ARK: Survival Ascended
    "346110",   # ARK: Survival Evolved
    "1063730",  # New World: Aeternum
    "394360",   # Hearts of Iron IV
    "281990",   # Stellaris
    "1158310",  # Crusader Kings III
    "255710",   # Cities: Skylines
    "949230",   # Cities: Skylines II
    "526870",   # Satisfactory
    "427520",   # Factorio
    "892970",   # Valheim
    "962130",   # Grounded
    "1172620",  # Sea of Thieves
    "1203220",  # NARAKA: BLADEPOINT
    "2073850",  # The First Descendant
    "2215430",  # Ghost of Tsushima DIRECTOR'S CUT
    "2054970",  # Dragon's Dogma 2
    "1687950",  # Persona 3 Reload
    "1382330",  # Persona 5 Royal
    "1113000",  # Persona 4 Golden
    "2379780",  # Balatro
    "1794680",  # Vampire Survivors
    "1942280",  # Brotato
    "1085660",  # Destiny 2
    "440",      # Team Fortress 2
    "1332010",  # Stray
    "1426210",  # It Takes Two
    "1057090",  # Ori and the Will of the Wisps
    "387290",   # Ori and the Blind Forest
    "268910",   # Cuphead
    "1151640",  # Horizon Zero Dawn Complete Edition
    "2420110",  # Horizon Forbidden West Complete Edition
    "1097150",  # Fall Guys
    "252950",   # Rocket League
    "1229490",  # ULTRAKILL
    "1281930",  # TUNIC
    "1092790",  # INSOUND MIND
    "1659040",  # HITMAN World of Assassination
    "238320",   # Outlast
    "414700",   # Outlast 2
    "1304930",  # The Outlast Trials
    "108710",   # Alan Wake
    "2138330",  # Alan Wake 2
    "870780",   # Control Ultimate Edition
    "2064650",  # Returnal
    "1517290",  # Battlefield 2042
    "1238810",  # Battlefield V
    "1238840",  # Battlefield 1
    "24860",    # Battlefield: Bad Company 2
    "22320",    # The Elder Scrolls III: Morrowind
    "22330",    # The Elder Scrolls IV: Oblivion
    "22370",    # Fallout 3
    "22380",    # Fallout: New Vegas
    "739630",   # Phasmophobia
    "1139900",  # Ghostlore
    "1172380",  # STAR WARS Jedi: Fallen Order
    "1774580",  # STAR WARS Jedi: Survivor
    "1904540",  # Lies of P
    "1627720",  # Lies of P
    "1363080",  # Manor Lords
    "1971870",  # Mortal Kombat 1
    "976310",   # Mortal Kombat 11
    "307780",   # Mortal Kombat X
    "1449850",  # Yu-Gi-Oh! Master Duel
    "601150",   # Devil May Cry 5
    "457140",   # Oxygen Not Included
    "294100",   # RimWorld
    "1142710",  # Total War: WARHAMMER III
    "594570",   # Total War: WARHAMMER II
    "364360",   # Total War: WARHAMMER
    "322330",   # Don't Starve Together
    "219740",   # Don't Starve
    "242760",   # The Forest
    "1092790",  # Little Nightmares II
    "424840",   # Little Nightmares
    "1178490",  # Subnautica: Below Zero
    "264710",   # Subnautica
    "105600",   # Terraria
    "218620",   # PAYDAY 2
    "1272080",  # PAYDAY 3
    "1245620",  # Elden Ring
    "945360",   # Among Us
    "286160",   # Tabletop Simulator
    "211820",   # Starbound
    "435150",   # Divinity: Original Sin 2
    "373420",   # Divinity: Original Sin
    "208650",   # Batman: Arkham Knight
    "200260",   # Batman: Arkham City
    "35140",    # Batman: Arkham Asylum
    "221380",   # Age of Empires II: Definitive Edition
    "813780",   # Age of Empires II (2013)
    "1466860",  # Age of Empires IV
    "933110",   # Age of Empires III: Definitive Edition
    "261550",   # Mount & Blade II: Bannerlord
    "48700",    # Mount & Blade: Warband
    "203160",   # Tomb Raider
    "391220",   # Rise of the Tomb Raider
    "750920",   # Shadow of the Tomb Raider
    "207610",   # The Walking Dead
    "261030",   # The Walking Dead: Season Two
    "287700",   # METAL GEAR SOLID V: THE PHANTOM PAIN
    "234650",   # Shadowrun Returns
    "300550",   # Shadowrun: Dragonfall
    "346940",   # Shadowrun: Hong Kong
    "238010",   # Deus Ex: Human Revolution
    "337000",   # Deus Ex: Mankind Divided
    "6910",     # Deus Ex: Game of the Year Edition
    "210970",   # The Witness
    "225540",   # Just Cause 3
    "517630",   # Just Cause 4
    "812140",   # Assassin's Creed Odyssey
    "582160",   # Assassin's Creed Origins
    "2208920",  # Assassin's Creed Mirage
    "1172380",  # STAR WARS Jedi: Fallen Order
]


async def enrich_and_save_game(
    session,
    details_provider: SteamDetailsProvider,
    media_repo: MediaRepository,
    app_id: str,
    default_title: Optional[str] = None
) -> Optional[Game]:
    """
    Fetches real Steam metadata & media, generates 11-D vector, and persists cleanly.
    """
    details = await details_provider.fetch_game_details(app_id)
    if not details:
        logger.warning(f"Failed to fetch details for Steam App ID {app_id}")
        return None

    title = details.get("title") or default_title or f"Steam App {app_id}"
    slug = generate_slug_from_title(title, app_id)

    # Check existing game by external_id or slug
    stmt = select(Game).where((Game.external_id == app_id) | (Game.slug == slug))
    res = await session.execute(stmt)
    game = res.scalars().first()

    # Generate deterministic 11-D vector from real genres, tags, categories
    vector = DeterministicVectorGenerator.generate_vector(
        tags=details.get("tags", []),
        genres=details.get("genres", []),
    )

    if not game:
        game = Game(
            external_id=app_id,
            title=title,
            slug=slug,
            tagline=details.get("tagline"),
            description=details.get("description", f"Authentic Steam title: {title}"),
            cover_image=details.get("cover_image", f"https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{app_id}/header.jpg"),
            banner_image=details.get("banner_image"),
            developer=details.get("developer"),
            publisher=details.get("publisher"),
            release_date=details.get("release_date"),
            base_price=details.get("base_price", 0.0),
            currency=details.get("currency", "USD"),
            critic_score=details.get("critic_score"),
            content_rating=details.get("content_rating", "T"),
            platforms=details.get("platforms", ["PC"]),
            genres=details.get("genres", ["Action"]),
            tags=details.get("tags", ["Steam"]),
            feature_vector=vector,
            game_metadata=details.get("game_metadata", {}),
            ingestion_status="ready",
        )
        session.add(game)
        await session.flush()
    else:
        game.title = title
        game.tagline = details.get("tagline") or game.tagline
        game.description = details.get("description") or game.description
        game.cover_image = details.get("cover_image") or game.cover_image
        game.banner_image = details.get("banner_image") or game.banner_image
        game.developer = details.get("developer") or game.developer
        game.publisher = details.get("publisher") or game.publisher
        if details.get("release_date"):
            game.release_date = details["release_date"]
        game.base_price = details.get("base_price", game.base_price)
        game.currency = details.get("currency", "USD")
        if details.get("critic_score"):
            game.critic_score = details["critic_score"]
        game.platforms = details.get("platforms", game.platforms)
        game.genres = details.get("genres", game.genres)
        game.tags = details.get("tags", game.tags)
        game.feature_vector = vector
        game.ingestion_status = "ready"

    # Link GameExternalId
    stmt_ext = select(GameExternalId).where(
        GameExternalId.game_id == game.id,
        GameExternalId.provider == "steam"
    )
    res_ext = await session.execute(stmt_ext)
    if not res_ext.scalars().first():
        ext_link = GameExternalId(
            game_id=game.id,
            provider="steam",
            external_id=app_id,
            external_url=f"https://store.steampowered.com/app/{app_id}",
            last_synced_at=datetime.now(timezone.utc),
        )
        session.add(ext_link)

    # Save authentic media gallery
    media_items: List[NormalizedMediaItem] = []

    # Primary Cover
    if game.cover_image:
        media_items.append(
            NormalizedMediaItem(
                media_type="cover",
                url=game.cover_image,
                thumbnail_url=game.cover_image,
                provider="steam",
                is_primary=True,
                sort_order=0,
            )
        )

    # Background Hero Banner
    if game.banner_image:
        media_items.append(
            NormalizedMediaItem(
                media_type="background",
                url=game.banner_image,
                thumbnail_url=game.banner_image,
                provider="steam",
                is_primary=False,
                sort_order=0,
            )
        )

    # Authentic Screenshots
    for s in details.get("screenshots", []):
        media_items.append(
            NormalizedMediaItem(
                media_type="screenshot",
                url=s["url"],
                thumbnail_url=s.get("thumbnail_url", s["url"]),
                width=s.get("width", 1920),
                height=s.get("height", 1080),
                provider="steam",
                is_primary=False,
                sort_order=s.get("sort_order", 1),
            )
        )

    if media_items:
        await media_repo.batch_upsert_media(game.id, media_items)

    await session.commit()
    return game


async def run_mass_enrichment(batch_limit: Optional[int] = None):
    logger.info("Starting Asynchronous Steam Batch Enrichment Worker...")

    async with AsyncSessionLocal() as session:
        details_provider = SteamDetailsProvider()
        media_repo = MediaRepository(session)
        ingestion_repo = IngestionRepository(session)

        # 1. Enriched popular curated list first if not already enriched
        unique_popular = list(dict.fromkeys(POPULAR_STEAM_APP_IDS))
        logger.info(f"Checking {len(unique_popular)} high-priority curated titles...")

        for idx, app_id in enumerate(unique_popular):
            try:
                stmt = select(Game).where(Game.external_id == app_id, Game.ingestion_status == "ready")
                existing_ready = await session.scalar(stmt)
                if not existing_ready:
                    g = await enrich_and_save_game(session, details_provider, media_repo, app_id)
                    if g:
                        logger.info(f"[Curated {idx+1}/{len(unique_popular)}] Enriched: {g.title} (AppID: {app_id})")
                    await asyncio.sleep(0.05)
            except Exception as e:
                logger.warning(f"Error enriching curated AppID {app_id}: {e}")

        # 2. Continuous enrichment of pending discovered games
        processed = 0
        while True:
            pending = await ingestion_repo.get_pending_enrichment_games(limit=50)
            if not pending:
                logger.info("All pending games have been enriched!")
                break

            for g in pending:
                try:
                    app_id = g.external_id or g.game_metadata.get("steam_appid")
                    if app_id:
                        await enrich_and_save_game(session, details_provider, media_repo, str(app_id), default_title=g.title)
                    else:
                        g.ingestion_status = "ready"
                        await session.commit()
                    processed += 1
                    if processed % 10 == 0:
                        logger.info(f"[Enrichment Worker] Enriched {processed} games so far...")
                    await asyncio.sleep(0.06)
                except Exception as e:
                    logger.warning(f"Enrichment error for {g.title}: {e}")
                    g.ingestion_status = "failed"
                    await session.commit()

            if batch_limit and processed >= batch_limit:
                logger.info(f"Reached batch limit of {batch_limit}. Worker stopping cleanly.")
                break

        total_in_db = await session.scalar(select(func.count(Game.id)))
        ready_in_db = await session.scalar(select(func.count(Game.id)).where(Game.ingestion_status == "ready"))
        logger.info(f"Enrichment Complete! Total in DB: {total_in_db} | Ready: {ready_in_db}")


if __name__ == "__main__":
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    asyncio.run(run_mass_enrichment(limit))
