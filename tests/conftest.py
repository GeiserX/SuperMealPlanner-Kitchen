"""A fake SuperMealPlanner on a real local port, and the integration paired with it.

Alex and Sam are invented. The JSON has the shape of supermealplanner/api.py.
"""

import asyncio
import copy
from collections.abc import AsyncGenerator
from typing import Any

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.supermealplanner_kitchen.const import DOMAIN

TOKEN = "kitchen-token-that-must-stay-here"
AGENT = "conversation.supermealplanner_kitchen"
HOURS = {
    "breakfast": ("00:00", "12:00"),
    "lunch": ("12:00", "16:00"),
    "side": ("12:00", "16:00"),
    "snack": ("16:00", "19:00"),
    "dinner": ("19:00", "24:00"),
}
RECIPES = {
    "porridge": ("Porridge with berries", ["Heat the milk.", "Add the oats."]),
    "lentils": ("Lentil stew", ["Chop the onion.", "Simmer for 40 minutes."]),
    "green-salad": ("Green salad", []),
    "hake-bake": ("Baked hake", ["Heat the oven.", "Slice the potatoes.", "Bake it all."]),
    "tomato-soup": ("Tomato soup", ["Blend the tomatoes."]),
}


def brief(rid: str) -> dict[str, Any]:
    return {
        "id": rid,
        "name": RECIPES[rid][0],
        "kind": "quick",
        "minutes": 30,
        "tags": [],
        "protein": "mixed",
        "video": None,
    }


def plate(rid: str, *lines: str) -> dict[str, Any]:
    return {
        "recipe": brief(rid),
        "factor": 1.0,
        "lines": list(lines),
        "kcal": 520,
        "protein_g": 31.5,
    }


def meal(name: str, *rids: str, away: dict[str, str] | None = None, nobody: bool = False) -> dict:
    eating = [p for p in ("alex", "sam") if (away or {}).get(p) != "out"]
    return {
        "meal": name,
        "hours": dict(zip(("from", "until"), HOURS[name], strict=True)),
        "open": False,
        **({"away": away} if away else {}),
        **({"nobody": True} if nobody else {}),
        "dishes": [
            {
                "recipe": brief(rid),
                "plates": [
                    {"person": p, "name": p.title(), **plate(rid, f"{rid} 200 g")} for p in eating
                ],
                "total": {**plate(rid, f"{rid} 400 g"), "factor": float(len(eating))},
            }
            for rid in rids
        ],
    }


class FakeServer:
    """What the tests turn on and off."""

    def __init__(self) -> None:
        self.url = ""
        self.token = TOKEN
        self.codes = {"418203": TOKEN}
        self.locale = "en"
        self.down = False
        self.meals = [
            meal("breakfast", "porridge"),
            meal("lunch", "lentils"),
            meal("side", "green-salad"),
            meal("dinner", "hake-bake", "tomato-soup"),
        ]
        self.tasks: dict[str, list[dict[str, Any]]] = {}
        self.asked: list[str] = []
        self.answers: dict[str, asyncio.Future[tuple[str, str]]] = {}
        self.auto: tuple[str, str] | None = ("done", "Sure.")  # None: a test answers by hand
        self.hold_recipe: dict[str, asyncio.Event] = {}
        self.requests: list[str] = []

    def app(self) -> web.Application:
        app = web.Application(middlewares=[self._door])
        app.router.add_post("/api/v1/pair", self._pair)
        app.router.add_get("/api/v1/meta", self._meta)
        app.router.add_get("/api/v1/day", self._day)
        app.router.add_get("/api/v1/tasks", self._tasks)
        app.router.add_get("/api/v1/recipe/{rid}", self._recipe)
        app.router.add_post("/api/v1/chef", self._say)
        app.router.add_get("/api/v1/chef/{sid}", self._answer)
        return app

    @web.middleware
    async def _door(self, request: web.Request, handler: Any) -> web.StreamResponse:
        self.requests.append(request.path)
        if self.down:
            request.transport.close()
            raise web.HTTPServiceUnavailable
        paired = request.headers.get("Authorization") == f"Bearer {self.token}"
        if not paired and not request.path.endswith("/pair"):
            return web.json_response({"detail": "pair this device first"}, status=401)
        return await handler(request)

    async def _pair(self, request: web.Request) -> web.Response:
        code = (await request.json())["code"].replace(" ", "").replace("-", "")
        if code == "000000":
            return web.json_response({"detail": "too many"}, status=429)
        if (token := self.codes.pop(code, None)) is None:
            return web.json_response({"detail": "wrong"}, status=401)
        self.token = token
        return web.json_response(
            {
                "token": token,
                "device_id": 3,
                "device": "Home Assistant Kitchen",
                "person": "alex",
                "person_name": "Alex",
                "household": "The Example Household",
            }
        )

    async def _meta(self, request: web.Request) -> web.Response:
        return web.json_response(
            {"household": "The Example Household", "timezone": "Europe/Madrid"}
            | {"locale": self.locale, "api": 1}
        )

    async def _day(self, request: web.Request) -> web.Response:
        return web.json_response({"day": request.query["d"], "meals": copy.deepcopy(self.meals)})

    async def _tasks(self, request: web.Request) -> web.Response:
        days = [{"day": day, "tasks": tasks} for day, tasks in self.tasks.items()]
        return web.json_response({"monday": "2026-01-12", "days": days})

    async def _recipe(self, request: web.Request) -> web.Response:
        rid = request.match_info["rid"]
        if rid in self.hold_recipe:
            await self.hold_recipe[rid].wait()
        if rid not in RECIPES:
            return web.json_response({"detail": "no such recipe"}, status=404)
        name, steps = RECIPES[rid]
        return web.json_response(
            {
                "recipe": {"id": rid, "name": name, "steps": steps},
                "plate": None,
                "plates": [],
                "total": plate(rid, f"{name} 400 g (≈ 2 pieces)", "Salt 2 g"),
            }
        )

    async def _say(self, request: web.Request) -> web.Response:
        text = (await request.json())["text"]
        self.asked.append(text)
        sid = str(len(self.asked))
        self.answers[text] = self.answers[sid] = asyncio.get_running_loop().create_future()
        if self.auto:
            self.answers[sid].set_result(self.auto)
        return web.json_response({"id": sid, "state": "thinking"}, status=202)

    async def _answer(self, request: web.Request) -> web.Response:
        sid = request.match_info["sid"]
        done, _ = await asyncio.wait([self.answers[sid]], timeout=float(request.query["wait"]))
        if not done:
            return web.json_response({"id": sid, "state": "thinking"})
        state, text = self.answers[sid].result()
        return web.json_response({"id": sid, "state": state, "text": text})


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations: None) -> None:
    """Let Home Assistant load custom_components/."""


@pytest.fixture(autouse=True)
def evening(freezer: Any) -> Any:
    """Half past seven in the evening in Madrid: dinner."""
    freezer.move_to("2026-01-14T18:30:00+00:00")
    return freezer


@pytest.fixture
async def server(hass: HomeAssistant, socket_enabled: None) -> AsyncGenerator[FakeServer]:
    assert await async_setup_component(hass, "homeassistant", {})
    fake = FakeServer()
    fake.tasks = {
        "2026-01-13": [task("20:00", "Yesterday's task")],
        "2026-01-14": [task("20:00", "Take the chicken out of the freezer")],
    }
    running = TestServer(fake.app())
    await running.start_server()
    fake.url = str(running.make_url("")).rstrip("/")
    yield fake
    for answer in fake.answers.values():
        answer.cancel()
    await running.close()


def task(at: str, text: str) -> dict[str, Any]:
    return {
        "key": f"thaw:{at}",
        "at": at,
        "kind": "thaw",
        "source": "auto",
        "text": text,
        "recipe": None,
        "eat": None,
    }


@pytest.fixture
async def entry(hass: HomeAssistant, server: FakeServer) -> MockConfigEntry:
    """Set the integration up, paired."""
    config_entry = MockConfigEntry(
        domain=DOMAIN, title="Kitchen", data={CONF_URL: server.url, CONF_TOKEN: TOKEN}
    )
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


@pytest.fixture
def kitchen(entry: MockConfigEntry) -> Any:
    return entry.runtime_data
