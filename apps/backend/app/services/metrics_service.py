"""Business rules for play events and reporting (Slice 8).

Definitions: a "WavePalace-qualified play" is 30 continuous seconds; a
"listener session" is one anonymous browser session. Listening time is counted
in 15-second heartbeats. All figures come from the web player only.
"""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException

from app.repositories.play_event_repository import PlayEventRepository
from app.schemas.metrics import (
    INTERNAL_METRIC_NOTE,
    ArtistMetrics,
    ChannelDayRollup,
    ChannelMetrics,
    DailyMetrics,
    ListeningRow,
    MetricsReport,
    MetricTotals,
    PlayEventDocument,
    PlayEventIn,
    RollupResult,
    TrackMetrics,
)
from app.services.channel_service import ChannelService

DEFAULT_RANGE_DAYS = 30
MAX_RANGE_DAYS = 366

_CSV_COLUMNS = [
    "date", "channel_slug", "channel_title", "track_title", "artist", "isrc",
    "duration_seconds", "qualified_plays", "listener_sessions", "listener_minutes",
    "metric_basis",
]


def utc_today() -> date:
    return datetime.now(timezone.utc).date()


def resolve_range(start: date | None, end: date | None) -> tuple[date, date]:
    end = end or utc_today()
    start = start or end - timedelta(days=DEFAULT_RANGE_DAYS - 1)
    if start > end:
        raise HTTPException(status_code=422, detail="start must not be after end")
    if (end - start).days >= MAX_RANGE_DAYS:
        raise HTTPException(status_code=422, detail=f"Range is limited to {MAX_RANGE_DAYS} days")
    return start, end


def _totals(rows: Iterable[ListeningRow]) -> dict:
    rows = list(rows)
    minutes = sum(r.heartbeats for r in rows) * 15 / 60
    return {
        "plays_started": sum(r.plays_started for r in rows),
        "qualified_plays": sum(r.qualified_plays for r in rows),
        "unique_listeners": len({r.session_id for r in rows}),
        "listener_minutes": round(minutes, 2),
        "aggregate_tuning_hours": round(minutes / 60, 2),
    }


def _group(rows: list[ListeningRow], key: Callable) -> dict:
    groups: dict = defaultdict(list)
    for row in rows:
        groups[key(row)].append(row)
    return groups


def _by_plays(items: list) -> list:
    return sorted(items, key=lambda m: (-m.qualified_plays, -m.listener_minutes))


def _csv_cell(value: object) -> object:
    # Titles and artist names come from submitters; stop spreadsheets from
    # evaluating them as formulas.
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{value}"
    return value


class MetricsService:
    def __init__(self, repository: PlayEventRepository, channel_service: ChannelService) -> None:
        self._repository = repository
        self._channel_service = channel_service

    # ------------------------------------------------------------------
    # Collection
    # ------------------------------------------------------------------

    async def record_event(self, event: PlayEventIn) -> None:
        channel = await self._channel_service.get_raw_by_slug(event.channel_slug)
        if channel is None or not channel.get("isPublished"):
            raise HTTPException(status_code=404, detail="Channel not found")

        # Title, artist and ISRC come from our playlist, never from the client,
        # and are copied now so later playlist edits don't rewrite history.
        track = next(
            (t for t in channel.get("playlist") or [] if t.get("url") == event.track_url),
            None,
        )
        if track is None:
            if event.track_url != channel.get("audioUrl"):
                raise HTTPException(status_code=422, detail="Track is not on this channel")
            track = {}

        await self._repository.record(PlayEventDocument(
            **event.model_dump(),
            track_title=track.get("title") or "",
            artist=track.get("artist") or "",
            isrc=track.get("isrc") or "",
            received_at=datetime.now(timezone.utc),
        ))

    # ------------------------------------------------------------------
    # Reports
    # ------------------------------------------------------------------

    async def report(
        self,
        start: date,
        end: date,
        *,
        channel_slug: str | None = None,
        artist: str | None = None,
        host: str | None = None,
    ) -> MetricsReport:
        channels = {c["slug"]: c for c in await self._channel_service.list_all()}
        rows = await self._repository.listening_rows(start, end)

        if channel_slug is not None:
            if channel_slug not in channels:
                raise HTTPException(status_code=404, detail="Channel not found")
            rows = [r for r in rows if r.channel_slug == channel_slug]
        if artist is not None:
            wanted = artist.strip().casefold()
            rows = [r for r in rows if r.artist.strip().casefold() == wanted]
        if host is not None:
            wanted = host.strip().casefold()
            slugs = {
                s for s, c in channels.items()
                if (c.get("hostName") or "").strip().casefold() == wanted
            }
            if not slugs:
                raise HTTPException(status_code=404, detail="Host not found")
            rows = [r for r in rows if r.channel_slug in slugs]

        tracks = []
        for (slug, url), group in _group(rows, lambda r: (r.channel_slug, r.track_url)).items():
            latest = max(group, key=lambda r: r.day)
            durations = [r.duration_seconds for r in group if r.duration_seconds]
            tracks.append(TrackMetrics(
                channel_slug=slug,
                track_url=url,
                track_title=latest.track_title,
                artist=latest.artist,
                isrc=latest.isrc,
                duration_seconds=max(durations) if durations else None,
                **_totals(group),
            ))

        return MetricsReport(
            start=start,
            end=end,
            totals=MetricTotals(**_totals(rows)),
            daily=[
                DailyMetrics(day=day, **_totals(group))
                for day, group in sorted(_group(rows, lambda r: r.day).items())
            ],
            channels=_by_plays([
                ChannelMetrics(
                    channel_slug=slug,
                    channel_title=channels.get(slug, {}).get("title", slug),
                    host_name=channels.get(slug, {}).get("hostName", ""),
                    **_totals(group),
                )
                for slug, group in _group(rows, lambda r: r.channel_slug).items()
            ]),
            artists=_by_plays([
                ArtistMetrics(artist=group[0].artist, **_totals(group))
                for name, group in _group(rows, lambda r: r.artist.strip().casefold()).items()
                if name
            ]),
            tracks=_by_plays(tracks),
        )

    async def usage_log_csv(self, start: date, end: date) -> str:
        channels = {c["slug"]: c for c in await self._channel_service.list_all()}
        rows = await self._repository.listening_rows(start, end)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(_CSV_COLUMNS)
        grouped = _group(rows, lambda r: (r.day, r.channel_slug, r.track_url))
        for (day, slug, _), group in sorted(grouped.items()):
            first = group[0]
            totals = _totals(group)
            durations = [r.duration_seconds for r in group if r.duration_seconds]
            writer.writerow([_csv_cell(v) for v in (
                day.isoformat(),
                slug,
                channels.get(slug, {}).get("title", slug),
                first.track_title,
                first.artist,
                first.isrc,
                round(max(durations)) if durations else "",
                totals["qualified_plays"],
                totals["unique_listeners"],
                totals["listener_minutes"],
                INTERNAL_METRIC_NOTE,
            )])
        return out.getvalue()

    async def roll_up(self, day: date) -> RollupResult:
        """Persist per-channel totals for one day. Safe to run repeatedly."""
        rows = await self._repository.listening_rows(day, day)
        rollups = [
            ChannelDayRollup(day=day, channel_slug=slug, **_totals(group))
            for slug, group in _group(rows, lambda r: r.channel_slug).items()
        ]
        await self._repository.save_rollups(rollups)
        return RollupResult(day=day, channels=len(rollups))
