"""
Abstract Game Media Provider Interface.
Normalizes external provider image and screenshot payloads into internal schemas.
"""

from abc import ABC, abstractmethod
from typing import Optional
from app.schemas.media import NormalizedGameMedia


class GameMediaProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str:
        pass

    @abstractmethod
    async def fetch_game_media(
        self,
        title: str,
        external_id: Optional[str] = None,
    ) -> Optional[NormalizedGameMedia]:
        """
        Fetches and normalizes game media (cover, screenshots, hero background, artworks).
        """
        pass
