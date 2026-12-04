"""Slice a finished channel video into the pieces behind its endless link.

The video is encoded once with a clean cut point every 6 s, so slicing only
copies it: no second encode and no joins re-encoded in the audio.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from pathlib import Path

logger = logging.getLogger("wavepalace.endless")

SECONDS = 6

# R2 folder per channel; the Cloudflare script reads index.m3u8 from it.
# Hand-listed while this is a one-channel test.
FOLDERS = {"late-night-house": "hls-test/late-night-house/v1"}


def with_cut_points(cmd: list[str]) -> list[str]:
    """Add cut points and a bitrate ceiling to an encode command (output last)."""
    if "libx264" not in cmd:
        return cmd
    extra = ["-force_key_frames", f"expr:gte(t,n_forced*{SECONDS})", "-maxrate", "2.5M", "-bufsize", "5M"]
    return cmd[:-1] + extra + cmd[-1:]


async def publish(video: Path, work: Path, folder: str, r2, run_ffmpeg) -> None:
    """Upload a new set of pieces, then point the index at it."""
    out = work / "hls"
    out.mkdir()
    await run_ffmpeg([
        "ffmpeg", "-y", "-i", str(video), "-c", "copy",
        "-f", "hls", "-hls_time", str(SECONDS), "-hls_playlist_type", "vod",
        "-hls_segment_filename", str(out / "seg%04d.ts"), str(out / "index.m3u8"),
    ])
    pieces = sorted(out.glob("seg*.ts"))
    if not pieces:
        raise RuntimeError("Slicing produced no pieces")

    version = f"r{int(time.time())}"
    for piece in pieces:
        await asyncio.to_thread(
            r2.upload_file, piece, f"{folder}/{version}/{piece.name}", "video/mp2t",
            "public, max-age=31536000, immutable",
        )
    index = re.sub(r"(?m)^(seg\d+\.ts)$", rf"{version}/\1", (out / "index.m3u8").read_text())
    # Last, so the index never lists a piece that is not there yet.
    await asyncio.to_thread(
        r2.upload_bytes, index.encode(), f"{folder}/index.m3u8",
        "application/vnd.apple.mpegurl", "public, max-age=30",
    )
    logger.info("Endless link updated: %d pieces in %s/%s", len(pieces), folder, version)
    try:
        # Keep the previous set for players still reading it.
        await asyncio.to_thread(r2.delete_old_versions, f"{folder}/", 2)
    except Exception:  # noqa: BLE001
        logger.exception("Could not remove old pieces in %s", folder)
