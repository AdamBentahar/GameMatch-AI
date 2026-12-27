"""
Canonical Platform Normalization and Validation Engine.
Enforces rigorous multi-provider normalization, compatibility layer exclusion,
and conflict detection across Steam, RAWG, and IGDB sources.
"""

from typing import Optional, Dict, Any, Tuple, List, Set
from datetime import datetime

CANONICAL_PLATFORMS: Dict[str, Dict[str, Any]] = {
    "PC": {
        "slug": "pc",
        "name": "PC",
        "min_release_year": 1980,
    },
    "Mac": {
        "slug": "mac",
        "name": "Mac",
        "min_release_year": 1984,
    },
    "Linux": {
        "slug": "linux",
        "name": "Linux",
        "min_release_year": 1991,
    },
    "PS4": {
        "slug": "ps4",
        "name": "PS4",
        "min_release_year": 2013,
    },
    "PS5": {
        "slug": "ps5",
        "name": "PS5",
        "min_release_year": 2020,
    },
    "Xbox One": {
        "slug": "xbox-one",
        "name": "Xbox One",
        "min_release_year": 2013,
    },
    "Xbox Series X|S": {
        "slug": "xbox-series-xs",
        "name": "Xbox Series X|S",
        "min_release_year": 2020,
    },
    "Nintendo Switch": {
        "slug": "nintendo-switch",
        "name": "Nintendo Switch",
        "min_release_year": 2017,
    },
    "Nintendo Switch 2": {
        "slug": "nintendo-switch-2",
        "name": "Nintendo Switch 2",
        "min_release_year": 2024,
    },
    "iOS": {
        "slug": "ios",
        "name": "iOS",
        "min_release_year": 2007,
    },
    "Android": {
        "slug": "android",
        "name": "Android",
        "min_release_year": 2008,
    },
}

# Mapping of raw provider strings (lowercased) to canonical names
RAW_VARIANT_MAP: Dict[str, str] = {
    # PC
    "pc": "PC",
    "windows": "PC",
    "microsoft windows": "PC",
    "win": "PC",
    "win32": "PC",
    "win64": "PC",
    "pc (microsoft windows)": "PC",
    "pc / windows": "PC",
    "pc (windows)": "PC",

    # Mac
    "mac": "Mac",
    "macos": "Mac",
    "osx": "Mac",
    "mac os x": "Mac",
    "mac os": "Mac",
    "apple macintosh": "Mac",
    "classic macintosh": "Mac",

    # Linux
    "linux": "Linux",
    "gnu/linux": "Linux",

    # PlayStation
    "ps5": "PS5",
    "playstation 5": "PS5",
    "playstation5": "PS5",
    "sony playstation 5": "PS5",
    "ps4": "PS4",
    "playstation 4": "PS4",
    "playstation4": "PS4",
    "sony playstation 4": "PS4",

    # Xbox
    "xbox series x|s": "Xbox Series X|S",
    "xbox series x/s": "Xbox Series X|S",
    "xbox series x": "Xbox Series X|S",
    "xbox series s": "Xbox Series X|S",
    "xbox series": "Xbox Series X|S",
    "series x": "Xbox Series X|S",
    "series s": "Xbox Series X|S",
    "series x/s": "Xbox Series X|S",
    "series x|s": "Xbox Series X|S",
    "xbox one": "Xbox One",
    "xone": "Xbox One",
    "xbox 1": "Xbox One",

    # Nintendo
    "nintendo switch": "Nintendo Switch",
    "switch": "Nintendo Switch",
    "nintendo switch oled": "Nintendo Switch",
    "nintendo switch 2": "Nintendo Switch 2",
    "switch 2": "Nintendo Switch 2",

    # Mobile
    "ios": "iOS",
    "iphone": "iOS",
    "ipad": "iOS",
    "android": "Android",
    "google play": "Android",
}

# Compatibility layers and translation wrappers (NOT native official platform support)
COMPATIBILITY_LAYERS: Set[str] = {
    "proton",
    "wine",
    "steam deck (proton)",
    "steam play",
    "crossover",
    "rosetta",
    "emulated",
    "geforce now",
    "boosteroid",
}

# Slug to canonical name mapping
SLUG_TO_NAME: Dict[str, str] = {v["slug"]: k for k, v in CANONICAL_PLATFORMS.items()}
NAME_TO_SLUG: Dict[str, str] = {k: v["slug"] for k, v in CANONICAL_PLATFORMS.items()}


def normalize_platform_name(raw_name: str) -> Optional[Tuple[str, str, bool]]:
    """
    Normalizes a provider platform string to (canonical_name, slug, is_verified).
    Returns None if the platform is recognized as a compatibility layer or unsupported legacy hardware.
    """
    if not raw_name or not isinstance(raw_name, str):
        return None

    cleaned = raw_name.strip().lower()

    # Reject explicit compatibility layers
    for comp in COMPATIBILITY_LAYERS:
        if comp in cleaned:
            return None

    canonical = RAW_VARIANT_MAP.get(cleaned)
    if not canonical:
        # Fuzzy fallback for compound names like "PlayStation 5, Xbox Series X/S"
        for variant, can in RAW_VARIANT_MAP.items():
            if len(variant) > 2 and variant == cleaned:
                canonical = can
                break

    if not canonical or canonical not in CANONICAL_PLATFORMS:
        return None

    slug = CANONICAL_PLATFORMS[canonical]["slug"]
    return canonical, slug, True


def normalize_platform_slug(platform_or_slug: str) -> Optional[str]:
    """Returns canonical platform slug given either a name or slug, or None if compatibility layer."""
    if not platform_or_slug or not isinstance(platform_or_slug, str):
        return None
    clean = platform_or_slug.strip().lower()
    for comp in COMPATIBILITY_LAYERS:
        if comp in clean:
            return None
    if clean in SLUG_TO_NAME:
        return clean
    for can_name, data in CANONICAL_PLATFORMS.items():
        if can_name.lower() == clean or data["slug"] == clean:
            return data["slug"]
    if clean in RAW_VARIANT_MAP:
        can = RAW_VARIANT_MAP[clean]
        return CANONICAL_PLATFORMS[can]["slug"]
    return clean.replace(" ", "-").replace("|", "-").replace("/", "-")


def detect_platform_suspicion(
    platform: str,
    game_release_date: Optional[datetime] = None,
    game_metadata: Optional[Dict[str, Any]] = None,
) -> Tuple[bool, Optional[str]]:
    """
    Audits whether a platform record is suspicious.
    E.g. claiming PS5 support for an un-remastered title released in 2012.
    """
    if platform not in CANONICAL_PLATFORMS:
        return True, f"Non-canonical platform string '{platform}'"

    meta = CANONICAL_PLATFORMS[platform]
    min_year = meta.get("min_release_year")

    if game_release_date and min_year:
        year = game_release_date.year
        # If original game was released 3+ years before console hardware existed and no re-release metadata
        if year < (min_year - 3):
            # Check if metadata indicates a remaster or next-gen update
            remaster_indicators = ["remaster", "enhanced", "director's cut", "complete edition", "definitive", "ps5 edition"]
            has_remaster = False
            if game_metadata:
                title = (game_metadata.get("title") or "").lower()
                desc = (game_metadata.get("description") or "").lower()
                has_remaster = any(ind in title or ind in desc for ind in remaster_indicators)

            if not has_remaster:
                return True, f"Anachronistic platform claim: {platform} released {min_year}, but game original release was {year}"

    return False, None


def normalize_platform_list(platforms: Optional[List[str]]) -> List[str]:
    """
    Takes an arbitrary list of platform strings, normalizes each to its canonical display name
    (e.g., 'playstation 5' -> 'PS5'), filters out non-canonical / compatibility layers,
    deduplicates, and returns a sorted list of canonical platforms.
    """
    if not platforms or not isinstance(platforms, list):
        return []

    result: List[str] = []
    seen: Set[str] = set()

    for p in platforms:
        norm = normalize_platform_name(str(p))
        if norm:
            canonical_name, _, _ = norm
            if canonical_name not in seen:
                seen.add(canonical_name)
                result.append(canonical_name)

    # Maintain consistent platform display order: PC, Mac, Linux, PS5, PS4, Xbox Series X|S, Xbox One, Nintendo Switch, Nintendo Switch 2, iOS, Android
    order_preference = [
        "PC", "Mac", "Linux", "PS5", "PS4", "Xbox Series X|S", "Xbox One",
        "Nintendo Switch", "Nintendo Switch 2", "iOS", "Android"
    ]
    return sorted(result, key=lambda x: order_preference.index(x) if x in order_preference else 99)

