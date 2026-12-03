"""Tests for artist song submissions — public form, admin review, add-to-channel."""

from __future__ import annotations

from itertools import count
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_artist_submission_service, get_r2_repository
from app.core.auth import get_current_admin
from app.main import app
from app.repositories.artist_submission_repository import SeedArtistSubmissionRepository
from app.repositories.channel_repository import SeedChannelRepository
from app.repositories.submission_options_repository import SeedSubmissionOptionsRepository
from app.services.artist_submission_service import ArtistSubmissionService
from app.services.channel_service import ChannelService

_ip_counter = count(1)

_MP3_URL = "https://stream.wavepalace.live/submissions/audio/abc123.mp3"


def _headers() -> dict[str, str]:
    return {"x-forwarded-for": f"198.51.100.{next(_ip_counter)}"}


def _valid_payload(**overrides) -> dict:
    payload = {
        "artist_name": "Henny Tha Bizness",
        "contact_email": "henny@example.com",
        "artist_links": ["https://open.spotify.com/artist/xyz"],
        "songs": [
            {
                "audio_url": _MP3_URL,
                "title": "Midnight Keys",
                "genre": ["House"],
                "mood": ["Late Night"],
                "note": "Release-ready master.",
            }
        ],
        "rights_attestation": True,
    }
    payload.update(overrides)
    return payload


@pytest.fixture()
def artist_client():
    from app.api.routes import artist_submissions as routes

    routes.reset_rate_limits()
    channel_service = ChannelService(SeedChannelRepository())
    service = ArtistSubmissionService(
        SeedArtistSubmissionRepository(),
        SeedSubmissionOptionsRepository(),
        channel_service,
        "https://stream.wavepalace.live",
    )
    r2 = MagicMock()
    r2.upload_multipart_stream = MagicMock()
    app.dependency_overrides[get_artist_submission_service] = lambda: service
    app.dependency_overrides[get_r2_repository] = lambda: r2
    with TestClient(app) as c:
        c.channel_service = channel_service  # type: ignore[attr-defined]
        yield c
    app.dependency_overrides.clear()
    routes.reset_rate_limits()


@pytest.fixture()
def admin_client(artist_client):
    app.dependency_overrides[get_current_admin] = lambda: {"sub": "admin"}
    yield artist_client
    app.dependency_overrides.pop(get_current_admin, None)


# ---------------------------------------------------------------------------
# Public submission
# ---------------------------------------------------------------------------


def test_submit_songs_happy_path(artist_client):
    res = artist_client.post(
        "/api/artist-submissions", json=_valid_payload(), headers=_headers()
    )
    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "pending"
    assert "Henny Tha Bizness" in body["message"]


def test_submit_requires_rights_attestation(artist_client):
    res = artist_client.post(
        "/api/artist-submissions",
        json=_valid_payload(rights_attestation=False),
        headers=_headers(),
    )
    assert res.status_code == 422
    assert "Rights attestation" in res.json()["detail"]


def test_submit_rejects_invalid_genre(artist_client):
    payload = _valid_payload()
    payload["songs"][0]["genre"] = ["Not A Genre"]
    res = artist_client.post("/api/artist-submissions", json=payload, headers=_headers())
    assert res.status_code == 422
    assert "invalid genre" in res.json()["detail"]


def test_submit_rejects_non_mp3_audio_url(artist_client):
    payload = _valid_payload()
    payload["songs"][0]["audio_url"] = "https://example.com/song.wav"
    res = artist_client.post("/api/artist-submissions", json=payload, headers=_headers())
    assert res.status_code == 422


def test_submit_rejects_http_audio_url(artist_client):
    payload = _valid_payload()
    payload["songs"][0]["audio_url"] = "http://example.com/song.mp3"
    res = artist_client.post("/api/artist-submissions", json=payload, headers=_headers())
    assert res.status_code == 422


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example.com/submissions/audio/abc123.mp3",
        "https://stream.wavepalace.live.evil.com/submissions/audio/abc123.mp3",
        "https://stream.wavepalace.live/audio/abc123.mp3",
        "https://stream.wavepalace.live/submissions/audio/../../audio/x.mp3",
        "https://stream.wavepalace.live/submissions/audio/abc123.mp3?next=x.mp3",
    ],
)
def test_submit_rejects_audio_not_uploaded_to_our_bucket(artist_client, url):
    payload = _valid_payload()
    payload["songs"][0]["audio_url"] = url
    res = artist_client.post("/api/artist-submissions", json=payload, headers=_headers())
    assert res.status_code == 422
    assert "uploaded through this form" in res.json()["detail"]


def test_submit_rejects_empty_song_list(artist_client):
    res = artist_client.post(
        "/api/artist-submissions", json=_valid_payload(songs=[]), headers=_headers()
    )
    assert res.status_code == 422


def test_submit_accepts_multiple_songs(artist_client):
    payload = _valid_payload()
    payload["songs"] = [
        {"audio_url": _MP3_URL, "title": f"Track {i}", "genre": ["House"], "mood": []}
        for i in range(3)
    ]
    res = artist_client.post("/api/artist-submissions", json=payload, headers=_headers())
    assert res.status_code == 201
    assert "3 songs" in res.json()["message"]


def test_upload_audio_rejects_non_mp3(artist_client):
    res = artist_client.post(
        "/api/artist-submissions/upload-audio",
        files={"file": ("song.wav", b"RIFF", "audio/wav")},
        headers=_headers(),
    )
    assert res.status_code == 400


def test_upload_audio_rejects_oversized_file(artist_client, monkeypatch):
    from app.api.routes import artist_submissions as routes

    monkeypatch.setattr(routes, "_AUDIO_MAX_MB", 0)
    res = artist_client.post(
        "/api/artist-submissions/upload-audio",
        files={"file": ("song.mp3", b"ID3", "audio/mpeg")},
        headers=_headers(),
    )
    assert res.status_code == 413


# ---------------------------------------------------------------------------
# Admin review
# ---------------------------------------------------------------------------


def _submit(client) -> str:
    res = client.post("/api/artist-submissions", json=_valid_payload(), headers=_headers())
    assert res.status_code == 201
    return res.json()["id"]


def test_admin_list_requires_auth(artist_client):
    res = artist_client.get("/api/admin/artist-submissions")
    assert res.status_code == 401


def test_admin_review_approves(admin_client):
    sid = _submit(admin_client)
    res = admin_client.patch(
        f"/api/admin/artist-submissions/{sid}",
        json={"status": "approved", "reviewer_notes": "Clean master, good fit."},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "approved"
    assert body["reviewed_at"] is not None
    assert body["reviewer_notes"] == "Clean master, good fit."


def test_admin_list_by_status(admin_client):
    sid = _submit(admin_client)
    admin_client.patch(
        f"/api/admin/artist-submissions/{sid}", json={"status": "rejected"}
    )
    pending = admin_client.get("/api/admin/artist-submissions?status=pending").json()
    rejected = admin_client.get("/api/admin/artist-submissions?status=rejected").json()
    assert all(s["id"] != sid for s in pending)
    assert any(s["id"] == sid for s in rejected)


# ---------------------------------------------------------------------------
# Add-to-channel — the no-copy/paste placement path
# ---------------------------------------------------------------------------


def test_add_song_to_channel_appends_track_and_flips_mux(admin_client):
    sid = _submit(admin_client)
    admin_client.patch(f"/api/admin/artist-submissions/{sid}", json={"status": "approved"})

    res = admin_client.post(
        f"/api/admin/artist-submissions/{sid}/songs/0/add-to-channel",
        json={"channel_slug": "late-night-house"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["songs"][0]["added_to_channel"] == "late-night-house"
    assert body["songs"][0]["added_at"] is not None

    # The channel playlist gained a TrackItem with correct url/title/artist,
    # and the mux was flagged outdated.
    channel = admin_client.portal.call(
        admin_client.channel_service.get_raw_by_slug, "late-night-house"
    )
    track = channel["playlist"][-1]
    assert track["url"] == _MP3_URL
    assert track["title"] == "Midnight Keys"
    assert track["artist"] == "Henny Tha Bizness"
    assert channel["muxOutdated"] is True


def test_add_song_twice_to_same_channel_is_rejected(admin_client):
    sid = _submit(admin_client)
    admin_client.patch(f"/api/admin/artist-submissions/{sid}", json={"status": "approved"})
    url = f"/api/admin/artist-submissions/{sid}/songs/0/add-to-channel"
    assert admin_client.post(url, json={"channel_slug": "late-night-house"}).status_code == 200
    assert admin_client.post(url, json={"channel_slug": "late-night-house"}).status_code == 409


def test_add_song_keeps_audio_url_track_on_empty_playlist(admin_client):
    service = admin_client.channel_service
    admin_client.portal.call(service.update, "late-night-house", {"playlist": []})
    original = admin_client.portal.call(service.get_raw_by_slug, "late-night-house")["audioUrl"]
    sid = _submit(admin_client)
    admin_client.patch(f"/api/admin/artist-submissions/{sid}", json={"status": "approved"})
    admin_client.post(
        f"/api/admin/artist-submissions/{sid}/songs/0/add-to-channel",
        json={"channel_slug": "late-night-house"},
    )
    channel = admin_client.portal.call(service.get_raw_by_slug, "late-night-house")
    assert [t["url"] for t in channel["playlist"]] == [original, _MP3_URL]


def test_add_song_requires_approved_status(admin_client):
    sid = _submit(admin_client)  # still pending
    res = admin_client.post(
        f"/api/admin/artist-submissions/{sid}/songs/0/add-to-channel",
        json={"channel_slug": "late-night-house"},
    )
    assert res.status_code == 409


def test_add_song_404_on_unknown_channel(admin_client):
    sid = _submit(admin_client)
    admin_client.patch(f"/api/admin/artist-submissions/{sid}", json={"status": "approved"})
    res = admin_client.post(
        f"/api/admin/artist-submissions/{sid}/songs/0/add-to-channel",
        json={"channel_slug": "no-such-channel"},
    )
    assert res.status_code == 404


def test_add_song_404_on_bad_index(admin_client):
    sid = _submit(admin_client)
    admin_client.patch(f"/api/admin/artist-submissions/{sid}", json={"status": "approved"})
    res = admin_client.post(
        f"/api/admin/artist-submissions/{sid}/songs/5/add-to-channel",
        json={"channel_slug": "late-night-house"},
    )
    assert res.status_code == 404


def test_add_song_requires_auth(artist_client):
    res = artist_client.post(
        "/api/admin/artist-submissions/x/songs/0/add-to-channel",
        json={"channel_slug": "late-night-house"},
    )
    assert res.status_code == 401
