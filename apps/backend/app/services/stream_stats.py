"""Players on a channel's endless link, worked out from the audio it served.

The Worker reports seconds of audio sent. A player takes one second of audio
per second, so seconds served over a period gives the players during it. These
are players (headsets, PCs, tabs), not confirmed people.
"""

from __future__ import annotations

import logging
import math
import time
from datetime import date, datetime, timezone

from app.core.config import Settings

logger = logging.getLogger("wavepalace.stream_stats")

_NOW_MINUTES = 2  # complete minutes averaged for "now"
_PEAK_MINUTES = 5
_CACHE_SECONDS = 20


class SeedStreamStatsRepository:
    def __init__(self) -> None:
        self._seconds: dict[tuple[str, int], float] = {}

    async def add(self, slug: str, minute: int, seconds: float) -> None:
        self._seconds[(slug, minute)] = self._seconds.get((slug, minute), 0) + seconds

    async def between(self, first: int, last: int) -> list[tuple[str, int, float]]:
        return [(s, m, v) for (s, m), v in self._seconds.items() if first <= m <= last]


class MongoStreamStatsRepository:
    def __init__(self, uri: str, database: str) -> None:
        from pymongo import AsyncMongoClient  # type: ignore

        self._minutes = AsyncMongoClient(uri)[database]["stream_minutes"]

    async def add(self, slug: str, minute: int, seconds: float) -> None:
        await self._minutes.update_one(
            {"minute": minute, "slug": slug}, {"$inc": {"seconds": seconds}}, upsert=True
        )

    async def between(self, first: int, last: int) -> list[tuple[str, int, float]]:
        cursor = self._minutes.find({"minute": {"$gte": first, "$lte": last}})
        return [(d["slug"], d["minute"], d["seconds"]) async for d in cursor]


def build_stream_stats_repository(settings: Settings):
    if settings.use_seed_mode:
        return SeedStreamStatsRepository()
    return MongoStreamStatsRepository(settings.mongodb_uri, settings.mongodb_database)


def _minute_of(day: date) -> int:
    return int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp() // 60)


class StreamStatsService:
    def __init__(self, repository) -> None:
        self._repository = repository
        self._cache: tuple[float, dict[str, int]] | None = None
        # Latest seat count per channel; short-lived, so it is not stored.
        self._seats: dict[str, tuple[float, int, int]] = {}

    def seats(self, slug: str) -> tuple[int, int]:
        """(taken, capacity); (0, 0) when there is no limit or no recent report."""
        at, taken, capacity = self._seats.get(slug, (0, 0, 0))
        return (taken, capacity) if time.time() - at < 60 * _NOW_MINUTES else (0, 0)

    async def record(self, slug: str, seconds: float, seats_taken: int = 0, capacity: int = 0) -> None:
        self._seats[slug] = (time.time(), seats_taken, capacity)
        await self._repository.add(slug, int(time.time() // 60), seconds)

    async def players_now(self) -> dict[str, int]:
        """Never raises: a count must not stop a channel page from loading."""
        now = time.time()
        if self._cache and now - self._cache[0] < _CACHE_SECONDS:
            return self._cache[1]
        minute = int(now // 60)
        try:
            rows = await self._repository.between(minute - _NOW_MINUTES, minute - 1)
        except Exception:  # noqa: BLE001
            logger.exception("Could not read stream players")
            return {}
        totals: dict[str, float] = {}
        for slug, _, seconds in rows:
            totals[slug] = totals.get(slug, 0) + seconds
        # Half a player or more counts, so a stray piece does not read as a listener.
        players = {s: math.floor(v / (60 * _NOW_MINUTES) + 0.5) for s, v in totals.items()}
        self._cache = (now, players)
        return players

    async def report(self, start: date, end: date) -> list[dict]:
        rows = await self._repository.between(_minute_of(start), _minute_of(end) + 1439)
        hours: dict[str, float] = {}
        blocks: dict[tuple[str, int], float] = {}
        for slug, minute, seconds in rows:
            hours[slug] = hours.get(slug, 0) + seconds / 3600
            key = (slug, minute // _PEAK_MINUTES)
            blocks[key] = blocks.get(key, 0) + seconds
        now = await self.players_now()
        return sorted(
            (
                {
                    "channel_slug": slug,
                    "players_now": now.get(slug, 0),
                    "peak_players": max(
                        math.floor(v / (60 * _PEAK_MINUTES) + 0.5)
                        for (s, _), v in blocks.items() if s == slug
                    ),
                    "listening_hours": round(total, 1),
                    "seats_taken": self.seats(slug)[0],
                    "capacity": self.seats(slug)[1],
                }
                for slug, total in hours.items()
            ),
            key=lambda r: -r["listening_hours"],
        )
