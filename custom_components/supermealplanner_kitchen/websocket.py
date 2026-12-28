"""The websocket commands of the panel, as docs/how-it-works.md describes them."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DOMAIN, signal_state
from .kitchen import Kitchen, KitchenError
from .speech import say

ACTIONS = ("home", "cook", "next", "previous", "step", "dismiss")


@callback
def async_register(hass: HomeAssistant) -> None:
    """Add both commands. Home Assistant has no way to remove one, so this runs once."""
    websocket_api.async_register_command(hass, ws_subscribe)
    websocket_api.async_register_command(hass, ws_command)


def _kitchen(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> Kitchen | None:
    """The kitchen a message is for, or None once the error is sent."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if (entry_id := msg.get("entry_id")) is not None:
        entries = [e for e in entries if e.entry_id == entry_id]
    if len(entries) != 1:
        connection.send_error(
            msg["id"], websocket_api.ERR_NOT_FOUND, "No kitchen is loaded for this request"
        )
        return None
    return entries[0].runtime_data


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/subscribe", vol.Optional("entry_id"): str}
)
@callback
def ws_subscribe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send the state now and after each change, also across a reload of the entry."""
    if (kitchen := _kitchen(hass, connection, msg)) is None:
        return

    @callback
    def send(state: dict[str, Any]) -> None:
        connection.send_message(websocket_api.event_message(msg["id"], state))

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(
        hass, signal_state(kitchen.config_entry.entry_id), send
    )
    connection.send_result(msg["id"])
    send(kitchen.state)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/command",
        vol.Optional("entry_id"): str,
        vol.Required("action"): vol.In(ACTIONS),
        vol.Optional("recipe"): str,
        vol.Optional("step"): cv.positive_int,
    }
)
@websocket_api.async_response
async def ws_command(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Do what a tap asks for: the same functions a spoken command calls."""
    if (kitchen := _kitchen(hass, connection, msg)) is None:
        return
    kitchen.questions.clear()  # a hand on the screen has moved on from the chef's question
    try:
        await kitchen.async_command(msg["action"], msg.get("recipe"), msg.get("step"))
    except KitchenError as err:
        if err.key not in ("last_step", "first_step"):  # a tap past either end does nothing
            total = len(kitchen.recipe["steps"]) if kitchen.recipe else 0
            connection.send_error(msg["id"], err.key, say("en", err.key, total=total))
            return
    connection.send_result(msg["id"])
