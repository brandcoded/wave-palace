import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_vrchat_play_service
from app.core.auth import get_current_admin
from app.main import app
from app.repositories.channel_repository import SeedChannelRepository
from app.services.channel_service import ChannelService
from app.services.vrchat_plays import SeedVRChatPlayRepository, VRChatPlayService

LINK = "/api/vrchat/play/late-night-house.mp4"


@pytest.fixture()
def client():
    service = VRChatPlayService(SeedVRChatPlayRepository(), ChannelService(SeedChannelRepository()), "s")
    app.dependency_overrides[get_vrchat_play_service] = lambda: service
    app.dependency_overrides[get_current_admin] = lambda: {"sub": "admin"}
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_link_redirects_and_counts_each_connection_once(client):
    for ip in ["1.1.1.1", "1.1.1.1", "2.2.2.2"]:
        res = client.get(LINK, headers={"x-forwarded-for": ip}, follow_redirects=False)
        assert res.status_code == 302
        assert res.headers["location"].endswith(".mp4")
    client.head(LINK, follow_redirects=False)
    row = client.get("/api/metrics/vrchat").json()[0]
    assert (row["opens"], row["connections"]) == (2, 2)


def test_unknown_channel_is_404(client):
    assert client.get("/api/vrchat/play/nope.mp4", follow_redirects=False).status_code == 404


def test_public_link_changes_only_when_counting_is_on(monkeypatch):
    doc = SeedChannelRepository()._channels[0]
    assert ChannelService.to_public(doc).vrchatPlaybackUrl == doc["vrchatPlaybackUrl"]
    monkeypatch.setenv("VRCHAT_PLAY_COUNT_BASE_URL", "https://api.example.test/")
    assert ChannelService.to_public(doc).vrchatPlaybackUrl == f"https://play.wavepalace.live/{doc['slug']}.m3u8"  # has pieces
