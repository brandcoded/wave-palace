"""VRChat sign-in, headcounts and status, against a fake VRChat."""

import asyncio

import httpx
import pytest

from app.services.vrchat_service import VRChatService, normalize_world_ids, totp_code

WORLD = "wrld_01234567-89ab-cdef-0123-456789abcdef"


def fake(calls, two_factor=None, login_status=200):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        calls.append(path)
        if path.endswith("/auth/user"):
            body = {"requiresTwoFactorAuth": two_factor} if two_factor else {"id": "usr"}
            return httpx.Response(login_status, json=body)
        if path.endswith("/totp/verify"):
            return httpx.Response(200, json={"verified": True})
        if "/worlds/" in path:
            return httpx.Response(200, json={"name": "Lounge", "occupants": 7})
        return httpx.Response(200, json={"status": {"indicator": "major", "description": "Outage"}})

    return httpx.MockTransport(handler)


def test_totp_matches_rfc_6238():
    assert totp_code("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", now=59) == "287082"


def test_world_ids_accept_links_and_reject_junk():
    link = f"https://vrchat.com/home/world/{WORLD}/info"
    assert normalize_world_ids([link, WORLD, " "]) == [WORLD]
    with pytest.raises(ValueError):
        normalize_world_ids(["my world"])


def test_headcount_is_cached():
    calls: list[str] = []
    service = VRChatService("u", "p", transport=fake(calls))
    asyncio.run(service.refresh([WORLD]))
    asyncio.run(service.refresh([WORLD]))
    assert service.state == "connected"
    assert service.active_world_count([WORLD]) == 1
    assert len(calls) == 2  # one sign-in, one world lookup


def test_authenticator_code_is_sent_when_asked():
    calls: list[str] = []
    service = VRChatService("u", "p", "JBSWY3DPEHPK3PXP", transport=fake(calls, ["totp", "otp"]))
    asyncio.run(service.refresh([WORLD]))
    assert service.state == "connected"
    assert any(c.endswith("/totp/verify") for c in calls)


@pytest.mark.parametrize(
    "kwargs,state",
    [({"two_factor": ["emailOtp"]}, "needs_two_factor"), ({"login_status": 401}, "sign_in_failed")],
)
def test_failed_sign_in_is_not_retried(kwargs, state):
    calls: list[str] = []
    service = VRChatService("u", "p", transport=fake(calls, **kwargs))
    asyncio.run(service.refresh([WORLD]))
    asyncio.run(service.refresh([WORLD]))
    assert service.state == state
    assert len(calls) == 1


def test_nothing_is_sent_without_credentials():
    calls: list[str] = []
    service = VRChatService(None, None, transport=fake(calls))
    asyncio.run(service.refresh([WORLD]))
    assert service.state == "not_configured" and calls == []


def test_platform_status_needs_no_account():
    service = VRChatService(None, None, transport=fake([]))
    assert asyncio.run(service.platform_status())["indicator"] == "major"
