"""Repository layer for artist song submissions."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import datetime
from uuid import uuid4

from app.core.config import Settings
from app.models.artist_submission import ArtistSubmissionDocument
from app.schemas.artist_submission import ArtistSubmissionRequest

logger = logging.getLogger("wavepalace.artist_submissions")


class ArtistSubmissionRepository(ABC):
    @abstractmethod
    async def create(self, submission: ArtistSubmissionRequest) -> ArtistSubmissionDocument:
        """Persist a submission and return the stored document."""

    @abstractmethod
    async def list_by_status(self, status: str) -> list[ArtistSubmissionDocument]:
        """Return submissions filtered by status, newest first."""

    @abstractmethod
    async def get_by_id(self, id: str) -> ArtistSubmissionDocument | None:
        """Return one submission by id, or None."""

    @abstractmethod
    async def update_review(
        self, id: str, status: str, reviewer_notes: str | None
    ) -> ArtistSubmissionDocument | None:
        """Set status + reviewed_at + reviewer_notes. Returns updated doc or None."""

    @abstractmethod
    async def mark_song_added(
        self, id: str, song_index: int, channel_slug: str
    ) -> ArtistSubmissionDocument | None:
        """Record that songs[song_index] was placed on channel_slug."""


def _new_document(submission: ArtistSubmissionRequest) -> ArtistSubmissionDocument:
    return ArtistSubmissionDocument(
        id=str(uuid4()),
        **submission.model_dump(mode="json"),
        status="pending",
        submitted_at=datetime.utcnow(),
    )


class SeedArtistSubmissionRepository(ArtistSubmissionRepository):
    def __init__(self) -> None:
        self._submissions: list[ArtistSubmissionDocument] = []

    async def create(self, submission: ArtistSubmissionRequest) -> ArtistSubmissionDocument:
        document = _new_document(submission)
        self._submissions.append(document)
        return document

    async def list_by_status(self, status: str) -> list[ArtistSubmissionDocument]:
        return sorted(
            [s for s in self._submissions if s.status == status],
            key=lambda s: s.submitted_at,
            reverse=True,
        )

    async def get_by_id(self, id: str) -> ArtistSubmissionDocument | None:
        return next((s for s in self._submissions if s.id == id), None)

    async def update_review(
        self, id: str, status: str, reviewer_notes: str | None
    ) -> ArtistSubmissionDocument | None:
        for i, s in enumerate(self._submissions):
            if s.id == id:
                updated = s.model_copy(
                    update={
                        "status": status,
                        "reviewed_at": datetime.utcnow(),
                        "reviewer_notes": reviewer_notes,
                    }
                )
                self._submissions[i] = updated
                return updated
        return None

    async def mark_song_added(
        self, id: str, song_index: int, channel_slug: str
    ) -> ArtistSubmissionDocument | None:
        for i, s in enumerate(self._submissions):
            if s.id == id:
                if song_index < 0 or song_index >= len(s.songs):
                    return None
                songs = list(s.songs)
                songs[song_index] = songs[song_index].model_copy(
                    update={"added_to_channel": channel_slug, "added_at": datetime.utcnow()}
                )
                updated = s.model_copy(update={"songs": songs})
                self._submissions[i] = updated
                return updated
        return None


class MongoArtistSubmissionRepository(ArtistSubmissionRepository):
    def __init__(self, uri: str, database: str) -> None:
        from pymongo import AsyncMongoClient  # type: ignore

        self._client = AsyncMongoClient(uri)
        self._collection = self._client[database]["artist_submissions"]

    async def create(self, submission: ArtistSubmissionRequest) -> ArtistSubmissionDocument:
        document = _new_document(submission)
        await self._collection.insert_one(document.model_dump(mode="json"))
        return document

    async def list_by_status(self, status: str) -> list[ArtistSubmissionDocument]:
        cursor = self._collection.find({"status": status}, {"_id": 0}).sort("submitted_at", -1)
        return [ArtistSubmissionDocument.model_validate(doc) async for doc in cursor]

    async def get_by_id(self, id: str) -> ArtistSubmissionDocument | None:
        doc = await self._collection.find_one({"id": id}, {"_id": 0})
        return ArtistSubmissionDocument.model_validate(doc) if doc else None

    async def update_review(
        self, id: str, status: str, reviewer_notes: str | None
    ) -> ArtistSubmissionDocument | None:
        doc = await self._collection.find_one_and_update(
            {"id": id},
            {"$set": {
                "status": status,
                "reviewed_at": datetime.utcnow(),
                "reviewer_notes": reviewer_notes,
            }},
            return_document=True,
            projection={"_id": 0},
        )
        return ArtistSubmissionDocument.model_validate(doc) if doc else None

    async def mark_song_added(
        self, id: str, song_index: int, channel_slug: str
    ) -> ArtistSubmissionDocument | None:
        doc = await self._collection.find_one_and_update(
            {"id": id, f"songs.{song_index}": {"$exists": True}},
            {"$set": {
                f"songs.{song_index}.added_to_channel": channel_slug,
                f"songs.{song_index}.added_at": datetime.utcnow(),
            }},
            return_document=True,
            projection={"_id": 0},
        )
        return ArtistSubmissionDocument.model_validate(doc) if doc else None


def build_artist_submission_repository(settings: Settings) -> ArtistSubmissionRepository:
    if settings.use_seed_mode:
        return SeedArtistSubmissionRepository()

    try:
        return MongoArtistSubmissionRepository(settings.mongodb_uri, settings.mongodb_database)
    except Exception:  # pragma: no cover - defensive fallback
        logger.exception("Mongo artist submissions connection failed; using in-memory store.")
        return SeedArtistSubmissionRepository()
