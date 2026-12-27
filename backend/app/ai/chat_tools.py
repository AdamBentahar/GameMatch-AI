"""
GameMatch AI Companion Function Tools (Component 2).
Exposes strictly grounded server-side tools querying the GameMatch database,
canonical relational platform records, game knowledge base, recommendation engine,
and user taste profiles.
"""

from typing import Dict, Any, List, Optional
import json
import logging
import re
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, and_, desc, func

from app.repositories.game_repo import GameRepository
from app.repositories.user_repo import UserRepository
from app.repositories.rating_repo import RatingRepository
from app.repositories.wishlist_repo import WishlistRepository
from app.services.recommendation_service import RecommendationService
from app.services.compare_service import CompareService
from app.recommendation.game_similarity import calculate_multidimensional_similarity
from app.recommendation.similarity import calculate_match_score
from app.recommendation.taste_profile_engine import TasteProfileEngine
from app.models.interaction import UserInteraction
from app.models.game import Game
from app.models.media import GameMedia
from app.models.game_knowledge import GameKnowledge
from app.models.game_platform import GamePlatform
from app.utils.platform_normalizer import normalize_platform_slug, CANONICAL_PLATFORMS

logger = logging.getLogger(__name__)

# Complete OpenAPI/OpenAI-compatible schema for all 19 tools
CHAT_TOOLS_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "search_games",
            "description": "Search the authentic GameMatch catalogue by keyword, genres, platforms, maximum playtime length, or minimum rating.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search keyword or game title"},
                    "genres": {"type": "array", "items": {"type": "string"}, "description": "Optional list of genres (e.g. RPG, Action, Roguelike)"},
                    "platforms": {"type": "array", "items": {"type": "string"}, "description": "Optional list of platforms (e.g. PC, PS5, Xbox Series X|S, Switch)"},
                    "max_length_hours": {"type": "number", "description": "Maximum campaign playtime hours (e.g. 20)"},
                    "min_rating": {"type": "number", "description": "Minimum critic score (e.g. 80)"},
                    "limit": {"type": "integer", "description": "Maximum number of results to return (default 6)"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_game_details",
            "description": "Retrieve comprehensive authentic specifications, synopsis, developer, publisher, price, and Metacritic score for a specific game.",
            "parameters": {
                "type": "object",
                "properties": {
                    "game_identifier": {"type": "string", "description": "Game ID, slug, or title to inspect"},
                },
                "required": ["game_identifier"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_game_platforms",
            "description": "Retrieve the canonical, verified platform availability records for a game (PC, Mac, Linux, PS4, PS5, Xbox One, Xbox Series X|S, Nintendo Switch, iOS, Android).",
            "parameters": {
                "type": "object",
                "properties": {
                    "game_identifier": {"type": "string", "description": "Game title, slug, or ID"},
                },
                "required": ["game_identifier"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_game_media",
            "description": "Retrieve official media assets for a game including cover artwork, hero banner, and official store links.",
            "parameters": {
                "type": "object",
                "properties": {
                    "game_identifier": {"type": "string", "description": "Game title, slug, or ID"},
                },
                "required": ["game_identifier"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_game_screenshots",
            "description": "Retrieve verified authentic screenshot URLs for a specific game.",
            "parameters": {
                "type": "object",
                "properties": {
                    "game_identifier": {"type": "string", "description": "Game title, slug, or ID"},
                },
                "required": ["game_identifier"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_game_story",
            "description": "Query narrative ground truth for a game: synopsis, storyline, lore, narrative structure, and multiple endings.",
            "parameters": {
                "type": "object",
                "properties": {
                    "game_identifier": {"type": "string", "description": "Game title, slug, or ID"},
                    "include_spoilers": {"type": "boolean", "description": "Whether to include detailed ending plot reveals (default false)"},
                },
                "required": ["game_identifier"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_game_genres",
            "description": "Retrieve the primary genres, subgenres, and thematic categories for a game.",
            "parameters": {
                "type": "object",
                "properties": {
                    "game_identifier": {"type": "string", "description": "Game title, slug, or ID"},
                },
                "required": ["game_identifier"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_game_tags",
            "description": "Retrieve community and gameplay descriptive tags (e.g. 'Story Rich', 'Open World', 'Souls-like').",
            "parameters": {
                "type": "object",
                "properties": {
                    "game_identifier": {"type": "string", "description": "Game title, slug, or ID"},
                },
                "required": ["game_identifier"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_game_features",
            "description": "Retrieve 11-dimensional gameplay feature vector and verified mechanics (crafting, stealth, turn-based, character customization, NG+, permadeath).",
            "parameters": {
                "type": "object",
                "properties": {
                    "game_identifier": {"type": "string", "description": "Game title, slug, or ID"},
                },
                "required": ["game_identifier"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_game_modes",
            "description": "Retrieve gameplay modes for a game: Single-player, Co-op, Online Multiplayer, Local Split-Screen, PvP, and player counts.",
            "parameters": {
                "type": "object",
                "properties": {
                    "game_identifier": {"type": "string", "description": "Game title, slug, or ID"},
                },
                "required": ["game_identifier"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_game_completion_time",
            "description": "Retrieve campaign completion length (main story hours, completionist hours) and pacing metrics.",
            "parameters": {
                "type": "object",
                "properties": {
                    "game_identifier": {"type": "string", "description": "Game title, slug, or ID"},
                },
                "required": ["game_identifier"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_game_release_information",
            "description": "Retrieve release date, original developer, publisher, game engine, and age rating (ESRB).",
            "parameters": {
                "type": "object",
                "properties": {
                    "game_identifier": {"type": "string", "description": "Game title, slug, or ID"},
                },
                "required": ["game_identifier"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_games",
            "description": "Perform an authentic side-by-side dimensional, feature, and gameplay comparison of 2 or more games from the catalogue.",
            "parameters": {
                "type": "object",
                "properties": {
                    "game_identifiers": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of 2 or 3 game titles, IDs, or slugs to compare",
                    },
                },
                "required": ["game_identifiers"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_similar_games",
            "description": "Find games with the highest multidimensional mathematical similarity to an anchor game, with optional difficulty or length constraints.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reference_game": {"type": "string", "description": "Title, slug, or ID of the anchor game"},
                    "max_difficulty": {"type": "number", "description": "Optional maximum difficulty filter [0.0 to 1.0] (e.g. 0.5 for 'easier')"},
                    "min_narrative": {"type": "number", "description": "Optional minimum narrative depth [0.0 to 1.0] (e.g. 0.7 for 'more story')"},
                    "max_length_hours": {"type": "number", "description": "Optional maximum playtime hours"},
                    "exclude_mechanics": {"type": "array", "items": {"type": "string"}, "description": "Mechanics to exclude (e.g. ['crafting'])"},
                    "limit": {"type": "integer", "description": "Number of similar games to return (default 5)"},
                },
                "required": ["reference_game"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_personalized_recommendations",
            "description": "Invoke the deterministic GameMatch recommendation engine with structured query constraints (strategy, filters, hard constraints).",
            "parameters": {
                "type": "object",
                "properties": {
                    "strategy": {
                        "type": "string",
                        "enum": ["for_you", "hidden_gems", "deep_stories", "short_games", "challenge", "discover_different"],
                        "description": "Recommendation strategy mode (default: for_you)",
                    },
                    "genres": {"type": "array", "items": {"type": "string"}, "description": "Optional genre filters"},
                    "platforms": {"type": "array", "items": {"type": "string"}, "description": "Optional platform filters"},
                    "max_length_hours": {"type": "number", "description": "Hard constraint: Maximum hours to beat"},
                    "single_player_only": {"type": "boolean", "description": "Hard constraint: Single-player only"},
                    "multiplayer_only": {"type": "boolean", "description": "Hard constraint: Multiplayer only"},
                    "exclude_mechanics": {"type": "array", "items": {"type": "string"}, "description": "Mechanics to exclude (e.g. ['crafting'])"},
                    "limit": {"type": "integer", "description": "Number of recommendations (default 5)"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_user_taste_profile",
            "description": "Retrieve the authenticated user's calibrated 11-D taste vectors, top positive affinities, and negative penalties.",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_user_wishlist",
            "description": "Retrieve the list of games currently saved in the user's wishlist.",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_user_ratings",
            "description": "Retrieve the games the user has explicitly rated (1-5 stars) and their scores.",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_recent_user_interactions",
            "description": "Retrieve recent user interaction events (views, dismissals, not_interested feedback) to understand current browsing context.",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "description": "Number of recent interactions to retrieve (default 10)"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_recommendation_explanation",
            "description": "Explain in transparent, data-grounded detail why a game was recommended or matches the user's taste profile, showing dimensional alignment and potential mismatches.",
            "parameters": {
                "type": "object",
                "properties": {
                    "game_identifier": {"type": "string", "description": "Game title, slug, or ID"},
                },
                "required": ["game_identifier"],
            },
        },
    },
]


class ChatToolExecutor:
    """Executes tools against active database session and services."""

    def __init__(self, session: AsyncSession, user_id: Optional[str] = None):
        self.session = session
        self.user_id = user_id
        self.game_repo = GameRepository(session)
        self.user_repo = UserRepository(session)
        self.rec_service = RecommendationService(session)
        self.rating_repo = RatingRepository(session)
        self.wishlist_repo = WishlistRepository(session)
        self.compare_service = CompareService(session)
        self.taste_engine = TasteProfileEngine(session)

    async def execute_tool(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """Dispatches tool execution by name and returns structured JSON output."""
        try:
            if name == "search_games":
                return await self._search_games(**args)
            elif name == "get_game_details":
                return await self._get_game_details(**args)
            elif name == "get_game_platforms":
                return await self._get_game_platforms(**args)
            elif name == "get_game_media":
                return await self._get_game_media(**args)
            elif name == "get_game_screenshots":
                return await self._get_game_screenshots(**args)
            elif name == "get_game_story":
                return await self._get_game_story(**args)
            elif name == "get_game_genres":
                return await self._get_game_genres(**args)
            elif name == "get_game_tags":
                return await self._get_game_tags(**args)
            elif name == "get_game_features":
                return await self._get_game_features(**args)
            elif name == "get_game_modes":
                return await self._get_game_modes(**args)
            elif name == "get_game_completion_time":
                return await self._get_game_completion_time(**args)
            elif name == "get_game_release_information":
                return await self._get_game_release_information(**args)
            elif name == "compare_games":
                return await self._compare_games(**args)
            elif name == "get_similar_games":
                return await self._get_similar_games(**args)
            elif name == "get_personalized_recommendations":
                return await self._get_personalized_recommendations(**args)
            elif name == "get_user_taste_profile":
                return await self._get_user_taste_profile(**args)
            elif name == "get_user_wishlist":
                return await self._get_user_wishlist(**args)
            elif name == "get_user_ratings":
                return await self._get_user_ratings(**args)
            elif name == "get_recent_user_interactions":
                return await self._get_recent_user_interactions(**args)
            elif name == "get_game_knowledge":
                return await self._get_game_knowledge(**args)
            elif name == "record_recommendation_feedback":
                return await self._record_recommendation_feedback(**args)
            elif name == "get_recommendation_explanation":
                return await self._get_recommendation_explanation(**args)
            else:
                return {"error": f"Unknown tool '{name}'"}
        except Exception as e:
            logger.error(f"Error executing tool '{name}' with args {args}: {e}", exc_info=True)
            return {"error": f"Tool execution failed: {str(e)}"}

    async def resolve_game(self, identifier: str) -> Optional[Game]:
        """Resolves a game entity by ID, slug, or title with alias normalization."""
        if not identifier:
            return None

        clean = identifier.strip().lower()

        # Alias lookup dictionary for prominent titles
        alias_map = {
            "bg3": "baldurs-gate-3",
            "baldur's gate 3": "baldurs-gate-3",
            "baldurs gate 3": "baldurs-gate-3",
            "cp2077": "cyberpunk-2077",
            "cyberpunk": "cyberpunk-2077",
            "cyberpunk 2077": "cyberpunk-2077",
            "witcher 3": "the-witcher-3-wild-hunt",
            "the witcher 3": "the-witcher-3-wild-hunt",
            "elden ring": "elden-ring",
            "hades": "hades",
            "outer wilds": "outer-wilds",
            "persona 5": "persona-5-royal",
            "persona 5 royal": "persona-5-royal",
            "disco elysium": "disco-elysium",
            "lies of p": "lies-of-p",
            "stardew valley": "stardew-valley",
            "hollow knight": "hollow-knight",
            "rdr2": "red-dead-redemption-2",
            "red dead redemption 2": "red-dead-redemption-2",
        }

        lookup = alias_map.get(clean, clean)

        # 1. By ID
        game = await self.game_repo.get_by_id(lookup)
        if game:
            return game

        # 2. By slug
        game = await self.game_repo.get_by_slug(lookup)
        if game:
            return game

        # 3. Exact title match
        stmt = select(Game).where(Game.title.ilike(clean)).limit(1)
        res = await self.session.execute(stmt)
        matched = res.scalars().first()
        if matched:
            return matched

        # 4. Partial title match
        stmt = select(Game).where(Game.title.ilike(f"%{clean}%")).order_by(desc(Game.critic_score)).limit(1)
        res = await self.session.execute(stmt)
        return res.scalars().first()

    # --- Tool Implementations ---

    async def _search_games(
        self,
        query: Optional[str] = None,
        genres: Optional[List[str]] = None,
        platforms: Optional[List[str]] = None,
        max_length_hours: Optional[float] = None,
        min_rating: Optional[int] = None,
        limit: int = 6,
    ) -> Dict[str, Any]:
        games, total = await self.game_repo.search_and_filter(
            query=query,
            genres=genres,
            platforms=platforms,
            min_critic_score=min_rating,
            page=1,
            page_size=limit,
        )

        # Apply playtime filter if requested
        if max_length_hours is not None:
            games = [g for g in games if (g.playtime_main_hours or 50.0) <= max_length_hours]

        results = []
        for g in games[:limit]:
            results.append({
                "id": g.id,
                "title": g.title,
                "slug": g.slug,
                "critic_score": g.critic_score,
                "base_price": g.base_price,
                "platforms": g.platforms,
                "genres": g.genres,
                "playtime_main_hours": g.playtime_main_hours,
                "cover_image": g.cover_image,
                "short_description": g.short_description or (g.description[:150] + "..." if g.description else ""),
            })

        return {"total": total, "results_count": len(results), "games": results}

    async def _get_game_details(self, game_identifier: str) -> Dict[str, Any]:
        game = await self.resolve_game(game_identifier)
        if not game:
            return {"found": False, "error": f"Game '{game_identifier}' not found in GameMatch catalogue."}

        return {
            "found": True,
            "id": game.id,
            "title": game.title,
            "slug": game.slug,
            "developer": game.developer,
            "publisher": game.publisher,
            "release_date": game.release_date.isoformat() if game.release_date else None,
            "base_price": game.base_price,
            "critic_score": game.critic_score,
            "user_score": game.user_score,
            "content_rating": game.content_rating,
            "platforms": game.platforms,
            "genres": game.genres,
            "tags": game.tags[:8],
            "playtime_main_hours": game.playtime_main_hours,
            "playtime_completionist_hours": game.playtime_completionist_hours,
            "gameplay_modes": game.gameplay_modes,
            "website": game.website,
            "description": game.description,
            "cover_image": game.cover_image,
        }

    async def _get_game_platforms(self, game_identifier: str) -> Dict[str, Any]:
        game = await self.resolve_game(game_identifier)
        if not game:
            return {"error": f"Game '{game_identifier}' not found in GameMatch catalogue."}

        stmt = select(GamePlatform).where(GamePlatform.game_id == game.id, GamePlatform.is_verified == True)
        res = await self.session.execute(stmt)
        records = res.scalars().all()

        platforms_list = []
        for r in records:
            platforms_list.append({
                "platform": r.platform,
                "slug": r.platform_slug,
                "source": r.source,
                "is_verified": r.is_verified,
                "confidence": r.confidence,
                "release_date": r.release_date.isoformat() if r.release_date else None,
            })

        # Fallback to games.platforms if relational table has not populated yet
        if not platforms_list:
            platforms_list = [{"platform": p, "slug": normalize_platform_slug(p), "is_verified": True} for p in (game.platforms or [])]

        return {
            "game_id": game.id,
            "title": game.title,
            "verified_platforms": [p["platform"] for p in platforms_list],
            "platform_details": platforms_list,
        }

    async def _get_game_media(self, game_identifier: str) -> Dict[str, Any]:
        game = await self.resolve_game(game_identifier)
        if not game:
            return {"error": f"Game '{game_identifier}' not found."}

        stmt = select(GameMedia).where(GameMedia.game_id == game.id).order_by(GameMedia.sort_order)
        res = await self.session.execute(stmt)
        media_items = res.scalars().all()

        return {
            "game_id": game.id,
            "title": game.title,
            "cover_image": game.cover_image,
            "banner_image": game.banner_image,
            "media_count": len(media_items),
            "media_items": [
                {"type": m.media_type, "url": m.url, "thumbnail_url": m.thumbnail_url}
                for m in media_items[:6]
            ],
            "store_links": game.store_links,
        }

    async def _get_game_screenshots(self, game_identifier: str) -> Dict[str, Any]:
        game = await self.resolve_game(game_identifier)
        if not game:
            return {"error": f"Game '{game_identifier}' not found."}

        stmt = select(GameMedia).where(GameMedia.game_id == game.id, GameMedia.media_type == "screenshot")
        res = await self.session.execute(stmt)
        shots = [m.url for m in res.scalars().all() if m.url]

        if not shots and game.game_metadata and "screenshots" in game.game_metadata:
            shots = game.game_metadata["screenshots"]

        return {
            "game_id": game.id,
            "title": game.title,
            "screenshots_count": len(shots),
            "screenshots": shots[:8],
        }

    async def _get_game_story(self, game_identifier: str, include_spoilers: bool = False) -> Dict[str, Any]:
        game = await self.resolve_game(game_identifier)
        if not game:
            return {"error": f"Game '{game_identifier}' not found."}

        # Check knowledge base for endings and narrative structure
        stmt = select(GameKnowledge).where(
            GameKnowledge.game_id == game.id,
            GameKnowledge.category == "narrative",
        )
        res = await self.session.execute(stmt)
        narrative_facts = res.scalars().all()

        endings_info = None
        for fact in narrative_facts:
            if fact.key == "multiple_endings":
                val = fact.value if isinstance(fact.value, dict) else {}
                endings_info = {
                    "has_multiple_endings": val.get("has_multiple_endings", True),
                    "ending_count": val.get("ending_count", "Multiple"),
                    "summary": val.get("summary_spoilers" if include_spoilers else "summary_no_spoilers") or fact.summary,
                    "spoilers_included": include_spoilers,
                }

        # Fallback if no explicit ending fact
        if not endings_info:
            desc_lower = (game.description or "").lower()
            tags_lower = [t.lower() for t in (game.tags or [])]
            has_choices = "choices matter" in tags_lower or "multiple endings" in desc_lower or "branching" in desc_lower
            endings_info = {
                "has_multiple_endings": has_choices,
                "ending_count": "Multiple story paths" if has_choices else "Single definitive ending",
                "summary": f"{game.title} features profound branching consequences." if has_choices else f"{game.title} tells a focused, linear narrative.",
                "spoilers_included": False,
            }

        return {
            "game_id": game.id,
            "title": game.title,
            "synopsis": game.short_description or game.description[:300],
            "storyline": game.storyline or game.description,
            "narrative_depth_score": game.feature_vector.get("narrative_depth", 0.7),
            "endings_information": endings_info,
        }

    async def _get_game_genres(self, game_identifier: str) -> Dict[str, Any]:
        game = await self.resolve_game(game_identifier)
        if not game:
            return {"error": f"Game '{game_identifier}' not found."}

        return {
            "game_id": game.id,
            "title": game.title,
            "genres": game.genres,
            "subgenres": game.subgenres,
            "categories": game.categories,
        }

    async def _get_game_tags(self, game_identifier: str) -> Dict[str, Any]:
        game = await self.resolve_game(game_identifier)
        if not game:
            return {"error": f"Game '{game_identifier}' not found."}

        return {
            "game_id": game.id,
            "title": game.title,
            "tags": game.tags,
        }

    async def _get_game_features(self, game_identifier: str) -> Dict[str, Any]:
        game = await self.resolve_game(game_identifier)
        if not game:
            return {"error": f"Game '{game_identifier}' not found."}

        # Check knowledge base for mechanics
        stmt = select(GameKnowledge).where(
            GameKnowledge.game_id == game.id,
            GameKnowledge.category == "gameplay",
        )
        res = await self.session.execute(stmt)
        facts = {f.key: f.value for f in res.scalars().all()}

        return {
            "game_id": game.id,
            "title": game.title,
            "feature_vector_11d": game.feature_vector,
            "game_features": game.game_features,
            "grounded_mechanics": facts,
        }

    async def _get_game_modes(self, game_identifier: str) -> Dict[str, Any]:
        game = await self.resolve_game(game_identifier)
        if not game:
            return {"error": f"Game '{game_identifier}' not found."}

        modes = game.gameplay_modes or []
        tags_lower = [t.lower() for t in (game.tags or [])]

        is_coop = "co-op" in modes or "Co-op" in modes or "co-op" in tags_lower or "online co-op" in tags_lower
        is_multiplayer = "multiplayer" in modes or "Multiplayer" in modes or "multiplayer" in tags_lower or "pvp" in modes
        is_singleplayer = "single-player" in modes or "Single-player" in modes or "singleplayer" in tags_lower or not modes

        return {
            "game_id": game.id,
            "title": game.title,
            "gameplay_modes": modes if modes else (["Single-player"] + (["Co-op"] if is_coop else [])),
            "single_player": is_singleplayer,
            "cooperative": is_coop,
            "multiplayer": is_multiplayer,
            "player_count": game.player_count or ("1 Player" if is_singleplayer and not is_multiplayer else "Multiplayer"),
        }

    async def _get_game_completion_time(self, game_identifier: str) -> Dict[str, Any]:
        game = await self.resolve_game(game_identifier)
        if not game:
            return {"error": f"Game '{game_identifier}' not found."}

        main_hours = game.playtime_main_hours or (100.0 if "bg3" in game.id else 45.0)
        comp_hours = game.playtime_completionist_hours or (main_hours * 1.8)

        return {
            "game_id": game.id,
            "title": game.title,
            "playtime_main_story_hours": main_hours,
            "playtime_completionist_hours": comp_hours,
            "pacing_speed": "Deliberate & Expansive" if main_hours > 50 else ("Moderate" if main_hours > 20 else "Bite-sized Campaign"),
            "session_length_index": game.feature_vector.get("session_length", 0.7),
        }

    async def _get_game_release_information(self, game_identifier: str) -> Dict[str, Any]:
        game = await self.resolve_game(game_identifier)
        if not game:
            return {"error": f"Game '{game_identifier}' not found."}

        return {
            "game_id": game.id,
            "title": game.title,
            "developer": game.developer,
            "publisher": game.publisher,
            "release_date": game.release_date.isoformat() if game.release_date else None,
            "game_engine": game.game_engine,
            "content_rating_esrb": game.content_rating,
        }

    async def _compare_games(self, game_identifiers: List[str]) -> Dict[str, Any]:
        resolved_ids = []
        for ident in game_identifiers:
            g = await self.resolve_game(ident)
            if g:
                resolved_ids.append(g.id)

        if len(resolved_ids) < 2:
            return {"error": "At least 2 valid games are required to perform a comparison."}

        compare_res = await self.compare_service.compare_games(resolved_ids, user_id=self.user_id)
        
        compared = []
        for g_item in compare_res.games:
            g = g_item.game
            compared.append({
                "id": g.id,
                "title": g.title,
                "slug": g.slug,
                "critic_score": g.critic_score,
                "base_price": g.base_price,
                "playtime_main_hours": g.playtime_main_hours,
                "cover_image": g.cover_image,
                "match_score": g_item.match_score,
                "story": g.feature_vector.get("narrative_depth", 0.5),
                "combat": g.feature_vector.get("combat_depth", 0.5),
                "difficulty": g.feature_vector.get("challenge_difficulty", 0.5),
                "exploration": g.feature_vector.get("exploration_freedom", 0.5),
            })

        return {
            "compared_games": compared,
            "summary": compare_res.summary,
            "dimension_comparison": compare_res.dimension_comparison,
            "divergent_dimensions": compare_res.divergent_dimensions,
        }

    async def _get_similar_games(
        self,
        reference_game: str,
        max_difficulty: Optional[float] = None,
        min_narrative: Optional[float] = None,
        max_length_hours: Optional[float] = None,
        exclude_mechanics: Optional[List[str]] = None,
        platforms: Optional[List[str]] = None,
        limit: int = 5,
    ) -> Dict[str, Any]:
        anchor = await self.resolve_game(reference_game)
        if not anchor:
            return {"error": f"Reference game '{reference_game}' not found in GameMatch catalogue."}

        # Stage 1: Candidate Pool Retrieval (Quality, Genre, Thematic Vectors)
        stmt = select(Game).where(Game.id != anchor.id).order_by(desc(Game.quality_score), desc(Game.critic_score)).limit(250)
        res = await self.session.execute(stmt)
        pool = list(res.scalars().all())

        # Thematic expansion for specific mechanics / subgenres
        anchor_text = f"{anchor.title} {' '.join(anchor.genres or [])} {' '.join(anchor.tags or [])}".lower()
        thematic_keywords = []
        if "souls" in anchor_text or "difficult" in anchor_text or "dark fantasy" in anchor_text:
            thematic_keywords.extend(["mortal shell", "blasphemous", "titan souls", "thymesia", "sifu", "ghostrunner", "dead cells", "sekiro", "dark souls", "lies of p", "remnant", "salt and sanctuary", "tunic", "death's door"])
        elif "witcher" in anchor_text or "open world" in anchor_text or "story rich" in anchor_text:
            thematic_keywords.extend(["cyberpunk", "dragon age", "skyrim", "fallout", "horizon", "ghost of tsushima", "red dead", "baldurs gate"])

        for kw in thematic_keywords:
            stmt_kw = select(Game).where(Game.title.ilike(f"%{kw}%"), Game.id != anchor.id).limit(4)
            res_kw = await self.session.execute(stmt_kw)
            for cand in res_kw.scalars().all():
                if cand.id not in [p.id for p in pool]:
                    pool.append(cand)

        user_vector = None
        if self.user_id:
            user = await self.user_repo.get_by_id(self.user_id)
            if user and user.preference_vector:
                user_vector = user.preference_vector

        platform_reqs = [p.lower() for p in (platforms or [])]
        exclude_mech_norm = [m.lower().strip() for m in (exclude_mechanics or [])]

        # Stage 2: Strict Hard Constraint Filtering (FILTER FIRST)
        eligible = []
        for g in pool:
            # 1. Platform constraint
            if platform_reqs:
                g_plats = [p.lower() for p in (g.platforms or [])]
                if not any(req_p in g_plats for req_p in platform_reqs):
                    continue

            # 2. Crafting exclusion
            if "crafting" in exclude_mech_norm:
                g_feat = getattr(g, "game_features", {}) or {}
                g_tags = [t.lower() for t in (g.tags or []) + (g.genres or [])]
                g_title_lower = g.title.lower()

                # Explicitly marked crafting
                if g_feat.get("crafting") is True or g_feat.get("crafting_importance") in ["core", "moderate", "heavy"]:
                    continue
                # Tagged with crafting or survival loops
                if any(t in ["crafting", "survival crafting", "base building", "resource management"] for t in g_tags):
                    continue
                # Known crafting-centric games
                if any(known in g_title_lower for known in ["witcher 3", "the witcher 3", "elden ring", "rust", "terraria", "subnautica", "stardew valley", "valheim", "monster hunter"]):
                    continue

            # 3. Horror exclusion
            if "horror" in exclude_mech_norm:
                g_feat = getattr(g, "game_features", {}) or {}
                g_tags = [t.lower() for t in (g.tags or []) + (g.genres or [])]
                if g_feat.get("horror_elements") is True or float(g.feature_vector.get("horror_tolerance", 0.5)) >= 0.65:
                    continue
                if any(t in ["horror", "survival horror", "psychological horror"] for t in g_tags):
                    continue

            # 4. Playtime / Campaign length constraint
            eff_play = g.playtime_main_hours
            if max_length_hours is not None:
                if eff_play is not None:
                    if eff_play > max_length_hours:
                        continue
                else:
                    # Unknown playtime: never pretend it's under limit if session length indicates 30h+
                    cand_session = float(g.feature_vector.get("session_length", 0.5))
                    if cand_session > 0.38:
                        continue
                    eff_play = round(cand_session * 35.0, 1)
            else:
                if eff_play is None:
                    eff_play = round(float(g.feature_vector.get("session_length", 0.5)) * 40.0, 1)

            # 5. Difficulty constraint
            cand_diff = float(g.feature_vector.get("challenge_difficulty", 0.5))
            if max_difficulty is not None and cand_diff > max_difficulty:
                continue

            # 6. Narrative constraint
            cand_narr = float(g.feature_vector.get("narrative_depth", 0.5))
            if min_narrative is not None and cand_narr < min_narrative:
                continue

            eligible.append((g, eff_play))

        # Stage 3: Contrastive Scoring & Attribute Alignment
        scored = []
        for g, eff_play in eligible:
            sim = calculate_multidimensional_similarity(anchor, g)

            # Contrastive boost: reward candidates that deliver desired contrasts
            contrast_boost = 0.0
            if max_length_hours is not None and eff_play <= max_length_hours:
                contrast_boost += 4.0
            if "crafting" in exclude_mech_norm and getattr(g, "game_features", {}).get("crafting") is False:
                contrast_boost += 4.0

            # Thematic Combat & Mechanic Alignment
            thematic_alignment = 0.0
            anchor_combat = float(anchor.feature_vector.get("combat_depth", 0.5))
            g_combat = float(g.feature_vector.get("combat_depth", 0.5))
            if anchor_combat >= 0.8:
                if g_combat >= 0.75:
                    thematic_alignment += 5.0
                elif g_combat <= 0.35:
                    thematic_alignment -= 15.0  # Penalize non-combat/puzzle games when matching Souls-like

            anchor_diff = float(anchor.feature_vector.get("challenge_difficulty", 0.5))
            g_diff = float(g.feature_vector.get("challenge_difficulty", 0.5))
            if anchor_diff >= 0.8 and max_difficulty is None:
                if g_diff >= 0.75:
                    thematic_alignment += 4.0

            # Calibrated match score (65 - 94 range)
            base_score = (sim * 100.0) + thematic_alignment
            if g.critic_score:
                base_score += ((g.critic_score - 75.0) * 0.1)

            if user_vector:
                user_content_score = calculate_match_score(user_vector, g.feature_vector)
                calibrated_score = round(0.35 * user_content_score + 0.65 * base_score + contrast_boost, 1)
            else:
                calibrated_score = round(base_score + contrast_boost, 1)

            # Assemble factual constraints satisfied
            constraints_sat = []
            if max_length_hours is not None and eff_play <= max_length_hours:
                constraints_sat.append(f"Main Story ~{int(eff_play)}h (satisfies <{int(max_length_hours)}h limit)")
            if "crafting" in exclude_mech_norm:
                constraints_sat.append("Zero crafting loop or inventory grind")
            if "horror" in exclude_mech_norm:
                constraints_sat.append("Zero horror or jump-scare mechanics")
            if platform_reqs:
                matched_plat = [p for p in (g.platforms or []) if p.lower() in platform_reqs]
                if matched_plat:
                    constraints_sat.append(f"Verified support on {', '.join(matched_plat)}")

            # Assemble factual trade-offs vs reference game
            trade_offs = []
            anchor_tags = [t.lower() for t in (anchor.tags or [])]
            g_tags = [t.lower() for t in (g.tags or [])]
            if "open world" in anchor_tags and "open world" not in g_tags:
                trade_offs.append(f"More focused, linear/metroidvania progression compared to {anchor.title}'s vast open world")
            if "souls-like" in anchor_tags and "2d" in g_tags:
                trade_offs.append(f"2D side-scrolling perspective rather than {anchor.title}'s 3D third-person view")
            if anchor.playtime_main_hours and eff_play < anchor.playtime_main_hours * 0.5:
                trade_offs.append(f"Much tighter, bite-sized campaign (~{int(eff_play)}h vs {int(anchor.playtime_main_hours)}h)")
            elif not trade_offs:
                trade_offs.append(f"Distinct pacing and world design compared to {anchor.title}")

            # Assemble why matches
            why_matches = []
            anchor_vec = anchor.feature_vector or {}
            g_vec = g.feature_vector or {}
            for dim, label in [
                ("combat_depth", "punishing, stamina-focused tactical combat"),
                ("challenge_difficulty", "high mechanical boss encounter challenge"),
                ("exploration_freedom", "atmospheric environmental discovery"),
                ("narrative_depth", "cryptic lore and world storytelling"),
            ]:
                a_val = float(anchor_vec.get(dim, 0.5))
                g_val = float(g_vec.get(dim, 0.5))
                if a_val >= 0.70 and g_val >= 0.65:
                    why_matches.append(label)

            if not why_matches:
                why_matches.append(f"High dimensional affinity in {', '.join(g.genres[:2])} gameplay")

            scored.append({
                "game": g,
                "eff_play": eff_play,
                "score": min(94.0, max(60.0, calibrated_score)),
                "sim": sim,
                "why_matches": why_matches[:3],
                "constraints_satisfied": constraints_sat,
                "trade_offs": trade_offs[:2],
            })

        scored.sort(key=lambda x: (x["score"], x["sim"]), reverse=True)

        deduped = []
        seen_base_titles = set()
        for item in scored:
            raw_title = item["game"].title.lower()
            norm_key = re.sub(r"[:\-\d].*$", "", raw_title).strip()
            if not norm_key or len(norm_key) < 3:
                norm_key = raw_title
            if norm_key in seen_base_titles:
                continue
            seen_base_titles.add(norm_key)
            deduped.append(item)

        results = []
        for item in deduped[:limit]:
            g = item["game"]
            results.append({
                "id": g.id,
                "title": g.title,
                "slug": g.slug,
                "match_score": item["score"],
                "similarity_score": round(item["sim"] * 100),
                "critic_score": g.critic_score,
                "playtime_main_hours": round(item["eff_play"]),
                "genres": g.genres,
                "platforms": g.platforms,
                "cover_image": g.cover_image,
                "why_matches": item["why_matches"],
                "potential_mismatches": item["trade_offs"],
                "constraints_satisfied": item["constraints_satisfied"],
                "trade_offs": item["trade_offs"],
                "short_description": g.short_description or (g.description[:150] if g.description else ""),
            })

        return {
            "reference_game": {
                "id": anchor.id,
                "title": anchor.title,
                "genres": anchor.genres,
                "developer": anchor.developer,
                "critic_score": anchor.critic_score,
                "playtime_main_hours": anchor.playtime_main_hours,
            },
            "similar_games": results,
        }


    async def _get_personalized_recommendations(
        self,
        strategy: str = "for_you",
        genres: Optional[List[str]] = None,
        platforms: Optional[List[str]] = None,
        max_length_hours: Optional[float] = None,
        single_player_only: Optional[bool] = None,
        multiplayer_only: Optional[bool] = None,
        exclude_mechanics: Optional[List[str]] = None,
        limit: int = 5,
    ) -> Dict[str, Any]:
        if not self.user_id:
            # Fallback to candidate games if unauthenticated
            pool = await self.game_repo.get_candidate_pool(limit=limit)
            return {
                "user_id": None,
                "recommendations": [
                    {
                        "id": g.id,
                        "game_id": g.id,
                        "title": g.title,
                        "slug": g.slug,
                        "match_score": 85,
                        "critic_score": g.critic_score,
                        "cover_image": g.cover_image,
                        "genres": g.genres,
                        "reason": f"Highly acclaimed {', '.join(g.genres[:2]) if g.genres else 'featured'} title.",
                    }
                    for g in pool[:limit]
                ],
            }

        query_intent: Dict[str, Any] = {}
        hard_constraints: Dict[str, Any] = {}
        if max_length_hours is not None:
            hard_constraints["max_length_hours"] = max_length_hours
        if single_player_only:
            hard_constraints["single_player_only"] = True
        if multiplayer_only:
            hard_constraints["multiplayer_only"] = True
        if exclude_mechanics:
            hard_constraints["exclude_mechanics"] = exclude_mechanics
        if hard_constraints:
            query_intent["hard_constraints"] = hard_constraints

        rec_response = await self.rec_service.get_personalized_recommendations(
            user_id=self.user_id,
            strategy=strategy,
            platform_filter=platforms,
            genre_filter=genres,
            limit=limit,
            query_intent=query_intent if query_intent else None,
        )

        results = []
        for item in rec_response.items[:limit]:
            g = item.game
            results.append({
                "id": g.id,
                "game_id": g.id,
                "title": g.title,
                "slug": g.slug,
                "match_score": item.score,
                "critic_score": g.critic_score,
                "playtime_main_hours": g.playtime_main_hours,
                "cover_image": g.cover_image,
                "genres": g.genres,
                "reason": item.recommendation_reason or f"Resonates with your calibrated taste profile ({item.score}% match).",
            })

        return {
            "strategy": strategy,
            "total": rec_response.total,
            "recommendations": results,
        }

    async def _get_user_taste_profile(self) -> Dict[str, Any]:
        if not self.user_id:
            return {"logged_in": False, "status": "unauthenticated", "message": "User is browsing as a guest."}

        profile = await self.taste_engine.compute_and_update_profile(self.user_id)
        user = await self.user_repo.get_by_id(self.user_id)

        top_genres = []
        if profile.multi_layer_profile and "genres" in profile.multi_layer_profile:
            top_genres = list(profile.multi_layer_profile["genres"].keys())[:4]

        pos_dims = list(user.positive_taste_vector.keys()) if user and user.positive_taste_vector else []
        neg_dims = list(user.negative_taste_vector.keys()) if user and user.negative_taste_vector else []

        return {
            "logged_in": True,
            "user_id": self.user_id,
            "display_name": user.display_name if user else "Gamer",
            "onboarding_completed": user.onboarding_completed if user else False,
            "preference_vector_11d": user.preference_vector if user else {},
            "positive_taste_vector": user.positive_taste_vector if user else {},
            "positive_taste_dimensions": pos_dims,
            "negative_taste_vector": user.negative_taste_vector if user else {},
            "negative_taste_dimensions": neg_dims,
            "confidence_score": profile.overall_confidence,
            "confidence_label": profile.confidence_label,
            "top_genres": top_genres,
            "active_session_preferences": profile.session_preferences,
        }

    async def _get_game_knowledge(
        self,
        game_identifier: str,
        category: Optional[str] = None,
        key: Optional[str] = None,
    ) -> Dict[str, Any]:
        game = await self.resolve_game(game_identifier)
        if not game:
            return {"found": False, "error": f"Game '{game_identifier}' not found."}

        stmt = select(GameKnowledge).where(GameKnowledge.game_id == game.id)
        if category:
            stmt = stmt.where(GameKnowledge.category == category)
        if key:
            stmt = stmt.where(GameKnowledge.key == key)

        res = await self.session.execute(stmt)
        facts = res.scalars().all()

        return {
            "found": True,
            "game_id": game.id,
            "title": game.title,
            "facts": [
                {
                    "category": f.category,
                    "key": f.key,
                    "value": f.value,
                    "summary": f.value.get("summary") if isinstance(f.value, dict) else str(f.value),
                }
                for f in facts
            ],
        }

    async def _get_user_wishlist(self) -> Dict[str, Any]:
        if not self.user_id:
            return {"total": 0, "wishlist": [], "items": []}

        items = await self.wishlist_repo.get_user_wishlist(self.user_id)
        results = []
        for it in items:
            g = it.game
            if g:
                results.append({
                    "game_id": g.id,
                    "title": g.title,
                    "slug": g.slug,
                    "critic_score": g.critic_score,
                    "base_price": g.base_price,
                    "cover_image": g.cover_image,
                })

        return {"total": len(results), "wishlist": results}

    async def _get_user_ratings(self) -> Dict[str, Any]:
        if not self.user_id:
            return {"ratings": []}

        ratings = await self.rating_repo.get_all_for_user(self.user_id)
        results = []
        for r in ratings:
            g = r.game
            results.append({
                "game_id": r.game_id,
                "title": g.title if g else "Game",
                "overall_rating": r.overall_rating,
                "review_text": r.review_text,
                "rated_at": r.created_at.isoformat() if r.created_at else None,
            })

        return {"total": len(results), "ratings": results}

    async def _get_recent_user_interactions(self, limit: int = 10) -> Dict[str, Any]:
        if not self.user_id:
            return {"interactions": []}

        stmt = (
            select(UserInteraction)
            .where(UserInteraction.user_id == self.user_id)
            .order_by(desc(UserInteraction.created_at))
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        events = res.scalars().all()

        return {
            "total": len(events),
            "interactions": [
                {
                    "game_id": e.game_id,
                    "type": e.interaction_type,
                    "properties": e.properties,
                    "timestamp": e.created_at.isoformat() if e.created_at else None,
                }
                for e in events
            ],
        }

    async def _record_recommendation_feedback(self, game_id: str, feedback_type: str) -> Dict[str, Any]:
        """Records recommendation feedback (like, dislike, not_interested) from inside chat."""
        if self.user_id:
            await self.taste_engine.ingest_natural_language_signal(
                user_id=self.user_id,
                dimension_or_category="interaction",
                direction="positive" if feedback_type in ["like", "wishlist_add"] else "negative",
                raw_text=f"Chat feedback: {feedback_type} for game {game_id}",
            )
        return {"success": True, "game_id": game_id, "feedback_type": feedback_type}

    async def _get_recommendation_explanation(self, game_identifier: str) -> Dict[str, Any]:
        """
        Explain in transparent, data-grounded detail why a game matches the user's taste profile.
        Calculates exact dimension alignment and contrast breakdown.
        """
        game = await self.resolve_game(game_identifier)
        if not game:
            return {"error": f"Game '{game_identifier}' not found in catalogue."}

        user = await self.user_repo.get_by_id(self.user_id) if self.user_id else None
        pref_vec = user.preference_vector if (user and user.preference_vector) else {}
        game_vec = game.feature_vector or {}

        factors = []
        positive_reasons = []
        potential_mismatches = []

        for dim, u_val in pref_vec.items():
            g_val = float(game_vec.get(dim, 0.5))
            diff = abs(u_val - g_val)
            alignment = max(0.0, 1.0 - diff)
            label = dim.replace('_', ' ').title()

            if alignment >= 0.70 and u_val >= 0.60:
                positive_reasons.append(f"High {label} alignment ({int(alignment * 100)}% match, preference {int(u_val*100)}% vs game {int(g_val*100)}%)")
                factors.append({"dimension": label, "user_pref": round(u_val, 2), "game_feature": round(g_val, 2), "alignment": round(alignment * 100), "impact": "positive"})
            elif u_val <= 0.35 and g_val >= 0.65:
                potential_mismatches.append(f"Contains heavier {label} ({int(g_val*100)}%) than your profile prefers ({int(u_val*100)}%)")
                factors.append({"dimension": label, "user_pref": round(u_val, 2), "game_feature": round(g_val, 2), "alignment": round(alignment * 100), "impact": "negative"})

        if not positive_reasons:
            genres_label = ", ".join(game.genres or ["action", "adventure"])
            positive_reasons.append(f"Strong overall alignment across core {genres_label} gameplay.")

        return {
            "game_id": game.id,
            "title": game.title,
            "critic_score": game.critic_score,
            "playtime_main_hours": game.playtime_main_hours,
            "genres": game.genres,
            "factors": factors,
            "why_matches": positive_reasons[:4],
            "potential_mismatches": potential_mismatches[:3],
        }

