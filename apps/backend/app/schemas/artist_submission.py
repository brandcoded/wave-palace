"""Pydantic schemas for artist song submissions (public form + admin review)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, HttpUrl, field_validator


class ArtistSongInput(BaseModel):
    """One song in a submission. audio_url must be an MP3 already uploaded via
    POST /api/artist-submissions/upload-audio (enforced by the service)."""

    audio_url: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1, max_length=200)
    genre: list[str] = Field(..., min_length=1)
    mood: list[str] = Field(default_factory=list)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("audio_url")
    @classmethod
    def _must_be_https_mp3(cls, v: str) -> str:
        if not v.startswith("https://"):
            raise ValueError("audio_url must be an https URL")
        if not v.split("?")[0].lower().endswith(".mp3"):
            raise ValueError("audio_url must point to an MP3 file")
        return v


class ArtistSubmissionRequest(BaseModel):
    artist_name: str = Field(..., min_length=1, max_length=120)
    contact_email: EmailStr
    # Attribution-only links (Spotify/SoundCloud/Instagram…) — never playback sources.
    artist_links: list[HttpUrl] = Field(default_factory=list, max_length=5)
    songs: list[ArtistSongInput] = Field(..., min_length=1, max_length=10)
    rights_attestation: bool


class ArtistSubmissionResponse(BaseModel):
    id: str
    status: Literal["pending"]
    submitted_at: datetime
    message: str


class AudioUploadResponse(BaseModel):
    url: str


class AddToChannelRequest(BaseModel):
    channel_slug: str = Field(..., min_length=1)
