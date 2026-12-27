"""
RAWG Metadata Provider.
Fetches story descriptions, playtime estimates, developer studios, and real screenshots from RAWG API.
"""

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
import httpx

from app.ingestion.providers.base import GameMetadataProvider
from app.schemas.metadata import NormalizedGameRecord
from app.schemas.media import NormalizedMediaItem
from app.config.settings import settings

logger = logging.getLogger(__name__)


class RAWGMetadataProvider(GameMetadataProvider):
    def __init__(self, api_key: Optional[str] = None, request_timeout: float = 10.0):
        self.api_key = api_key or getattr(settings, "RAWG_API_KEY", None)
        self.request_timeout = request_timeout

    @property
    def provider_name(self) -> str:
        return "rawg"

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    async def fetch_game_metadata(
        self,
        external_id: Optional[str] = None,
        title: Optional[str] = None,
    ) -> Optional[NormalizedGameRecord]:
        if not self.is_configured():
            return None

        rawg_id = external_id
        if not rawg_id and title:
            rawg_id = await self.match_identity_by_title(title)

        if not rawg_id:
            return None

        url = f"https://api.rawg.io/api/games/{rawg_id}"
        params = {"key": self.api_key}

        try:
            async with httpx.AsyncClient(timeout=self.request_timeout) as client:
                res = await client.get(url, params=params)
                if res.status_code != 200:
                    return None

                raw = res.json()

                # Platforms
                platforms = [p.get("platform", {}).get("name") for p in raw.get("platforms", []) if p.get("platform", {}).get("name")]

                # Genres
                genres = [g.get("name") for g in raw.get("genres", []) if g.get("name")]

                # Tags
                tags = [t.get("name") for t in raw.get("tags", []) if t.get("name")]

                # Developers & Publishers
                developers = [d.get("name") for d in raw.get("developers", []) if d.get("name")]
                publishers = [p.get("name") for p in raw.get("publishers", []) if p.get("name")]

                # Release Date
                release_date_str = raw.get("released")
                release_date = None
                if release_date_str:
                    try:
                        release_date = datetime.strptime(release_date_str, "%Y-%m-%d")
                    except Exception:
                        pass

                # Descriptions
                desc_raw = raw.get("description_raw") or raw.get("description") or ""

                # Playtime
                playtime = float(raw.get("playtime", 0.0)) or None

                # Rating
                user_score = float(raw.get("rating", 0.0)) if raw.get("rating") else None
                critic_score = raw.get("metacritic")

                # Media: Cover and screenshots
                bg_image = raw.get("background_image")
                cover_image = bg_image
                banner_image = raw.get("background_image_additional") or bg_image

                # Fetch screenshots
                screenshots: List[NormalizedMediaItem] = []
                sc_res = await client.get(f"https://api.rawg.io/api/games/{rawg_id}/screenshots", params=params)
                if sc_res.status_code == 200:
                    sc_data = sc_res.json()
                    for idx, item in enumerate(sc_data.get("results", [])):
                        img_url = item.get("image")
                        if img_url:
                            screenshots.append(
                                NormalizedMediaItem(
                                    media_type="screenshot",
                                    url=img_url,
                                    thumbnail_url=img_url,
                                    width=item.get("width", 1920),
                                    height=item.get("height", 1080),
                                    provider=self.provider_name,
                                    external_id=str(item.get("id", idx)),
                                    sort_order=idx + 1,
                                    is_primary=False,
                                )
                            )

                # Content rating
                esrb = raw.get("esrb_rating")
                content_rating = esrb.get("name") if esrb else None

                return NormalizedGameRecord(
                    title=raw.get("name"),
                    original_title=raw.get("name_original") or raw.get("name"),
                    short_description=desc_raw[:300] if desc_raw else None,
                    full_description=desc_raw,
                    storyline=desc_raw if len(desc_raw) > 300 else None,
                    genres=genres,
                    tags=tags,
                    developers=developers,
                    publishers=publishers,
                    release_date=release_date,
                    platforms=platforms,
                    content_rating=content_rating,
                    website=raw.get("website"),
                    critic_score=critic_score,
                    user_score=user_score,
                    playtime_main_hours=playtime,
                    cover_image=cover_image,
                    banner_image=banner_image,
                    screenshots=screenshots[:10],
                    external_ids={"rawg": str(rawg_id)},
                )

        except Exception as e:
            logger.warning(f"RAWG metadata fetch failed for game {rawg_id}: {e}")
            return None

    async def match_identity_by_title(self, title: str) -> Optional[str]:
        if not self.is_configured():
            return None

        url = "https://api.rawg.io/api/games"
        params = {"key": self.api_key, "search": title, "page_size": 1}

        try:
            async with httpx.AsyncClient(timeout=self.request_timeout) as client:
                res = await client.get(url, params=params)
                if res.status_code == 200:
                    data = res.json()
                    results = data.get("results", [])
                    if results:
                        return str(results[0].get("id"))
        except Exception as e:
            logger.debug(f"RAWG identity match failed for '{title}': {e}")
        return None
