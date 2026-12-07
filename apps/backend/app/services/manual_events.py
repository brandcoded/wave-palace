"""Events typed in by an admin, for platforms whose calendars we cannot read."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

MAX_MANUAL_EVENTS = 20


def _start(value: object) -> datetime:
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def normalize_manual_events(events: list[dict]) -> list[dict]:
    """Tidy what the admin typed; blank rows are dropped, bad ones raise ValueError."""
    result = []
    for event in events:
        title = str(event.get("title") or "").strip()[:120]
        platform = str(event.get("platform") or "").strip()[:30]
        raw_start = str(event.get("starts_at") or "").strip()
        if not title and not raw_start:
            continue
        if not title or not platform or not raw_start:
            raise ValueError("Each event needs a title, a platform and a start time.")
        try:
            start = _start(raw_start)
            hours = float(event.get("hours") or 2)
        except (ValueError, TypeError):
            raise ValueError(f"Check the date and length of '{title}'.") from None
        if not 0 < hours <= 24:
            raise ValueError(f"'{title}' must last between 0 and 24 hours.")
        result.append({
            "title": title,
            "platform": platform,
            "host": str(event.get("host") or "").strip()[:60],
            "starts_at": start.astimezone(timezone.utc).isoformat(),
            "hours": hours,
        })
    if len(result) > MAX_MANUAL_EVENTS:
        raise ValueError(f"A channel can list at most {MAX_MANUAL_EVENTS} typed events.")
    return sorted(result, key=lambda e: e["starts_at"])


def with_manual(events: dict, channel: dict, now: datetime | None = None) -> dict:
    """Add the channel's unfinished typed events to a calendar's {live, upcoming}."""
    now = now or datetime.now(timezone.utc)
    live, upcoming = list(events["live"]), list(events["upcoming"])
    for event in channel.get("manualEvents") or []:
        start = _start(event["starts_at"])
        end = start + timedelta(hours=event["hours"])
        if end <= now:
            continue
        (live if start <= now else upcoming).append({
            "title": event["title"], "starts_at": start, "ends_at": end,
            "group": event.get("host") or "", "sponsored": False, "platform": event["platform"],
        })
    order = lambda e: e["starts_at"]
    return {"live": sorted(live, key=order), "upcoming": sorted(upcoming, key=order)}
