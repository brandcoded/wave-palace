from app.services.stream_link import with_stream_link

MP4 = "https://stream.wavepalace.live/muxed/a/a.mp4"


def test_stream_link_choices(monkeypatch):
    monkeypatch.setenv("VRCHAT_PLAY_COUNT_BASE_URL", "https://api.example")
    link = lambda **d: with_stream_link({"slug": "a", **d})["streamLink"]
    assert link(vrchatPlaybackUrl=MP4, endlessAt="2026-01-01") == "https://play.wavepalace.live/a.m3u8"
    assert link(vrchatPlaybackUrl=MP4) == "https://api.example/api/vrchat/play/a.mp4"
    assert link(vrchatPlaybackUrl=MP4, liveStreamUrl="https://live.example/x") == "https://live.example/x"
    assert link(vrchatPlaybackUrl="") == ""
