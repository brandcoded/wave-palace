"""Admin: when VRChat videos rebuild by themselves."""

from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from app.api.dependencies import get_options_repository
from app.core.auth import require_roles
from app.services import next_event

router = APIRouter(prefix="/api/admin/video-builds", tags=["admin-video-builds"])


class BuildSettings(BaseModel):
    enabled: bool
    pausedUntil: str = ""  # YYYY-MM-DD, Eastern; "" is not paused
    times: list[str] = Field(min_length=1, max_length=next_event.MAX_TIMES)  # HH:MM, Eastern
    includeEdits: bool = False

    @field_validator("pausedUntil")
    @classmethod
    def _date(cls, value: str) -> str:
        return date.fromisoformat(value).isoformat() if value else ""

    @field_validator("times")
    @classmethod
    def _times(cls, values: list[str]) -> list[str]:
        return sorted({datetime.strptime(v, "%H:%M").strftime("%H:%M") for v in values})


async def _view(store) -> dict:
    settings = await next_event.load_settings(store)
    upcoming = next_event.next_run(settings, datetime.now(timezone.utc))
    return {
        **{key: settings[key] for key in next_event.DEFAULT_SETTINGS},
        "nextRunAt": upcoming.isoformat() if upcoming else None,
        "lastRunAt": settings.get("lastRunAt"),
        "lastBuilt": settings.get("lastBuilt") or [],
    }


@router.get("")
async def get_settings(_=Depends(require_roles("admin")), store=Depends(get_options_repository)) -> dict:
    return await _view(store)


@router.put("")
async def save_settings(
    body: BuildSettings,
    _=Depends(require_roles("admin")),
    store=Depends(get_options_repository),
) -> dict:
    # savedAt stops a time that has already passed today from building the moment it is saved.
    await store.update_build_settings({**body.model_dump(), "savedAt": datetime.now(timezone.utc).isoformat()})
    return await _view(store)
