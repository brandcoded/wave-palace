"""The video build copies audio prepared in a separate FFmpeg run."""

from pathlib import Path

from app.services import mux_service as mux


def test_video_command_copies_prepared_audio():
    tracks = [Path("t0.mp3"), Path("t1.mp3")]
    for built in (
        mux._build_video_split_screen_cmd(Path("seg.mp4"), 3, tracks, Path("o.mp4"), 60),
        mux._build_image_mux_cmd(Path("c.jpg"), tracks, Path("o.mp4"), 60),
    ):
        cmd = mux._with_ready_audio(built, len(tracks), Path("audio.m4a"))
        joined = " ".join(cmd)
        assert "t0.mp3" not in joined and "concat" not in joined
        assert cmd[cmd.index("-c:a") + 1] == "copy"
        assert "1:a" in cmd and "-b:a" not in cmd
        assert cmd[-1] == "o.mp4"


def test_long_videos_are_capped_to_fit_the_disk():
    cmd = ["ffmpeg", "-c:v", "libx264", "-maxrate", "2.5M", "-bufsize", "5M", "o.mp4"]
    assert mux._fit_disk(cmd, 600) == cmd
    long = mux._fit_disk(cmd, 8467)
    assert long.count("-maxrate") == 1 and long[long.index("-maxrate") + 1] == "533k"
    assert long[-1] == "o.mp4"
