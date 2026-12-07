import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from app.services import next_event
from app.services.channel_service import PUBLIC_EXCLUDE
from app.services.manual_events import normalize_manual_events, with_manual

NOW = datetime(2026, 12, 10, tzinfo=timezone.utc)


def typed(title="Meetup", hours_from_now=24, **extra):
    return {"title": title, "platform": "Somnium Space", "host": "Crew",
            "starts_at": (NOW + timedelta(hours=hours_from_now)).isoformat(), **extra}


def test_normalize_drops_blank_rows_and_rejects_half_filled():
    assert normalize_manual_events([{"title": "", "starts_at": ""}]) == []
    assert normalize_manual_events([typed()])[0]["hours"] == 2
    with pytest.raises(ValueError):
        normalize_manual_events([{**typed(), "platform": ""}])


def test_typed_events_are_split_and_finished_ones_dropped():
    channel = {"manualEvents": normalize_manual_events(
        [typed("Later"), typed("Now", -1), typed("Over", -5)]
    )}
    events = with_manual({"live": [], "upcoming": []}, channel, NOW)
    assert [e["title"] for e in events["live"]] == ["Now"]
    assert [e["title"] for e in events["upcoming"]] == ["Later"]


def test_video_lines_include_typed_events_without_any_group_calendar():
    channel = {"manualEvents": normalize_manual_events([typed()])}
    lines = asyncio.run(next_event.current_events(None, channel, NOW))
    assert lines[0]["platform"] == "Somnium Space" and "Crew" in lines[0]["details"]
    assert "manualEvents" in PUBLIC_EXCLUDE
