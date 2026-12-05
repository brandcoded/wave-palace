from app.services import emoji_text
from app.services.mux_service import _escape_drawtext, _line

FIRE = "Mix 2025 \U0001F525 (Part 1)"


def test_emoji_found_and_stripped_but_symbols_kept():
    assert emoji_text.has_emoji(FIRE)
    assert _escape_drawtext(FIRE) == _escape_drawtext("Mix 2025 (Part 1)")
    assert not emoji_text.has_emoji("DJ \u266a \u2605 Ty")


def test_only_lines_with_emoji_are_painted():
    painted: list = []
    assert _line(painted, "Plain", 1, 2, 30, "f", 255, "drawtext=x") == ["drawtext=x"]
    assert _line(painted, FIRE, 1, 2, 30, "f", 255, "drawtext=x") == []
    assert painted[0]["text"] == FIRE


def test_the_emoji_font_ships_with_the_app():
    assert emoji_text.EMOJI_FONT.exists()
