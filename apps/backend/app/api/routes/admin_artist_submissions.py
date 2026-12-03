"""Admin review routes for artist song submissions."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.dependencies import (
    get_artist_submission_service,
    get_notification_delivery_service,
)
from app.api.routes.admin_channels import fire_new_track_notifications
from app.core.auth import get_current_admin
from app.core.config import Settings, get_settings
from app.models.artist_submission import ArtistSubmissionDocument
from app.schemas.artist_submission import AddToChannelRequest
from app.services.artist_submission_service import ArtistSubmissionService
from app.services.notification_delivery_service import NotificationDeliveryService

router = APIRouter(prefix="/api/admin/artist-submissions", tags=["admin-artist-submissions"])

_VALID_STATUSES = {"pending", "approved", "rejected"}


class ReviewRequest(BaseModel):
    status: str
    reviewer_notes: str | None = None


@router.get("", response_model=list[ArtistSubmissionDocument])
async def list_artist_submissions(
    status: str = "pending",
    _: dict = Depends(get_current_admin),
    service: ArtistSubmissionService = Depends(get_artist_submission_service),
) -> list[ArtistSubmissionDocument]:
    if status not in _VALID_STATUSES:
        raise HTTPException(status_code=422, detail=f"Invalid status '{status}'")
    return await service.list_by_status(status)


@router.patch("/{id}", response_model=ArtistSubmissionDocument)
async def review_artist_submission(
    id: str,
    body: ReviewRequest,
    _: dict = Depends(get_current_admin),
    service: ArtistSubmissionService = Depends(get_artist_submission_service),
) -> ArtistSubmissionDocument:
    if body.status not in _VALID_STATUSES:
        raise HTTPException(status_code=422, detail=f"Invalid status '{body.status}'")
    result = await service.review(id, body.status, body.reviewer_notes)
    if result is None:
        raise HTTPException(status_code=404, detail="Submission not found")
    return result


@router.post("/{id}/songs/{song_index}/add-to-channel", response_model=ArtistSubmissionDocument)
async def add_song_to_channel(
    id: str,
    song_index: int,
    body: AddToChannelRequest,
    _: dict = Depends(get_current_admin),
    service: ArtistSubmissionService = Depends(get_artist_submission_service),
    delivery_svc: NotificationDeliveryService = Depends(get_notification_delivery_service),
    settings: Settings = Depends(get_settings),
) -> ArtistSubmissionDocument:
    submission, channel, track = await service.add_song_to_channel(
        id, song_index, body.channel_slug
    )
    # Same follower hook as adding a track in the channel editor.
    fire_new_track_notifications(delivery_svc, settings, channel, [track])
    return submission
