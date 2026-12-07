"""The next-event line on VRChat videos and the rebuild it triggers."""

import asyncio
from datetime import datetime, timedelta, timezone

from app.services import next_event

START = datetime(2099, 12, 6, 3, 0, tzinfo=timezone.utc)  # 10:00 PM ET the day before


def event(title="Party", hours=2, start=START):
    return {"title": title, "starts_at": start, "ends_at": start + timedelta(hours=hours)}


def test_lists_timed_events_in_eastern_time():
    items = next_event.format_lines(
        [event("Loft", hours=23.98), event("Guest DJ\u02f8 Ty \uff5c Jig \U0001F389")] + [event("More")] * 9
    )
    assert items[0] == {
        "title": "Guest DJ: Ty | Jig", "details": "Sat, Dec 5 · 10:00 PM ET",
        "platform": "VRChat", "starts": START.isoformat(),
    }
    assert items[1]["title"] == "More"
    long = "Guest DJ: Ty Skyy the DJ | Jiggy Saturdays at the Rooftop Lounge"
    named = next_event.format_lines([{**event(long), "group": "BYOB", "platform": "Roblox"}])[0]
    assert (named["title"], named["platform"]) == (long, "Roblox")
    assert named["details"].startswith("BYOB  ·  Sat, Dec 5")
    assert len(items) == next_event.MAX_EVENTS
    assert next_event.format_lines([event(hours=24)]) == []


def test_stored_events_drop_once_started():
    channel = {"muxEvents": next_event.format_lines([event()])}
    assert next_event.stored_events(channel, START - timedelta(hours=1))
    assert next_event.stored_events(channel, START) == []
    assert next_event.stored_events({}) == []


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


def test_rebuilds_only_when_the_lines_change():
    lines = next_event.format_lines([event()])
    assert rebuilt(Repo(), Calendar([event()])) == ["a"]
    assert rebuilt(Repo(muxEvents=lines), Calendar([event()])) == []
    assert rebuilt(Repo(muxEvents=lines), Calendar([])) == ["a"]  # cancelled


def test_a_reworded_title_waits_but_a_moved_event_rebuilds():
    lines = next_event.format_lines([event()])
    assert rebuilt(Repo(muxEvents=lines), Calendar([event(title="Party!")])) == []
    assert rebuilt(Repo(muxEvents=lines), Calendar([event(start=START + timedelta(hours=1))])) == ["a"]


def test_never_rebuilds_on_unreadable_calendar_or_unbuilt_video():
    assert rebuilt(Repo(muxEvents=[{"line": "old", "starts": START.isoformat()}]), Calendar([], readable=False)) == []
    assert rebuilt(Repo(muxLastAt=None), Calendar([event()])) == []
    assert rebuilt(Repo(isPublished=False), Calendar([event()])) == []


def test_events_take_turns_and_fade(tmp_path):
    from app.services import mux_service

    font = tmp_path / "DejaVuSans.ttf"
    font.write_bytes(b"")
    lines = [
        {"title": "Party, Part 2 " * 12, "details": "BYOB  ·  10:00 PM ET", "platform": "Somnium Space"},
        {"line": "Another"},
    ]
    for draw in (mux_service._drawtext_overlay, mux_service._drawtext_split_screen):
        chain = draw("T", "H", "G", "M", str(font), event_lines=lines, event_dir=str(tmp_path))
        assert "between(mod(t,90),5,17)" in chain and "between(mod(t,90),50,62)" in chain  # now and then
        assert chain.count(":alpha='") == 6  # heading, 2 title lines, details; heading, title
        assert "Party" not in chain
        read = lambda name: (tmp_path / name).read_text(encoding="utf-8")
        assert read("event0_0.txt") == "UPCOMING SOMNIUM SPACE EVENT"
        assert read("event0_1.txt").startswith("Party, Part 2")
        assert read("event0_3.txt").startswith("BYOB")
        assert read("event1_0.txt") == "UPCOMING VRCHAT EVENT"


def test_a_single_event_still_fades_in_and_out(tmp_path):
    from app.services import mux_service

    font = tmp_path / "DejaVuSans.ttf"
    font.write_bytes(b"")
    chain = mux_service._drawtext_overlay(
        "T", "H", "G", "M", str(font), event_lines=[{"title": "Only one"}], event_dir=str(tmp_path)
    )
    assert "between(mod(t,45),5,17)" in chain and ":alpha='" in chain
