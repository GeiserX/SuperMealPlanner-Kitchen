"""SuperMealPlanner Kitchen: a hands-free kitchen screen for a SuperMealPlanner household."""

from __future__ import annotations

import hashlib
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_TOKEN, CONF_URL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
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
    # The address changes with the file, so a browser never runs an old panel after an update
    content = await hass.async_add_executor_job(PANEL_FILE.read_bytes)
    hass.data[MODULE_URL] = f"{url}?v={hashlib.sha256(content).hexdigest()[:12]}"
    await hass.http.async_register_static_paths([StaticPathConfig(url, str(PANEL_FILE))])
    return True


async def async_setup_entry(hass: HomeAssistant, entry: KitchenConfigEntry) -> bool:
    """Read the day, then add the agent and the panel."""
    client = Client(async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_TOKEN])
    kitchen = Kitchen(hass, entry, client)
    await kitchen.async_config_entry_first_refresh()
    entry.runtime_data = kitchen
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_PATH,
        webcomponent_name=PANEL_ELEMENT,
        module_url=hass.data[MODULE_URL],
        sidebar_title="Kitchen",
        sidebar_icon="mdi:chef-hat",
        config={"entry_id": entry.entry_id},
    )
    kitchen.start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: KitchenConfigEntry) -> bool:
    """Take the agent and the panel away."""
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        frontend.async_remove_panel(hass, PANEL_PATH)
    return unloaded
