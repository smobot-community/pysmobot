"""Async client for the Smobot's local, unauthenticated LAN API.

Only two endpoints exist in the device's own web UI, and this client only ever calls
those two - see notes/api.md and CLAUDE.md in the main repo. In particular it never
touches `/update` or `/wifi`, and the only write it can send is the set point.
"""

from __future__ import annotations

import json
from types import TracebackType

import aiohttp

from .exceptions import SmobotConnectionError, SmobotResponseError
from .models import SmobotStatus

_DEFAULT_TIMEOUT = 6.0
_DEFAULT_MIN_F = 150
_DEFAULT_MAX_F = 600
_SETPOINT_STEP = 5


class SmobotClient:
    """Client for one Smobot controller on the local network.

    If `session` is omitted, the client creates and owns its own `aiohttp.ClientSession`;
    use it as an async context manager (`async with SmobotClient(host) as client:`) so
    that session gets closed. If you pass a `session`, you own it and are responsible for
    closing it.
    """

    def __init__(
        self,
        host: str,
        session: aiohttp.ClientSession | None = None,
        timeout: float = _DEFAULT_TIMEOUT,
    ) -> None:
        self._host = host
        self._timeout = aiohttp.ClientTimeout(total=timeout)
        self._external_session = session
        self._owned_session: aiohttp.ClientSession | None = None

    def _base_url(self) -> str:
        return f"http://{self._host}"

    def _session(self) -> aiohttp.ClientSession:
        if self._external_session is not None:
            return self._external_session
        if self._owned_session is None:
            self._owned_session = aiohttp.ClientSession()
        return self._owned_session

    async def close(self) -> None:
        """Close the session this client created, if any. No-op if you passed your own."""
        if self._owned_session is not None:
            await self._owned_session.close()
            self._owned_session = None

    async def __aenter__(self) -> SmobotClient:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()

    async def get_status(self) -> SmobotStatus:
        """Fetch the current status: `GET /ajax/smobot`."""
        url = f"{self._base_url()}/ajax/smobot"
        try:
            async with self._session().get(url, timeout=self._timeout) as resp:
                body = await resp.text()
                status = resp.status
        except TimeoutError as exc:
            raise SmobotConnectionError(f"timed out reaching {self._host}") from exc
        except aiohttp.ClientError as exc:
            raise SmobotConnectionError(f"could not reach {self._host}: {exc}") from exc

        if status != 200:
            raise SmobotResponseError(f"GET /ajax/smobot returned HTTP {status}")

        try:
            data = json.loads(body)
        except json.JSONDecodeError as exc:
            raise SmobotResponseError(f"GET /ajax/smobot returned invalid JSON: {exc}") from exc

        return SmobotStatus.from_json(data)

    async def set_setpoint(
        self,
        value: int,
        *,
        min_f: int = _DEFAULT_MIN_F,
        max_f: int = _DEFAULT_MAX_F,
    ) -> None:
        """Set the grill set point: `POST /ajax/setgrillset`, form-encoded `setpoint=<int>`.

        This is the only write pysmobot ever sends, and it is never sent automatically -
        callers decide when to call this. `value` is rejected (raises `ValueError`) if it
        falls outside `[min_f, max_f]` or isn't a multiple of 5 (the device UI's own step);
        it is never silently clamped. The device confirms the write with a bare `OK` body;
        anything else raises `SmobotResponseError` rather than assuming it took.
        """
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"setpoint must be an int, got {value!r}")
        if not (min_f <= value <= max_f):
            raise ValueError(f"setpoint {value} is outside the allowed range [{min_f}, {max_f}]")
        if value % _SETPOINT_STEP != 0:
            raise ValueError(f"setpoint {value} is not a multiple of {_SETPOINT_STEP}")

        url = f"{self._base_url()}/ajax/setgrillset"
        try:
            async with self._session().post(
                url, data={"setpoint": str(value)}, timeout=self._timeout
            ) as resp:
                body = await resp.text()
                status = resp.status
        except TimeoutError as exc:
            raise SmobotConnectionError(f"timed out reaching {self._host}") from exc
        except aiohttp.ClientError as exc:
            raise SmobotConnectionError(f"could not reach {self._host}: {exc}") from exc

        if status != 200:
            raise SmobotResponseError(f"POST /ajax/setgrillset returned HTTP {status}")
        if body.strip() != "OK":
            raise SmobotResponseError(f"POST /ajax/setgrillset returned unexpected body {body!r}")
