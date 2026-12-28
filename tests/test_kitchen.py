"""What the screen shows as the day, the server and the pairing change."""

import asyncio
from datetime import timedelta
from typing import Any

from homeassistant.components.frontend import DATA_PANELS
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryDisabler, ConfigEntryState
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.supermealplanner_kitchen.const import DOMAIN, PANEL_PATH, signal_state

from .conftest import AGENT, FakeServer, meal, task


async def to(hass: HomeAssistant, freezer: Any, when: str) -> None:
    """Let the clock reach a time in UTC."""
    freezer.move_to(when)
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)


async def later(hass: HomeAssistant, freezer: Any, **delta: int) -> None:
    await to(hass, freezer, (dt_util.utcnow() + timedelta(**delta)).isoformat())


async def test_state(kitchen: Any, entry: MockConfigEntry) -> None:
    assert kitchen.state == {
        "v": 1,
        "entry_id": entry.entry_id,
        "language": "en",
        "online": True,
        "view": "idle",
        "today": {
            "date": "2026-01-14",
            "meal": {
                "id": "dinner",
                "name": "Dinner",
                "from": "19:00",
                "until": "24:00",
                "say": "Baked hake",
                "dishes": [
                    {
                        "recipe": rid,
                        "name": name,
                        "plates": [
                            {"person": "alex", "name": "Alex", "kcal": 520}
                            | {"lines": [f"{rid} 200 g"]},
                            {"person": "sam", "name": "Sam", "kcal": 520}
                            | {"lines": [f"{rid} 200 g"]},
                        ],
                    }
                    for rid, name in (("hake-bake", "Baked hake"), ("tomato-soup", "Tomato soup"))
                ],
            },
            "tasks": [
                {"at": "20:00", "kind": "thaw", "text": "Take the chicken out of the freezer"}
            ],
        },
        "cook": None,
        "answer": None,
    }


async def test_the_day_goes_by(
    hass: HomeAssistant, entry: MockConfigEntry, server: FakeServer, kitchen: Any, evening: Any
) -> None:
    server.tasks["2026-01-15"] = [task("10:00", "Soak the chickpeas")]
    before = len(server.requests)
    await to(hass, evening, "2026-01-14T23:00:01+00:00")  # midnight in Madrid
    assert len(server.requests) > before
    assert kitchen.state["today"]["date"] == "2026-01-15"
    assert kitchen.state["today"]["meal"]["id"] == "breakfast"
    assert [t["text"] for t in kitchen.state["today"]["tasks"]] == ["Soak the chickpeas"]
    # noon: lunch and its salad are one meal, and no snack is planned, so dinner comes next
    await to(hass, evening, "2026-01-15T11:00:01+00:00")
    lunch = kitchen.state["today"]["meal"]
    assert lunch["id"] == "lunch"
    assert [d["recipe"] for d in lunch["dishes"]] == ["lentils", "green-salad"]
    await to(hass, evening, "2026-01-15T15:00:01+00:00")
    assert kitchen.state["today"]["meal"]["id"] == "dinner"


async def test_the_meal_changes_on_time_without_the_server(
    hass: HomeAssistant, entry: MockConfigEntry, server: FakeServer, kitchen: Any, evening: Any
) -> None:
    await to(hass, evening, "2026-01-15T10:59:00+00:00")
    assert kitchen.state["today"]["meal"]["id"] == "breakfast"
    server.down = True
    pushed = []
    unsub = async_dispatcher_connect(hass, signal_state(entry.entry_id), pushed.append)
    await to(hass, evening, "2026-01-15T11:00:01+00:00")
    unsub()
    assert pushed[0]["today"]["meal"]["id"] == "lunch"
    assert pushed[-1]["online"] is False


async def test_meals_nobody_eats_at_home(
    hass: HomeAssistant, entry: MockConfigEntry, server: FakeServer, kitchen: Any
) -> None:
    out = {"alex": "out", "sam": "out"}
    server.meals[-1] = meal("dinner", "hake-bake", away=out, nobody=True)
    await kitchen.async_refresh()
    assert kitchen.state["today"]["meal"] is None
    # both take it along: there are plates, but not at this table
    server.meals[-1] = meal("dinner", "hake-bake", away={"alex": "packed", "sam": "packed"})
    await kitchen.async_refresh()
    assert kitchen.state["today"]["meal"] is None
    # the same, and guests eat it at this table
    server.meals[-1]["dishes"][0]["total"]["factor"] = 3.0
    await kitchen.async_refresh()
    assert kitchen.state["today"]["meal"]["id"] == "dinner"
    # one of the two is at home
    server.meals[-1] = meal("dinner", "hake-bake", away={"alex": "out"})
    await kitchen.async_refresh()
    assert [p["person"] for p in kitchen.state["today"]["meal"]["dishes"][0]["plates"]] == ["sam"]
    # the household is out and guests come: no plates by name, but a dinner to cook
    server.meals[-1] = meal("dinner", "hake-bake", away=out)
    await kitchen.async_refresh()
    assert kitchen.state["today"]["meal"]["id"] == "dinner"


async def test_server_down_then_back(
    hass: HomeAssistant, entry: MockConfigEntry, server: FakeServer, kitchen: Any, evening: Any
) -> None:
    shown = kitchen.state["today"]
    await kitchen.async_command("cook", recipe="hake-bake")
    server.down = True
    await later(hass, evening, minutes=6)
    assert kitchen.state["online"] is False
    assert kitchen.state["today"] == shown
    await kitchen.async_command("next")  # the open recipe goes on
    assert kitchen.state["cook"]["step"] == 1
    server.down = False
    await later(hass, evening, minutes=6)
    assert kitchen.state["online"] is True
    assert kitchen.state["cook"]["step"] == 1


async def test_yesterday_is_not_shown_as_today(
    hass: HomeAssistant, entry: MockConfigEntry, server: FakeServer, kitchen: Any, evening: Any
) -> None:
    server.down = True
    await to(hass, evening, "2026-01-14T23:00:01+00:00")
    today = kitchen.state["today"]
    assert (today["date"], today["meal"], today["tasks"]) == ("2026-01-14", None, [])


async def test_an_answer_with_another_shape_is_a_failure(
    entry: MockConfigEntry, server: FakeServer, kitchen: Any
) -> None:
    del server.meals[0]["hours"]
    await kitchen.async_refresh()
    assert kitchen.state["online"] is False
    assert kitchen.state["today"]["meal"]["id"] == "dinner"


async def test_revoked_token(
    hass: HomeAssistant, entry: MockConfigEntry, server: FakeServer, kitchen: Any, evening: Any
) -> None:
    server.token = "another"
    await later(hass, evening, minutes=6)
    assert kitchen.state["online"] is False
    assert kitchen.state["today"]["meal"]["id"] == "dinner"
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == [SOURCE_REAUTH]


async def test_server_down_at_start(hass: HomeAssistant, server: FakeServer) -> None:
    server.down = True
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_URL: server.url, CONF_TOKEN: "x"})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert PANEL_PATH in hass.data[DATA_PANELS]  # an open screen stays on it and waits
    await hass.config_entries.async_remove(entry.entry_id)
    assert PANEL_PATH not in hass.data[DATA_PANELS]


async def test_a_slow_recipe_does_not_replace_a_later_one(
    hass: HomeAssistant, entry: MockConfigEntry, server: FakeServer, kitchen: Any
) -> None:
    server.hold_recipe["hake-bake"] = asyncio.Event()
    slow = hass.async_create_task(kitchen.async_command("cook", recipe="hake-bake"))
    while not any(path.endswith("hake-bake") for path in server.requests):
        await asyncio.sleep(0)
    await kitchen.async_command("cook", recipe="tomato-soup")
    server.hold_recipe["hake-bake"].set()
    await slow
    assert kitchen.state["cook"]["recipe"] == "tomato-soup"


async def test_unload_and_reload(
    hass: HomeAssistant, entry: MockConfigEntry, server: FakeServer, kitchen: Any, evening: Any
) -> None:
    panel = hass.data[DATA_PANELS][PANEL_PATH]
    assert panel.config["_panel_custom"]["name"] == "supermealplanner-kitchen-panel"
    server.auto = None
    asking = kitchen.ask("Can I use cod?", "en")
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert asking.cancelled()
    assert hass.data[DATA_PANELS][PANEL_PATH] is panel  # else the browser leaves the page
    assert hass.states.get(AGENT).state == "unavailable"
    asked = len(server.requests)
    for hours in (1, 6, 24):
        await later(hass, evening, hours=hours)
    assert len(server.requests) == asked  # no timer is left behind
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert hass.data[DATA_PANELS][PANEL_PATH] is panel
    assert entry.runtime_data is not kitchen


async def test_the_dish_to_suggest_is_one_that_opens(
    entry: MockConfigEntry, server: FakeServer, kitchen: Any
) -> None:
    assert kitchen.state["today"]["meal"]["say"] == "Baked hake"
    server.meals[-1]["dishes"][0]["recipe"]["name"] = "Salad"  # "cook salad" is lunch's salad
    await kitchen.async_refresh()
    assert kitchen.state["today"]["meal"]["say"] == "Tomato soup"
    server.meals[-1]["dishes"][0]["recipe"]["name"] = "Tomato soup"
    await kitchen.async_refresh()
    assert kitchen.state["today"]["meal"]["say"] is None


async def test_the_panel_goes_with_a_disabled_entry_that_never_loaded(
    hass: HomeAssistant, server: FakeServer
) -> None:
    server.down = True
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_URL: server.url, CONF_TOKEN: "x"})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert PANEL_PATH in hass.data[DATA_PANELS]
    await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)
    assert PANEL_PATH not in hass.data[DATA_PANELS]


async def test_the_panel_goes_with_a_disabled_or_removed_entry(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)
    await hass.async_block_till_done()
    assert PANEL_PATH not in hass.data[DATA_PANELS]
    await hass.config_entries.async_set_disabled_by(entry.entry_id, None)
    await hass.async_block_till_done()
    assert PANEL_PATH in hass.data[DATA_PANELS]
    await hass.config_entries.async_remove(entry.entry_id)
    assert PANEL_PATH not in hass.data[DATA_PANELS]
