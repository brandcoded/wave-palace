import asyncio
from datetime import datetime, timedelta, timezone

import httpx

from app.services.vrchat_calendar import VRChatCalendar, totp_code

SOURCES = [{"group_id": "grp_a", "label": "BYOB", "sponsored": True}]


def fake(calls, login_status=200):
    now = datetime.now(timezone.utc)

    def row(title, start, end):
        return {"title": title, "startsAt": (now + start).isoformat(), "endsAt": (now + end).isoformat()}

    def handler(request):
        calls.append(request.url.path)
        if request.url.path.endswith("/auth/user"):
            return httpx.Response(login_status, json={"id": "usr"})
        h = timedelta(hours=1)
        return httpx.Response(200, json={"results": [
            row("Later", 5 * h, 6 * h), row("Now", -h, h), row("Over", -3 * h, -2 * h)
        ]})

    return httpx.MockTransport(handler)


def test_totp_matches_rfc_6238():
    assert totp_code("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", now=59) == "287082"


def test_events_split_into_live_and_upcoming_and_are_cached():
    calls: list[str] = []
    calendar = VRChatCalendar("u", "p", transport=fake(calls))
    asyncio.run(calendar.refresh(["grp_a"]))
    asyncio.run(calendar.refresh(["grp_a"]))
    events = calendar.events(SOURCES)
    assert [e["title"] for e in events["live"]] == ["Now"]
    assert [e["title"] for e in events["upcoming"]] == ["Later"]
    assert events["live"][0]["sponsored"] and "group_id" not in events["live"][0]
    assert len(calls) == 2


def test_failed_sign_in_is_not_retried():
    calls: list[str] = []
    calendar = VRChatCalendar("u", "p", transport=fake(calls, login_status=401))
    asyncio.run(calendar.refresh(["grp_a"]))
    asyncio.run(calendar.refresh(["grp_a"]))
    assert calendar.state == "sign_in_failed" and len(calls) == 1


def test_nothing_is_sent_without_credentials():
    calls: list[str] = []
    asyncio.run(VRChatCalendar(None, None, transport=fake(calls)).refresh(["grp_a"]))
    assert calls == []
