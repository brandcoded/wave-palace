import asyncio
from datetime import datetime

from fastapi.testclient import TestClient

from app.main import app
from app.repositories.submission_options_repository import SeedSubmissionOptionsRepository
from app.services import next_event
from app.services.next_event import DEFAULT_SETTINGS, ZONE, is_due, next_run


def at(month, day, hour, minute=0, year=2027):
    return datetime(year, month, day, hour, minute, tzinfo=ZONE)


def test_default_stays_paused_until_january():
    december = at(12, 20, 18, 5, year=2026)
    assert not is_due(DEFAULT_SETTINGS, december)
    assert next_run(DEFAULT_SETTINGS, december) == at(1, 1, 12)
    assert not is_due(DEFAULT_SETTINGS, at(1, 1, 0, 5))  # last year's evening slot
    assert is_due(DEFAULT_SETTINGS, at(1, 1, 12, 1))


def test_each_time_runs_once_and_off_never_runs():
    settings = {**DEFAULT_SETTINGS, "lastRunAt": at(2, 1, 12, 1).isoformat()}
    assert not is_due(settings, at(2, 1, 17, 59))
    assert is_due(settings, at(2, 1, 18, 0))
    assert not is_due({**settings, "enabled": False}, at(2, 1, 18, 0))
    assert next_run({**settings, "enabled": False}, at(2, 1, 9)) is None


def test_saved_edits_build_only_when_asked():
    class Repo:
        async def list_channels(self):
            return [{"slug": "a", "isPublished": True, "muxLastAt": "x", "muxOutdated": True}]

    async def rebuild(slug):
        return True

    def run(include):
        return asyncio.run(next_event.rebuild_changed(Repo(), None, rebuild, include))

    assert run(False) == [] and run(True) == ["a"]
    store = SeedSubmissionOptionsRepository()
    asyncio.run(store.update_build_settings({"pausedUntil": "", "includeEdits": True}))
    now = at(2, 1, 18, 1)
    assert asyncio.run(next_event.run_once(Repo(), None, rebuild, store, now)) == ["a"]
    assert asyncio.run(next_event.run_once(Repo(), None, rebuild, store, now)) == []


def test_settings_need_an_admin():
    client = TestClient(app)
    assert client.get("/api/admin/video-builds").status_code == 401
