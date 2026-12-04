import asyncio
from datetime import datetime, timezone

from app.services import stream_stats
from app.services.stream_stats import SeedStreamStatsRepository, StreamStatsService


def test_players_peak_and_hours(monkeypatch):
    start = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc).timestamp()
    clock = [start]
    monkeypatch.setattr(stream_stats.time, "time", lambda: clock[0])
    service = StreamStatsService(SeedStreamStatsRepository())

    async def run():
        for _ in range(5):  # 3 players for 5 minutes
            await service.record("a", 180)
            clock[0] += 60
        day = datetime.fromtimestamp(start, timezone.utc).date()
        assert await service.players_now() == {"a": 3}
        assert await service.report(day, day) == [
            {"channel_slug": "a", "players_now": 3, "peak_players": 3, "listening_hours": 0.2,
             "seats_taken": 0, "capacity": 0}
        ]
        clock[0] += 600
        assert await service.players_now() == {}

    asyncio.run(run())


def test_report_needs_the_key(client, monkeypatch):
    body = {"channel": "late-night-house", "seconds": 60}
    url = "/api/vrchat/stream-stats"
    monkeypatch.delenv("STATS_KEY", raising=False)
    assert client.post(url, json=body, headers={"x-stats-key": ""}).status_code == 403
    monkeypatch.setenv("STATS_KEY", "k")
    assert client.post(url, json=body, headers={"x-stats-key": "no"}).status_code == 403
    assert client.post(url, json=body, headers={"x-stats-key": "k"}).status_code == 204
    full = {**body, "seats_taken": 42, "capacity": 100}
    assert client.post(url, json=full, headers={"x-stats-key": "k"}).status_code == 204
    channel = client.get("/api/channels/late-night-house").json()
    assert (channel["seats_taken"], channel["seat_capacity"]) == (42, 100)
    bad = {"channel": "nope", "seconds": 60}
    assert client.post(url, json=bad, headers={"x-stats-key": "k"}).status_code == 404
