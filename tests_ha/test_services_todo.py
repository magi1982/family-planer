"""Services and to-do list entities with example data."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.family_planer import get_planner
from custom_components.family_planer.const import DOMAIN


def _planner(hass: HomeAssistant, entry: MockConfigEntry) -> Any:
    return get_planner(hass, entry.entry_id)


async def test_services(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    planner = _planner(hass, loaded)
    await hass.services.async_call(DOMAIN, "rollover", {}, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "set_item", {"item_id": "nope"}, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "rollover", {"entry_id": "nope"}, blocking=True)
    assert not hass.services.has_service(DOMAIN, "optimize_lists")  # smart lists moved to Family Lists (0.25.0)
    res = await hass.services.async_call(DOMAIN, "announce", {}, blocking=True, return_response=True)
    assert res is not None and "message" in res
    res = await hass.services.async_call(DOMAIN, "queue_announcement", {"message": "Essen ist fertig", "key": "food"},
                                         blocking=True, return_response=True)
    assert res is not None and "queued" in res
    res = await hass.services.async_call(DOMAIN, "clear_announcement", {"key": "food"}, blocking=True, return_response=True)
    assert res is not None and "removed" in res

    await hass.services.async_call(DOMAIN, "add_points", {"person": "Lea", "points": 20, "reason": "Bonus"}, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "add_points", {"person": "Nobody", "points": 5}, blocking=True)

    res = await hass.services.async_call(DOMAIN, "add_pet_points", {"person": ["Lea", "Mia"], "points": 10},
                                         blocking=True, return_response=True)
    assert res is not None and set(res["points"]) == {"Lea", "Mia"}
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "add_pet_points", {"person": ["Nobody"], "points": 10}, blocking=True,
                                       return_response=True)
    res = await hass.services.async_call(DOMAIN, "add_pet_items", {"person": ["Tom"], "item": ["futter"], "count": 2},
                                         blocking=True, return_response=True)
    assert res is not None and "Tom" in res["items"]
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "add_pet_items", {"person": ["Nobody"], "item": ["futter"]},
                                       blocking=True, return_response=True)
    assert planner is not None


async def test_import_legacy_empty(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    res = await hass.services.async_call(DOMAIN, "import_legacy", {}, blocking=True, return_response=True)
    assert isinstance(res, dict)


async def _enable_admin_lists(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, str]:
    reg = er.async_get(hass)
    ids = {}
    for key in ("sonder", "plan", "todos"):
        ent = reg.async_get_entity_id("todo", DOMAIN, f"{entry.entry_id}_admin_{key}")
        assert ent
        reg.async_update_entity(ent, disabled_by=None)
        ids[key] = ent
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    return ids


async def _items(hass: HomeAssistant, entity_id: str) -> list[dict[str, Any]]:
    res = await hass.services.async_call("todo", "get_items", {"entity_id": entity_id}, blocking=True, return_response=True)
    assert res is not None
    return list(res[entity_id]["items"])  # type: ignore[call-overload]


async def test_person_chore_list(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    planner = _planner(hass, loaded)
    lea = planner.person_by_name("Lea")
    await planner.async_save_chore(None, {"title": "Tisch decken", "assign": {lea: {str(d): {} for d in range(1, 8)}}})
    await planner.async_rollover()
    await hass.async_block_till_done()
    reg = er.async_get(hass)
    ent = next(e.entity_id for e in er.async_entries_for_config_entry(reg, loaded.entry_id)
               if e.domain == "todo" and e.unique_id.endswith(f"{lea}_chores"))
    items = await _items(hass, ent)
    if items:
        await hass.services.async_call("todo", "update_item", {"entity_id": ent, "item": items[0]["uid"],
                                                               "status": "completed"}, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call("todo", "update_item", {"entity_id": ent, "item": "nope", "status": "completed"},
                                       blocking=True)


async def test_admin_lists(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    ids = await _enable_admin_lists(hass, loaded)
    planner = _planner(hass, loaded)

    # special chores
    await hass.services.async_call("todo", "add_item", {"entity_id": ids["sonder"], "item": "Käfig umstellen",
                                                         "description": "Wann: Mi\nGrösse: klein\nWer: alle"}, blocking=True)
    sid = next(s for s, d in planner.data["sonder"].items() if d.get("title") == "Käfig umstellen")
    await hass.services.async_call("todo", "update_item", {"entity_id": ids["sonder"], "item": sid, "status": "completed"},
                                   blocking=True)
    assert planner.data["sonder"][sid]["on"] is False
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call("todo", "add_item", {"entity_id": ids["sonder"], "item": "X",
                                                             "description": "Grösse: riesig"}, blocking=True)
    await hass.services.async_call("todo", "remove_item", {"entity_id": ids["sonder"], "item": sid}, blocking=True)
    assert sid not in planner.data["sonder"]

    # chore plan
    await hass.services.async_call("todo", "add_item", {"entity_id": ids["plan"], "item": "Ratten füttern",
                                                         "description": "Lea: Mo, Di\nMia: Mi (alle 2 Wochen)"}, blocking=True)
    cid = next(c for c, d in planner.data["chores"].items() if d.get("title") == "Ratten füttern")
    await hass.services.async_call("todo", "update_item", {"entity_id": ids["plan"], "item": cid, "rename": "Ratten tränken"},
                                   blocking=True)
    assert planner.data["chores"][cid]["title"] == "Ratten tränken"
    await hass.services.async_call("todo", "update_item", {"entity_id": ids["plan"], "item": cid,
                                                           "description": "Wer: Tom\nTage: Sa"}, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call("todo", "add_item", {"entity_id": ids["plan"], "item": "Niemand",
                                                             "description": "Tage: Mo"}, blocking=True)
    await hass.services.async_call("todo", "remove_item", {"entity_id": ids["plan"], "item": cid}, blocking=True)
    assert cid not in planner.data["chores"]

    # to-dos
    await hass.services.async_call("todo", "add_item", {"entity_id": ids["todos"], "item": "Zimmer aufräumen",
                                                         "description": "Wer: Mia"}, blocking=True)
    tid = next(t for t, d in planner.data["todos"].items() if d.get("title") == "Zimmer aufräumen")
    await hass.services.async_call("todo", "update_item", {"entity_id": ids["todos"], "item": tid, "status": "completed"},
                                   blocking=True)
    assert planner.data["todos"][tid]["done"]
    await hass.services.async_call("todo", "update_item", {"entity_id": ids["todos"], "item": tid,
                                                           "description": "Wer: Lea\nGrösse: gross"}, blocking=True)
    assert planner.data["todos"][tid]["person_id"] == planner.person_by_name("Lea")
    items = await _items(hass, ids["todos"])
    assert any(i["uid"] == tid for i in items)
    await hass.services.async_call("todo", "remove_item", {"entity_id": ids["todos"], "item": tid}, blocking=True)

    for key in ("sonder", "plan", "todos"):
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call("todo", "update_item", {"entity_id": ids[key], "item": "nope", "rename": "x"},
                                           blocking=True)

    # a user without admin rights may read, but not change
    child = await hass.auth.async_create_user("Kind", group_ids=["system-users"])
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call("todo", "add_item", {"entity_id": ids["todos"], "item": "Hausaufgaben"},
                                       blocking=True, context=Context(user_id=child.id))
    admin = await hass.auth.async_create_user("Eltern", group_ids=["system-admin"])
    await hass.services.async_call("todo", "add_item", {"entity_id": ids["todos"], "item": "Hausaufgaben",
                                                         "description": "Wer: Tom"},
                                   blocking=True, context=Context(user_id=admin.id))
