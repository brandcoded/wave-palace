"""What a host may change on a channel they own: details, cover and video loop."""

from __future__ import annotations

from typing import Literal

import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.api.dependencies import get_channel_service, get_options_repository, get_r2_repository
from app.api.routes import admin_uploads
from app.api.routes.admin_channels import _require_publishable, _video_changed
from app.core.auth import require_channel_owner
from app.core.config import Settings, get_settings
from app.repositories.submission_options_repository import OPTION_FIELDS
from app.services.channel_service import ChannelService
from app.services.stream_link import with_stream_link

router = APIRouter(prefix="/api/host/channels", tags=["host-channels"])

_owner = require_channel_owner()
_HOST_VIDEO_MAX_MB = 100  # read into memory on a small server
_FIELDS = (
    "slug", "title", "description", "genre", "mood", "energy", "theme",
    "coverImageUrl", "visualLoopUrl", "isPublished", "muxOutdated",
    "hostImageUrl", "hostImageStyle",
)
_MEDIA = ("coverImageUrl", "visualLoopUrl", "hostImageUrl")


class HostChannelPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")  # anything else is admin-only

    title: str | None = Field(None, min_length=1, max_length=120)
    description: str | None = Field(None, max_length=2000)
    genre: list[str] | None = None
    mood: list[str] | None = None
    energy: list[str] | None = None
    theme: list[str] | None = None
    coverImageUrl: str | None = None
    visualLoopUrl: str | None = None
    hostImageUrl: str | None = None
    hostImageStyle: Literal["waist", "full", "logo"] | None = None


async def _view(raw: dict, service: ChannelService, options) -> dict:
    channel = {key: raw.get(key) for key in _FIELDS}
    channel["canEdit"] = raw.get("auto_publish", True)
    channel["streamLink"] = with_stream_link(raw)["streamLink"]
    return {
        "channel": channel,
        "options": await options.get_all(),
        "defaultCover": await service.default_cover(),
    }


def _must_edit(raw: dict, user) -> None:
    staff = {"admin", "music_director"} & set(user.roles)
    if not staff and not raw.get("auto_publish", True):
        raise HTTPException(403, "Changes to this channel need an admin. Ask them to make it.")


async def _editable(
    pair=Depends(_owner), service: ChannelService = Depends(get_channel_service)
) -> None:
    user, channel = pair
    _must_edit(await service.get_raw_by_slug(channel.slug) or {}, user)


@router.get("/{slug}")
async def get_channel(
    slug: str,
    _=Depends(_owner),
    service: ChannelService = Depends(get_channel_service),
    options=Depends(get_options_repository),
) -> dict:
    return await _view(await service.get_raw_by_slug(slug), service, options)


@router.patch("/{slug}")
async def update_channel(
    slug: str,
    body: HostChannelPatch,
    pair=Depends(_owner),
    service: ChannelService = Depends(get_channel_service),
    options=Depends(get_options_repository),
    settings: Settings = Depends(get_settings),
) -> dict:
    before = dict(await service.get_raw_by_slug(slug) or {})
    _must_edit(before, pair[0])
    patch = {k: v for k, v in body.model_dump().items() if v is not None}

    allowed = await options.get_all()
    for field in OPTION_FIELDS:
        # Values already on the channel stay valid even if the list has changed.
        unknown = set(patch.get(field, [])) - set(allowed[field]) - set(before.get(field) or [])
        if unknown:
            raise HTTPException(422, f"Not a {field} option: {', '.join(sorted(unknown))}")

    base = settings.r2_public_base_url.rstrip("/")
    for field in _MEDIA:
        url = patch.get(field)
        if url and url != before.get(field) and not (base and url.startswith(f"{base}/")):
            raise HTTPException(422, "Upload the file here rather than linking to it.")

    _require_publishable(before, {**before, **patch}, await service.default_cover())
    if _video_changed(before, patch):
        patch["muxOutdated"] = True
    return await _view(await service.update(slug, patch), service, options)


@router.post("/{slug}/upload/image", dependencies=[Depends(_editable)])
async def upload_image(file: UploadFile, r2=Depends(get_r2_repository)) -> dict:
    return await admin_uploads.upload_image(file, {}, r2)


@router.post("/{slug}/upload/host-image", dependencies=[Depends(_editable)])
async def upload_host_image(file: UploadFile, r2=Depends(get_r2_repository)) -> dict:
    return await admin_uploads.upload_host_image(file, {}, r2)


@router.post("/{slug}/upload/video", dependencies=[Depends(_editable)])
async def upload_video(file: UploadFile, r2=Depends(get_r2_repository)) -> dict:
    admin_uploads._check_type(file.content_type, {"video/mp4"})
    key = f"media/videos/{uuid.uuid4()}.mp4"
    return {"url": await admin_uploads._upload_stream(file, key, "video/mp4", _HOST_VIDEO_MAX_MB, r2)}


@router.post("/{slug}/upload/video-frame", dependencies=[Depends(_editable)])
async def video_frame(
    body: admin_uploads.VideoFrameRequest,
    r2=Depends(get_r2_repository),
    settings: Settings = Depends(get_settings),
) -> dict:
    return await admin_uploads.cover_from_video(body, {}, r2, settings)
