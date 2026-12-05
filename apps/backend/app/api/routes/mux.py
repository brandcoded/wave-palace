"""Mux API routes. Starting a job needs a staff session; status polling is open.

POST /api/channels/{slug}/mux        — start a background mux job for one channel (returns 202)
GET  /api/channels/{slug}/mux/status — poll the status of the single-channel job
POST /api/mux/all                    — start a background job muxing every published channel
GET  /api/mux/status                 — poll the status of the most recent /api/mux/all job

Both single-channel and bulk mux run as background tasks so Render's HTTP
timeout (observed at ~30 min on long encodes) is never an issue. Poll the
status endpoint until state is "done" or "error".
"""

from __future__ import annotations

import asyncio
import logging
import time

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from app.api.dependencies import get_mux_service
from app.core.auth import get_current_admin
from app.services.mux_service import MuxService, build_queue

router = APIRouter(tags=["mux (internal)"])
logger = logging.getLogger("wavepalace.mux.routes")

# Bump when the mux pipeline changes; surfaced by GET /api/mux/status.
MUX_BUILD = "next-event-v2"

# In-memory status of the most recent /api/mux/all run. Single Render instance
# / single uvicorn worker, so a module-level dict is sufficient for this
# admin-only tool. Reset each time a new /api/mux/all job starts.
_JOB: dict = {"running": False, "started_at": None, "finished_at": None, "channels": {}}

# Per-slug state for single-channel async mux jobs.
_CHANNEL_JOBS: dict[str, dict] = {}


def start_channel_mux(slug: str, background_tasks: BackgroundTasks, service: MuxService) -> bool:
    """Queue a background mux for one channel; False if one is already running."""
    if _CHANNEL_JOBS.get(slug, {}).get("state") == "running":
        return False
    _CHANNEL_JOBS[slug] = {
        "state": "running",
        "url": None,
        "error": None,
        "started_at": time.time(),
        "finished_at": None,
    }
    background_tasks.add_task(_run_mux_channel, slug, service)
    return True


@router.post(
    "/api/channels/{slug}/mux",
    status_code=202,
    summary="Start background mux of one channel",
    dependencies=[Depends(get_current_admin)],
)
async def mux_channel(
    slug: str,
    background_tasks: BackgroundTasks,
    service: MuxService = Depends(get_mux_service),
) -> dict:
    if not start_channel_mux(slug, background_tasks, service):
        raise HTTPException(status_code=409, detail="Mux already running for this channel.")
    return {"slug": slug, "status": "accepted", "poll": f"/api/channels/{slug}/mux/status"}


async def rebuild_now(slug: str, service: MuxService) -> bool:
    """Run one rebuild and wait for it; False if skipped or failed."""
    tasks = BackgroundTasks()
    if _JOB["running"] or not start_channel_mux(slug, tasks, service):
        return False
    await tasks()
    return _CHANNEL_JOBS[slug]["state"] == "done"


async def _run_mux_channel(slug: str, service: MuxService) -> None:
    try:
        url = await service.mux_channel(slug)
        _CHANNEL_JOBS[slug].update(state="done", url=url, finished_at=time.time())
        logger.info("MUX DONE [%s] -> %s", slug, url)
    except Exception as exc:  # noqa: BLE001
        _CHANNEL_JOBS[slug].update(state="error", error=str(exc), finished_at=time.time())
        logger.error("MUX FAILED [%s]: %s", slug, exc)


@router.get("/api/channels/{slug}/mux/status", summary="Status of the single-channel mux job")
async def mux_channel_status(slug: str) -> dict:
    job = _CHANNEL_JOBS.get(slug)
    if job is None:
        raise HTTPException(status_code=404, detail="No mux job found for this channel.")
    if job["state"] == "running":
        queue = build_queue()
        if slug in queue["waiting"]:
            return {"slug": slug, **job, "state": "queued"}
        # Time the build itself, not the wait before it.
        job = {**job, "started_at": queue["building"].get(slug, job["started_at"])}
    return {"slug": slug, **job}


@router.get("/api/mux/queue", summary="The video building now and those waiting")
async def mux_queue() -> dict:
    queue = build_queue()
    return {"building": list(queue["building"]), "waiting": queue["waiting"]}


async def _run_mux_all(service: MuxService) -> None:
    slugs = await service.published_slugs()
    _JOB["channels"] = {s: {"state": "pending", "url": None, "error": None} for s in slugs}
    for slug in slugs:
        _JOB["channels"][slug]["state"] = "running"
        try:
            url = await service.mux_channel(slug)
            _JOB["channels"][slug].update(state="done", url=url)
            logger.info("MUX DONE [%s] -> %s", slug, url)
        except Exception as exc:  # noqa: BLE001
            _JOB["channels"][slug].update(state="error", error=str(exc))
            logger.error("MUX FAILED [%s]: %s", slug, exc)
    _JOB["running"] = False
    _JOB["finished_at"] = time.time()


@router.post(
    "/api/mux/all",
    status_code=202,
    summary="Start background mux of all channels",
    dependencies=[Depends(get_current_admin)],
)
async def mux_all(
    background_tasks: BackgroundTasks,
    service: MuxService = Depends(get_mux_service),
) -> dict:
    if _JOB["running"]:
        raise HTTPException(status_code=409, detail="A mux job is already running. Poll /api/mux/status.")
    _JOB.update(running=True, started_at=time.time(), finished_at=None, channels={})
    background_tasks.add_task(_run_mux_all, service)
    return {"status": "accepted", "poll": "/api/mux/status"}


@router.get("/api/mux/status", summary="Status of the most recent mux-all job")
async def mux_status() -> dict:
    waiting = build_queue()["waiting"]
    channels = {
        slug: {**ch, "state": "pending"} if ch["state"] == "running" and slug in waiting else ch
        for slug, ch in _JOB["channels"].items()
    }
    return {"build": MUX_BUILD, **_JOB, "channels": channels}
