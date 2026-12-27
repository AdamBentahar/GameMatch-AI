"""
Abstract Game Metadata Provider Interface.
Defines standard contracts for Steam, RAWG, and IGDB provider implementations.
"""

from abc import ABC, abstractmethod
from typing import Optional
from app.schemas.metadata import NormalizedGameRecord


class GameMetadataProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Provider identifier: 'steam', 'rawg', 'igdb'."""
        pass

    @abstractmethod
    def is_configured(self) -> bool:
        """Returns True if required API keys / network clients are available."""
        pass

    @abstractmethod
    async def fetch_game_metadata(
        self,
        external_id: Optional[str] = None,
        title: Optional[str] = None,
    ) -> Optional[NormalizedGameRecord]:
        """
        Fetches full game metadata, descriptions, genres, modes, and media.
        """
        pass

    @abstractmethod
    async def match_identity_by_title(
        self,
        title: str,
    ) -> Optional[str]:
        """
        Searches provider catalogue by title and returns provider's external ID
        for cross-provider identity linking without duplication.
        """
        pass
