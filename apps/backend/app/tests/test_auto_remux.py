"""Publishing rebuilds a stale VRChat video; unchanged saves do not mark it stale."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_channel_service, get_optional_mux_service
from app.api.routes import mux as mux_routes
from app.core.auth import get_current_admin
from app.main import app
from app.repositories.channel_repository import SeedChannelRepository
from app.services.channel_service import ChannelService
from app.services.mux_service import MuxService
from app.services.vrchat_link import follower_vrchat_url

SLUG = "late-night-house"
URL = f"/api/admin/channels/{SLUG}"


@pytest.fixture()
def ctx():
    mux_routes._CHANNEL_JOBS.clear()
    service = ChannelService(SeedChannelRepository())
    mux = MagicMock(spec=MuxService)
    mux.mux_channel = AsyncMock(return_value="https://stream.wavepalace.live/muxed/x.mp4")
    app.dependency_overrides[get_channel_service] = lambda: service
    app.dependency_overrides[get_optional_mux_service] = lambda: mux
    app.dependency_overrides[get_current_admin] = lambda: {"id": "admin", "roles": ["admin"]}
    with TestClient(app) as client:
        yield client, mux
    app.dependency_overrides.clear()
    mux_routes._CHANNEL_JOBS.clear()


def test_publishing_a_stale_channel_rebuilds_the_video(ctx):
    client, mux = ctx
    client.patch(URL, json={"isPublished": False})
    client.patch(URL, json={"title": "Renamed"})
    mux.mux_channel.assert_not_called()

    assert client.patch(URL, json={"isPublished": True}).status_code == 200
    mux.mux_channel.assert_called_once_with(SLUG)


def test_saving_unchanged_values_does_not_mark_video_stale(ctx):
    client, mux = ctx
    current = client.patch(URL, json={}).json()
    res = client.patch(
        URL,
        json={"title": current["title"], "playlist": current.get("playlist") or [], "isPublished": True},
    )
    assert not res.json().get("muxOutdated")
    mux.mux_channel.assert_not_called()


def test_sponsor_change_on_a_live_channel_rebuilds_the_video(ctx):
    client, mux = ctx
    client.patch(URL, json={"isPublished": True})
    assert client.patch(f"{URL}/sponsor", json=None).status_code == 200
    mux.mux_channel.assert_called_with(SLUG)


def test_alerts_fall_back_to_the_normal_vrchat_link():
    assert follower_vrchat_url({"vrchatPlaybackUrl": "https://a/x.mp4"}) == "https://a/x.mp4"
    assert (
        follower_vrchat_url({"vrchatPlaybackUrl": "https://a/x.mp4", "vrchatFallbackUrl": "https://b/y.mp4"})
        == "https://b/y.mp4"
    )
    assert follower_vrchat_url({"vrchatPlaybackUrl": ""}) is None
