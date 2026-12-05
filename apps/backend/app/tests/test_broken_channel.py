"""One incomplete channel must not break the public list or the VRChat video."""

import asyncio

from app.services.channel_service import ChannelService
from app.services.mux_service import _escape_drawtext

GOOD = {
    "id": "c1", "slug": "good", "title": "Good", "description": "", "hostName": "H",
    "coverImageUrl": "", "audioUrl": "https://example.com/a.mp3",
    "vrchatPlaybackUrl": "", "isPublished": True,
}


class _Repo:
    async def list_channels(self):
        return [GOOD, {**GOOD, "slug": "bad", "audioUrl": "not a link"}]


def test_blank_cover_is_listed_and_bad_channel_is_skipped():
    loop = asyncio.new_event_loop()
    channels = loop.run_until_complete(ChannelService(_Repo()).list_published())
    loop.close()
    assert [c.slug for c in channels] == ["good"]


def test_commas_do_not_end_the_filter():
    assert _escape_drawtext("Late Night, Warm") == "Late Night\\, Warm"
    assert _escape_drawtext("[a];b") == "\\[a\\]\;b"
