"""Pets, special chores, levels and to-dos in the planner (example data only)."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.family_planer import admin_lists, get_planner, levels, pets


def _planner(hass: HomeAssistant, entry: MockConfigEntry) -> Any:
    return get_planner(hass, entry.entry_id)


async def test_pet_actions(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    planner = _planner(hass, loaded)
    lea = planner.person_by_name("Lea")
    await planner.async_save_section("pets", {"enabled": False})
    with pytest.raises(pets.PetError):
        await planner.async_pet(lea, "spin", {})
    await planner.async_save_section("pets", {"enabled": True, "wheel": True})
    await planner.async_add_pet_points(lea, 500)
    await planner.async_add_pet_items(lea, "futter", 3)
    with pytest.raises(KeyError):
        await planner.async_add_pet_points("nope", 5)
    with pytest.raises(KeyError):
        await planner.async_add_pet_items("nope", "futter", 1)
    actions: list[tuple[str, dict[str, Any]]] = [
        ("onoff", {"on": True}), ("spin", {}), ("hatch", {}), ("spend", {"amount": 5}), ("use", {"item": "futter"}),
        ("nick", {"nick": "Flocke"}), ("active", {}), ("artfx", {"skin": "", "aura": False}),
        ("evolve", {"name": "Flocke"}), ("settle", {}), ("bogus", {}), ("onoff", {"on": False}), ("spin", {}),
    ]
    done = 0
    for action, args in actions:
        try:
            res = await planner.async_pet(lea, action, args)
        except pets.PetError:
            continue
        assert isinstance(res, dict)
        done += 1
    assert done >= 2
    assert planner.pets_view()


async def test_special_chore_lifecycle(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    planner = _planner(hass, loaded)
    lea = planner.person_by_name("Lea")
    spec = admin_lists.parse_sonder("Käfig putzen", "Wann: täglich\nWer: alle\nPunkte: 5", planner.data["persons"],
                                    planner.today())
    spec["on"] = True
    sid = await planner.async_sonder_save(None, spec)
    await planner.async_sonder_save(sid, {**spec, "title": "Käfig sauber machen"})
    planner.refresh_sonder()
    inst = next((i for i, x in planner.data["sonder_inst"].items() if x["sid"] == sid), None)
    assert inst, planner.data["sonder_inst"]
    with pytest.raises(ValueError):
        await planner.async_sonder_set(inst, True)  # nobody took it yet
    await planner.async_sonder_claim(inst, lea)
    await planner.async_sonder_release(inst)
    await planner.async_sonder_claim(inst, lea)
    await planner.async_sonder_set(inst, True)
    assert planner.sonder_points(planner.data["sonder_inst"][inst]) >= 0
    with pytest.raises(ValueError):
        await planner.async_sonder_release(inst)  # done: cannot be given back
    await planner.async_sonder_set(inst, False)
    tpl = next(iter(planner.data["sonder_tpls"]), None)
    if tpl:
        new = await planner.async_sonder_template(tpl)
        assert new in planner.data["sonder"]
    with pytest.raises(KeyError):
        await planner.async_sonder_template("nope")
    await planner.async_sonder_delete(sid)


async def test_levels_and_pictures(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    planner = _planner(hass, loaded)
    mia = planner.person_by_name("Mia")
    for _ in range(5):
        await planner.async_adjust_points(mia, 2000, "Test")
    planner._eval_levels()
    assert planner.image_allowed(mia, "emoji:🐭")
    sarah = planner.person_by_name("Sarah")
    locked = "av2:" + ".".join(sorted(levels.UNLOCK_IDS))
    assert not planner.image_allowed(sarah, locked)  # Sarah has unlocked nothing


async def test_todos_points_and_ticks(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    planner = _planner(hass, loaded)
    tom = planner.person_by_name("Tom")
    tid = await planner.async_save_todo(None, {"title": "Velo putzen", "person_id": tom, "size": "l"}, True)
    assert planner.todo_points(planner.data["todos"][tid]) > 0
    await planner.async_set_todo(tid, True)
    await planner.async_set_todo(tid, True)  # twice: booked once
    await planner.async_set_todo(tid, False)
    with pytest.raises((KeyError, ValueError)):
        await planner.async_save_todo(None, {"title": "", "person_id": tom}, False)
    await planner.async_delete_todo(tid)
