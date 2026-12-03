"""Storage for play events and daily channel rollups (Slice 8)."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import date, datetime, time, timedelta, timezone

from app.core.config import Settings
from app.schemas.metrics import ChannelDayRollup, ListeningRow, PlayEventDocument

logger = logging.getLogger("wavepalace.play_events")

_COUNTERS = {
    "play_started": "plays_started",
    "play_30s": "qualified_plays",
    "heartbeat_15s": "heartbeats",
}


class PlayEventRepository(ABC):
    @abstractmethod
    async def record(self, event: PlayEventDocument) -> None:
        """Store an event; a repeat of (play_id, event, seq) is ignored."""

    @abstractmethod
    async def listening_rows(self, start: date, end: date) -> list[ListeningRow]:
        """Collapsed events for the inclusive UTC date range."""

    @abstractmethod
    async def save_rollups(self, rollups: list[ChannelDayRollup]) -> None:
        """Insert or replace one rollup per (day, channel)."""


class SeedPlayEventRepository(PlayEventRepository):
    def __init__(self) -> None:
        self._events: dict[tuple[str, str, int], PlayEventDocument] = {}
        self.rollups: dict[tuple[date, str], ChannelDayRollup] = {}

    async def record(self, event: PlayEventDocument) -> None:
        self._events.setdefault((event.play_id, event.event, event.seq), event)

    async def listening_rows(self, start: date, end: date) -> list[ListeningRow]:
        rows: dict[tuple, ListeningRow] = {}
        for e in self._events.values():
            day = e.received_at.date()
            if not start <= day <= end:
                continue
            key = (day, e.channel_slug, e.track_url, e.session_id)
            row = rows.get(key)
            if row is None:
                row = rows[key] = ListeningRow(
                    day=day,
                    channel_slug=e.channel_slug,
                    track_url=e.track_url,
                    session_id=e.session_id,
                    track_title=e.track_title,
                    artist=e.artist,
                    isrc=e.isrc,
                )
            if e.duration_seconds:
                row.duration_seconds = max(row.duration_seconds or 0, e.duration_seconds)
            counter = _COUNTERS.get(e.event)
            if counter:
                setattr(row, counter, getattr(row, counter) + 1)
        return list(rows.values())

    async def save_rollups(self, rollups: list[ChannelDayRollup]) -> None:
        for r in rollups:
            self.rollups[(r.day, r.channel_slug)] = r


class MongoPlayEventRepository(PlayEventRepository):
    def __init__(self, uri: str, database: str) -> None:
        from pymongo import AsyncMongoClient  # type: ignore

        db = AsyncMongoClient(uri)[database]
        self._events = db["play_events"]
        self._rollups = db["metric_rollups"]
        self._indexed = False

    async def _ensure_indexes(self) -> None:
        if self._indexed:
            return
        await self._events.create_index([("play_id", 1), ("event", 1), ("seq", 1)], unique=True)
        await self._events.create_index("received_at")
        self._indexed = True

    async def record(self, event: PlayEventDocument) -> None:
        await self._ensure_indexes()
        await self._events.update_one(
            {"play_id": event.play_id, "event": event.event, "seq": event.seq},
            {"$setOnInsert": event.model_dump()},
            upsert=True,
        )

    async def listening_rows(self, start: date, end: date) -> list[ListeningRow]:
        lower = datetime.combine(start, time.min, tzinfo=timezone.utc)
        upper = datetime.combine(end + timedelta(days=1), time.min, tzinfo=timezone.utc)

        def count(name: str) -> dict:
            return {"$sum": {"$cond": [{"$eq": ["$event", name]}, 1, 0]}}

        cursor = await self._events.aggregate(
            [
                {"$match": {"received_at": {"$gte": lower, "$lt": upper}}},
                {"$group": {
                    "_id": {
                        "day": {"$dateToString": {"format": "%Y-%m-%d", "date": "$received_at"}},
                        "channel_slug": "$channel_slug",
                        "track_url": "$track_url",
                        "session_id": "$session_id",
                    },
                    "track_title": {"$first": "$track_title"},
                    "artist": {"$first": "$artist"},
                    "isrc": {"$first": "$isrc"},
                    "duration_seconds": {"$max": "$duration_seconds"},
                    **{field: count(name) for name, field in _COUNTERS.items()},
                }},
            ],
            allowDiskUse=True,
        )
        return [ListeningRow(**doc.pop("_id"), **doc) async for doc in cursor]

    async def save_rollups(self, rollups: list[ChannelDayRollup]) -> None:
        for r in rollups:
            doc = r.model_dump(mode="json")
            await self._rollups.replace_one(
                {"day": doc["day"], "channel_slug": r.channel_slug}, doc, upsert=True
            )


def build_play_event_repository(settings: Settings) -> PlayEventRepository:
    if settings.use_seed_mode:
        return SeedPlayEventRepository()
    try:
        return MongoPlayEventRepository(settings.mongodb_uri, settings.mongodb_database)
    except Exception:  # pragma: no cover - defensive fallback
        logger.exception("Mongo play events connection failed; using in-memory store.")
        return SeedPlayEventRepository()
