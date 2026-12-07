"""Upcoming and live events from VRChat group calendars.

Uses VRChat's unofficial API with the operator's own account, so it is built to
be gentle: nothing runs on a timer, results are cached, and a failed sign-in is
not retried for an hour. Does nothing unless VRCHAT_USERNAME and
VRCHAT_PASSWORD are set. Credentials, cookies and codes are never logged.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import logging
import os
import struct
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import httpx

logger = logging.getLogger("wavepalace.vrchat")

API = "https://api.vrchat.cloud/api/1"
USER_AGENT = "WavePalace/1.0 https://wavepalace.live"
CACHE_SECONDS = 900
LOGIN_BACKOFF_SECONDS = 3600
MAX_UPCOMING = 5
MAX_PAGES = 10


def totp_code(secret: str, now: float | None = None) -> str:
    """RFC 6238 code from a base32 authenticator setup key."""
    clean = secret.replace(" ", "").upper()
    key = base64.b32decode(clean + "=" * (-len(clean) % 8))
    counter = struct.pack(">Q", int((time.time() if now is None else now) // 30))
    digest = hmac.new(key, counter, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{number % 1_000_000:06d}"


def _when(value: object) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


class VRChatCalendar:
    def __init__(
        self,
        username: str | None,
        password: str | None,
        totp_secret: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._username = username
        self._password = password
        self._totp_secret = totp_secret
        self._client = httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT}, timeout=10, transport=transport
        )
        self._signed_in = False
        self._retry_after = 0.0
        self._groups: dict[str, tuple[float, list[dict]]] = {}  # id -> (fetched, events)
        self._lock = asyncio.Lock()
        self._tasks: set[asyncio.Task] = set()
        # not_configured | not_checked | connected | needs_two_factor | sign_in_failed | unavailable
        self.state = "not_checked" if self.configured else "not_configured"

    @classmethod
    def from_env(cls) -> "VRChatCalendar":
        return cls(
            os.getenv("VRCHAT_USERNAME") or None,
            os.getenv("VRCHAT_PASSWORD") or None,
            os.getenv("VRCHAT_TOTP_SECRET") or None,
        )

    @property
    def configured(self) -> bool:
        return bool(self._username and self._password)

    def _stale(self, group_ids: list[str]) -> list[str]:
        cutoff = time.time() - CACHE_SECONDS
        return [g for g in group_ids if self._groups.get(g, (0, []))[0] < cutoff]

    def refresh_soon(self, group_ids: list[str]) -> None:
        if self.configured and self._stale(group_ids) and not self._lock.locked():
            task = asyncio.create_task(self.refresh(group_ids))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

    def has_data(self, group_ids: list[str]) -> bool:
        return all(g in self._groups for g in group_ids)

    def events(self, sources: list[dict], now: datetime | None = None, limit: int | None = MAX_UPCOMING) -> dict:
        """Cached events as {live, upcoming}; ties keep the channel's source order."""
        now = now or datetime.now(timezone.utc)
        live: list[dict] = []
        upcoming: list[dict] = []
        for source in sources:
            for event in self._groups.get(source["group_id"], (0, []))[1]:
                if event["ends_at"] <= now:
                    continue
                item = {**event, "group": source.get("label") or "", "sponsored": bool(source.get("sponsored")),
                        "platform": source.get("platform") or "VRChat"}
                (live if event["starts_at"] <= now else upcoming).append(item)
        order = lambda e: e["starts_at"]
        return {"live": sorted(live, key=order), "upcoming": sorted(upcoming, key=order)[:limit]}

    async def refresh(self, group_ids: list[str]) -> None:
        if not self.configured:
            return
        async with self._lock:
            try:
                if not await self._sign_in():
                    return
                for group_id in self._stale(group_ids):
                    # A bare request returned one event of two with hasNext set, so ask from
                    # today and follow the pages.
                    rows: list[dict] = []
                    status = 200
                    today = datetime.now(timezone.utc).strftime("%Y-%m-%dT00:00:00Z")
                    for page in range(MAX_PAGES):
                        res = await self._client.get(
                            f"{API}/calendar/{group_id}", params={"n": 60, "offset": len(rows), "date": today}
                        )
                        status = res.status_code
                        if status != 200:
                            break
                        body = res.json()
                        batch = (body.get("results") if isinstance(body, dict) else body) or []
                        rows += batch
                        if not batch or not (isinstance(body, dict) and body.get("hasNext")):
                            break
                    if status == 401:
                        self._signed_in = False
                        return
                    if status == 429:
                        self._retry_after = time.time() + CACHE_SECONDS
                        return
                    if status not in (200, 403, 404):
                        logger.warning("VRChat calendar %s answered %s", group_id, status)
                        continue  # a VRChat outage must not read as "no events"
                    if status != 200:
                        rows = []
                    events = []
                    for row in rows or []:
                        start, end = _when(row.get("startsAt")), _when(row.get("endsAt"))
                        if start and not end:
                            end = start + timedelta(hours=2)  # no end time given
                        if start and end and row.get("title") and not row.get("deletedAt"):
                            events.append({"title": str(row["title"])[:120], "starts_at": start, "ends_at": end})
                        else:
                            logger.info("VRChat calendar %s skipped a row: keys=%s", group_id, sorted(row)[:20])
                    logger.info("VRChat calendar %s: %d rows, %d events", group_id, len(rows or []), len(events))
                    self._groups[group_id] = (time.time(), events)
            except (httpx.HTTPError, ValueError, AttributeError):
                self.state = "unavailable"
                self._retry_after = time.time() + CACHE_SECONDS

    async def _sign_in(self) -> bool:
        if time.time() < self._retry_after:
            return False
        if self._signed_in:
            return True
        token = base64.b64encode(
            f"{quote(self._username or '', safe='')}:{quote(self._password or '', safe='')}".encode()
        ).decode()
        res = await self._client.get(f"{API}/auth/user", headers={"Authorization": f"Basic {token}"})
        if res.status_code != 200:
            return self._fail("sign_in_failed")
        methods = [m.lower() for m in res.json().get("requiresTwoFactorAuth") or []]
        if methods:
            if "totp" not in methods or not self._totp_secret:
                return self._fail("needs_two_factor")
            verify = await self._client.post(
                f"{API}/auth/twofactorauth/totp/verify", json={"code": totp_code(self._totp_secret)}
            )
            if verify.status_code != 200 or not verify.json().get("verified"):
                return self._fail("needs_two_factor")
        self._signed_in = True
        self.state = "connected"
        return True

    def _fail(self, state: str) -> bool:
        self.state = state
        self._retry_after = time.time() + LOGIN_BACKOFF_SECONDS
        logger.warning("VRChat sign-in did not complete: %s", state)
        return False
