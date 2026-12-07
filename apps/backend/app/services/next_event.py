"""The group event lines that fade in and out on a channel's VRChat video.

The video is a finished file, so the line carries a date and time rather than
"Live now". At the times set in the admin, a video is rebuilt only when an event is
added, removed, moved or has started; a reworded title waits for the next build.
This keeps the server's upload bandwidth down.
"""

from __future__ import annotations

import asyncio
import logging
import unicodedata
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.services.manual_events import with_manual

logger = logging.getLogger("wavepalace.next_event")

ZONE = ZoneInfo("America/New_York")
# Events this long are standing "open all day" listings, not something to announce.
ALL_DAY = timedelta(hours=12)
TICK_SECONDS = 60
MAX_TIMES = 4
# Used until an admin saves their own. The date keeps December's bandwidth pause.
DEFAULT_SETTINGS = {
    "enabled": True,
    "pausedUntil": "2027-01-01",
    "times": ["12:00", "18:00"],
    "includeEdits": False,
}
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
    events: dict = {"live": [], "upcoming": []}
    if sources:
        if calendar is None or not calendar.configured:
            return None
        group_ids = [s["group_id"] for s in sources]
        await calendar.refresh(group_ids)
        if not calendar.has_data(group_ids):
            return None
        events = calendar.events(sources, now, limit=None)
    return format_lines(with_manual(events, channel, now)["upcoming"])


def stored_events(channel: dict, now: datetime | None = None) -> list[dict]:
    """The lines from the last build, minus events that have already started."""
    now = now or datetime.now(timezone.utc)
    return [e for e in channel.get("muxEvents") or [] if datetime.fromisoformat(e["starts"]) > now]


def _schedule(lines: list[dict]) -> list[tuple]:
    return [(line.get("starts"), line.get("platform")) for line in lines]


async def rebuild_changed(repository, calendar, rebuild, include_edits: bool = False) -> list[str]:
    """Rebuild, one at a time, each published video that is out of date."""
    rebuilt = []
    for channel in await repository.list_channels():
        # Only videos that already exist; publishing and the button make the first one.
        if not channel.get("isPublished") or not channel.get("muxLastAt"):
            continue
        try:
            edited = include_edits and bool(channel.get("muxOutdated"))
            if not edited:
                current = await current_events(calendar, channel)
                if current is None or _schedule(current) == _schedule(channel.get("muxEvents") or []):
                    continue
            if await rebuild(channel["slug"]):
                rebuilt.append(channel["slug"])
        except Exception:  # noqa: BLE001 - one channel must not stop the rest
            logger.exception("Next-event check failed for %s", channel.get("slug"))
    return rebuilt


def _slots(settings: dict, day) -> list[datetime]:
    return [
        datetime(day.year, day.month, day.day, int(t[:2]), int(t[3:]), tzinfo=ZONE)
        for t in sorted(settings["times"])
    ]


def _resumes(settings: dict) -> datetime | None:
    until = settings.get("pausedUntil")
    return datetime.fromisoformat(until).replace(tzinfo=ZONE) if until else None


def next_run(settings: dict, now: datetime) -> datetime | None:
    """The next scheduled build time (Eastern); None when automatic builds are off."""
    if not settings["enabled"] or not settings["times"]:
        return None
    start = max(now.astimezone(ZONE), _resumes(settings) or now.astimezone(ZONE))
    for offset in (0, 1):
        for slot in _slots(settings, start.date() + timedelta(days=offset)):
            if slot >= start:
                return slot
    return None


def is_due(settings: dict, now: datetime) -> bool:
    """True when a scheduled time has passed that has not been run or saved over."""
    if not settings["enabled"] or not settings["times"]:
        return False
    local = now.astimezone(ZONE)
    passed = [
        slot
        for offset in (-1, 0)
        for slot in _slots(settings, local.date() + timedelta(days=offset))
        if slot <= local
    ]
    if not passed:
        return False
    slot, resumes = passed[-1], _resumes(settings)
    if resumes and slot < resumes:
        return False
    return all(
        slot > datetime.fromisoformat(settings[key]) for key in ("lastRunAt", "savedAt") if settings.get(key)
    )


async def load_settings(store) -> dict:
    return {**DEFAULT_SETTINGS, **await store.get_build_settings()}


async def run_once(repository, calendar, rebuild, store, now: datetime | None = None) -> list[str]:
    """Build what has changed, if a scheduled time has arrived."""
    now = now or datetime.now(timezone.utc)
    settings = await load_settings(store)
    if not is_due(settings, now):
        return []
    # Recorded first, so a crash or restart does not repeat the same builds.
    await store.update_build_settings({"lastRunAt": now.isoformat(), "lastBuilt": []})
    built = await rebuild_changed(repository, calendar, rebuild, settings["includeEdits"])
    await store.update_build_settings({"lastBuilt": built})
    return built


async def run_forever(repository, calendar, rebuild, store) -> None:
    while True:
        await asyncio.sleep(TICK_SECONDS)
        try:
            await run_once(repository, calendar, rebuild, store)
        except Exception:  # noqa: BLE001
            logger.exception("Scheduled video build failed")
