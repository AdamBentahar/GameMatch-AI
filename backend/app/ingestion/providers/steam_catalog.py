"""
Steam Catalog Discovery Provider.
Discovers the entire publicly available Steam game catalogue with continuous pagination,
resumable continuation cursors, retry resilience, and conservative non-game filtering.
"""

import logging
import asyncio
import re
from typing import Optional, List, Dict, Any
import httpx
from app.schemas.ingestion import DiscoveredGamePayload
from app.config.settings import settings


logger = logging.getLogger(__name__)

# Non-game keyword exclusions (DLCs, soundtracks, dev tools, servers, etc.)
EXCLUDED_NAME_SUBSTRINGS = [
    "soundtrack",
    "ost",
    "dlc",
    "demo",
    "trailer",
    "teaser",
    "dedicated server",
    "server",
    "sdk",
    "software",
    "tool",
    "driver",
    "hardware",
    "vr experience",
    "test app",
    "benchmark",
    "wallpaper",
    "artbook",
    "season pass",
    "upgrade pack",
    "expansion pack",
    "cosmetic pack",
    "sound track",
    "bonus content",
    "playtest",
]


class SteamCatalogProvider:
    def __init__(self, api_key: Optional[str] = None, request_delay_seconds: float = 0.1):
        self.api_key = api_key or getattr(settings, "STEAM_API_KEY", None)
        self.request_delay_seconds = request_delay_seconds

    @property
    def provider_name(self) -> str:
        return "steam"

    def is_valid_game_title(self, name: str) -> bool:
        if not name or len(name.strip()) < 2:
            return False

        lower_name = name.lower()

        # Reject common junk / non-game substrings
        for excluded in EXCLUDED_NAME_SUBSTRINGS:
            if excluded in lower_name:
                return False

        # Reject obvious placeholder titles
        if lower_name.startswith("unannounced") or lower_name.startswith("steamdb"):
            return False

        return True

    async def fetch_app_batch(
        self,
        cursor: Optional[str] = None,
        max_retries: int = 4,
    ) -> Dict[str, Any]:
        """
        Fetches the next batch of discovered games using pagination.
        Supports both IStoreService (when API key is configured) and public multi-page Steam discovery.
        
        Cursor formats:
        - None or '0' -> Initial batch
        - 'appid:N' or numeric string -> IStoreService last_appid N
        - 'page:N' -> Public SteamSpy page N
        - 'store:OFFSET' -> Steam Storefront search offset
        
        Returns:
        {
            "items": List[DiscoveredGamePayload],
            "next_cursor": Optional[str],
            "has_more": bool,
            "page_or_batch": int or str,
            "total_in_batch": int,
        }
        """
        # If Steam API key is provided, use official IStoreService
        if self.api_key:
            return await self._fetch_istore_batch(cursor=cursor, max_retries=max_retries)
        
        # If cursor is a storefront search cursor
        if cursor and cursor.startswith("store:"):
            return await self._fetch_storefront_batch(cursor=cursor, max_retries=max_retries)

        # Default public discovery
        return await self._fetch_public_page_batch(cursor=cursor, max_retries=max_retries)

    async def _fetch_istore_batch(
        self,
        cursor: Optional[str] = None,
        max_retries: int = 4,
    ) -> Dict[str, Any]:
        """
        Fetches using official IStoreService/GetAppList/v1 (up to 50,000 items per request).
        """
        last_appid = 0
        if cursor:
            clean_cursor = cursor.replace("appid:", "")
            try:
                last_appid = int(clean_cursor)
            except ValueError:
                last_appid = 0

        url = "https://api.steampowered.com/IStoreService/GetAppList/v1/"
        params = {
            "key": self.api_key,
            "include_games": "true",
            "include_dlc": "false",
            "include_software": "false",
            "include_videos": "false",
            "include_hardware": "false",
            "last_appid": last_appid,
            "max_results": 50000,
        }

        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient(timeout=35.0) as client:
                    res = await client.get(url, params=params)
                    if res.status_code == 429:
                        wait_sec = (attempt + 1) * 3.0
                        logger.warning(f"[CATALOGUE] IStoreService 429 rate limit. Backing off for {wait_sec}s...")
                        await asyncio.sleep(wait_sec)
                        continue

                    if res.status_code != 200:
                        logger.warning(f"[CATALOGUE] IStoreService returned status {res.status_code}. Retrying...")
                        await asyncio.sleep(1.5)
                        continue

                    data = res.json().get("response", {})
                    raw_apps = data.get("apps", [])
                    have_more = data.get("have_more_results", False)
                    last_returned_id = data.get("last_appid", last_appid)

                    filtered_items: List[DiscoveredGamePayload] = []
                    for app in raw_apps:
                        app_id = str(app.get("appid"))
                        name = app.get("name", "")
                        if self.is_valid_game_title(name):
                            filtered_items.append(
                                DiscoveredGamePayload(
                                    provider=self.provider_name,
                                    external_id=app_id,
                                    title=name.strip(),
                                    external_url=f"https://store.steampowered.com/app/{app_id}",
                                    initial_metadata={"last_modified": app.get("last_modified")},
                                )
                            )

                    next_cursor = f"appid:{last_returned_id}" if have_more else None
                    non_games = len(raw_apps) - len(filtered_items)

                    logger.info(
                        f"[CATALOGUE] Provider: Steam | Batch Starting AppID: {last_appid} | "
                        f"Apps Received: {len(raw_apps)} | Accepted: {len(filtered_items)} | "
                        f"Non-games Filtered: {non_games} | Next Cursor: {next_cursor}"
                    )

                    return {
                        "items": filtered_items,
                        "next_cursor": next_cursor,
                        "has_more": have_more,
                        "page_or_batch": last_appid,
                        "total_in_batch": len(raw_apps),
                    }
            except Exception as e:
                logger.warning(f"[CATALOGUE] Error calling IStoreService (attempt {attempt+1}/{max_retries}): {e}")
                await asyncio.sleep(2.0)

        # Fallback to public page discovery if IStoreService request fails repeatedly
        logger.info("[CATALOGUE] Falling back to public Steam discovery stream...")
        return await self._fetch_public_page_batch(cursor=cursor, max_retries=max_retries)

    async def _fetch_public_page_batch(
        self,
        cursor: Optional[str] = None,
        max_retries: int = 4,
    ) -> Dict[str, Any]:
        """
        Fetches games in batches from public Steam discovery stream.
        Paginates through pages 0..87 (87,000+ titles) and smoothly transitions to
        storefront discovery when exhausted.
        """
        page_num = 0
        if cursor:
            clean_cursor = cursor.replace("page:", "").replace("appid:", "")
            try:
                page_num = int(clean_cursor)
            except ValueError:
                page_num = 0

        # If we exceeded SteamSpy's max page count (87), transition to Steam Storefront discovery
        if page_num > 87:
            logger.info(f"[CATALOGUE] Steam public pages complete at {page_num}. Seamlessly transitioning to Steam Storefront stream...")
            return await self._fetch_storefront_batch(cursor="store:0", max_retries=max_retries)

        url = f"https://steamspy.com/api.php?request=all&page={page_num}"

        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient(timeout=25.0) as client:
                    res = await client.get(url)
                    if res.status_code == 429:
                        wait_sec = (attempt + 1) * 3.0
                        logger.warning(f"[CATALOGUE] Steam discovery 429. Backing off for {wait_sec}s...")
                        await asyncio.sleep(wait_sec)
                        continue

                    if res.status_code == 500:
                        # Page exhausted or temporary server issue
                        logger.info(f"[CATALOGUE] Steam public stream ended at page {page_num}. Transitioning to Steam Storefront stream...")
                        return await self._fetch_storefront_batch(cursor="store:0", max_retries=max_retries)

                    if res.status_code != 200:
                        logger.warning(f"[CATALOGUE] Steam discovery returned status {res.status_code} on page {page_num}. Retrying...")
                        await asyncio.sleep(1.5)
                        continue

                    if not res.text or not res.text.strip() or res.text.strip() in ["null", "[]", "{}"]:
                        logger.info(f"[CATALOGUE] Steam public page {page_num} returned empty. Transitioning to Storefront stream...")
                        return await self._fetch_storefront_batch(cursor="store:0", max_retries=max_retries)

                    try:
                        data = res.json()
                    except Exception:
                        logger.info(f"[CATALOGUE] Steam public stream JSON ended at page {page_num}. Transitioning...")
                        return await self._fetch_storefront_batch(cursor="store:0", max_retries=max_retries)

                    if not isinstance(data, dict) or len(data) == 0:
                        return await self._fetch_storefront_batch(cursor="store:0", max_retries=max_retries)

                    filtered_items: List[DiscoveredGamePayload] = []
                    for app_id_str, app_info in data.items():
                        name = app_info.get("name", "")
                        app_id = str(app_info.get("appid", app_id_str))

                        if self.is_valid_game_title(name):
                            developer = app_info.get("developer")
                            publisher = app_info.get("publisher")
                            userscore = app_info.get("userscore", 0)
                            positive = app_info.get("positive", 0)
                            price = float(app_info.get("price", 0)) / 100.0 if app_info.get("price") else 0.0

                            filtered_items.append(
                                DiscoveredGamePayload(
                                    provider=self.provider_name,
                                    external_id=app_id,
                                    title=name.strip(),
                                    external_url=f"https://store.steampowered.com/app/{app_id}",
                                    initial_metadata={
                                        "developer": developer,
                                        "publisher": publisher,
                                        "userscore": userscore,
                                        "positive_reviews": positive,
                                        "base_price": price,
                                    },
                                )
                            )

                    next_page = page_num + 1
                    has_more = next_page <= 87
                    next_cursor = f"page:{next_page}" if has_more else "store:0"
                    non_games = len(data) - len(filtered_items)

                    logger.info(
                        f"[CATALOGUE] Provider: Steam | Batch: {page_num} | "
                        f"Apps Received: {len(data)} | Games Accepted: {len(filtered_items)} | "
                        f"Non-games Filtered: {non_games} | Next Cursor: {next_cursor}"
                    )

                    return {
                        "items": filtered_items,
                        "next_cursor": next_cursor,
                        "has_more": True,
                        "page_or_batch": page_num,
                        "total_in_batch": len(data),
                    }
            except Exception as e:
                logger.warning(f"[CATALOGUE] Error on page {page_num} (attempt {attempt+1}/{max_retries}): {e}")
                await asyncio.sleep(2.0)

        # Retries failed; return current state to allow checkpointing
        return {
            "items": [],
            "next_cursor": f"page:{page_num}",
            "has_more": True,
            "page_or_batch": page_num,
            "total_in_batch": 0,
        }

    async def _fetch_storefront_batch(
        self,
        cursor: str,
        max_retries: int = 4,
    ) -> Dict[str, Any]:
        """
        Paginates through official Steam Storefront search catalogue.
        `store:OFFSET` (e.g. store:0, store:100, store:200, ...).
        Exhausts thousands of storefront-indexed games with live pricing and titles.
        """
        offset = 0
        try:
            offset = int(cursor.replace("store:", ""))
        except ValueError:
            offset = 0

        count_per_batch = 100
        url = (
            f"https://store.steampowered.com/search/results/?"
            f"query&start={offset}&count={count_per_batch}&dynamic_data=&sort_by=_ASC&snr=1_7_7_7000_7&category1=998&infinite=1"
        )
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient(timeout=25.0, headers=headers) as client:
                    res = await client.get(url)
                    if res.status_code == 429:
                        wait_sec = (attempt + 1) * 3.0
                        logger.warning(f"[CATALOGUE] Steam storefront 429. Backing off for {wait_sec}s...")
                        await asyncio.sleep(wait_sec)
                        continue

                    if res.status_code != 200:
                        logger.warning(f"[CATALOGUE] Steam storefront returned {res.status_code} at offset {offset}.")
                        await asyncio.sleep(1.5)
                        continue

                    data = res.json()
                    html = data.get("results_html", "")
                    total_count = data.get("total_count", 0)

                    if not html or not html.strip():
                        logger.info(f"[CATALOGUE] Steam storefront discovery exhausted at offset {offset}.")
                        return {
                            "items": [],
                            "next_cursor": None,
                            "has_more": False,
                            "page_or_batch": f"store:{offset}",
                            "total_in_batch": 0,
                        }

                    # Parse appids and titles from HTML
                    app_matches = re.findall(r'href="https://store\.steampowered\.com/app/(\d+)/([^/?"]*)', html)
                    title_matches = re.findall(r'<span class="title">([^<]+)</span>', html)

                    discovered: List[DiscoveredGamePayload] = []
                    seen_in_batch = set()

                    for idx, (app_id, raw_slug) in enumerate(app_matches):
                        if app_id in seen_in_batch:
                            continue
                        seen_in_batch.add(app_id)

                        title = title_matches[idx] if idx < len(title_matches) else raw_slug.replace("_", " ")
                        if self.is_valid_game_title(title):
                            discovered.append(
                                DiscoveredGamePayload(
                                    provider=self.provider_name,
                                    external_id=app_id,
                                    title=title.strip(),
                                    external_url=f"https://store.steampowered.com/app/{app_id}",
                                    initial_metadata={"store_slug": raw_slug},
                                )
                            )

                    next_offset = offset + count_per_batch
                    has_more = len(app_matches) > 0 and (total_count == 0 or next_offset < total_count)
                    next_cursor = f"store:{next_offset}" if has_more else None

                    logger.info(
                        f"[CATALOGUE] Provider: Steam Storefront | Offset: {offset} | "
                        f"Apps Received: {len(app_matches)} | Games Accepted: {len(discovered)} | "
                        f"Next Cursor: {next_cursor}"
                    )

                    return {
                        "items": discovered,
                        "next_cursor": next_cursor,
                        "has_more": has_more,
                        "page_or_batch": f"store:{offset}",
                        "total_in_batch": len(app_matches),
                    }
            except Exception as e:
                logger.warning(f"[CATALOGUE] Steam storefront error at offset {offset} (attempt {attempt+1}/{max_retries}): {e}")
                await asyncio.sleep(2.0)

        return {
            "items": [],
            "next_cursor": f"store:{offset}",
            "has_more": True,
            "page_or_batch": f"store:{offset}",
            "total_in_batch": 0,
        }
