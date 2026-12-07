"""Admin channel management routes."""

from __future__ import annotations

import asyncio
import re
from typing import Any

from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Body, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.dependencies import (
    get_channel_service,
    get_optional_mux_service,
    get_notification_delivery_service,
    get_user_repository,
)
from app.api.routes.mux import start_channel_mux
from app.core.auth import get_current_admin
from app.core.config import Settings, get_settings
from app.schemas.channel import Channel
from app.schemas.sponsor import Sponsor
from app.schemas.user import UserPublic
from app.services.calendar_sources import normalize_calendar_sources
from app.services.manual_events import normalize_manual_events
from app.services.channel_service import ChannelService
from app.services.mux_service import MuxService
from app.services.notification_delivery_service import NotificationDeliveryService
from app.services.stream_link import with_stream_link
from app.services.url_validator import URLCheckResult, validate_urls
from app.services.vrchat_link import follower_vrchat_url, normalize_live_stream_url

import logging

logger = logging.getLogger("wavepalace.admin_channels")

router = APIRouter(prefix="/api/admin/channels", tags=["admin-channels"])

# Hold references to fire-and-forget notification tasks so the event loop
# doesn't garbage-collect them mid-flight (a known asyncio.create_task footgun).
_notify_tasks: set[asyncio.Task] = set()


async def _notify_new_tracks_safe(
    delivery_svc: "NotificationDeliveryService", **kwargs
) -> None:
    """Run new-track delivery, logging the outcome and any error.

    Previously this ran as a bare create_task whose exceptions and skip reasons
    were silently swallowed — so a follower getting no DM produced no signal.
    """
    try:
        result = await delivery_svc.notify_new_tracks(**kwargs)
        logger.info("notify_new_tracks(%s) result: %s", kwargs.get("channel_slug"), result)
    except Exception:
        logger.exception("notify_new_tracks failed for %s", kwargs.get("channel_slug"))

def fire_new_track_notifications(
    delivery_svc: NotificationDeliveryService,
    settings: Settings,
    channel: dict,
    added: list[dict],
) -> None:
    """Notify followers about newly added tracks without blocking the response."""
    slug = channel["slug"]
    origin = settings.frontend_origin.split(",")[0].strip()
    task = asyncio.create_task(
        _notify_new_tracks_safe(
            delivery_svc,
            channel_slug=slug,
            channel_name=channel.get("title", slug),
            new_tracks=added,
            channel_url=f"{origin}/channels/{slug}",
            vrchat_url=follower_vrchat_url(channel),
        )
    )
    _notify_tasks.add(task)
    task.add_done_callback(_notify_tasks.discard)


# Fields whose changes require a mux update (VRChat video re-encode).
_OVERLAY_FIELDS = {
    "manualEvents",
    "title", "hostName", "genre", "mood",
    "visualLoopUrl", "coverImageUrl", "playlist",
    "visualizer_style", "visualizer_theme", "visualizer_backdrop",
    "hostImageUrl", "hostImageStyle",
}


def _comparable(value: Any) -> Any:
    """Drop empty values so "missing", None, "" and [] count as the same."""
    if isinstance(value, dict):
        return {k: _comparable(v) for k, v in value.items() if v not in (None, "", [])}
    if isinstance(value, list):
        return [_comparable(v) for v in value]
    return None if value == "" else value


def _video_changed(before: dict, patch: dict) -> bool:
    """True when a field baked into the VRChat video actually differs.

    The editor saves the whole form, so presence in the patch is not enough.
    """
    return any(
        _comparable(patch[k]) != _comparable(before.get(k)) and (patch[k] or before.get(k))
        for k in patch.keys() & _OVERLAY_FIELDS
    )


def _slugify(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


class ChannelCreateRequest(BaseModel):
    title: str
    description: str = ""
    genre: list[str] = Field(default_factory=list)
    mood: list[str] = Field(default_factory=list)
    energy: list[str] = Field(default_factory=list)
    theme: list[str] = Field(default_factory=list)
    hostName: str = ""
    coverImageUrl: str = ""
    visualLoopUrl: str | None = None
    audioUrl: str = ""
    playlist: list[dict] = []
    externalLinks: list[dict] = []
    rightsStatus: str = "owned_or_cleared"
    isPublished: bool = False


class ChannelPatchRequest(BaseModel):
    title: str | None = None
    description: str | None = None
    genre: list[str] | None = None
    mood: list[str] | None = None
    energy: list[str] | None = None
    theme: list[str] | None = None
    hostName: str | None = None
    coverImageUrl: str | None = None
    visualLoopUrl: str | None = None
    audioUrl: str | None = None
    playlist: list[dict] | None = None
    externalLinks: list[dict] | None = None
    rightsStatus: str | None = None
    isPublished: bool | None = None
    streamingActive: bool | None = None
    vrchatFallbackUrl: str | None = None
    liveStreamUrl: str | None = None  # "" clears it
    owner_ids: list[str] | None = None
    auto_publish: bool | None = None
    visualizer_style: str | None = None
    visualizer_theme: str | None = None
    visualizer_backdrop: str | None = None
    renderer_template: str | None = None
    calendarSources: list[dict] | None = None
    manualEvents: list[dict] | None = None
    hostImageUrl: str | None = None  # "" removes it
    hostImageStyle: Literal["waist", "full", "logo"] | None = None


def _missing_to_publish(channel: dict, default_cover: str = "") -> list[str]:
    """What a channel still needs before listeners may see it."""
    missing = []
    if not (channel.get("coverImageUrl") or default_cover):
        missing.append("a cover image")
    if not channel.get("playlist") and not channel.get("audioUrl"):
        missing.append("a song")
    return missing


def _require_publishable(before: dict | None, after: dict, default_cover: str = "") -> None:
    """Block publishing, or emptying a live channel, without cover and song.

    A channel that is already live and already incomplete can still be edited.
    """
    missing = _missing_to_publish(after, default_cover)
    if not after.get("isPublished") or not missing:
        return
    if before and before.get("isPublished") and set(missing) <= set(_missing_to_publish(before, default_cover)):
        return
    raise HTTPException(status_code=422, detail=f"Add {' and '.join(missing)} before publishing.")


class StreamingBulkRequest(BaseModel):
    streamingActive: bool


@router.get("", response_model=list[dict])
async def list_all_channels(
    _: dict = Depends(get_current_admin),
    service: ChannelService = Depends(get_channel_service),
) -> list[dict]:
    return [with_stream_link(c) for c in await service.list_all()]


@router.post("", response_model=dict, status_code=201)
async def create_channel(
    body: ChannelCreateRequest,
    _: dict = Depends(get_current_admin),
    service: ChannelService = Depends(get_channel_service),
) -> dict:
    import uuid

    slug = _slugify(body.title)
    channel_id = f"channel_{slug.replace('-', '_')}"
    data: dict[str, Any] = {
        "id": channel_id,
        "slug": slug,
        "vrchatPlaybackUrl": "",
        "playCount": 0,
        **body.model_dump(exclude_none=False),
    }
    _require_publishable(None, data, await service.default_cover())
    return await service.create(data)


@router.post("/streaming/bulk", response_model=dict)
async def bulk_set_streaming(
    body: StreamingBulkRequest,
    _: dict = Depends(get_current_admin),
    service: ChannelService = Depends(get_channel_service),
) -> dict:
    """Flip streamingActive on all channels at once."""
    channels = await service.list_all()
    count = 0
    for ch in channels:
        updated = await service.update(ch["slug"], {"streamingActive": body.streamingActive})
        if updated is not None:
            count += 1
    return {"updated": count, "streamingActive": body.streamingActive}


@router.patch("/{slug}", response_model=dict)
async def update_channel(
    slug: str,
    body: ChannelPatchRequest,
    background_tasks: BackgroundTasks,
    _: dict = Depends(get_current_admin),
    service: ChannelService = Depends(get_channel_service),
    delivery_svc: NotificationDeliveryService = Depends(get_notification_delivery_service),
    settings: Settings = Depends(get_settings),
    mux_service: MuxService | None = Depends(get_optional_mux_service),
) -> dict:
    patch = {k: v for k, v in body.model_dump().items() if v is not None}
    if "liveStreamUrl" in patch:
        try:
            patch["liveStreamUrl"] = normalize_live_stream_url(patch["liveStreamUrl"])
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    if "manualEvents" in patch:
        try:
            patch["manualEvents"] = normalize_manual_events(patch["manualEvents"])
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    if "calendarSources" in patch:
        try:
            patch["calendarSources"] = normalize_calendar_sources(patch["calendarSources"])
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    # Read before the write: needed to detect real changes, new tracks and publishing.
    before = dict(await service.get_raw_by_slug(slug) or {})
    # audioUrl is no longer typed in by hand: the first track fills it.
    tracks = patch.get("playlist") or []
    if tracks and not (patch.get("audioUrl") or before.get("audioUrl")):
        patch["audioUrl"] = tracks[0].get("url", "")
    elif tracks and patch.get("audioUrl") == "":
        patch["audioUrl"] = before.get("audioUrl") or tracks[0].get("url", "")
    if before:
        _require_publishable(before, {**before, **patch}, await service.default_cover())
    if _video_changed(before, patch):
        patch["muxOutdated"] = True
    old_playlist_urls: set[str] = {
        t.get("url", "") for t in (before.get("playlist") or []) if isinstance(t, dict)
    }

    updated = await service.update(slug, patch)
    if updated is None:
        raise HTTPException(status_code=404, detail="Channel not found")

    # Fire new-track notifications for added tracks
    if "playlist" in patch:
        new_playlist = patch["playlist"]
        added = [
            t for t in new_playlist
            if isinstance(t, dict) and t.get("url", "") not in old_playlist_urls
        ]
        if added:
            fire_new_track_notifications(delivery_svc, settings, updated, added)

    # Going live with a stale VRChat video: rebuild it without a separate step.
    published_now = patch.get("isPublished") is True and not before.get("isPublished")
    if mux_service and published_now and updated.get("muxOutdated"):
        start_channel_mux(slug, background_tasks, mux_service)

    return updated


@router.delete("/{slug}")
async def delete_channel(
    slug: str,
    _: dict = Depends(get_current_admin),
    service: ChannelService = Depends(get_channel_service),
) -> dict:
    deleted = await service.delete(slug)
    if not deleted:
        raise HTTPException(status_code=404, detail="Channel not found")
    return {"ok": True}


@router.patch("/{slug}/sponsor", response_model=dict)
async def update_channel_sponsor(
    slug: str,
    background_tasks: BackgroundTasks,
    body: Annotated[Sponsor | None, Body()] = None,
    _: dict = Depends(get_current_admin),
    service: ChannelService = Depends(get_channel_service),
    mux_service: MuxService | None = Depends(get_optional_mux_service),
) -> dict:
    sponsor_data = body.model_dump() if body is not None else None
    updated = await service.update(slug, {
        "sponsor": sponsor_data,
        "muxOutdated": True,  # Sponsor text in overlay always requires re-encode
    })
    if updated is None:
        raise HTTPException(status_code=404, detail="Channel not found")
    if mux_service and updated.get("isPublished"):
        start_channel_mux(slug, background_tasks, mux_service)
    return updated


@router.get("/{slug}/owners", response_model=list[UserPublic])
async def list_channel_owners(
    slug: str,
    _: dict = Depends(get_current_admin),
    service: ChannelService = Depends(get_channel_service),
    user_repo=Depends(get_user_repository),
) -> list[UserPublic]:
    """Resolve a channel's owner_ids to public user records (Slice 11)."""
    channel = await service.get_raw_by_slug(slug)
    if channel is None:
        raise HTTPException(status_code=404, detail="Channel not found")
    owners: list[UserPublic] = []
    for uid in channel.get("owner_ids") or []:
        user = await user_repo.get(uid)
        if user is not None:
            owners.append(UserPublic(**user.model_dump()))
    return owners


class MoveOwnerBody(BaseModel):
    to_slug: str


@router.post("/{slug}/owners/{user_id}/move")
async def move_channel_owner(
    slug: str,
    user_id: str,
    body: MoveOwnerBody,
    _: dict = Depends(get_current_admin),
    service: ChannelService = Depends(get_channel_service),
) -> dict:
    """Transfer a host from one channel to another in one atomic operation (Slice 11)."""
    src = await service.get_raw_by_slug(slug)
    if src is None:
        raise HTTPException(status_code=404, detail="Source channel not found")

    src_owners: list[str] = list(src.get("owner_ids") or [])
    if user_id not in src_owners:
        raise HTTPException(status_code=400, detail="User is not an owner of the source channel")

    dst = await service.get_raw_by_slug(body.to_slug)
    if dst is None:
        raise HTTPException(status_code=404, detail="Target channel not found")

    # Remove from source
    new_src_owners = [uid for uid in src_owners if uid != user_id]
    await service.update(slug, {"owner_ids": new_src_owners})

    # Add to target (idempotent)
    dst_owners: list[str] = list(dst.get("owner_ids") or [])
    if user_id not in dst_owners:
        await service.update(body.to_slug, {"owner_ids": dst_owners + [user_id]})

    return {"from_slug": slug, "to_slug": body.to_slug, "user_id": user_id}


@router.post("/{slug}/validate-urls", response_model=list[URLCheckResult])
async def validate_channel_urls(
    slug: str,
    _: dict = Depends(get_current_admin),
    service: ChannelService = Depends(get_channel_service),
) -> list[URLCheckResult]:
    channels = await service.list_all()
    ch = next((c for c in channels if c.get("slug") == slug), None)
    if ch is None:
        raise HTTPException(status_code=404, detail="Channel not found")

    playlist = ch.get("playlist") or []
    audio_urls: list[str] = []
    for track in playlist:
        if isinstance(track, dict):
            url = track.get("url", "")
        else:
            url = str(track)
        if url:
            audio_urls.append(url)

    visual_loop_url: str | None = ch.get("visualLoopUrl") or None

    return await validate_urls(audio_urls, visual_loop_url, ch.get("liveStreamUrl"))


@router.post("/{slug}/notify", response_model=dict)
async def manual_notify_channel(
    slug: str,
    _: dict = Depends(get_current_admin),
    service: ChannelService = Depends(get_channel_service),
    delivery_svc: NotificationDeliveryService = Depends(get_notification_delivery_service),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Manually trigger new-track notifications for a channel, bypassing throttle.

    Sends to all confirmed follows with notify_new_tracks=True.
    """
    ch = await service.get_raw_by_slug(slug)
    if ch is None:
        raise HTTPException(status_code=404, detail="Channel not found")

    origin = settings.frontend_origin.split(",")[0].strip()
    tracks = [t for t in (ch.get("playlist") or []) if isinstance(t, dict)]
    return await delivery_svc.notify_new_tracks(
        channel_slug=slug,
        channel_name=ch.get("title", slug),
        new_tracks=tracks,
        channel_url=f"{origin}/channels/{slug}",
        vrchat_url=follower_vrchat_url(ch),
        ignore_throttle=True,
    )
