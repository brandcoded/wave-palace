"""Emoji in video text.

FFmpeg's drawtext cannot draw colour emoji, so a line that has them is painted
into a transparent picture and laid over the video instead.
"""

from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

EMOJI_FONT = Path(__file__).resolve().parents[2] / "assets" / "fonts" / "NotoColorEmoji.ttf"
_EMOJI_NATIVE = 109  # the only size the colour font loads at

# Pictographs plus the joiners and modifiers that belong to them. Plain symbols
# such as ♪ or ★ are left to the text font.
_ONE = "[\U0001F000-\U0001FAFF\u2615\u26A1\u26BD\u2705\u2728\u274C\u2753-\u2757\u2764\u2B50\u23F0-\u23F3]"
_TAIL = "[\uFE0F\u200D\u20E3\U000E0020-\U000E007F]"
EMOJI = re.compile(f"((?:{_ONE}{_TAIL}*)+)")


def has_emoji(text: str) -> bool:
    return bool(EMOJI.search(text))


def strip_emoji(text: str) -> str:
    """For lines that stay in drawtext, where emoji would show as boxes."""
    if not has_emoji(text):
        return text
    return " ".join(EMOJI.sub("", text).split())


def _emoji_picture(text: str, height: int) -> Image.Image:
    font = ImageFont.truetype(str(EMOJI_FONT), _EMOJI_NATIVE)
    box = font.getbbox(text)
    picture = Image.new("RGBA", (max(box[2], 1), max(box[3], 1)))
    ImageDraw.Draw(picture).text((0, 0), text, font=font, embedded_color=True)
    picture = picture.crop(picture.getbbox() or (0, 0, 1, 1))
    width = max(1, round(picture.width * height / picture.height))
    return picture.resize((width, height), Image.LANCZOS)


def render_lines(lines: list[dict], path: Path, canvas: tuple[int, int] = (1280, 720)) -> None:
    """Each line: text, x, y (top, as drawtext), size, font (path), alpha."""
    image = Image.new("RGBA", canvas)
    draw = ImageDraw.Draw(image)
    for line in lines:
        size = line["size"]
        font = ImageFont.truetype(line["font"], size)
        x, baseline = line["x"], line["y"] + round(size * 0.76)
        for index, run in enumerate(EMOJI.split(line["text"])):
            if not run:
                continue
            if index % 2:  # the captured emoji runs
                picture = _emoji_picture(run, size)
                image.alpha_composite(picture, (round(x), baseline - round(size * 0.86)))
                x += picture.width
                continue
            draw.text((x + 1, baseline + 1), run, font=font, anchor="ls", fill=(0, 0, 0, 204))
            draw.text((x, baseline), run, font=font, anchor="ls", fill=(255, 255, 255, line.get("alpha", 255)))
            # Measured with a mark after it, so a trailing space keeps its width.
            x += draw.textlength(run + ".", font=font) - draw.textlength(".", font=font)
    image.save(path)
