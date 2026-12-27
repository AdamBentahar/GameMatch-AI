"""
Steam Store Details Provider.
Fetches full game metadata, pricing, platforms, and screenshots from Steam Store API.
"""

import logging
from typing import Optional, Dict, Any, List
import httpx
from datetime import datetime

logger = logging.getLogger(__name__)


class SteamDetailsProvider:
    def __init__(self, request_timeout: float = 10.0):
        self.request_timeout = request_timeout

    async def fetch_game_details(self, app_id: str) -> Optional[Dict[str, Any]]:
        """
        Fetches detailed store metadata for a given Steam App ID.
        """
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

                # Ensure it is a game, not DLC / hardware / music
                game_type = raw.get("type", "game")
                if game_type not in ["game", "mod"]:
                    return None

                # Extract Platforms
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

                # Extract Genres
                genres = [g.get("description", "") for g in raw.get("genres", []) if g.get("description")]
                if not genres:
                    genres = ["Action", "Indie"]

                # Extract Categories as Tags
                tags = [c.get("description", "") for c in raw.get("categories", []) if c.get("description")]
                tags.extend(genres)

                # Extract Pricing
                price_overview = raw.get("price_overview", {})
                base_price = float(price_overview.get("initial", price_overview.get("final", 0))) / 100.0 if price_overview else 0.0
                currency = price_overview.get("currency", "USD")

                # Extract Release Date
                release_date_str = raw.get("release_date", {}).get("date")
                release_date = None
                if release_date_str:
                    try:
                        release_date = datetime.strptime(release_date_str, "%d %b, %Y")
                    except Exception:
                        pass

                # Extract Screenshots
                screenshots: List[Dict[str, Any]] = []
                for idx, sc in enumerate(raw.get("screenshots", [])):
                    path_full = sc.get("path_full")
                    path_thumb = sc.get("path_thumbnail") or path_full
                    if path_full:
                        screenshots.append({
                            "url": path_full,
                            "thumbnail_url": path_thumb,
                            "width": 1920,
                            "height": 1080,
                            "sort_order": idx + 1,
                        })

                # Content rating (ESRB)
                required_age = int(raw.get("required_age", 0))
                content_rating = "M" if required_age >= 17 else ("T" if required_age >= 13 else "E10+")

                cover_image = raw.get("header_image") or (screenshots[0]["url"] if screenshots else "")
                banner_image = raw.get("background_raw") or raw.get("background") or cover_image

                return {
                    "title": raw.get("name"),
                    "description": raw.get("short_description") or raw.get("about_the_game", ""),
                    "tagline": raw.get("short_description", "")[:250],
                    "cover_image": cover_image,
                    "banner_image": banner_image,
                    "developer": raw.get("developers", ["Unknown"])[0] if raw.get("developers") else None,
                    "publisher": raw.get("publishers", ["Unknown"])[0] if raw.get("publishers") else None,
                    "release_date": release_date,
                    "base_price": base_price,
                    "currency": currency,
                    "critic_score": raw.get("metacritic", {}).get("score"),
                    "content_rating": content_rating,
                    "platforms": platforms,
                    "genres": genres,
                    "tags": list(set(tags)),
                    "screenshots": screenshots,
                    "game_metadata": {
                        "steam_appid": app_id,
                        "controller_support": raw.get("controller_support"),
                        "website": raw.get("website"),
                    }
                }

        except Exception as e:
            logger.warning(f"Failed to fetch Steam details for appid {app_id}: {e}")
            return None
