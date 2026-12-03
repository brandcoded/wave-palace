"""VRChat world headcounts and platform status.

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
import re
import struct
import time
from urllib.parse import quote

import httpx

logger = logging.getLogger("wavepalace.vrchat")

API = "https://api.vrchat.cloud/api/1"
STATUS_URL = "https://status.vrchat.com/api/v2/status.json"
USER_AGENT = "WavePalace/1.0 https://wavepalace.live"
CACHE_SECONDS = 300
LOGIN_BACKOFF_SECONDS = 3600
MAX_WORLDS_PER_CHANNEL = 5
_WORLD_ID = re.compile(r"wrld_[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")


def normalize_world_ids(values: list[str]) -> list[str]:
    """Accept world IDs or pasted world page links; raise ValueError otherwise."""
    result: list[str] = []
    for value in values:
        if not value.strip():
            continue
        match = _WORLD_ID.search(value)
        if not match:
            raise ValueError(f"Not a VRChat world ID or link: {value.strip()[:80]}")
        if match.group(0) not in result:
            result.append(match.group(0))
    if len(result) > MAX_WORLDS_PER_CHANNEL:
        raise ValueError(f"A channel can list at most {MAX_WORLDS_PER_CHANNEL} worlds")
    return result


def totp_code(secret: str, now: float | None = None) -> str:
    """RFC 6238 code from a base32 authenticator setup key."""
    clean = secret.replace(" ", "").upper()
    key = base64.b32decode(clean + "=" * (-len(clean) % 8))
    counter = struct.pack(">Q", int((time.time() if now is None else now) // 30))
    digest = hmac.new(key, counter, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{number % 1_000_000:06d}"


class VRChatService:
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
        self._worlds: dict[str, dict] = {}  # id -> {name, occupants, at}
        self._platform: dict = {"indicator": "unknown", "description": "", "at": 0.0}
        self._lock = asyncio.Lock()
        self._tasks: set[asyncio.Task] = set()
        # not_configured | not_checked | connected | needs_two_factor | sign_in_failed | unavailable
        self.state = "not_checked" if self.configured else "not_configured"

    @classmethod
    def from_env(cls) -> "VRChatService":
        return cls(
            os.getenv("VRCHAT_USERNAME") or None,
            os.getenv("VRCHAT_PASSWORD") or None,
            os.getenv("VRCHAT_TOTP_SECRET") or None,
        )

    @property
    def configured(self) -> bool:
        return bool(self._username and self._password)

    # -- reads (never wait on VRChat) -----------------------------------

    def cached_world(self, world_id: str) -> dict | None:
        return self._worlds.get(world_id)

    def active_world_count(self, world_ids: list[str]) -> int:
        """Listed worlds that currently have someone in them."""
        fresh_after = time.time() - CACHE_SECONDS * 3
        return sum(
            1
            for w in world_ids
            if (c := self._worlds.get(w)) and c["occupants"] > 0 and c["at"] > fresh_after
        )

    def refresh_soon(self, world_ids: list[str]) -> None:
        """Refresh stale entries in the background."""
        if self.configured and self._stale(world_ids) and not self._lock.locked():
            task = asyncio.create_task(self.refresh(world_ids))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

    def _stale(self, world_ids: list[str]) -> list[str]:
        cutoff = time.time() - CACHE_SECONDS
        return [w for w in world_ids if self._worlds.get(w, {}).get("at", 0) < cutoff]

    # -- network ---------------------------------------------------------

    async def refresh(self, world_ids: list[str]) -> None:
        if not self.configured:
            return
        async with self._lock:
            try:
                if not await self._sign_in():
                    return
                for world_id in self._stale(world_ids):
                    res = await self._client.get(f"{API}/worlds/{world_id}")
                    if res.status_code == 401:
                        self._signed_in = False  # session expired; sign in next time
                        return
                    if res.status_code == 429:
                        self._retry_after = time.time() + CACHE_SECONDS
                        return
                    body = res.json() if res.status_code == 200 else {}
                    self._worlds[world_id] = {
                        "name": body.get("name") or "World not found",
                        "occupants": int(body.get("occupants") or 0),
                        "at": time.time(),
                    }
            except (httpx.HTTPError, ValueError):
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

    async def platform_status(self) -> dict:
        """VRChat's public status page (no account needed)."""
        if time.time() - self._platform["at"] > CACHE_SECONDS:
            try:
                res = await self._client.get(STATUS_URL)
                res.raise_for_status()
                status = res.json()["status"]
                self._platform = {
                    "indicator": status["indicator"],
                    "description": status["description"],
                    "at": time.time(),
                }
            except (httpx.HTTPError, ValueError, KeyError):
                self._platform = {"indicator": "unknown", "description": "", "at": time.time()}
        return {k: self._platform[k] for k in ("indicator", "description")}
