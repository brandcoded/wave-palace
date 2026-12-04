"""The endless (HLS) link counts a play once however often a player asks."""

import asyncio

from app.services import vrchat_plays


class Channels:
    async def get_raw_by_slug(self, slug):
        return {"isPublished": slug != "hidden", "vrchatPlaybackUrl": "u"}


def test_endless_link_and_single_count(monkeypatch):
    repo = vrchat_plays.SeedVRChatPlayRepository()
    service = vrchat_plays.VRChatPlayService(repo, Channels(), "s")
    clock = [1000.0]
    monkeypatch.setattr(vrchat_plays.time, "time", lambda: clock[0])

    async def run():
        assert (await service.endless_target("late-night-house")).endswith(".m3u8")
        assert await service.endless_target("other") is None
        for _ in range(300):  # half an hour of re-requests
            await service.record("late-night-house", "1.2.3.4", ongoing=True)
            clock[0] += 6

    asyncio.run(run())
    assert list(repo._opens.values()) == [1]
