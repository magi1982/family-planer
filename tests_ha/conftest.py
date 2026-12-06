"""A Home Assistant for the planner; the panel and card registration is replaced (no frontend package in tests)."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.family_planer.const import CONF_MODULES, CONF_PERSONS, DOMAIN

PERSONS = ["Lea", "Mia", "Sarah", "Tom"]  # sample names only


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: Any) -> None:
    """Load the integration from custom_components."""


@pytest.fixture(autouse=True)
def no_frontend_package(hass: HomeAssistant) -> None:
    """The test environment has no frontend package: count frontend and panel_custom as set up."""
    hass.config.components.update({"frontend", "panel_custom"})


@pytest.fixture(autouse=True)
def frontend() -> Generator[dict[str, MagicMock]]:
    with (
        patch("homeassistant.components.panel_custom.async_register_panel", AsyncMock()) as panel,
        patch("homeassistant.components.frontend.add_extra_js_url") as add_js,
        patch("homeassistant.components.frontend.async_remove_panel") as remove_panel,
    ):
        yield {"panel": panel, "add_js": add_js, "remove_panel": remove_panel}


@pytest.fixture
async def http(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "http", {})


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Family Planer",
        data={CONF_MODULES: {"week": True, "lists": True}, CONF_PERSONS: PERSONS, "lists": []},
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def loaded(hass: HomeAssistant, http: None, entry: MockConfigEntry) -> MockConfigEntry:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
