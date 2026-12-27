"""
IGDB Game Media Provider Adapter.
Normalizes IGDB cover and screenshot endpoints into internal GameMedia structure.
"""

import logging
from typing import Optional, List
import httpx
from app.media.provider import GameMediaProvider
from app.schemas.media import NormalizedGameMedia, NormalizedMediaItem

logger = logging.getLogger(__name__)


class IGDBMediaProvider(GameMediaProvider):
    def __init__(self, client_id: Optional[str] = None, client_secret: Optional[str] = None):
        self.client_id = client_id
        self.client_secret = client_secret
        self._access_token: Optional[str] = None

    @property
    def provider_name(self) -> str:
        return "igdb"

    def is_configured(self) -> bool:
        return bool(self.client_id and self.client_secret)

    def _build_igdb_url(self, image_id: str, size: str = "t_1080p") -> str:
        return f"https://images.igdb.com/igdb/image/upload/{size}/{image_id}.jpg"

    async def _get_access_token(self) -> Optional[str]:
        if self._access_token:
            return self._access_token
        if not self.is_configured():
            return None

        try:
            auth_url = f"https://id.twitch.tv/oauth2/token?client_id={self.client_id}&client_secret={self.client_secret}&grant_type=client_credentials"
            async with httpx.AsyncClient(timeout=6.0) as client:
                res = await client.post(auth_url)
                if res.status_code == 200:
                    data = res.json()
                    self._access_token = data.get("access_token")
                    return self._access_token
        except Exception as e:
            logger.warning(f"IGDB token acquisition failed: {e}")
        return None

    async def fetch_game_media(
        self,
        title: str,
        external_id: Optional[str] = None,
    ) -> Optional[NormalizedGameMedia]:
        if not self.is_configured():
            return None

        token = await self._get_access_token()
        if not token:
            return None

        headers = {
            "Client-ID": self.client_id,
            "Authorization": f"Bearer {token}",
        }

        query = f"""
            fields name, cover.image_id, screenshots.image_id, artworks.image_id;
            search "{title}";
            limit 1;
        """

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                res = await client.post(
                    "https://api.igdb.com/v4/games",
                    headers=headers,
                    content=query,
                )
                if res.status_code != 200:
                    return None

                data = res.json()
                if not data or not isinstance(data, list):
                    return None

                game_data = data[0]

                cover_item: Optional[NormalizedMediaItem] = None
                if "cover" in game_data and "image_id" in game_data["cover"]:
                    img_id = game_data["cover"]["image_id"]
                    cover_item = NormalizedMediaItem(
                        media_type="cover",
                        url=self._build_igdb_url(img_id, "t_cover_big"),
                        thumbnail_url=self._build_igdb_url(img_id, "t_thumb"),
                        provider=self.provider_name,
                        external_id=str(img_id),
                        sort_order=0,
                        is_primary=True,
                    )

                screenshots: List[NormalizedMediaItem] = []
                for idx, sc in enumerate(game_data.get("screenshots", [])):
                    if "image_id" in sc:
                        img_id = sc["image_id"]
                        screenshots.append(
                            NormalizedMediaItem(
                                media_type="screenshot",
                                url=self._build_igdb_url(img_id, "t_1080p"),
                                thumbnail_url=self._build_igdb_url(img_id, "t_thumb"),
                                width=1920,
                                height=1080,
                                provider=self.provider_name,
                                external_id=str(img_id),
                                sort_order=idx + 1,
                                is_primary=False,
                            )
                        )

                artworks: List[NormalizedMediaItem] = []
                for idx, art in enumerate(game_data.get("artworks", [])):
                    if "image_id" in art:
                        img_id = art["image_id"]
                        artworks.append(
                            NormalizedMediaItem(
                                media_type="artwork",
                                url=self._build_igdb_url(img_id, "t_1080p"),
                                thumbnail_url=self._build_igdb_url(img_id, "t_thumb"),
                                provider=self.provider_name,
                                external_id=str(img_id),
                                sort_order=idx,
                                is_primary=False,
                            )
                        )

                # Hero background from top artwork or screenshot
                bg_item: Optional[NormalizedMediaItem] = None
                if artworks:
                    bg_item = NormalizedMediaItem(
                        media_type="background",
                        url=artworks[0].url,
                        thumbnail_url=artworks[0].thumbnail_url,
                        provider=self.provider_name,
                        external_id=artworks[0].external_id,
                        sort_order=0,
                        is_primary=False,
                    )
                elif screenshots:
                    bg_item = NormalizedMediaItem(
                        media_type="background",
                        url=screenshots[0].url,
                        thumbnail_url=screenshots[0].thumbnail_url,
                        provider=self.provider_name,
                        external_id=screenshots[0].external_id,
                        sort_order=0,
                        is_primary=False,
                    )

                return NormalizedGameMedia(
                    cover=cover_item,
                    background=bg_item,
                    screenshots=screenshots[:12],
                    artworks=artworks[:6],
                )

        except Exception as e:
            logger.warning(f"IGDB fetch failed for '{title}': {e}")
            return None
