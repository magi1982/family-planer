"""Setup dialog, start and stop."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.family_planer.const import (
    CONF_MODULES,
    CONF_PERSONS,
    CONF_TITLE,
    DOMAIN,
)


async def _start(hass: HomeAssistant) -> dict:
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})


async def test_full_setup(hass: HomeAssistant) -> None:
    result = await _start(hass)
    assert result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_TITLE: "Planer"})
    assert result["step_id"] == "week"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_PERSONS: " "})
    assert result["errors"] == {CONF_PERSONS: "no_persons"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_PERSONS: "Lea, lea"})
    assert result["errors"] == {CONF_PERSONS: "duplicate_person"}
    with patch("custom_components.family_planer.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_PERSONS: "Lea, Mia"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Planer"
    assert result["data"][CONF_PERSONS] == ["Lea", "Mia"]
    assert result["data"][CONF_MODULES] == {"week": True} and "lists" not in result["data"]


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


async def test_old_smart_lists_are_migrated(hass: HomeAssistant, http: None, entry: MockConfigEntry,
                                            hass_storage: dict[str, Any]) -> None:
    """0.25.0: stored smart lists and their settings disappear, names -> to-dos keep working, a hint appears once."""
    key = f"{DOMAIN}.{entry.entry_id}"
    hass_storage[key] = {"version": 1, "minor_version": 1, "key": key, "data": {
        "persons": {}, "chores": {}, "items": {}, "history": {}, "ledger": [], "rewards": {}, "requests": {},
        "settings": {"modules": {"week": True, "lists": True}, "ai_task": "ai_task.example", "optimize_time": "03:00",
                     "prune_days": 30, "nav": {"order": ["planer", "listen", "einstellungen"], "hidden": []}},
        "lists": {"l1": {"name": "Einkauf", "entity": "todo.example_shopping", "person_todos": True,
                         "categories": [], "assignments": {}}},
        "status": {"list:l1": {"ok": True, "ts": "2026-12-01T10:00:00", "info": "3"}},
    }}
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    planner = entry.runtime_data
    assert "lists" not in planner.data and "lists_moved" not in planner.data
    assert planner.module_on("week") and "lists" not in planner.settings["modules"]
    assert not {"ai_task", "optimize_time", "prune_days"} & set(planner.settings)
    assert planner.todo_settings()["name_lists"] == ["todo.example_shopping"]
    assert "listen" not in planner.settings_view()["general"]["nav"]["order"]
    assert not any(k.startswith("list:") for k in planner.data.get("status", {}))
    issue = ir.async_get(hass).async_get_issue(DOMAIN, f"lists_moved_{entry.entry_id}")
    assert issue is not None and issue.translation_key == "lists_moved"
