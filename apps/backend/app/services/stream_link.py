"""The link staff and hosts copy: the same one the public channel page gives."""

from __future__ import annotations

from app.services.vrchat_plays import counted_link


def with_stream_link(doc: dict) -> dict:
    """*doc* plus "streamLink" ("" until a video exists)."""
    link = str(doc.get("liveStreamUrl") or "")
    if not link:
        direct = str(doc.get("vrchatPlaybackUrl") or "")
        if not direct.startswith("https://"):
            direct = ""
        link = counted_link(doc.get("slug", ""), direct, doc.get("endlessAt"))
    return {**doc, "streamLink": link}
