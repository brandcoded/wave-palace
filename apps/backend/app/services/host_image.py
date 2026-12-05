"""The host's picture on VRChat videos: a cut-out person or a group logo."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image

_CENTER_X = 1060  # right of the frame, clear of the titles
# style -> (widest, tallest) on the 1280x720 frame
_BOXES = {"waist": (400, 540), "full": (300, 540), "logo": (240, 240)}
_LOGO_CENTER_Y = 360  # above the bottom strip


def render(data: bytes, style: str, out: Path) -> None:
    """Write a 1280x720 see-through layer with the picture in its place."""
    picture = Image.open(io.BytesIO(data)).convert("RGBA")
    picture = picture.crop(picture.getbbox() or (0, 0, *picture.size))
    wide, tall = _BOXES.get(style, _BOXES["waist"])
    scale = min(wide / picture.width, tall / picture.height)
    size = (max(1, round(picture.width * scale)), max(1, round(picture.height * scale)))
    picture = picture.resize(size, Image.LANCZOS)
    # People stand on the bottom edge; a logo floats.
    top = _LOGO_CENTER_Y - size[1] // 2 if style == "logo" else 720 - size[1]
    layer = Image.new("RGBA", (1280, 720), (0, 0, 0, 0))
    layer.paste(picture, (_CENTER_X - size[0] // 2, top))
    layer.save(out)
