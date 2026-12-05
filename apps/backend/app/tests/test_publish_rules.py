"""A channel needs a cover image and a song before it can be published."""

import pytest
from fastapi import HTTPException

from app.api.routes.admin_channels import _require_publishable

DRAFT = {"isPublished": False, "coverImageUrl": "", "audioUrl": "", "playlist": []}
READY = {**DRAFT, "coverImageUrl": "https://x/c.jpg", "playlist": [{"url": "https://x/a.mp3"}]}


def test_publishing_needs_cover_and_song():
    with pytest.raises(HTTPException) as error:
        _require_publishable(DRAFT, {**DRAFT, "isPublished": True})
    assert error.value.detail == "Add a cover image and a song before publishing."
    _require_publishable(DRAFT, {**READY, "isPublished": True})
    _require_publishable(None, DRAFT)


def test_live_channel_cannot_lose_its_cover_but_old_gaps_stay_editable():
    live = {**READY, "isPublished": True}
    with pytest.raises(HTTPException):
        _require_publishable(live, {**live, "coverImageUrl": ""})
    gap = {**live, "coverImageUrl": ""}
    _require_publishable(gap, {**gap, "title": "New"})
