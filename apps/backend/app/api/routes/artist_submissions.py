"""Public routes for artist song submissions."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, status

from app.api.dependencies import get_artist_submission_service, get_r2_repository
from app.repositories.r2_repository import R2Repository
from app.schemas.artist_submission import (
    ArtistSubmissionRequest,
    ArtistSubmissionResponse,
    AudioUploadResponse,
)
from app.services.artist_submission_service import ArtistSubmissionService

router = APIRouter(prefix="/api", tags=["artist-submissions"])

_AUDIO_TYPES = {"audio/mpeg", "audio/mp3"}
_AUDIO_MAX_MB = 50
_UPLOAD_LIMIT = 15   # uploads per IP per hour (multi-song submissions)
_SUBMIT_LIMIT = 3
_WINDOW_SECONDS = 60 * 60
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _check_rate_limit(key: str, limit: int) -> None:
    now = time.time()
    bucket = _RATE_BUCKETS[key]
    while bucket and now - bucket[0] > _WINDOW_SECONDS:
        bucket.popleft()
    if len(bucket) >= limit:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    bucket.append(now)


@router.post(
    "/artist-submissions/upload-audio",
    response_model=AudioUploadResponse,
)
async def upload_song_audio(
    request: Request,
    file: UploadFile,
    r2: R2Repository = Depends(get_r2_repository),
) -> AudioUploadResponse:
    _check_rate_limit(f"artist-upload:{_client_ip(request)}", _UPLOAD_LIMIT)

    if file.content_type not in _AUDIO_TYPES:
        raise HTTPException(status_code=400, detail="Only MP3 files are accepted")

    # file.size is measured from the received bytes; the header can be absent.
    if (file.size or 0) > _AUDIO_MAX_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {_AUDIO_MAX_MB} MB limit")

    # Unapproved uploads accumulate under submissions/audio/ — cleanable by
    # prefix (manual R2 lifecycle rule / periodic sweep; no auto-delete yet).
    key = f"submissions/audio/{uuid4()}.mp3"
    url = await r2.upload_multipart_stream(file, key, "audio/mpeg")
    return AudioUploadResponse(url=url)


@router.post(
    "/artist-submissions",
    response_model=ArtistSubmissionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_songs(
    request: Request,
    data: ArtistSubmissionRequest,
    service: ArtistSubmissionService = Depends(get_artist_submission_service),
) -> ArtistSubmissionResponse:
    _check_rate_limit(f"artist-submit:{_client_ip(request)}", _SUBMIT_LIMIT)
    return await service.submit(data)


def reset_rate_limits() -> None:
    """Test helper to clear in-memory rate buckets."""
    _RATE_BUCKETS.clear()
