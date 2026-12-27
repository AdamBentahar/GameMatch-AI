"""
Local / Fallback Game Media Provider.
Provides high-resolution screenshots, banners, and covers from the curated seed catalog.
"""

from typing import Optional, Dict, Any, List
from app.media.provider import GameMediaProvider
from app.schemas.media import NormalizedGameMedia, NormalizedMediaItem


class LocalMediaProvider(GameMediaProvider):
    def __init__(self, catalog: Optional[List[Dict[str, Any]]] = None):
        self._catalog_map: Dict[str, Dict[str, Any]] = {}
        if catalog:
            for g in catalog:
                self._catalog_map[g["title"].lower()] = g
                if "slug" in g:
                    self._catalog_map[g["slug"].lower()] = g

    @property
    def provider_name(self) -> str:
        return "local_seed"

    async def fetch_game_media(
        self,
        title: str,
        external_id: Optional[str] = None,
    ) -> Optional[NormalizedGameMedia]:
        g = self._catalog_map.get(title.lower())
        if not g:
            return None

        cover_url = g.get("cover_image", "")
        banner_url = g.get("banner_image") or cover_url
        screenshots_data = g.get("game_metadata", {}).get("screenshots", [])

        cover_item = NormalizedMediaItem(
            media_type="cover",
            url=cover_url,
            thumbnail_url=cover_url,
            provider=self.provider_name,
            sort_order=0,
            is_primary=True,
        )

        bg_item = NormalizedMediaItem(
            media_type="background",
            url=banner_url,
            thumbnail_url=banner_url,
            provider=self.provider_name,
            sort_order=0,
            is_primary=False,
        )

        screenshots: List[NormalizedMediaItem] = []
        for idx, sc_url in enumerate(screenshots_data):
            screenshots.append(
                NormalizedMediaItem(
                    media_type="screenshot",
                    url=sc_url if isinstance(sc_url, str) else sc_url.get("url"),
                    thumbnail_url=sc_url if isinstance(sc_url, str) else sc_url.get("thumbnail_url", sc_url.get("url")),
                    width=1920,
                    height=1080,
                    provider=self.provider_name,
                    sort_order=idx + 1,
                    is_primary=False,
                )
            )

        return NormalizedGameMedia(
            cover=cover_item,
            background=bg_item,
            screenshots=screenshots,
        )
