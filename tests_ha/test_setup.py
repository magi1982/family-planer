"""Setup dialog, start and stop."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.family_planer.const import (
    CONF_ENTITY,
    CONF_MAX_CATEGORIES,
    CONF_MODULES,
    CONF_NAME,
    CONF_PERSONS,
    CONF_TITLE,
    DOMAIN,
)


async def _start(hass: HomeAssistant) -> dict:
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})


async def test_full_setup(hass: HomeAssistant) -> None:
    result = await _start(hass)
    assert result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_TITLE: "Planer", CONF_MODULES: []})
    assert result["errors"] == {CONF_MODULES: "no_module"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_TITLE: "Planer", CONF_MODULES: ["week", "lists"]})
    assert result["step_id"] == "week"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_PERSONS: " "})
    assert result["errors"] == {CONF_PERSONS: "no_persons"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_PERSONS: "Lea, lea"})
    assert result["errors"] == {CONF_PERSONS: "duplicate_person"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_PERSONS: "Lea, Mia"})
    assert result["step_id"] == "lists"
    with patch("custom_components.family_planer.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_NAME: "Einkaufen", CONF_ENTITY: "todo.shopping_list", CONF_MAX_CATEGORIES: 10}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Planer"
    assert result["data"][CONF_PERSONS] == ["Lea", "Mia"]
    assert result["data"]["lists"][0]["entity"] == "todo.shopping_list"


async def test_lists_only_without_list(hass: HomeAssistant) -> None:
    hass.config.language = "de"
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_TITLE: "Listen", CONF_MODULES: ["lists"]})
    assert result["step_id"] == "lists"
    with patch("custom_components.family_planer.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_NAME: "Einkaufen", CONF_MAX_CATEGORIES: 10})
    assert result["data"]["lists"] == []


async def test_second_planner_asks_first(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    result = await _start(hass)
    assert result["step_id"] == "second"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["step_id"] == "user"


async def test_setup_and_unload(hass: HomeAssistant, loaded: MockConfigEntry, frontend: dict[str, MagicMock]) -> None:
    assert loaded.state is ConfigEntryState.LOADED
    frontend["panel"].assert_awaited()
    assert hass.states.async_entity_ids("todo")
    assert await hass.config_entries.async_unload(loaded.entry_id)
    await hass.async_block_till_done()
    assert loaded.state is ConfigEntryState.NOT_LOADED
    frontend["remove_panel"].assert_called_once()
