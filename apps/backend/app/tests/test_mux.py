"""Tests for the mux service and mux API routes.

All external I/O (FFmpeg, file downloads, R2 uploads) is mocked so the
suite runs without network access, ffmpeg binary, or R2 credentials.
"""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_mux_service
from app.core.auth import get_current_admin
from app.main import app
from app.repositories.channel_repository import SeedChannelRepository
from app.services.mux_service import MuxService, build_queue


# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------

_FAKE_URL = "https://stream.wavepalace.live/muxed/channel_late_night_house/late-night-house.mp4"


def _make_mux_service(mux_result: str = _FAKE_URL) -> MuxService:
    """Return a MuxService whose mux methods are mocked."""
    svc = MagicMock(spec=MuxService)
    svc.mux_channel = AsyncMock(return_value=mux_result)
    svc.published_slugs = AsyncMock(return_value=["late-night-house"])
    svc.mux_all_published = AsyncMock(
        return_value={"late-night-house": mux_result}
    )
    return svc


@pytest.fixture()
def mux_client() -> TestClient:
    # Reset the module-level job stores so tests don't leak state into each other.
    from app.api.routes import mux as mux_routes
    mux_routes._JOB.update(running=False, started_at=None, finished_at=None, channels={})
    mux_routes._CHANNEL_JOBS.clear()

    svc = _make_mux_service()
    app.dependency_overrides[get_mux_service] = lambda: svc
    app.dependency_overrides[get_current_admin] = lambda: {"sub": "admin"}
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Route tests
# ---------------------------------------------------------------------------


def test_starting_a_mux_requires_sign_in(mux_client):
    del app.dependency_overrides[get_current_admin]
    assert mux_client.post("/api/channels/late-night-house/mux").status_code == 401
    assert mux_client.post("/api/mux/all").status_code == 401


def test_mux_channel_returns_202(mux_client):
    res = mux_client.post("/api/channels/late-night-house/mux")
    assert res.status_code == 202
    body = res.json()
    assert body["slug"] == "late-night-house"
    assert body["status"] == "accepted"
    assert "poll" in body


def test_mux_channel_status_done(mux_client):
    """After the background task completes, status endpoint returns done + url."""
    mux_client.post("/api/channels/late-night-house/mux")
    res = mux_client.get("/api/channels/late-night-house/mux/status")
    assert res.status_code == 200
    body = res.json()
    assert body["state"] == "done"
    assert body["url"] == _FAKE_URL


def test_mux_channel_status_404_when_never_started(mux_client):
    res = mux_client.get("/api/channels/never-started/mux/status")
    assert res.status_code == 404


def test_mux_channel_409_when_already_running(mux_client):
    """Second POST while state is 'running' returns 409."""
    from app.api.routes import mux as mux_routes
    mux_routes._CHANNEL_JOBS["late-night-house"] = {
        "state": "running", "url": None, "error": None,
        "started_at": time.time(), "finished_at": None,
    }
    res = mux_client.post("/api/channels/late-night-house/mux")
    assert res.status_code == 409


def test_mux_channel_404_on_missing_slug(mux_client):
    """Service raises ValueError → background worker records error state."""
    svc = MagicMock(spec=MuxService)
    svc.mux_channel = AsyncMock(side_effect=ValueError("Channel not found: nope"))
    app.dependency_overrides[get_mux_service] = lambda: svc
    mux_client.post("/api/channels/nope/mux")
    status = mux_client.get("/api/channels/nope/mux/status").json()
    assert status["state"] == "error"
    assert "Channel not found" in status["error"]
    app.dependency_overrides.clear()


def test_mux_all_accepts_and_points_to_status(mux_client):
    res = mux_client.post("/api/mux/all")
    assert res.status_code == 202
    assert res.json()["status"] == "accepted"
    assert res.json()["poll"] == "/api/mux/status"


def test_mux_all_runs_background_and_records_status(mux_client):
    res = mux_client.post("/api/mux/all")
    assert res.status_code == 202

    status = mux_client.get("/api/mux/status").json()
    assert status["running"] is False
    assert status["channels"]["late-night-house"]["state"] == "done"
    assert status["channels"]["late-night-house"]["url"] == _FAKE_URL


def test_mux_status_records_per_channel_error(mux_client):
    svc = MagicMock(spec=MuxService)
    svc.published_slugs = AsyncMock(return_value=["broken"])
    svc.mux_channel = AsyncMock(side_effect=RuntimeError("ffmpeg failed"))
    app.dependency_overrides[get_mux_service] = lambda: svc

    mux_client.post("/api/mux/all")
    status = mux_client.get("/api/mux/status").json()
    assert status["channels"]["broken"]["state"] == "error"
    assert "ffmpeg failed" in status["channels"]["broken"]["error"]
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# MuxService unit tests (mocked FFmpeg + R2)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_mux_service_mux_channel_happy_path():
    repo = SeedChannelRepository()
    r2 = MagicMock()
    r2.upload_file.return_value = _FAKE_URL
    svc = MuxService(repository=repo, r2=r2)

    with (
        patch("app.services.mux_service._download"),
        patch("app.services.mux_service._run_ffmpeg", new_callable=AsyncMock) as mock_ff,
        patch("app.services.mux_service._probe_duration", new_callable=AsyncMock) as mock_probe,
        patch("app.services.mux_service.asyncio.to_thread") as mock_thread,
    ):
        mock_probe.return_value = 128.0
        async def fake_to_thread(fn, *args, **kwargs):
            return fn(*args, **kwargs)

        mock_thread.side_effect = fake_to_thread
        mock_ff.return_value = None

        url = await svc.mux_channel("late-night-house")

    assert url == _FAKE_URL


@pytest.mark.asyncio
async def test_mux_service_raises_on_missing_channel():
    repo = SeedChannelRepository()
    r2 = MagicMock()
    svc = MuxService(repository=repo, r2=r2)

    with pytest.raises(ValueError, match="Channel not found"):
        await svc.mux_channel("does-not-exist")


@pytest.mark.asyncio
async def test_mux_all_published_skips_unpublished():
    repo = SeedChannelRepository()
    r2 = MagicMock()
    svc = MuxService(repository=repo, r2=r2)

    with patch.object(svc, "mux_channel", new_callable=AsyncMock) as mock_mux:
        mock_mux.return_value = _FAKE_URL
        results = await svc.mux_all_published()

    assert "hidden-draft" not in results
    assert len(results) == 3


@pytest.mark.asyncio
async def test_mux_all_records_error_per_channel():
    repo = SeedChannelRepository()
    r2 = MagicMock()
    svc = MuxService(repository=repo, r2=r2)

    with patch.object(svc, "mux_channel", new_callable=AsyncMock) as mock_mux:
        mock_mux.side_effect = RuntimeError("ffmpeg not found")
        results = await svc.mux_all_published()

    assert all(v.startswith("ERROR:") for v in results.values())


# ---------------------------------------------------------------------------
# Overlay / drawtext unit tests
# ---------------------------------------------------------------------------


def test_escape_drawtext_handles_special_chars():
    from app.services.mux_service import _escape_drawtext

    result = _escape_drawtext("It's Showtime: 100% Lit")
    assert "\\'" in result
    assert "\\:" in result
    assert "%%" in result


def test_escape_drawtext_escapes_backslash_first():
    from app.services.mux_service import _escape_drawtext

    # Escaped twice: once for the filter graph, once for drawtext.
    assert _escape_drawtext("a\\b") == "a\\\\\\\\b"


def test_drawtext_overlay_empty_when_font_missing():
    from app.services.mux_service import _drawtext_overlay

    result = _drawtext_overlay("Title", "Host", "Genre", "Mood", "/nonexistent/font.ttf")
    assert result == ""


def test_drawtext_overlay_contains_title_host_genre_mood(tmp_path):
    from app.services.mux_service import _drawtext_overlay

    font = tmp_path / "DejaVuSans.ttf"
    font.write_bytes(b"fake")
    result = _drawtext_overlay("Late Night House", "DJ Skyy", "House", "Late Night", str(font))
    assert "Late Night House" in result
    assert "Hosted by DJ Skyy" in result
    assert "House" in result
    assert "Late Night" in result
    assert "drawbox" in result


def test_drawtext_overlay_includes_time_windowed_per_track(tmp_path):
    from app.services.mux_service import _drawtext_overlay

    font = tmp_path / "DejaVuSans.ttf"
    font.write_bytes(b"fake")
    track_times = [
        (0.0, 120.0, "Come Thru", "DJ Skyy"),
        (120.0, 250.0, "Day Trips", "DJ Skyy"),
    ]
    result = _drawtext_overlay("LNH", "DJ Skyy", "House", "Late Night", str(font), track_times)
    assert "between(t,0.000,120.000)" in result
    assert "between(t,120.000,250.000)" in result
    assert "Come Thru" in result
    assert "Day Trips" in result


def test_drawtext_overlay_skips_empty_track_titles(tmp_path):
    from app.services.mux_service import _drawtext_overlay

    font = tmp_path / "DejaVuSans.ttf"
    font.write_bytes(b"fake")
    track_times = [(0.0, 120.0, "", "")]
    result = _drawtext_overlay("LNH", "DJ", "House", "Late Night", str(font), track_times)
    assert "between(t" not in result


def test_build_image_mux_cmd_overlay_in_filter_complex(tmp_path):
    from app.services.mux_service import _build_image_mux_cmd

    cover = tmp_path / "cover.jpg"
    cover.write_bytes(b"x")
    audios = [tmp_path / "track0.mp3"]
    overlay = "drawbox=x=0:y=548:w=1280:h=172,drawtext=text=Come Thru"
    cmd = _build_image_mux_cmd(cover, audios, tmp_path / "out.mp4", 300.0, overlay=overlay)

    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "drawtext" in fc
    assert "Come Thru" in fc


def test_build_image_mux_cmd_no_overlay_no_drawtext():
    from app.services.mux_service import _build_image_mux_cmd

    cmd = _build_image_mux_cmd(
        Path("/tmp/c.jpg"), [Path("/tmp/t0.mp3")], Path("/tmp/out.mp4"), 300.0
    )
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "drawtext" not in fc


def test_build_image_mux_cmd_concats_full_playlist():
    from app.services.mux_service import _build_image_mux_cmd

    cover = Path("/tmp/cover.jpg")
    audios = [Path(f"/tmp/track{i}.mp3") for i in range(4)]
    cmd = _build_image_mux_cmd(cover, audios, Path("/tmp/out.mp4"), total_duration=512.5)

    assert cmd.count("-i") == 5
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "concat=n=4:v=0:a=1[aout]" in fc
    assert "-t" in cmd
    assert cmd[cmd.index("-t") + 1] == "512.500"
    assert "-shortest" not in cmd
    assert "-loop" in cmd


def test_build_segment_cmd_no_overlay():
    from app.services.mux_service import _build_segment_cmd

    cmd = _build_segment_cmd(Path("/tmp/loop.mp4"), Path("/tmp/seg.mp4"))
    vf = cmd[cmd.index("-vf") + 1]
    assert "drawtext" not in vf
    assert "scale=1280" in vf


def test_build_video_mux_cmd_no_overlay_uses_stream_copy():
    from app.services.mux_service import _build_video_mux_cmd

    cmd = _build_video_mux_cmd(
        Path("/tmp/seg.mp4"), 31, [Path("/tmp/t0.mp3")], Path("/tmp/out.mp4"), 300.0
    )
    assert cmd[cmd.index("-c:v") + 1] == "copy"
    assert "drawtext" not in " ".join(cmd)
    assert cmd[cmd.index("-stream_loop") + 1] == "31"


def test_build_video_mux_cmd_with_overlay_reencodes(tmp_path):
    from app.services.mux_service import _build_video_mux_cmd

    overlay = "drawbox=x=0:y=548:w=1280:h=172,drawtext=text=Come Thru:enable='between(t,0.000,120.000)'"
    cmd = _build_video_mux_cmd(
        Path("/tmp/seg.mp4"), 31, [Path("/tmp/t0.mp3")], Path("/tmp/out.mp4"), 300.0,
        overlay=overlay,
    )
    assert cmd[cmd.index("-c:v") + 1] == "libx264"
    assert "ultrafast" in cmd
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "drawtext" in fc
    assert "between(t" in fc


def test_build_video_mux_cmd_streamloops_segment():
    from app.services.mux_service import _build_video_mux_cmd

    seg = Path("/tmp/seg.mp4")
    audios = [Path(f"/tmp/track{i}.mp3") for i in range(4)]
    cmd = _build_video_mux_cmd(seg, repeats=31, audios=audios, output=Path("/tmp/out.mp4"), total_duration=889.6)

    assert cmd[cmd.index("-stream_loop") + 1] == "31"
    assert cmd[cmd.index("-t") + 1] == "889.600"


# ---------------------------------------------------------------------------
# Visualizer filter unit tests
# ---------------------------------------------------------------------------


def test_viz_filter_none_returns_none():
    from app.services.mux_service import _viz_filter

    assert _viz_filter("none", "violet") is None
    assert _viz_filter("", "teal") is None
    assert _viz_filter("unknown_style", "rose") is None


def test_viz_filter_bars_uses_showfreqs_log():
    from app.services.mux_service import _viz_filter

    f = _viz_filter("bars", "violet")
    assert f is not None
    assert "showfreqs" in f
    assert "fscale=log" in f
    assert "mode=bar" in f
    # No legacy filters
    assert "showwaves" not in f
    assert "avectorscope" not in f


def test_viz_filter_terrain_uses_showfreqs_dot():
    from app.services.mux_service import _viz_filter

    f = _viz_filter("terrain", "teal")
    assert f is not None
    assert "showfreqs" in f
    assert "mode=dot" in f
    assert "showwaves" not in f


def test_viz_filter_waveform_uses_showfreqs_line():
    from app.services.mux_service import _viz_filter

    f = _viz_filter("waveform", "ember")
    assert f is not None
    assert "showfreqs" in f
    assert "mode=line" in f
    # Must NOT use showwaves (old implementation)
    assert "showwaves" not in f


def test_viz_filter_blob_uses_showcqt():
    from app.services.mux_service import _viz_filter

    f = _viz_filter("blob", "rose")
    assert f is not None
    assert "showcqt" in f
    assert "colorchannelmixer" in f
    assert "avectorscope" not in f


def test_viz_filter_circular_uses_showcqt():
    from app.services.mux_service import _viz_filter

    f = _viz_filter("circular", "ice")
    assert f is not None
    assert "showcqt" in f
    assert "colorchannelmixer" in f
    assert "avectorscope" not in f


def test_viz_filter_theme_changes_filter_content():
    """Different themes must produce different filter strings (color is honored)."""
    from app.services.mux_service import _viz_filter

    violet = _viz_filter("bars", "violet")
    teal   = _viz_filter("bars", "teal")
    ember  = _viz_filter("bars", "ember")
    assert violet != teal
    assert teal != ember
    # Theme color hex must appear in the filter string
    assert "0xa78bfa" in violet
    assert "0x2dd4bf" in teal
    assert "0xfb923c" in ember


def test_viz_filter_all_styles_produce_1280x120():
    """Every non-none style must request a 1280×120 output."""
    from app.services.mux_service import _viz_filter

    for style in ("bars", "terrain", "waveform", "blob", "circular"):
        f = _viz_filter(style, "violet")
        assert f is not None, f"Expected filter for style={style!r}"
        assert "1280x120" in f, f"Expected 1280x120 in filter for style={style!r}"


def test_build_image_mux_cmd_viz_overlays_at_consistent_position():
    from app.services.mux_service import _build_image_mux_cmd, _VIZ_POSITION

    for style in ("bars", "terrain", "waveform", "blob", "circular"):
        cmd = _build_image_mux_cmd(
            Path("/tmp/c.jpg"), [Path("/tmp/t0.mp3")], Path("/tmp/out.mp4"),
            300.0, viz_style=style, viz_theme="violet",
        )
        fc = cmd[cmd.index("-filter_complex") + 1]
        assert f"overlay={_VIZ_POSITION}" in fc, f"Expected overlay at {_VIZ_POSITION} for {style!r}"
        # All styles should be a bottom strip — old circular was 490:210
        assert "490:210" not in fc


def test_build_image_mux_cmd_viz_no_legacy_filters():
    """No old showwaves / avectorscope must appear in any mux command."""
    from app.services.mux_service import _build_image_mux_cmd

    for style in ("bars", "terrain", "waveform", "blob", "circular"):
        cmd = _build_image_mux_cmd(
            Path("/tmp/c.jpg"), [Path("/tmp/t0.mp3")], Path("/tmp/out.mp4"),
            300.0, viz_style=style, viz_theme="teal",
        )
        cmd_str = " ".join(cmd)
        assert "showwaves" not in cmd_str, f"showwaves found for style={style!r}"
        assert "avectorscope" not in cmd_str, f"avectorscope found for style={style!r}"


def test_build_video_mux_cmd_viz_theme_honored():
    """viz_theme must influence the filter_complex content."""
    from app.services.mux_service import _build_video_mux_cmd

    cmd_violet = _build_video_mux_cmd(
        Path("/tmp/seg.mp4"), 5, [Path("/tmp/t0.mp3")], Path("/tmp/out.mp4"),
        300.0, viz_style="bars", viz_theme="violet",
    )
    cmd_ember = _build_video_mux_cmd(
        Path("/tmp/seg.mp4"), 5, [Path("/tmp/t0.mp3")], Path("/tmp/out.mp4"),
        300.0, viz_style="bars", viz_theme="ember",
    )
    fc_violet = cmd_violet[cmd_violet.index("-filter_complex") + 1]
    fc_ember  = cmd_ember[cmd_ember.index("-filter_complex") + 1]
    assert fc_violet != fc_ember
    assert "0xa78bfa" in fc_violet
    assert "0xfb923c" in fc_ember


@pytest.mark.asyncio
async def test_only_one_video_builds_at_a_time():
    """Two long builds together overran the server's temporary disk."""
    running, most = 0, 0

    seen = {}

    async def build(slug):
        nonlocal running, most
        seen.setdefault(slug, build_queue())
        running += 1
        most = max(most, running)
        await asyncio.sleep(0.01)
        running -= 1
        if slug == "a":
            raise RuntimeError("boom")  # a failed build must free the queue
        return slug

    first, second = MuxService(None, None), MuxService(None, None)
    first._build_channel = second._build_channel = build
    results = await asyncio.gather(
        first.mux_channel("a"), second.mux_channel("b"), return_exceptions=True
    )

    assert most == 1
    assert list(seen["a"]["building"]) == ["a"]
    assert list(seen["b"]["building"]) == ["b"]
    assert build_queue() == {"building": {}, "waiting": []}
    assert isinstance(results[0], RuntimeError) and results[1] == "b"
