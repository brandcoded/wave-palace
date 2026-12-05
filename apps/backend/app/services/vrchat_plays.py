"""Counting how often channel VRChat links are opened.

VRChat players request the link directly, so this is the only signal there is:
it cannot tell which world they are in or how long they stay. No IP address is
stored, only a hash that changes every day.
"""

from __future__ import annotations

import hashlib
import logging
import os
import time
from datetime import date, datetime, timezone

from app.core.config import Settings

logger = logging.getLogger("wavepalace.vrchat_plays")

# A player may request the same link several times while loading.
_REPEAT_SECONDS = 600

ENDLESS_WORKER = "https://wavepalace-hls-test.brandcodedllc.workers.dev"
ENDLESS_PUBLIC = "https://play.wavepalace.live"
# Had pieces before channels recorded `endlessAt`.
_ALREADY_ENDLESS = {"late-night-house"}


def has_endless(slug: str, endless_at: object) -> bool:
    return bool(endless_at) or slug in _ALREADY_ENDLESS


def counted_link(slug: str, direct_url: str, endless_at: object = None) -> str:
    """The link shown for a channel: endless when it has one, else the counted
    MP4; the direct URL while counting is off."""
    base = (os.getenv("VRCHAT_PLAY_COUNT_BASE_URL") or "").rstrip("/")
    if not base or not direct_url:
        return direct_url
    if has_endless(slug, endless_at):
        return f"{ENDLESS_PUBLIC}/{slug}.m3u8"
    return f"{base}/api/vrchat/play/{slug}.mp4"


class SeedVRChatPlayRepository:
    def __init__(self) -> None:
        self._opens: dict[tuple[str, str, str], int] = {}

    async def add(self, day: str, slug: str, visitor: str) -> None:
        key = (day, slug, visitor)
        self._opens[key] = self._opens.get(key, 0) + 1

    async def totals(self, start: str, end: str) -> dict[str, tuple[int, int]]:
        result: dict[str, tuple[int, int]] = {}
        for (day, slug, _), opens in self._opens.items():
            if start <= day <= end:
                total, visitors = result.get(slug, (0, 0))
                result[slug] = (total + opens, visitors + 1)
        return result


class MongoVRChatPlayRepository:
    def __init__(self, uri: str, database: str) -> None:
        from pymongo import AsyncMongoClient  # type: ignore

        self._opens = AsyncMongoClient(uri)[database]["vrchat_opens"]

    async def add(self, day: str, slug: str, visitor: str) -> None:
        await self._opens.update_one(
            {"day": day, "slug": slug, "visitor": visitor}, {"$inc": {"opens": 1}}, upsert=True
        )

    async def totals(self, start: str, end: str) -> dict[str, tuple[int, int]]:
        cursor = await self._opens.aggregate(
            [
                {"$match": {"day": {"$gte": start, "$lte": end}}},
                {"$group": {"_id": "$slug", "opens": {"$sum": "$opens"}, "visitors": {"$sum": 1}}},
            ]
        )
        return {d["_id"]: (d["opens"], d["visitors"]) async for d in cursor}


def build_vrchat_play_repository(settings: Settings):
    if settings.use_seed_mode:
        return SeedVRChatPlayRepository()
    return MongoVRChatPlayRepository(settings.mongodb_uri, settings.mongodb_database)


class VRChatPlayService:
    def __init__(self, repository, channel_service, secret: str) -> None:
        self._repository = repository
        self._channels = channel_service
        self._secret = secret
        self._recent: dict[tuple[str, str], float] = {}

    async def target(self, slug: str) -> str | None:
        channel = await self._channels.get_raw_by_slug(slug)
        if not channel or not channel.get("isPublished"):
            return None
        return channel.get("liveStreamUrl") or channel.get("vrchatPlaybackUrl") or None

    async def endless_target(self, slug: str) -> str | None:
        channel = await self._channels.get_raw_by_slug(slug)
        if not await self.target(slug) or not has_endless(slug, channel.get("endlessAt")):
            return None
        return f"{ENDLESS_WORKER}/{slug}.m3u8"

    async def record(self, slug: str, ip: str, ongoing: bool = False) -> None:
        """Never raises: counting must not stop a video from playing."""
        day = datetime.now(timezone.utc).date().isoformat()
        visitor = hashlib.sha256(f"{self._secret}|{day}|{ip}".encode()).hexdigest()[:24]
        now = time.time()
        if len(self._recent) > 10_000:
            self._recent.clear()
        if now - self._recent.get((slug, visitor), 0) < _REPEAT_SECONDS:
            if ongoing:  # an endless player may keep asking; that is still one play
                self._recent[(slug, visitor)] = now
            return
        self._recent[(slug, visitor)] = now
        try:
            await self._repository.add(day, slug, visitor)
        except Exception:
            logger.exception("Could not count a VRChat play for %s", slug)

    async def report(self, start: date, end: date) -> list[dict]:
        totals = await self._repository.totals(start.isoformat(), end.isoformat())
        titles = {c["slug"]: c.get("title", c["slug"]) for c in await self._channels.list_all()}
        return sorted(
            (
                {"channel_slug": s, "channel_title": titles.get(s, s), "opens": o, "connections": v}
                for s, (o, v) in totals.items()
            ),
            key=lambda r: -r["opens"],
        )
