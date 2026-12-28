"""The SuperMealPlanner API calls the kitchen makes."""

from __future__ import annotations

import asyncio
import time
from typing import Any
from urllib.parse import quote

import aiohttp

WAIT = 25  # what one GET /chef/{id} holds at most on the server
TIMEOUT = aiohttp.ClientTimeout(total=20, connect=10)
CHEF_TIMEOUT = aiohttp.ClientTimeout(total=WAIT + 15, connect=10)


class ApiError(Exception):
    """The server could not be reached, or refused. `status` is None when it did not answer."""

    def __init__(self, status: int | None, message: str) -> None:
        """Keep the HTTP status next to the message."""
        super().__init__(message)
        self.status = status


class Slow(Exception):
    """The chef had no answer within the time we wait."""


async def _call(
    session: aiohttp.ClientSession,
    method: str,
    url: str,
    limit: aiohttp.ClientTimeout = TIMEOUT,
    **kwargs: Any,
) -> dict[str, Any]:
    """One request, answered as a JSON object or an ApiError."""
    try:
        async with session.request(method, url, timeout=limit, **kwargs) as resp:
            if resp.status >= 400:
                raise ApiError(resp.status, f"the server answered {resp.status}")
            body = await resp.json()
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise ApiError(None, type(err).__name__) from err
    if not isinstance(body, dict):
        raise ApiError(None, "the server did not answer with a JSON object")
    return body


async def pair(session: aiohttp.ClientSession, url: str, code: str) -> dict[str, Any]:
    """Swap a six-digit code from the bot's /pair for a device token."""
    return await _call(
        session,
        "POST",
        f"{url}/api/v1/pair",
        json={"code": code, "device": "Home Assistant Kitchen"},
    )


class Client:
    """The API as one paired device."""

    def __init__(self, session: aiohttp.ClientSession, url: str, token: str) -> None:
        """Remember where the server is and who we are."""
        self._session = session
        self._base = f"{url.rstrip('/')}/api/v1"
        self._headers = {"Authorization": f"Bearer {token}"}

    async def _get(self, path: str, **params: str) -> dict[str, Any]:
        return await _call(
            self._session, "GET", f"{self._base}/{path}", params=params, headers=self._headers
        )

    async def meta(self) -> dict[str, Any]:
        """The household's language, timezone and people."""
        return await self._get("meta")

    async def day(self, date: str) -> dict[str, Any]:
        """Every meal of a day with everyone's plates."""
        return await self._get("day", d=date)

    async def tasks(self, date: str) -> dict[str, Any]:
        """The tasks of the week a day is in."""
        return await self._get("tasks", d=date)

    async def recipe(self, recipe: str, date: str) -> dict[str, Any]:
        """A whole recipe, sized for who eats it that day."""
        return await self._get(f"recipe/{quote(recipe, safe='')}", d=date)

    async def ask(self, text: str, budget: float) -> tuple[bool, str]:
        """Say `text` to the chef, waiting `budget` seconds at most: (answered, what to say)."""
        deadline = time.monotonic() + budget
        try:
            async with asyncio.timeout(budget):
                turn = await _call(
                    self._session,
                    "POST",
                    f"{self._base}/chef",
                    json={"text": text},
                    headers=self._headers,
                )
                while turn.get("state") == "thinking":
                    left = deadline - time.monotonic()
                    turn = await _call(
                        self._session,
                        "GET",
                        f"{self._base}/chef/{quote(str(turn.get('id')), safe='')}",
                        limit=CHEF_TIMEOUT,
                        params={"wait": str(int(min(WAIT, max(1, left))))},
                        headers=self._headers,
                    )
        except TimeoutError as err:
            raise Slow from err
        return turn.get("state") == "done", str(turn.get("text") or "").strip()
