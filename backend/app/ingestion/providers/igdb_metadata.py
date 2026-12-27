"""
IGDB Metadata Provider.
Fetches deep storylines, franchises, game engines, and 1080p authentic screenshots from IGDB API v4.
"""

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
import httpx

from app.ingestion.providers.base import GameMetadataProvider
from app.schemas.metadata import NormalizedGameRecord
from app.schemas.media import NormalizedMediaItem
from app.config.settings import settings

logger = logging.getLogger(__name__)


class IGDBMetadataProvider(GameMetadataProvider):
    def __init__(
        self,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        request_timeout: float = 10.0,
    ):
        self.client_id = client_id or getattr(settings, "IGDB_CLIENT_ID", None)
        self.client_secret = client_secret or getattr(settings, "IGDB_CLIENT_SECRET", None)
        self.request_timeout = request_timeout
        self._access_token: Optional[str] = None

    @property
    def provider_name(self) -> str:
        return "igdb"

    def is_configured(self) -> bool:
        return bool(self.client_id and self.client_secret)

    async def _get_access_token(self) -> Optional[str]:
        if self._access_token:
            return self._access_token
        if not self.is_configured():
            return None

        url = "https://id.twitch.tv/oauth2/token"
        params = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "grant_type": "client_credentials",
        }
        try:
            async with httpx.AsyncClient(timeout=self.request_timeout) as client:
                res = await client.post(url, params=params)
                if res.status_code == 200:
                    self._access_token = res.json().get("access_token")
                    return self._access_token
        except Exception as e:
            logger.warning(f"IGDB token request failed: {e}")
        return None

    def _build_image_url(self, image_id: str, size: str = "t_1080p") -> str:
        return f"https://images.igdb.com/igdb/image/upload/{size}/{image_id}.jpg"

    async def fetch_game_metadata(
        self,
        external_id: Optional[str] = None,
        title: Optional[str] = None,
    ) -> Optional[NormalizedGameRecord]:
        if not self.is_configured():
            return None

        token = await self._get_access_token()
        if not token:
            return None

        igdb_id = external_id
        if not igdb_id and title:
            igdb_id = await self.match_identity_by_title(title)

        if not igdb_id:
            return None

        headers = {
            "Client-ID": self.client_id,
            "Authorization": f"Bearer {token}",
        }

        query = (
            f"fields name, storyline, summary, genres.name, themes.name, franchises.name, "
            f"game_engines.name, first_release_date, platforms.name, cover.image_id, "
            f"screenshots.image_id, artworks.image_id, involved_companies.company.name, "
            f"involved_companies.developer, involved_companies.publisher, total_rating; "
            f"where id = {igdb_id};"
        )

        try:
            async with httpx.AsyncClient(timeout=self.request_timeout) as client:
                res = await client.post("https://api.igdb.com/v4/games", data=query, headers=headers)
                if res.status_code != 200:
                    return None

                items = res.json()
                if not items:
                    return None

                raw = items[0]

                # Genres & Themes
                genres = [g.get("name") for g in raw.get("genres", []) if g.get("name")]
                themes = [t.get("name") for t in raw.get("themes", []) if t.get("name")]
                tags = list(set(genres + themes))

                # Companies
                developers = []
                publishers = []
                for comp in raw.get("involved_companies", []):
                    name = comp.get("company", {}).get("name")
                    if name:
                        if comp.get("developer"):
                            developers.append(name)
                        if comp.get("publisher"):
                            publishers.append(name)

                # Platforms
                platforms = [p.get("name") for p in raw.get("platforms", []) if p.get("name")]

                # Release Date
                rel_ts = raw.get("first_release_date")
                release_date = datetime.fromtimestamp(rel_ts, tz=timezone.utc) if rel_ts else None

                # Franchises & Game Engines
                franchises = [f.get("name") for f in raw.get("franchises", []) if f.get("name")]
                engines = [e.get("name") for e in raw.get("game_engines", []) if e.get("name")]

                # Media
                cover_id = raw.get("cover", {}).get("image_id")
                cover_image = self._build_image_url(cover_id, "t_cover_big") if cover_id else None

                screenshots: List[NormalizedMediaItem] = []
                for idx, sc in enumerate(raw.get("screenshots", [])):
                    sc_id = sc.get("image_id")
                    if sc_id:
                        screenshots.append(
                            NormalizedMediaItem(
                                media_type="screenshot",
                                url=self._build_image_url(sc_id, "t_1080p"),
                                thumbnail_url=self._build_image_url(sc_id, "t_thumb"),
                                width=1920,
                                height=1080,
                                provider=self.provider_name,
                                external_id=str(sc_id),
                                sort_order=idx + 1,
                                is_primary=False,
                            )
                        )

                return NormalizedGameRecord(
                    title=raw.get("name"),
                    short_description=raw.get("summary"),
                    full_description=raw.get("summary"),
                    storyline=raw.get("storyline"),
                    genres=genres,
                    tags=tags,
                    developers=developers,
                    publishers=publishers,
                    release_date=release_date,
                    platforms=platforms,
                    game_engine=engines[0] if engines else None,
                    franchises=franchises,
                    critic_score=int(raw.get("total_rating")) if raw.get("total_rating") else None,
                    cover_image=cover_image,
                    screenshots=screenshots[:10],
                    external_ids={"igdb": str(igdb_id)},
                )

        except Exception as e:
            logger.warning(f"IGDB metadata fetch failed for {igdb_id}: {e}")
            return None

    async def match_identity_by_title(self, title: str) -> Optional[str]:
        if not self.is_configured():
            return None

        token = await self._get_access_token()
        if not token:
            return None

        headers = {
            "Client-ID": self.client_id,
            "Authorization": f"Bearer {token}",
        }
        clean_title = title.replace('"', '')
        query = f'search "{clean_title}"; fields id, name; limit 1;'

        try:
            async with httpx.AsyncClient(timeout=self.request_timeout) as client:
                res = await client.post("https://api.igdb.com/v4/games", data=query, headers=headers)
                if res.status_code == 200:
                    items = res.json()
                    if items:
                        return str(items[0].get("id"))
        except Exception as e:
            logger.debug(f"IGDB title match failed for '{title}': {e}")
        return None
