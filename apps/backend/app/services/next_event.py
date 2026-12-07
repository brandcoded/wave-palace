"""The group event lines that fade in and out on a channel's VRChat video.

The video is a finished file, so the line carries a date and time rather than
"Live now". A daily check rebuilds the video only when an event is added, removed,
moved or has started; a reworded title waits for the next build. This keeps the
server's upload bandwidth down.
"""

from __future__ import annotations

import asyncio
import logging
import unicodedata
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

logger = logging.getLogger("wavepalace.next_event")

ZONE = ZoneInfo("America/New_York")
# Events this long are standing "open all day" listings, not something to announce.
ALL_DAY = timedelta(hours=12)
CHECK_SECONDS = 24 * 3600
FIRST_CHECK_SECONDS = 120
# Render bandwidth is nearly used up: no automatic rebuilds until January.
# The admin's build buttons still work.
PAUSED_UNTIL = datetime(2027, 1, 1, tzinfo=ZONE)
TITLE_CHARS = 120  # only a safety cap; the video wraps long titles
MAX_EVENTS = 4


def _clean(title: str) -> str:
    """VRChat swaps punctuation for look-alikes; undo that and drop emoji."""
    text = unicodedata.normalize("NFKC", title.replace("˸", ":"))
    text = "".join(c for c in text if ord(c) <= 0xFFFF and unicodedata.category(c) not in ("So", "Cc", "Cf", "Co", "Cn"))
    text = " ".join(text.split())
    return text if len(text) <= TITLE_CHARS else text[: TITLE_CHARS - 1].rstrip() + "…"


def format_lines(upcoming: list[dict]) -> list[dict]:
    """[{title, details, platform, starts}] for the next few timed events, soonest first."""
    items: list[dict] = []
    for event in upcoming:
        if event["ends_at"] - event["starts_at"] >= ALL_DAY:
            continue
        when = event["starts_at"].astimezone(ZONE)
        stamp = f"{when:%a, %b} {when.day} · {when.hour % 12 or 12}:{when:%M %p} ET"
        items.append({
            "title": _clean(event["title"]),
            "details": "  ·  ".join(filter(None, [_clean(event.get("group") or ""), stamp])),
            "platform": _clean(event.get("platform") or "") or "VRChat",
            "starts": event["starts_at"].isoformat(),
        })
        if len(items) == MAX_EVENTS:
            break
    return items


async def current_events(calendar, channel: dict, now: datetime | None = None) -> list[dict] | None:
    """The channel's event lines; None when the calendars could not be read."""
    sources = channel.get("calendarSources") or []
    if not sources:
        return []
    if calendar is None or not calendar.configured:
        return None
    group_ids = [s["group_id"] for s in sources]
    await calendar.refresh(group_ids)
    if not calendar.has_data(group_ids):
        return None
    return format_lines(calendar.events(sources, now, limit=None)["upcoming"])


def stored_events(channel: dict, now: datetime | None = None) -> list[dict]:
    """The lines from the last build, minus events that have already started."""
    now = now or datetime.now(timezone.utc)
    return [e for e in channel.get("muxEvents") or [] if datetime.fromisoformat(e["starts"]) > now]


def _schedule(lines: list[dict]) -> list[tuple]:
    return [(line.get("starts"), line.get("platform")) for line in lines]


async def rebuild_changed(repository, calendar, rebuild) -> list[str]:
    """Rebuild, one at a time, each published video whose line is out of date."""
    rebuilt = []
    for channel in await repository.list_channels():
        # Only videos that already exist; publishing and the button make the first one.
        if not channel.get("isPublished") or not channel.get("muxLastAt"):
            continue
        try:
            current = await current_events(calendar, channel)
            if current is None or _schedule(current) == _schedule(channel.get("muxEvents") or []):
                continue
            if await rebuild(channel["slug"]):
                rebuilt.append(channel["slug"])
        except Exception:  # noqa: BLE001 - one channel must not stop the rest
            logger.exception("Next-event check failed for %s", channel.get("slug"))
    return rebuilt


async def run_forever(repository, calendar, rebuild) -> None:
    await asyncio.sleep(FIRST_CHECK_SECONDS)
    while True:
        try:
            if datetime.now(timezone.utc) >= PAUSED_UNTIL:
                await rebuild_changed(repository, calendar, rebuild)
        except Exception:  # noqa: BLE001
            logger.exception("Next-event check failed")
        await asyncio.sleep(CHECK_SECONDS)
