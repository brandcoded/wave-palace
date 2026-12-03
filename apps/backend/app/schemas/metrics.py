"""Schemas for play events and artist/channel reporting (Slice 8)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

EventName = Literal["play_started", "play_30s", "heartbeat_15s", "play_stopped"]

# Anonymous client-generated ids (UUIDs). No account, IP or other PII is stored.
_ID = r"^[A-Za-z0-9-]{8,64}$"

INTERNAL_METRIC_NOTE = (
    "WavePalace internal metric from the web player only - not certified royalty data"
)


class PlayEventIn(BaseModel):
    event: EventName
    session_id: str = Field(..., pattern=_ID)
    play_id: str = Field(..., pattern=_ID)
    channel_slug: str = Field(..., min_length=1, max_length=200)
    track_url: str = Field(..., min_length=1, max_length=2000)
    # Heartbeat number within the play (0 for every other event).
    seq: int = Field(default=0, ge=0, le=1000)
    duration_seconds: float | None = Field(default=None, ge=0, le=4 * 60 * 60)


class PlayEventDocument(PlayEventIn):
    track_title: str = ""
    artist: str = ""
    isrc: str = ""
    received_at: datetime


class ListeningRow(BaseModel):
    """Events collapsed to one listener session, on one track, on one day."""

    day: date
    channel_slug: str
    track_url: str
    session_id: str
    track_title: str = ""
    artist: str = ""
    isrc: str = ""
    duration_seconds: float | None = None
    plays_started: int = 0
    qualified_plays: int = 0
    heartbeats: int = 0


class MetricTotals(BaseModel):
    plays_started: int = 0
    qualified_plays: int = 0
    unique_listeners: int = 0
    listener_minutes: float = 0
    aggregate_tuning_hours: float = 0


class ChannelMetrics(MetricTotals):
    channel_slug: str
    channel_title: str = ""
    host_name: str = ""


class ArtistMetrics(MetricTotals):
    artist: str


class TrackMetrics(MetricTotals):
    channel_slug: str
    track_url: str
    track_title: str = ""
    artist: str = ""
    isrc: str = ""
    duration_seconds: float | None = None


class DailyMetrics(MetricTotals):
    day: date


class MetricsReport(BaseModel):
    start: date
    end: date
    note: str = INTERNAL_METRIC_NOTE
    totals: MetricTotals
    daily: list[DailyMetrics]
    channels: list[ChannelMetrics]
    artists: list[ArtistMetrics]
    tracks: list[TrackMetrics]


class ChannelDayRollup(MetricTotals):
    day: date
    channel_slug: str


class RollupResult(BaseModel):
    day: date
    channels: int
