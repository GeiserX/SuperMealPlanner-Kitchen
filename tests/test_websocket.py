"""The panel's two commands, as docs/how-it-works.md writes them."""

import asyncio
import json
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import DATA_DISPATCHER
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator, WebSocketGenerator

from custom_components.supermealplanner_kitchen.const import DOMAIN, signal_state

from .conftest import TOKEN, FakeServer


class Panel:
    """A browser: every raw message it gets is kept, to look for the token."""

    def __init__(self, client: Any) -> None:
        self.client = client
        self.raw: list[str] = []
        self.states: list[dict[str, Any]] = []

    async def receive(self) -> dict[str, Any]:
        async with asyncio.timeout(5):
            raw = await self.client.receive_str()
        self.raw.append(raw)
        message = json.loads(raw)
        if message["type"] == "event":
            self.states.append(message["event"])
        return message

    async def call(self, kind: str, **data: Any) -> dict[str, Any]:
        await self.client.send_json_auto_id({"type": kind, **data})
        while (message := await self.receive())["type"] != "result":
            pass
        return message

    async def subscribe(self, **data: Any) -> dict[str, Any]:
        result = await self.call(f"{DOMAIN}/subscribe", **data)
        assert result["success"], result
        await self.receive()
        return result

    async def command(self, action: str, **data: Any) -> dict[str, Any]:
        return await self.call(f"{DOMAIN}/command", action=action, **data)


@pytest.fixture
async def panel(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client: WebSocketGenerator
) -> Panel:
    return Panel(await hass_ws_client(hass))


async def test_two_panels_share_one_state(
    hass: HomeAssistant, panel: Panel, hass_ws_client: WebSocketGenerator, kitchen: Any
) -> None:
    other = Panel(await hass_ws_client(hass))
    await panel.subscribe()
    await other.subscribe(entry_id=kitchen.config_entry.entry_id)
    assert panel.states == other.states == [kitchen.state]
    assert (await panel.command("cook", recipe="hake-bake"))["success"]
    await other.receive()
    assert other.states[-1]["view"] == "cook"
    assert other.states[-1]["cook"] == {
        "recipe": "hake-bake",
        "name": "Baked hake",
        "step": 0,
        "steps": ["Heat the oven.", "Slice the potatoes.", "Bake it all."],
        "ingredients": ["Baked hake 400 g (≈ 2 pieces)", "Salt 2 g"],
    }
    assert (await panel.command("step", step=2))["success"]
    assert panel.states[-1]["cook"]["step"] == 2
    seen = len(panel.states)
    assert (await panel.command("next"))["success"]  # past the end: nothing happens
    assert (await panel.command("previous"))["success"]
    assert (await panel.command("previous"))["success"]
    assert (await panel.command("previous"))["success"]  # past the start
    assert [s["cook"]["step"] for s in panel.states[seen:]] == [1, 0]
    assert (await panel.command("home"))["success"]
    assert (panel.states[-1]["view"], panel.states[-1]["cook"]) == ("idle", None)


async def test_dismiss_goes_back_to_the_view_under_it(
    hass: HomeAssistant, panel: Panel, kitchen: Any
) -> None:
    await panel.subscribe()
    await panel.command("cook", recipe="hake-bake")
    await kitchen.ask("Can I use cod?", "en")
    await panel.command("dismiss")
    assert "answer" in [s["view"] for s in panel.states]
    assert (panel.states[-1]["view"], panel.states[-1]["answer"]) == ("cook", None)


@pytest.mark.parametrize(
    ("data", "code"),
    [
        ({"action": "next"}, "no_recipe"),
        ({"action": "cook", "recipe": "nothing"}, "not_found"),
        ({"action": "cook"}, "not_found"),
        ({"action": "explode"}, "invalid_format"),
        ({"action": "home", "entry_id": "another"}, "not_found"),
    ],
)
async def test_errors(panel: Panel, data: dict[str, Any], code: str) -> None:
    result = await panel.call(f"{DOMAIN}/command", **data)
    assert result["error"]["code"] == code


async def test_step_out_of_range_and_server_down(
    panel: Panel, server: FakeServer, kitchen: Any
) -> None:
    await panel.command("cook", recipe="hake-bake")
    assert (await panel.command("step", step=3))["error"]["code"] == "no_step"
    assert (await panel.command("step"))["error"]["code"] == "no_step"
    server.down = True
    assert (await panel.command("cook", recipe="lentils"))["error"]["code"] == "unavailable"
    assert kitchen.state["cook"]["recipe"] == "hake-bake"


async def test_subscription_outlives_a_reload_and_unsubscribes_clean(
    hass: HomeAssistant, entry: MockConfigEntry, panel: Panel
) -> None:
    subscribed = await panel.subscribe()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await panel.receive()
    assert panel.states[-1]["online"] is False
    refused = await panel.call(f"{DOMAIN}/subscribe")
    assert refused["error"]["code"] == "not_found"
    assert await hass.config_entries.async_setup(entry.entry_id)
    await panel.receive()
    assert panel.states[-1]["online"] is True
    assert (await panel.call("unsubscribe_events", subscription=subscribed["id"]))["success"]
    assert not hass.data[DATA_DISPATCHER].get(signal_state(entry.entry_id))
    seen = len(panel.states)
    await panel.command("cook", recipe="hake-bake")
    assert len(panel.states) == seen


async def test_the_token_never_reaches_the_browser(
    hass: HomeAssistant, panel: Panel, server: FakeServer, kitchen: Any
) -> None:
    await panel.subscribe()
    await panel.command("cook", recipe="hake-bake")
    await panel.command("next")
    await kitchen.ask("Can I use cod?", "en")
    server.token = "another"
    await panel.command("cook", recipe="lentils")
    await kitchen.ask("And now?", "en")
    await kitchen.async_refresh()
    await panel.call("get_panels")
    await panel.call("config_entries/get", domain=DOMAIN)
    await panel.call("system_log/list")
    assert len(panel.states) >= 6
    assert TOKEN not in "".join(panel.raw)


async def test_the_panel_file(
    hass: HomeAssistant, panel: Panel, hass_client: ClientSessionGenerator
) -> None:
    panels = (await panel.call("get_panels"))["result"]
    custom = panels["supermealplanner-kitchen"]["config"]["_panel_custom"]
    assert custom["name"] == "supermealplanner-kitchen-panel"
    assert "?v=" in custom["module_url"]
    response = await (await hass_client()).get(custom["module_url"])
    assert response.status == 200
    assert "supermealplanner-kitchen-panel" in await response.text()
