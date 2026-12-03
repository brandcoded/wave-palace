"""Business rules for artist song submissions.

Mirrors SubmissionService (Slice 2) with one addition: an approved song can be
appended to any channel's playlist in one action — the audio already lives in
R2, so placement is a metadata append ({url, title, artist} TrackItem shape),
never a download/re-upload.
"""

from __future__ import annotations

import re

from fastapi import HTTPException

from app.models.artist_submission import ArtistSubmissionDocument
from app.repositories.artist_submission_repository import ArtistSubmissionRepository
from app.repositories.submission_options_repository import SubmissionOptionsRepository
from app.schemas.artist_submission import ArtistSubmissionRequest, ArtistSubmissionResponse
from app.services.channel_service import ChannelService


# Matches the filenames the upload route generates (uuid4().mp3) — no slashes,
# query strings or traversal segments.
_UPLOADED_FILE = re.compile(r"[A-Za-z0-9_-]+\.mp3")


class ArtistSubmissionService:
    def __init__(
        self,
        repository: ArtistSubmissionRepository,
        options_repository: SubmissionOptionsRepository,
        channel_service: ChannelService,
        media_base_url: str,
    ) -> None:
        self._audio_prefix = f"{media_base_url.rstrip('/')}/submissions/audio/"
        self._repository = repository
        self._options_repository = options_repository
        self._channel_service = channel_service

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    async def submit(self, data: ArtistSubmissionRequest) -> ArtistSubmissionResponse:
        if not data.rights_attestation:
            raise HTTPException(status_code=422, detail="Rights attestation required")

        options = await self._options_repository.get_all()
        for i, song in enumerate(data.songs):
            # A third-party host could swap the file after review, so only audio
            # uploaded to our own bucket can ever reach a playlist.
            name = song.audio_url.removeprefix(self._audio_prefix)
            if name == song.audio_url or not _UPLOADED_FILE.fullmatch(name):
                raise HTTPException(
                    status_code=422,
                    detail=f"Song {i + 1}: audio must be uploaded through this form",
                )
            for field in ("genre", "mood"):
                allowed = set(options[field])
                for value in getattr(song, field):
                    if value not in allowed:
                        raise HTTPException(
                            status_code=422,
                            detail=f"Song {i + 1}: invalid {field} value: {value}",
                        )

        document = await self._repository.create(data)
        n = len(data.songs)
        return ArtistSubmissionResponse(
            id=document.id,
            status="pending",
            submitted_at=document.submitted_at,
            message=(
                f"Thanks {data.artist_name} — your {n} song{'s' if n != 1 else ''} "
                f"{'are' if n != 1 else 'is'} in review. Every track is heard by a human. "
                f"We'll reach out at {data.contact_email} if it's a fit."
            ),
        )

    # ------------------------------------------------------------------
    # Admin
    # ------------------------------------------------------------------

    async def list_by_status(self, status: str) -> list[ArtistSubmissionDocument]:
        return await self._repository.list_by_status(status)

    async def review(
        self, id: str, status: str, reviewer_notes: str | None
    ) -> ArtistSubmissionDocument | None:
        return await self._repository.update_review(id, status, reviewer_notes)

    async def add_song_to_channel(
        self, id: str, song_index: int, channel_slug: str
    ) -> tuple[ArtistSubmissionDocument, dict, dict]:
        """Append songs[song_index] to channel_slug's playlist as a TrackItem.

        Returns (submission, updated channel, appended track).

        Flips muxOutdated so the VRChat video is flagged for re-encode (the
        route-layer _OVERLAY_FIELDS flip only covers the admin channel PATCH
        path, so we set it explicitly here).
        """
        submission = await self._repository.get_by_id(id)
        if submission is None:
            raise HTTPException(status_code=404, detail="Submission not found")
        if submission.status != "approved":
            raise HTTPException(
                status_code=409, detail="Submission must be approved before placement"
            )
        if song_index < 0 or song_index >= len(submission.songs):
            raise HTTPException(status_code=404, detail="Song not found")

        channel = await self._channel_service.get_raw_by_slug(channel_slug)
        if channel is None:
            raise HTTPException(status_code=404, detail="Channel not found")

        song = submission.songs[song_index]
        playlist = list(channel.get("playlist") or [])
        audio_url = channel.get("audioUrl")
        # The player falls back to audioUrl only while the playlist is empty, so
        # carry that track over or appending would silently replace it.
        if not playlist and audio_url:
            playlist.append({"url": audio_url, "title": "", "artist": ""})
        if any(t.get("url") == song.audio_url for t in playlist):
            raise HTTPException(status_code=409, detail="Song is already on that channel")
        playlist.append({
            "url": song.audio_url,
            "title": song.title,
            "artist": submission.artist_name,
        })
        patch: dict = {"playlist": playlist, "muxOutdated": True}
        if not audio_url:
            patch["audioUrl"] = song.audio_url
        updated_channel = await self._channel_service.update(channel_slug, patch)
        if updated_channel is None:
            raise HTTPException(status_code=404, detail="Channel not found")

        updated = await self._repository.mark_song_added(id, song_index, channel_slug)
        if updated is None:  # pragma: no cover - defensive; index checked above
            raise HTTPException(status_code=404, detail="Song not found")
        return updated, updated_channel, playlist[-1]
