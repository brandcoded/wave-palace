"""Admin submission options management routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.dependencies import get_channel_service, get_options_repository, get_submission_service
from app.core.auth import get_current_admin
from app.repositories.submission_options_repository import OPTION_FIELDS
from app.services.channel_service import ChannelService
from app.services.submission_service import SubmissionService

router = APIRouter(prefix="/api/admin/options", tags=["admin-options"])

_VALID_FIELDS = set(OPTION_FIELDS)


class OptionsUpdateRequest(BaseModel):
    options: list[str]


@router.get("")
async def get_options(
    _: dict = Depends(get_current_admin),
    service: SubmissionService = Depends(get_submission_service),
) -> dict:
    return await service.get_submission_options()


@router.patch("/{field}")
async def update_options(
    field: str,
    body: OptionsUpdateRequest,
    _: dict = Depends(get_current_admin),
    service: SubmissionService = Depends(get_submission_service),
) -> dict:
    if field not in _VALID_FIELDS:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid field '{field}'. Must be one of: {sorted(_VALID_FIELDS)}",
        )
    cleaned = [o.strip() for o in body.options if o.strip()]
    if not cleaned:
        raise HTTPException(status_code=422, detail="options must be a non-empty list of strings")
    await service.update_submission_options(field, cleaned)
    return {"field": field, "options": cleaned}


class DefaultCoverRequest(BaseModel):
    url: str  # "" clears it


@router.get("/default-cover")
async def get_default_cover(
    _: dict = Depends(get_current_admin),
    repo=Depends(get_options_repository),
) -> dict:
    return {"url": await repo.get_default_cover()}


@router.put("/default-cover")
async def set_default_cover(
    body: DefaultCoverRequest,
    _: dict = Depends(get_current_admin),
    repo=Depends(get_options_repository),
    channels: ChannelService = Depends(get_channel_service),
) -> dict:
    url = body.url.strip()
    if url and not url.startswith("https://"):
        raise HTTPException(status_code=422, detail="Use an https:// image address.")
    all_channels = await channels.list_all()
    borrowers = [c for c in all_channels if not c.get("coverImageUrl")]
    if not url and any(c.get("isPublished") for c in borrowers):
        raise HTTPException(
            status_code=422,
            detail="Published channels are using this image. Replace it instead of removing it.",
        )
    await repo.set_default_cover(url)
    # Their VR videos show the old picture unless a video loop covers it.
    for channel in borrowers:
        if not channel.get("visualLoopUrl"):
            await channels.update(channel["slug"], {"muxOutdated": True})
    return {"url": url}
