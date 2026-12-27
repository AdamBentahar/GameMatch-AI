"""
RAWG Game Media Provider Adapter.
Normalizes RAWG background images and screenshot endpoints into internal GameMedia structure.
"""

import logging
from typing import Optional, List
import httpx
from app.media.provider import GameMediaProvider
from app.schemas.media import NormalizedGameMedia, NormalizedMediaItem

logger = logging.getLogger(__name__)


class RAWGMediaProvider(GameMediaProvider):
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key

    @property
    def provider_name(self) -> str:
        return "rawg"

    def is_configured(self) -> bool:
        return bool(self.api_key)

    async def fetch_game_media(
        self,
        title: str,
        external_id: Optional[str] = None,
    ) -> Optional[NormalizedGameMedia]:
        if not self.is_configured():
            return None

        params = {
            "key": self.api_key,
            "search": title,
            "page_size": 1,
        }

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                res = await client.get("https://api.rawg.io/api/games", params=params)
                if res.status_code != 200:
                    return None

                data = res.json()
                results = data.get("results", [])
                if not results:
                    return None

                game_raw = results[0]
                rawg_game_id = game_raw.get("id")

                # Cover / background
                bg_url = game_raw.get("background_image")
                cover_item: Optional[NormalizedMediaItem] = None
                bg_item: Optional[NormalizedMediaItem] = None

                if bg_url:
                    cover_item = NormalizedMediaItem(
                        media_type="cover",
                        url=bg_url,
                        thumbnail_url=bg_url,
                        provider=self.provider_name,
                        external_id=str(rawg_game_id),
                        sort_order=0,
                        is_primary=True,
                    )
                    bg_item = NormalizedMediaItem(
                        media_type="background",
                        url=bg_url,
                        thumbnail_url=bg_url,
                        provider=self.provider_name,
                        external_id=str(rawg_game_id),
                        sort_order=0,
                        is_primary=False,
                    )

                # Fetch detailed screenshots endpoint
                screenshots: List[NormalizedMediaItem] = []
                if rawg_game_id:
                    sc_res = await client.get(
                        f"https://api.rawg.io/api/games/{rawg_game_id}/screenshots",
                        params={"key": self.api_key},
                    )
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
                                        external_id=str(item.get("id")),
                                        sort_order=idx + 1,
                                        is_primary=False,
                                    )
                                )

                # Fallback to inline short_screenshots if detail request was empty
                if not screenshots:
                    for idx, sc in enumerate(game_raw.get("short_screenshots", [])):
                        img_url = sc.get("image")
                        if img_url:
                            screenshots.append(
                                NormalizedMediaItem(
                                    media_type="screenshot",
                                    url=img_url,
                                    thumbnail_url=img_url,
                                    provider=self.provider_name,
                                    external_id=str(sc.get("id")),
                                    sort_order=idx + 1,
                                    is_primary=False,
                                )
                            )

                return NormalizedGameMedia(
                    cover=cover_item,
                    background=bg_item,
                    screenshots=screenshots[:12],
                )

        except Exception as e:
            logger.warning(f"RAWG fetch failed for '{title}': {e}")
            return None
