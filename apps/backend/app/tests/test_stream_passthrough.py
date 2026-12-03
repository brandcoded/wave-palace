"""Tests for External Stream Passthrough (`liveStreamUrl`)."""

from __future__ import annotations

import pytest
import respx
from fastapi.testclient import TestClient
from httpx import Response

from app.api.dependencies import get_channel_service
from app.core.auth import get_current_admin
from app.main import app
from app.repositories.channel_repository import SeedChannelRepository
from app.services.channel_service import ChannelService
from app.services.url_validator import validate_urls
from app.services.vrchat_link import follower_vrchat_url, normalize_live_stream_url

_SLUG = "late-night-house"
_STREAM = "https://stream.vrcdn.live/live/abc.live.ts"


@pytest.fixture()
def client():
    service = ChannelService(SeedChannelRepository())
    app.dependency_overrides[get_channel_service] = lambda: service
    app.dependency_overrides[get_current_admin] = lambda: {"sub": "admin"}
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _patch(client, value):
    return client.patch(f"/api/admin/channels/{_SLUG}", json={"liveStreamUrl": value})


def test_passthrough_overrides_public_vrchat_link_and_clears(client):
    original = client.get(f"/api/channels/{_SLUG}").json()["vrchatPlaybackUrl"]

    res = _patch(client, f"  {_STREAM} ")
    assert res.status_code == 200
    # The stored mux/stream URL is left alone.
    assert res.json()["vrchatPlaybackUrl"] == original
    assert res.json()["liveStreamUrl"] == _STREAM
    assert not res.json().get("muxOutdated")

    assert client.get(f"/api/channels/{_SLUG}").json()["vrchatPlaybackUrl"] == _STREAM
    listed = {c["slug"]: c for c in client.get("/api/channels").json()}
    assert listed[_SLUG]["vrchatPlaybackUrl"] == _STREAM

    assert _patch(client, "").json()["liveStreamUrl"] is None
    assert client.get(f"/api/channels/{_SLUG}").json()["vrchatPlaybackUrl"] == original


def test_unrelated_patch_keeps_passthrough(client):
    _patch(client, _STREAM)
    client.patch(f"/api/admin/channels/{_SLUG}", json={"description": "new"})
    assert client.get(f"/api/channels/{_SLUG}").json()["vrchatPlaybackUrl"] == _STREAM


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com/stream.ts",
        "https://example.com/watch",
        "https://www.twitch.tv/someone.m3u8",
        "https://youtu.be/abc.mp4",
        "not a url",
    ],
)
def test_invalid_stream_url_rejected(client, url):
    assert _patch(client, url).status_code == 422


@pytest.mark.parametrize("ext", ["ts", "mp4", "m3u8"])
def test_supported_formats(ext):
    url = f"https://host.example/live/x.{ext}?key=1"
    assert normalize_live_stream_url(url) == url


def test_follower_link_prefers_external_stream():
    assert follower_vrchat_url({"liveStreamUrl": _STREAM, "vrchatFallbackUrl": "f"}) == _STREAM
    assert follower_vrchat_url({"vrchatFallbackUrl": "f"}) == "f"


@pytest.mark.asyncio
async def test_url_check_reports_stream_without_content_type_warnings():
    with respx.mock:
        respx.head(_STREAM).mock(return_value=Response(405))
        respx.get(_STREAM).mock(return_value=Response(200, headers={"content-type": "video/mp2t"}))
        results = await validate_urls([], None, _STREAM)
    assert results[0].ok
    assert results[0].warnings == []


@pytest.mark.asyncio
async def test_url_check_flags_hls():
    url = "https://host.example/live.m3u8"
    with respx.mock:
        respx.head(url).mock(return_value=Response(200))
        results = await validate_urls([], None, url)
    assert any("HLS" in w for w in results[0].warnings)
