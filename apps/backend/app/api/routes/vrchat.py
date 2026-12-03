"""VRChat platform status (public) and world headcounts (staff only)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import get_channel_service, get_vrchat_service
from app.core.auth import get_current_admin
from app.services.channel_service import ChannelService
from app.services.vrchat_service import VRChatService

router = APIRouter(tags=["vrchat"])


@router.get("/api/vrchat/status")
async def platform_status(vrchat: VRChatService = Depends(get_vrchat_service)) -> dict:
    return await vrchat.platform_status()


@router.get("/api/admin/channels/{slug}/vrchat", dependencies=[Depends(get_current_admin)])
async def channel_worlds(
    slug: str,
    service: ChannelService = Depends(get_channel_service),
    vrchat: VRChatService = Depends(get_vrchat_service),
) -> dict:
    channel = await service.get_raw_by_slug(slug)
    if channel is None:
        raise HTTPException(status_code=404, detail="Channel not found")
    world_ids = channel.get("vrchatWorldIds") or []
    await vrchat.refresh(world_ids)  # also verifies the sign-in when no worlds are listed
    worlds = []
    for world_id in world_ids:
        cached = vrchat.cached_world(world_id)
        worlds.append(
            {
                "id": world_id,
                "name": cached["name"] if cached else None,
                "occupants": cached["occupants"] if cached else None,
            }
        )
    return {"state": vrchat.state, "worlds": worlds}
