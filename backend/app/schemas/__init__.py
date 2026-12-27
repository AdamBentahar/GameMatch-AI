"""
Pydantic Schemas export.
"""

from app.schemas.auth import (
    SignupRequest,
    LoginRequest,
    TokenResponse,
    RefreshTokenRequest,
)
from app.schemas.user import (
    UserResponse,
    UserUpdatePreferences,
    TasteProfileDimension,
    TasteProfileResponse,
)
from app.schemas.game import (
    GameBase,
    GameResponse,
    GameSummary,
    GameSearchFilter,
    PaginatedGamesResponse,
)
from app.schemas.rating import (
    RatingCreateRequest,
    RatingBatchCreateRequest,
    RatingResponse,
    RatingWithGameResponse,
)
from app.schemas.recommendation import (
    DimensionContribution,
    RecommendationItem,
    RecommendationListResponse,
    RecommendationFeedbackRequest,
)
from app.schemas.compare import (
    GameCompareItem,
    CompareResponse,
)
from app.schemas.ai import (
    AIExplanationRequest,
    AIExplanationPayload,
    AIExplanationContext,
)
from app.schemas.analytics import (
    AnalyticsEventCreate,
    AnalyticsEventResponse,
)
from app.schemas.media import (
    GameMediaBase,
    GameMediaCreate,
    GameMediaResponse,
    NormalizedMediaItem,
    NormalizedGameMedia,
    GameMediaGalleryResponse,
)
from app.schemas.ingestion import (
    CatalogueImportJobBase,
    CatalogueImportJobCreate,
    CatalogueImportJobResponse,
    CatalogueStatsResponse,
    ExternalGameIdResponse,
    DiscoveredGamePayload,
)

__all__ = [
    "SignupRequest",
    "LoginRequest",
    "TokenResponse",
    "RefreshTokenRequest",
    "UserResponse",
    "UserUpdatePreferences",
    "TasteProfileDimension",
    "TasteProfileResponse",
    "GameBase",
    "GameResponse",
    "GameSummary",
    "GameSearchFilter",
    "PaginatedGamesResponse",
    "RatingCreateRequest",
    "RatingBatchCreateRequest",
    "RatingResponse",
    "RatingWithGameResponse",
    "DimensionContribution",
    "RecommendationItem",
    "RecommendationListResponse",
    "RecommendationFeedbackRequest",
    "GameCompareItem",
    "CompareResponse",
    "AIExplanationRequest",
    "AIExplanationPayload",
    "AIExplanationContext",
    "AnalyticsEventCreate",
    "AnalyticsEventResponse",
    "GameMediaBase",
    "GameMediaCreate",
    "GameMediaResponse",
    "NormalizedMediaItem",
    "NormalizedGameMedia",
    "GameMediaGalleryResponse",
    "CatalogueImportJobBase",
    "CatalogueImportJobCreate",
    "CatalogueImportJobResponse",
    "CatalogueStatsResponse",
    "ExternalGameIdResponse",
    "DiscoveredGamePayload",
]


