"""The next-event line on VRChat videos and the rebuild it triggers."""

import asyncio
from datetime import datetime, timedelta, timezone

from app.services import next_event

START = datetime(2099, 12, 6, 3, 0, tzinfo=timezone.utc)  # 10:00 PM ET the day before


def event(title="Party", hours=2, start=START):
    return {"title": title, "starts_at": start, "ends_at": start + timedelta(hours=hours)}


def test_skips_all_day_events_and_formats_pacific_time():
    line, starts = next_event.format_line([event("Loft", hours=23.98), event("Guest DJ˸ Ty ｜ Jig \U0001F389")])
    assert line == "Next: Guest DJ: Ty | Jig  ·  Sat, Dec 5 · 10:00 PM ET"
    assert starts == START
    assert next_event.format_line([event(hours=24)]) == ("", None)


def test_stored_line_is_dropped_once_its_event_started():
    channel = {"muxEventLine": "Next: Party", "muxEventStartsAt": START.isoformat()}
    assert next_event.stored_line(channel, START - timedelta(hours=1))[0] == "Next: Party"
    assert next_event.stored_line(channel, START)[0] == ""
    assert next_event.stored_line({})[0] == ""


class Calendar:
    configured = True

    def __init__(self, events, readable=True):
        self.found, self.readable = events, readable

    async def refresh(self, ids):
        pass

    def has_data(self, ids):
        return self.readable

    def events(self, sources, now=None, limit=5):
        return {"live": [], "upcoming": self.found}


class Repo:
    def __init__(self, **extra):
        self.channel = {
            "slug": "a", "isPublished": True, "muxLastAt": "2026-01-01",
            "calendarSources": [{"group_id": "grp_x"}], **extra,
        }

    async def list_channels(self):
        return [self.channel]


def rebuilt(repo, calendar):
    async def rebuild(slug):
        return True

    return asyncio.run(next_event.rebuild_changed(repo, calendar, rebuild))


def test_rebuilds_only_when_the_line_changes():
    line = next_event.format_line([event()])[0]
    assert rebuilt(Repo(), Calendar([event()])) == ["a"]
    assert rebuilt(Repo(muxEventLine=line), Calendar([event()])) == []
    assert rebuilt(Repo(muxEventLine=line), Calendar([])) == ["a"]  # cancelled


def test_never_rebuilds_on_unreadable_calendar_or_unbuilt_video():
    assert rebuilt(Repo(muxEventLine="old"), Calendar([], readable=False)) == []
    assert rebuilt(Repo(muxLastAt=None), Calendar([event()])) == []
    assert rebuilt(Repo(isPublished=False), Calendar([event()])) == []


def test_line_reaches_ffmpeg_through_a_text_file(tmp_path):
    from app.services import mux_service

    font = tmp_path / "DejaVuSans.ttf"
    font.write_bytes(b"")
    line = "Next: Party, Part 2  ·  Sat, Dec 5 · 10:00 PM ET"
    for draw in (mux_service._drawtext_overlay, mux_service._drawtext_split_screen):
        file = tmp_path / "next_event.txt"
        chain = draw("T", "H", "G", "M", str(font), event_line=line, event_file=str(file))
        assert f"textfile={file}:expansion=none" in chain
        assert "Party" not in chain
        assert file.read_text(encoding="utf-8").startswith("Next: Party, Part 2")
