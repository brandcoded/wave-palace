"""VRChat link rules for External Stream Passthrough.

A channel with ``liveStreamUrl`` set hands VRChat players the host's own stream
instead of the WavePalace link. The stored mux/streaming URLs are never
overwritten, so clearing the field restores normal routing.
"""

from __future__ import annotations

from urllib.parse import urlparse

from app.services.vrchat_plays import counted_link

_STREAM_EXTENSIONS = (".ts", ".mp4", ".m3u8")
# Restreaming these breaks their terms of service, and VRChat can't use them here.
_BLOCKED_DOMAINS = ("twitch.tv", "youtube.com", "youtu.be")


def normalize_live_stream_url(value: str) -> str | None:
    """Return the cleaned URL, None to clear it, or raise ValueError."""
    url = value.strip()
    if not url:
        return None
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host:
        raise ValueError("External stream URL must be an https URL")
    if any(host == d or host.endswith(f".{d}") for d in _BLOCKED_DOMAINS):
        raise ValueError("Twitch and YouTube streams are not supported")
    if not parsed.path.lower().endswith(_STREAM_EXTENSIONS):
        raise ValueError("External stream URL must be a direct .ts, .mp4 or .m3u8 link")
    return url


def follower_vrchat_url(channel: dict) -> str | None:
    """The VRChat link to put in follower notifications."""
    return (
        channel.get("liveStreamUrl")
        or channel.get("vrchatFallbackUrl")
        or counted_link(channel.get("slug", ""), channel.get("vrchatPlaybackUrl") or "")
        or None
    )
