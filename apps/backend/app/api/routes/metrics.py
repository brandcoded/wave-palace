"""Play event collection and admin reporting routes (Slice 8)."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.api.dependencies import get_metrics_service
from app.core.auth import get_current_admin
from app.schemas.metrics import MetricsReport, PlayEventIn, RollupResult
from app.services.metrics_service import MetricsService, resolve_range, utc_today

router = APIRouter(prefix="/api", tags=["metrics"])

# A listener sends about 4 heartbeats a minute; this leaves room for shared IPs.
_EVENT_LIMIT = 120
_WINDOW_SECONDS = 60
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def _check_rate_limit(request: Request) -> None:
    forwarded = request.headers.get("x-forwarded-for")
    ip = forwarded.split(",")[0].strip() if forwarded else (
        request.client.host if request.client else "unknown"
    )
    now = time.time()
    if len(_RATE_BUCKETS) > 10_000:
        _RATE_BUCKETS.clear()  # bound memory; the window is only a minute
    bucket = _RATE_BUCKETS[ip]
    while bucket and now - bucket[0] > _WINDOW_SECONDS:
        bucket.popleft()
    if len(bucket) >= _EVENT_LIMIT:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    bucket.append(now)


def reset_rate_limits() -> None:
    """Test helper to clear in-memory rate buckets."""
    _RATE_BUCKETS.clear()


@router.post("/events", status_code=status.HTTP_202_ACCEPTED)
async def record_event(
    request: Request,
    event: PlayEventIn,
    service: MetricsService = Depends(get_metrics_service),
) -> dict:
    _check_rate_limit(request)
    await service.record_event(event)
    return {"ok": True}


@router.get("/metrics/summary", response_model=MetricsReport)
async def summary_report(
    start: date | None = None,
    end: date | None = None,
    _: dict = Depends(get_current_admin),
    service: MetricsService = Depends(get_metrics_service),
) -> MetricsReport:
    return await service.report(*resolve_range(start, end))


@router.get("/metrics/channels/{slug}", response_model=MetricsReport)
async def channel_report(
    slug: str,
    start: date | None = None,
    end: date | None = None,
    _: dict = Depends(get_current_admin),
    service: MetricsService = Depends(get_metrics_service),
) -> MetricsReport:
    return await service.report(*resolve_range(start, end), channel_slug=slug)


@router.get("/metrics/artists/{name:path}", response_model=MetricsReport)
async def artist_report(
    name: str,
    start: date | None = None,
    end: date | None = None,
    _: dict = Depends(get_current_admin),
    service: MetricsService = Depends(get_metrics_service),
) -> MetricsReport:
    return await service.report(*resolve_range(start, end), artist=name)


@router.get("/metrics/hosts/{name:path}", response_model=MetricsReport)
async def host_report(
    name: str,
    start: date | None = None,
    end: date | None = None,
    _: dict = Depends(get_current_admin),
    service: MetricsService = Depends(get_metrics_service),
) -> MetricsReport:
    return await service.report(*resolve_range(start, end), host=name)


@router.post("/metrics/rollup", response_model=RollupResult)
async def roll_up(
    day: date | None = None,
    _: dict = Depends(get_current_admin),
    service: MetricsService = Depends(get_metrics_service),
) -> RollupResult:
    """Nightly job target. Defaults to yesterday (UTC)."""
    return await service.roll_up(day or utc_today() - timedelta(days=1))


@router.get("/usage-logs/export.csv")
async def export_usage_log(
    start: date | None = None,
    end: date | None = None,
    _: dict = Depends(get_current_admin),
    service: MetricsService = Depends(get_metrics_service),
) -> Response:
    start, end = resolve_range(start, end)
    return Response(
        content=await service.usage_log_csv(start, end),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition":
                f'attachment; filename="wavepalace-internal-usage-{start}_{end}.csv"'
        },
    )
