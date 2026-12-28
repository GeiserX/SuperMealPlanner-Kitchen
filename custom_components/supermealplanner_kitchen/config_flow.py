"""Pair the kitchen with SuperMealPlanner, with a code from the bot's /pair."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from yarl import URL

from .client import ApiError, pair
from .const import CONF_CODE, DOMAIN


class KitchenConfigFlow(ConfigFlow, domain=DOMAIN):
    """One entry: the kitchen, as the person whose private chat gave the code."""

    VERSION = 1

    async def _pair(self, url: str, code: str) -> tuple[dict[str, Any], dict[str, str]]:
        """The server's answer to a code, and the form's errors."""
        try:
            address = URL(url)
            # aiohttp refuses a login in the address next to our token
            login = address.user or address.password
            valid = address.scheme in ("http", "https") and bool(address.host) and not login
        except ValueError:
            valid = False
        if not valid:
            return {}, {CONF_URL: "invalid_url"}
        try:
            got = await pair(async_get_clientsession(self.hass), url, code)
        except ApiError as err:
            errors = {401: "invalid_code", 429: "too_many_codes"}
            return {}, {"base": errors.get(err.status or 0, "cannot_connect")}
        return (got, {}) if got.get("token") else ({}, {"base": "cannot_connect"})

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the server's address and a pairing code."""
        errors: dict[str, str] = {}
        if user_input is not None:
            url = user_input[CONF_URL].strip().rstrip("/")
            got, errors = await self._pair(url, user_input[CONF_CODE])
            if not errors:
                return self.async_create_entry(
                    title=got.get("household") or "SuperMealPlanner",
                    data={CONF_URL: url, CONF_TOKEN: got["token"]},
                )
        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=(user_input or {}).get(CONF_URL, "http://")): str,
                vol.Required(CONF_CODE): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The bot took this device away: pair again."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new code for the same server."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            got, errors = await self._pair(entry.data[CONF_URL], user_input[CONF_CODE])
            if not errors:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_TOKEN: got["token"]}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_CODE): str}),
            errors=errors,
        )
