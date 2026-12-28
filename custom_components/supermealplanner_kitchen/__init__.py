"""SuperMealPlanner Kitchen: a hands-free kitchen screen for a SuperMealPlanner household."""

from __future__ import annotations

import hashlib
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
    ConfigEntryState,
)
from homeassistant.const import CONF_TOKEN, CONF_URL, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.typing import ConfigType
from homeassistant.util.hass_dict import HassKey

from . import websocket
from .client import Client
from .const import DOMAIN, PANEL_ELEMENT, PANEL_PATH
from .kitchen import Kitchen, KitchenConfigEntry

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.CONVERSATION]
PANEL_FILE = Path(__file__).parent / "frontend" / f"{PANEL_ELEMENT}.js"
MODULE_URL: HassKey[str] = HassKey(f"{DOMAIN}_module_url")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Add what lives as long as Home Assistant: the websocket commands and the panel's file."""
    websocket.async_register(hass)
    url = f"/{DOMAIN}/{PANEL_FILE.name}"
    # The address changes with the file, so no browser loads an old panel from its cache after an
    # update. A page that was open keeps the old one until it is loaded again.
    content = await hass.async_add_executor_job(PANEL_FILE.read_bytes)
    hass.data[MODULE_URL] = f"{url}?v={hashlib.sha256(content).hexdigest()[:12]}"
    await hass.http.async_register_static_paths([StaticPathConfig(url, str(PANEL_FILE))])

    @callback
    def changed(_change: ConfigEntryChange, entry: ConfigEntry) -> None:
        """Take the panel away from a disabled entry, also from one that never loaded."""
        if (
            entry.domain == DOMAIN
            and entry.disabled_by
            and entry.state is ConfigEntryState.NOT_LOADED
        ):
            frontend.async_remove_panel(hass, PANEL_PATH, warn_if_unknown=False)

    async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, changed)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: KitchenConfigEntry) -> bool:
    """Add the panel, read the day, then add the agent."""
    # First, and it stays through a reload: a browser that finds its panel gone goes to another
    # page, and nobody touches the kitchen screen to bring it back.
    if not frontend.async_panel_exists(hass, PANEL_PATH):
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=PANEL_PATH,
            webcomponent_name=PANEL_ELEMENT,
            module_url=hass.data[MODULE_URL],
            sidebar_title="Kitchen",
            sidebar_icon="mdi:chef-hat",
            config={"entry_id": entry.entry_id},
        )
    client = Client(async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_TOKEN])
    kitchen = Kitchen(hass, entry, client)
    await kitchen.async_config_entry_first_refresh()
    entry.runtime_data = kitchen
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    kitchen.start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: KitchenConfigEntry) -> bool:
    """Take the agent away. The panel stays: it may be a reload."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: KitchenConfigEntry) -> None:
    """Take the panel away for good."""
    frontend.async_remove_panel(hass, PANEL_PATH, warn_if_unknown=False)
