"""MongoDB document model for artist song submissions.

Distinct from SubmissionDocument (Slice 2 channel proposals): artists submit
individual songs for placement on existing channels. Audio is uploaded to R2
at submission time so an approved song can be appended to a channel playlist
without any manual copy/paste or re-upload.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class ArtistSongDocument(BaseModel):
    audio_url: str
    title: str
    genre: list[str]
    mood: list[str] = []
    note: str | None = None
    # Set when a reviewer places the song on a channel playlist.
    added_to_channel: str | None = None
    added_at: datetime | None = None


class ArtistSubmissionDocument(BaseModel):
    id: str
    artist_name: str
    contact_email: str
    artist_links: list[str] = []
    songs: list[ArtistSongDocument]
    rights_attestation: bool
    status: str = "pending"
    submitted_at: datetime
    reviewed_at: datetime | None = None
    reviewer_notes: str | None = None

    model_config = {"populate_by_name": True}
