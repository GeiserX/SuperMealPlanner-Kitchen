"""Pairing, and pairing again."""

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.supermealplanner_kitchen.const import CONF_CODE, DOMAIN

from .conftest import TOKEN, FakeServer


async def test_pair(hass: HomeAssistant, server: FakeServer) -> None:
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert flow["type"] is FlowResultType.FORM
    done = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_URL: f" {server.url}/ ", CONF_CODE: "418 203"}
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert done["title"] == "The Example Household"
    assert done["data"] == {CONF_URL: server.url, CONF_TOKEN: TOKEN}
    await hass.async_block_till_done()
    assert hass.states.get("conversation.supermealplanner_kitchen") is not None
    again = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert again["reason"] == "single_instance_allowed"


@pytest.mark.parametrize(
    ("url", "code", "errors"),
    [
        (None, "111111", {"base": "invalid_code"}),
        (None, "000000", {"base": "too_many_codes"}),
        ("http://127.0.0.1:1", "418203", {"base": "cannot_connect"}),
        ("kitchen", "418203", {CONF_URL: "invalid_url"}),
        ("http://", "418203", {CONF_URL: "invalid_url"}),
        ("http://alex:pw@127.0.0.1:1", "418203", {CONF_URL: "invalid_url"}),
    ],
)
async def test_errors_then_success(
    hass: HomeAssistant, server: FakeServer, url: str | None, code: str, errors: dict[str, str]
) -> None:
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    form = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_URL: url or server.url, CONF_CODE: code}
    )
    assert form["errors"] == errors
    done = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_URL: server.url, CONF_CODE: "418203"}
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY


async def test_pair_again(hass: HomeAssistant, entry: MockConfigEntry, server: FakeServer) -> None:
    server.token = "revoked"
    server.codes["777777"] = "a-new-token"
    flow = await entry.start_reauth_flow(hass)
    wrong = await hass.config_entries.flow.async_configure(flow["flow_id"], {CONF_CODE: "123456"})
    assert wrong["errors"] == {"base": "invalid_code"}
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], {CONF_CODE: "777777"})
    assert done["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert entry.data == {CONF_URL: server.url, CONF_TOKEN: "a-new-token"}
    assert entry.runtime_data.state["online"] is True
