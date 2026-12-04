"""Counted VRChat playback link, its report, and group calendar events."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.api.dependencies import get_channel_service, get_vrchat_calendar, get_vrchat_play_service
from app.core.auth import get_current_admin
from app.services.channel_service import ChannelService
from app.services.metrics_service import resolve_range
from app.services.vrchat_calendar import VRChatCalendar
from app.services.vrchat_plays import VRChatPlayService

router = APIRouter(tags=["vrchat"])


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.api_route("/api/vrchat/play/{slug}.mp4", methods=["GET", "HEAD"])
async def play(
    slug: str,
    request: Request,
    service: VRChatPlayService = Depends(get_vrchat_play_service),
) -> RedirectResponse:
    url = await service.target(slug)
    if url is None:
        raise HTTPException(status_code=404, detail="Channel not found")
    if request.method == "GET":
        await service.record(slug, _client_ip(request))
    return RedirectResponse(url, status_code=302, headers={"Cache-Control": "no-store"})


@router.api_route("/api/vrchat/play/{slug}.m3u8", methods=["GET", "HEAD"])
async def play_endless(
    slug: str,
    request: Request,
    service: VRChatPlayService = Depends(get_vrchat_play_service),
) -> RedirectResponse:
    url = await service.endless_target(slug)
    if url is None:
        raise HTTPException(status_code=404, detail="No endless link for this channel")
    if request.method == "GET":
        await service.record(slug, _client_ip(request), ongoing=True)
    return RedirectResponse(url, status_code=302, headers={"Cache-Control": "no-store"})


@router.get("/api/metrics/vrchat", dependencies=[Depends(get_current_admin)])
async def vrchat_report(
    start: date | None = None,
    end: date | None = None,
    service: VRChatPlayService = Depends(get_vrchat_play_service),
) -> list[dict]:
    return await service.report(*resolve_range(start, end))


@router.get("/api/channels/{slug}/events")
async def channel_events(
    slug: str,
    channels: ChannelService = Depends(get_channel_service),
    calendar: VRChatCalendar = Depends(get_vrchat_calendar),
) -> dict:
    channel = await channels.get_raw_by_slug(slug)
    if not channel or not channel.get("isPublished"):
        raise HTTPException(status_code=404, detail="Channel not found")
    sources = channel.get("calendarSources") or []
    calendar.refresh_soon([s["group_id"] for s in sources])  # never makes visitors wait
    return calendar.events(sources)


@router.get("/api/admin/channels/{slug}/calendar", dependencies=[Depends(get_current_admin)])
async def calendar_status(
    slug: str,
    channels: ChannelService = Depends(get_channel_service),
    calendar: VRChatCalendar = Depends(get_vrchat_calendar),
) -> dict:
    channel = await channels.get_raw_by_slug(slug)
    if channel is None:
        raise HTTPException(status_code=404, detail="Channel not found")
    sources = channel.get("calendarSources") or []
    await calendar.refresh([s["group_id"] for s in sources])
    events = calendar.events(sources)
    return {"state": calendar.state, "found": len(events["live"]) + len(events["upcoming"])}
