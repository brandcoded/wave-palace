"""The "Next: …" line burned into a channel's VRChat video.

The video is a finished file, so the line carries a date and time rather than
"Live now". An hourly check rebuilds the video only when the line would change.
"""

from __future__ import annotations

import asyncio
import logging
import unicodedata
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

logger = logging.getLogger("wavepalace.next_event")

ZONE = ZoneInfo("America/Los_Angeles")
# Events this long are standing "open all day" listings, not something to announce.
ALL_DAY = timedelta(hours=12)
CHECK_SECONDS = 3600
FIRST_CHECK_SECONDS = 120
TITLE_CHARS = 36


def _clean(title: str) -> str:
    """VRChat swaps punctuation for look-alikes; undo that and drop emoji."""
    text = unicodedata.normalize("NFKC", title.replace("˸", ":"))
    text = "".join(c for c in text if ord(c) <= 0xFFFF and unicodedata.category(c) not in ("So", "Cc", "Cf", "Co", "Cn"))
    text = " ".join(text.split())
    return text if len(text) <= TITLE_CHARS else text[: TITLE_CHARS - 1].rstrip() + "…"


def format_line(upcoming: list[dict]) -> tuple[str, datetime | None]:
    for event in upcoming:
        if event["ends_at"] - event["starts_at"] >= ALL_DAY:
            continue
        when = event["starts_at"].astimezone(ZONE)
        stamp = f"{when:%a, %b} {when.day} · {when.hour % 12 or 12}:{when:%M %p} PT"
        return f"Next: {_clean(event['title'])}  ·  {stamp}", event["starts_at"]
    return "", None


async def current_line(calendar, channel: dict, now: datetime | None = None) -> tuple[str, datetime | None] | None:
    """(line, start) for the channel; None when the calendars could not be read."""
    sources = channel.get("calendarSources") or []
    if not sources:
        return "", None
    if calendar is None or not calendar.configured:
        return None
    group_ids = [s["group_id"] for s in sources]
    await calendar.refresh(group_ids)
    if not calendar.has_data(group_ids):
        return None
    return format_line(calendar.events(sources, now, limit=None)["upcoming"])


def stored_line(channel: dict, now: datetime | None = None) -> tuple[str, datetime | None]:
    """The line from the last build, unless its event has already started."""
    try:
        starts = datetime.fromisoformat(str(channel.get("muxEventStartsAt")))
    except ValueError:
        return "", None
    if starts <= (now or datetime.now(timezone.utc)):
        return "", None
    return channel.get("muxEventLine") or "", starts


async def rebuild_changed(repository, calendar, rebuild) -> list[str]:
    """Rebuild, one at a time, each published video whose line is out of date."""
    rebuilt = []
    for channel in await repository.list_channels():
        # Only videos that already exist; publishing and the button make the first one.
        if not channel.get("isPublished") or not channel.get("muxLastAt"):
            continue
        try:
            current = await current_line(calendar, channel)
            if current is None or current[0] == (channel.get("muxEventLine") or ""):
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
            await rebuild_changed(repository, calendar, rebuild)
        except Exception:  # noqa: BLE001
            logger.exception("Next-event check failed")
        await asyncio.sleep(CHECK_SECONDS)
