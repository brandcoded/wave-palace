"""Admin media upload routes — image, video, audio → Cloudflare R2."""

from __future__ import annotations

import asyncio
import io
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile
from PIL import Image
from pydantic import BaseModel, Field

from app.api.dependencies import get_r2_repository
from app.core.auth import get_current_admin
from app.core.config import Settings, get_settings
from app.repositories.r2_repository import R2Repository

router = APIRouter(prefix="/api/admin/upload", tags=["admin-uploads"])

_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
_VIDEO_TYPES = {"video/mp4"}
_AUDIO_TYPES = {"audio/mpeg", "audio/mp3"}

_IMAGE_MAX_MB = 20
_VIDEO_MAX_MB = 200
_AUDIO_MAX_MB = 1024


def _process_image(data: bytes) -> bytes:
    """Resize to max 1920×1080, convert to WebP, compress if over 500 KB.
    Returns image bytes as WebP. Raises on corrupt image."""
    img = Image.open(io.BytesIO(data))
    img = img.convert("RGB")

    if img.width > 1920 or img.height > 1080:
        img.thumbnail((1920, 1080), Image.LANCZOS)

    output = io.BytesIO()
    quality = 85
    while quality >= 55:
        output.seek(0)
        output.truncate(0)
        img.save(output, format="WebP", quality=quality)
        if len(output.getvalue()) <= 500 * 1024:
            return output.getvalue()
        quality -= 15

    return output.getvalue()


def _process_cutout(data: bytes) -> bytes:
    """Like _process_image, but keeps the see-through background."""
    img = Image.open(io.BytesIO(data)).convert("RGBA")
    img = img.crop(img.getbbox() or (0, 0, *img.size))
    img.thumbnail((1080, 1080), Image.LANCZOS)
    output = io.BytesIO()
    img.save(output, format="WebP", quality=90)
    return output.getvalue()


def _check_type(content_type: str | None, allowed: set[str]) -> None:
    if content_type not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{content_type}'. Allowed: {sorted(allowed)}",
        )


def _ext_for(content_type: str) -> str:
    mapping = {
        "image/jpeg": "jpg",
        "image/png": "png",
        "image/webp": "webp",
        "video/mp4": "mp4",
        "audio/mpeg": "mp3",
        "audio/mp3": "mp3",
    }
    return mapping.get(content_type, "bin")


async def _upload_stream(
    file: UploadFile,
    r2_key: str,
    content_type: str,
    max_mb: int,
    r2: R2Repository,
) -> str:
    max_bytes = max_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {max_mb} MB limit.",
        )
    return r2.upload_bytes(data, r2_key, content_type)


@router.post("/image")
async def upload_image(
    file: UploadFile,
    _: dict = Depends(get_current_admin),
    r2: R2Repository = Depends(get_r2_repository),
) -> dict:
    _check_type(file.content_type, _IMAGE_TYPES)
    max_bytes = _IMAGE_MAX_MB * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {_IMAGE_MAX_MB} MB limit.",
        )
    processed = _process_image(data)
    r2_key = f"media/images/{uuid.uuid4()}.webp"
    url = r2.upload_bytes(processed, r2_key, "image/webp")
    return {"url": url}


@router.post("/host-image")
async def upload_host_image(
    file: UploadFile,
    _: dict = Depends(get_current_admin),
    r2: R2Repository = Depends(get_r2_repository),
) -> dict:
    _check_type(file.content_type, {"image/png", "image/webp"})
    data = await file.read(_IMAGE_MAX_MB * 1024 * 1024 + 1)
    if len(data) > _IMAGE_MAX_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {_IMAGE_MAX_MB} MB limit.")
    try:
        processed = _process_cutout(data)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail="That file is not a readable picture.") from exc
    url = r2.upload_bytes(processed, f"media/images/{uuid.uuid4()}.webp", "image/webp")
    return {"url": url}


class VideoFrameRequest(BaseModel):
    videoUrl: str
    seconds: float = Field(0, ge=0, le=3600)


async def _grab_frame(video_url: str, seconds: float) -> bytes:
    """One PNG frame from a video, or b"" if it could not be read."""
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-v", "error", "-protocol_whitelist", "https,tls,tcp",
        "-ss", f"{seconds:.3f}", "-i", video_url,
        "-frames:v", "1", "-threads", "1", "-f", "image2pipe", "-vcodec", "png", "-",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=60)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        return b""
    return out if proc.returncode == 0 else b""


@router.post("/video-frame")
async def cover_from_video(
    body: VideoFrameRequest,
    _: dict = Depends(get_current_admin),
    r2: R2Repository = Depends(get_r2_repository),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Save one frame of an uploaded looping video as an image."""
    base = settings.r2_public_base_url.rstrip("/")
    if not base or not body.videoUrl.startswith(f"{base}/"):
        raise HTTPException(status_code=422, detail="Upload the video here first, then pick a frame.")
    frame = await _grab_frame(body.videoUrl, body.seconds)
    if not frame:
        raise HTTPException(status_code=422, detail="Could not read a picture at that point in the video.")
    url = r2.upload_bytes(_process_image(frame), f"media/images/{uuid.uuid4()}.webp", "image/webp")
    return {"url": url}


@router.post("/video")
async def upload_video(
    file: UploadFile,
    _: dict = Depends(get_current_admin),
    r2: R2Repository = Depends(get_r2_repository),
) -> dict:
    _check_type(file.content_type, _VIDEO_TYPES)
    r2_key = f"media/videos/{uuid.uuid4()}.mp4"
    url = await _upload_stream(file, r2_key, "video/mp4", _VIDEO_MAX_MB, r2)
    return {"url": url}


@router.post("/audio")
async def upload_audio(
    request: Request,
    file: UploadFile,
    _: dict = Depends(get_current_admin),
    r2: R2Repository = Depends(get_r2_repository),
) -> dict:
    _check_type(file.content_type, _AUDIO_TYPES)
    cl = request.headers.get("content-length")
    if cl and int(cl) > _AUDIO_MAX_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {_AUDIO_MAX_MB} MB limit.")
    r2_key = f"media/audio/{uuid.uuid4()}.mp3"
    url = await r2.upload_multipart_stream(file, r2_key, "audio/mpeg")
    return {"url": url}
