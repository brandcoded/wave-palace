import io

from PIL import Image

from app.api.routes.admin_uploads import _process_cutout
from app.services import host_image
from app.services.mux_service import _with_frame, _with_host


def cutout() -> bytes:
    img = Image.new("RGBA", (400, 600), (0, 0, 0, 0))
    img.paste((255, 0, 0, 255), (100, 100, 300, 600))
    img.paste((0, 0, 0, 0), (150, 200, 250, 300))  # a gap inside the figure
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def test_upload_keeps_the_see_through_background():
    kept = Image.open(io.BytesIO(_process_cutout(cutout())))
    assert kept.mode == "RGBA" and kept.size == (200, 500)  # empty edges trimmed


def test_people_stand_on_the_bottom_and_logos_float(tmp_path):
    for style, bottom in (("waist", 720), ("full", 720), ("logo", 480)):
        host_image.render(cutout(), style, tmp_path / "h.png")
        left, top, right, low = Image.open(tmp_path / "h.png").getbbox()
        assert low == bottom and 800 < left < right <= 1280


def test_picture_sits_under_the_text(tmp_path):
    chain = _with_frame(_with_host("drawtext=x", tmp_path / "h.png"), False)
    assert chain.index("[frm]") < chain.index("[hst]") < chain.index("drawtext")


def test_picture_is_in_front_of_both_panels_and_behind_the_text(tmp_path):
    from app.services import mux_service

    font = tmp_path / "DejaVuSans.ttf"
    font.write_bytes(b"")
    chain = mux_service._drawtext_overlay(
        "T", "H", "G", "M", str(font), host_picture=tmp_path / "h.png"
    )
    top, bottom = chain.index("y=96:"), chain.index("y=511:")
    picture, text = chain.index("[hst]"), chain.index("drawtext")
    assert max(top, bottom) < picture < text
