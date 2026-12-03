"""Counted VRChat playback link and its report."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.api.dependencies import get_vrchat_play_service
from app.core.auth import get_current_admin
from app.services.metrics_service import resolve_range
from app.services.vrchat_plays import VRChatPlayService

router = APIRouter(tags=["vrchat"])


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
        forwarded = request.headers.get("x-forwarded-for")
        ip = forwarded.split(",")[0].strip() if forwarded else (
            request.client.host if request.client else "unknown"
        )
        await service.record(slug, ip)
    return RedirectResponse(url, status_code=302, headers={"Cache-Control": "no-store"})


@router.get("/api/metrics/vrchat", dependencies=[Depends(get_current_admin)])
async def vrchat_report(
    start: date | None = None,
    end: date | None = None,
    service: VRChatPlayService = Depends(get_vrchat_play_service),
) -> list[dict]:
    return await service.report(*resolve_range(start, end))
