from app.services.mux_service import _FRAME_DIR, _build_image_mux_cmd, _with_frame


def test_both_frames_ship_with_the_app():
    assert (_FRAME_DIR / "frame.png").exists() and (_FRAME_DIR / "frame_wordmark.png").exists()


def test_frame_sits_under_the_text_and_split_screen_skips_the_wordmark(tmp_path):
    chain = _with_frame("drawbox=x=0", is_split=True)
    assert chain.index("overlay=0:0") < chain.index("drawbox") and "frame.png" in chain
    assert "frame_wordmark.png" in _with_frame("", is_split=False)
    cmd = _build_image_mux_cmd(tmp_path / "c.jpg", [tmp_path / "t.mp3"], tmp_path / "o.mp4", 5.0, overlay=chain)
    assert "movie=filename=" in cmd[cmd.index("-filter_complex") + 1]


def test_missing_frame_changes_nothing(tmp_path):
    assert _with_frame("drawbox=x=0", is_split=True, frame_dir=tmp_path) == "drawbox=x=0"


def test_all_text_stays_in_the_title_safe_area():
    import re

    from app.services.mux_service import SAFE_X, SAFE_Y, _drawtext_overlay, _drawtext_split_screen

    long = "An Extremely Long Name That Would Otherwise Run Off The Edge Of The Video " * 2
    for build in (_drawtext_overlay, _drawtext_split_screen):
        chain = build(long, long, "House", "Warm", __file__, [(0, 9, long, long)], long, [(0, 9, "AB1234")])
        assert "{" not in chain and long not in chain
        for x in re.findall(r"drawtext=[^,]*?:x=(\d+):", chain):
            assert int(x) >= SAFE_X
        for y, size in re.findall(r"drawtext=[^,]*?:y=(\d+):fontsize=(\d+)", chain):
            assert SAFE_Y <= int(y) and int(y) + int(size) <= 720 - SAFE_Y
