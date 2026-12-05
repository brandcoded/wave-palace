import asyncio

from app.api.routes.admin_channels import _missing_to_publish
from app.repositories.submission_options_repository import SeedSubmissionOptionsRepository
from app.services.channel_service import ChannelService

DEFAULT = "https://stream.wavepalace.live/media/images/default.webp"


class _Repo:
    def __init__(self, doc):
        self.doc = doc

    async def list_channels(self):
        return [self.doc]


def _doc(cover):
    return {
        "id": "c", "slug": "c", "title": "C", "description": "", "hostName": "H",
        "coverImageUrl": cover, "audioUrl": "https://example.com/a.mp3",
        "vrchatPlaybackUrl": "", "isPublished": True,
    }


def _listed_cover(cover, default):
    async def run():
        options = SeedSubmissionOptionsRepository()
        await options.set_default_cover(default)
        return (await ChannelService(_Repo(_doc(cover)), options).list_published())[0]

    loop = asyncio.new_event_loop()
    try:
        return str(loop.run_until_complete(run()).coverImageUrl)
    finally:
        loop.close()


def test_default_fills_only_missing_covers():
    assert _listed_cover("", DEFAULT) == DEFAULT
    assert _listed_cover("https://example.com/own.jpg", DEFAULT) == "https://example.com/own.jpg"


def test_default_cover_satisfies_publishing():
    channel = {"audioUrl": "https://example.com/a.mp3"}
    assert _missing_to_publish(channel) == ["a cover image"]
    assert _missing_to_publish(channel, DEFAULT) == []
