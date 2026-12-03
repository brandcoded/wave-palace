"""Tests for Slice 8: play events, reports, rollups and the usage log."""

from __future__ import annotations

import csv
import io
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_channel_service, get_metrics_service
from app.api.routes import metrics as routes
from app.core.auth import get_current_admin
from app.main import app
from app.repositories.channel_repository import SeedChannelRepository
from app.repositories.play_event_repository import SeedPlayEventRepository
from app.services.channel_service import ChannelService
from app.services.metrics_service import MetricsService, utc_today

_SLUG = "late-night-house"
_URL = "https://stream.wavepalace.live/test/one.mp3"
_URL_2 = "https://stream.wavepalace.live/test/two.mp3"


@pytest.fixture()
def client():
    routes.reset_rate_limits()
    channels = ChannelService(SeedChannelRepository())
    repo = SeedPlayEventRepository()
    service = MetricsService(repo, channels)
    app.dependency_overrides[get_channel_service] = lambda: channels
    app.dependency_overrides[get_metrics_service] = lambda: service
    with TestClient(app) as c:
        c.portal.call(channels.update, _SLUG, {"playlist": [
            {"url": _URL, "title": "One", "artist": "DJ Skyy", "isrc": "USABC2600001"},
            {"url": _URL_2, "title": "=HYPERLINK(1)", "artist": "Other"},
        ]})
        c.channels = channels  # type: ignore[attr-defined]
        c.repo = repo  # type: ignore[attr-defined]
        yield c
    app.dependency_overrides.clear()
    routes.reset_rate_limits()


def _admin(client):
    app.dependency_overrides[get_current_admin] = lambda: {"sub": "admin"}
    return client


def _event(event="play_started", session="session-aaaa", play="play-0000-1", **extra):
    return {
        "event": event, "session_id": session, "play_id": play,
        "channel_slug": _SLUG, "track_url": _URL, **extra,
    }


def _send(client, **kwargs):
    res = client.post("/api/events", json=_event(**kwargs))
    assert res.status_code == 202, res.text


def _listen(client, session, play, heartbeats, **extra):
    _send(client, session=session, play=play, **extra)
    if heartbeats >= 2:
        _send(client, event="play_30s", session=session, play=play, **extra)
    for seq in range(1, heartbeats + 1):
        _send(client, event="heartbeat_15s", session=session, play=play, seq=seq, **extra)


def test_summary_counts_plays_listeners_and_minutes(client):
    _listen(client, "session-aaaa", "play-0000-1", 8, duration_seconds=200)
    _listen(client, "session-bbbb", "play-0000-2", 4)
    _listen(client, "session-bbbb", "play-0000-3", 1)  # under 30s: not qualified

    report = _admin(client).get("/api/metrics/summary").json()
    totals = report["totals"]
    assert totals["plays_started"] == 3
    assert totals["qualified_plays"] == 2
    assert totals["unique_listeners"] == 2
    assert totals["listener_minutes"] == 3.25
    assert totals["aggregate_tuning_hours"] == 0.05
    assert report["channels"][0]["channel_slug"] == _SLUG
    assert report["artists"][0]["artist"] == "DJ Skyy"
    track = report["tracks"][0]
    assert (track["isrc"], track["duration_seconds"]) == ("USABC2600001", 200)
    assert "not certified royalty data" in report["note"]


def test_repeated_events_are_counted_once(client):
    for _ in range(3):
        _listen(client, "session-aaaa", "play-0000-1", 2)
    totals = _admin(client).get("/api/metrics/summary").json()["totals"]
    assert totals["qualified_plays"] == 1
    assert totals["listener_minutes"] == 0.5


def test_history_survives_playlist_edits(client):
    _listen(client, "session-aaaa", "play-0000-1", 2)
    client.portal.call(client.channels.update, _SLUG, {"playlist": []})
    track = _admin(client).get("/api/metrics/summary").json()["tracks"][0]
    assert (track["track_title"], track["artist"]) == ("One", "DJ Skyy")


def test_event_rejects_unknown_channel_and_foreign_track(client):
    assert client.post("/api/events", json=_event(**{"channel_slug": "nope"})).status_code == 404
    res = client.post("/api/events", json=_event(track_url="https://evil.example.com/x.mp3"))
    assert res.status_code == 422


@pytest.mark.parametrize("bad", [
    {"event": "download"}, {"session": "x"}, {"seq": 5000}, {"duration_seconds": -1},
])
def test_event_rejects_bad_fields(client, bad):
    assert client.post("/api/events", json=_event(**bad)).status_code == 422


def test_event_rate_limit(client):
    for i in range(routes._EVENT_LIMIT):
        _send(client, play=f"play-{i:08d}")
    assert client.post("/api/events", json=_event()).status_code == 429


def test_channel_artist_and_host_reports_filter(client):
    _listen(client, "session-aaaa", "play-0000-1", 2)
    _listen(client, "session-bbbb", "play-0000-2", 2, track_url=_URL_2)
    admin = _admin(client)

    channel = admin.get(f"/api/metrics/channels/{_SLUG}").json()
    assert channel["totals"]["qualified_plays"] == 2
    artist = admin.get("/api/metrics/artists/dj%20skyy").json()
    assert artist["totals"]["qualified_plays"] == 1
    host_name = client.portal.call(client.channels.get_raw_by_slug, _SLUG)["hostName"]
    host = admin.get(f"/api/metrics/hosts/{host_name}").json()
    assert host["totals"]["qualified_plays"] == 2

    assert admin.get("/api/metrics/channels/nope").status_code == 404
    assert admin.get("/api/metrics/hosts/nobody").status_code == 404


def test_date_range_filters_and_validates(client):
    _listen(client, "session-aaaa", "play-0000-1", 2)
    admin = _admin(client)
    yesterday = utc_today() - timedelta(days=1)
    past = admin.get(f"/api/metrics/summary?start={yesterday}&end={yesterday}").json()
    assert past["totals"]["plays_started"] == 0
    assert admin.get("/api/metrics/summary?start=2026-02-01&end=2026-01-01").status_code == 422
    assert admin.get("/api/metrics/summary?start=2020-01-01&end=2026-01-01").status_code == 422


def test_usage_log_csv_escapes_formulas(client):
    _listen(client, "session-aaaa", "play-0000-1", 2)
    _listen(client, "session-bbbb", "play-0000-2", 2, track_url=_URL_2)
    res = _admin(client).get("/api/usage-logs/export.csv")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/csv")
    rows = {r["artist"]: r for r in csv.DictReader(io.StringIO(res.text))}
    assert rows["DJ Skyy"]["isrc"] == "USABC2600001"
    assert rows["DJ Skyy"]["qualified_plays"] == "1"
    assert rows["Other"]["track_title"] == "'=HYPERLINK(1)"
    assert "not certified royalty data" in rows["Other"]["metric_basis"]


def test_rollup_is_idempotent(client):
    _listen(client, "session-aaaa", "play-0000-1", 2)
    admin = _admin(client)
    for _ in range(2):
        res = admin.post(f"/api/metrics/rollup?day={utc_today()}")
        assert res.json()["channels"] == 1
    assert len(client.repo.rollups) == 1
    assert client.repo.rollups[(utc_today(), _SLUG)].qualified_plays == 1


@pytest.mark.parametrize("method,path", [
    ("get", "/api/metrics/summary"),
    ("get", f"/api/metrics/channels/{_SLUG}"),
    ("get", "/api/metrics/artists/x"),
    ("get", "/api/metrics/hosts/x"),
    ("post", "/api/metrics/rollup"),
    ("get", "/api/usage-logs/export.csv"),
])
def test_reports_require_admin(client, method, path):
    assert getattr(client, method)(path).status_code == 401
