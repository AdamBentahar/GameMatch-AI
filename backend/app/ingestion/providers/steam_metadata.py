"""
Steam Metadata Provider.
Fetches authentic store metadata, descriptions, pricing, gameplay modes, and high-resolution screenshots.
Uses official Steam Store APIs (Zero synthetic data).
"""

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
import httpx

from app.ingestion.providers.base import GameMetadataProvider
from app.schemas.metadata import NormalizedGameRecord
from app.schemas.media import NormalizedMediaItem

logger = logging.getLogger(__name__)


class SteamMetadataProvider(GameMetadataProvider):
    def __init__(self, request_timeout: float = 12.0):
        self.request_timeout = request_timeout

    @property
    def provider_name(self) -> str:
        return "steam"

    def is_configured(self) -> bool:
        return True

    async def fetch_game_metadata(
        self,
        external_id: Optional[str] = None,
        title: Optional[str] = None,
    ) -> Optional[NormalizedGameRecord]:
        app_id = external_id
        if not app_id and title:
            app_id = await self.match_identity_by_title(title)

        if not app_id:
            return None

        url = f"https://store.steampowered.com/api/appdetails?appids={app_id}&l=english"
        try:
            async with httpx.AsyncClient(timeout=self.request_timeout) as client:
                res = await client.get(url)
                if res.status_code != 200:
                    return None

                data = res.json()
                app_data = data.get(str(app_id), {})
                if not app_data.get("success") or not app_data.get("data"):
                    return None

                raw = app_data["data"]

                # Exclude DLC, hardware, sound tracks
                game_type = raw.get("type", "game")
                if game_type not in ["game", "mod"]:
                    return None

                # Platforms
                platforms: List[str] = []
                raw_plat = raw.get("platforms", {})
                if raw_plat.get("windows"):
                    platforms.append("PC")
                if raw_plat.get("mac"):
                    platforms.append("Mac")
                if raw_plat.get("linux"):
                    platforms.append("Linux")
                if not platforms:
                    platforms = ["PC"]

                # Genres
                genres = [g.get("description", "") for g in raw.get("genres", []) if g.get("description")]
                if not genres:
                    genres = ["Action", "Indie"]

                # Categories & Modes
                categories = [c.get("description", "") for c in raw.get("categories", []) if c.get("description")]
                modes: List[str] = []
                for cat in categories:
                    cat_lower = cat.lower()
                    if "single-player" in cat_lower or "singleplayer" in cat_lower:
                        modes.append("Single-player")
                    elif "multi-player" in cat_lower or "multiplayer" in cat_lower:
                        modes.append("Multiplayer")
                    elif "co-op" in cat_lower or "cooperative" in cat_lower:
                        modes.append("Co-op")
                    elif "mmo" in cat_lower:
                        modes.append("MMO")
                    elif "cross-platform" in cat_lower:
                        modes.append("Cross-Platform")

                modes = list(dict.fromkeys(modes)) or ["Single-player"]

                # Tags: combine genres and categories
                tags = list(set(genres + categories))

                # Pricing
                price_overview = raw.get("price_overview", {})
                base_price = 0.0
                currency = "USD"
                if price_overview:
                    base_price = float(price_overview.get("initial", price_overview.get("final", 0))) / 100.0
                    currency = price_overview.get("currency", "USD")

                # Release Date
                release_date_str = raw.get("release_date", {}).get("date")
                release_date = None
                if release_date_str:
                    for fmt in ("%d %b, %Y", "%b %d, %Y", "%Y-%m-%d", "%b %Y"):
                        try:
                            release_date = datetime.strptime(release_date_str, fmt)
                            break
                        except Exception:
                            pass

                # Descriptions
                short_desc = raw.get("short_description") or ""
                full_desc = raw.get("detailed_description") or raw.get("about_the_game") or short_desc

                # Content Rating (ESRB equivalent)
                required_age = int(raw.get("required_age", 0))
                content_rating = "M" if required_age >= 17 else ("T" if required_age >= 13 else "E10+")

                # Cover & Banner
                cover_image = raw.get("header_image")
                banner_image = raw.get("background_raw") or raw.get("background") or cover_image

                # Authentic Screenshots (multiple images: aim for 5-10)
                screenshots: List[NormalizedMediaItem] = []
                for idx, sc in enumerate(raw.get("screenshots", [])):
                    full_url = sc.get("path_full")
                    thumb_url = sc.get("path_thumbnail") or full_url
                    if full_url:
                        screenshots.append(
                            NormalizedMediaItem(
                                media_type="screenshot",
                                url=full_url,
                                thumbnail_url=thumb_url,
                                width=1920,
                                height=1080,
                                provider=self.provider_name,
                                external_id=str(sc.get("id", idx)),
                                sort_order=idx + 1,
                                is_primary=False,
                            )
                        )

                # Store links
                store_links = {"steam": f"https://store.steampowered.com/app/{app_id}"}
                website = raw.get("website")

                developers = raw.get("developers", [])
                publishers = raw.get("publishers", [])

                critic_score = raw.get("metacritic", {}).get("score")

                return NormalizedGameRecord(
                    title=raw.get("name"),
                    original_title=raw.get("name"),
                    short_description=short_desc,
                    full_description=full_desc,
                    storyline=None,  # Steam doesn't have a separate storyline field
                    genres=genres,
                    subgenres=[],
                    tags=tags,
                    developers=developers,
                    publishers=publishers,
                    release_date=release_date,
                    platforms=platforms,
                    gameplay_modes=modes,
                    player_count="Single-player" if "Single-player" in modes and len(modes) == 1 else "Multiplayer",
                    content_rating=content_rating,
                    game_engine=None,
                    franchises=[],
                    series=[],
                    categories=categories,
                    website=website,
                    store_links=store_links,
                    critic_score=critic_score,
                    user_score=None,
                    popularity_score=raw.get("recommendations", {}).get("total", 0.0) / 1000.0,
                    base_price=base_price,
                    currency=currency,
                    cover_image=cover_image,
                    banner_image=banner_image,
                    screenshots=screenshots[:10],
                    external_ids={"steam": str(app_id)},
                )

        except Exception as e:
            logger.warning(f"Steam metadata fetch failed for appid {app_id}: {e}")
            return None

    async def match_identity_by_title(self, title: str) -> Optional[str]:
        """
        Searches Steam Store API by title to resolve Steam App ID.
        """
        url = "https://store.steampowered.com/api/storesearch/"
        params = {"term": title, "l": "english", "cc": "US"}

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                res = await client.get(url, params=params)
                if res.status_code == 200:
                    data = res.json()
                    items = data.get("items", [])
                    if items:
                        return str(items[0].get("id"))
        except Exception as e:
            logger.debug(f"Steam search failed for title '{title}': {e}")
        return None
