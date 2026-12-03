"""Group calendars a channel will cycle through. Order is the cycling order."""

from __future__ import annotations

import re

MAX_SOURCES = 50
_GROUP_ID = re.compile(r"grp_[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")


def normalize_calendar_sources(sources: list[dict]) -> list[dict]:
    """Accept group IDs or pasted group links; raise ValueError otherwise."""
    result: list[dict] = []
    seen: set[str] = set()
    for source in sources:
        raw = str(source.get("group_id") or "").strip()
        if not raw:
            continue
        match = _GROUP_ID.search(raw)
        if not match:
            raise ValueError(f"Not a VRChat group link or ID: {raw[:80]}")
        group_id = match.group(0)
        if group_id in seen:
            continue
        seen.add(group_id)
        result.append(
            {
                "group_id": group_id,
                "label": str(source.get("label") or "").strip()[:60],
                "sponsored": bool(source.get("sponsored")),
            }
        )
    if len(result) > MAX_SOURCES:
        raise ValueError(f"A channel can list at most {MAX_SOURCES} group calendars")
    return result
