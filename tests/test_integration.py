"""The integration in a real Home Assistant core, talking Modbus TCP."""

import json
from pathlib import Path

from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    SOURCE_USER,
    ConfigEntryState,
)
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

DOMAIN = "bg_ws100"


def _input(gateway, unit=31, **extra):
    return {"host": "127.0.0.1", "port": gateway.port, "unit_id": unit, **extra}


async def _submit(hass, user_input):
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert flow["type"] == "form", flow
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], user_input)
    await hass.async_block_till_done()
    return result


async def _add(hass, gateway, unit=31, name="Rack 1"):
    result = await _submit(hass, _input(gateway, unit, name=name))
    assert result["type"] == "create_entry", result
    return result["result"]


def _state(hass, entry, key):
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.unique_id}_{key}"
    )
    assert entity_id, key
    return hass.states.get(entity_id)


async def test_add_a_meter(hass, gateway) -> None:
    """Name, device, units and values arrive; rarely used sensors start disabled."""
    entry = await _add(hass, gateway)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.title == "Rack 1"
    assert entry.unique_id == "001234567890"

    [device] = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert device.name == "Rack 1"
    assert (device.serial_number, device.sw_version) == ("001234567890", "101")

    values = {
        key: (float(state.state), state.attributes["unit_of_measurement"])
        for key in (
            "voltage",
            "current",
            "active_power",
            "active_energy_import",
            "active_energy_export",
        )
        if (state := _state(hass, entry, key))
    }
    assert values == {
        "voltage": (229.84, "V"),
        "current": (1.787, "A"),
        "active_power": (277, "W"),
        "active_energy_import": (6449.01, "kWh"),
        "active_energy_export": (1.0, "kWh"),
    }
    energy = _state(hass, entry, "active_energy_import").attributes
    assert energy["state_class"] == "total_increasing"
    assert energy["device_class"] == "energy"

    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert len(entities) == 17
    assert sum(not entity.disabled for entity in entities) == 5
    assert gateway.functions == {3}, "the integration must never write"


async def test_only_blocks_in_use_are_read(hass, gateway) -> None:
    """Demand is read after its sensor is enabled; energy at most once a minute."""
    entry = await _add(hass, gateway)
    gateway.requests.clear()
    for _ in range(3):
        await entry.runtime_data.async_refresh()
    assert [address for _, address, _ in gateway.requests] == [0x0100] * 3

    registry = er.async_get(hass)
    key = f"{entry.unique_id}_active_demand_import"
    registry.async_update_entity(
        registry.async_get_entity_id("sensor", DOMAIN, key), disabled_by=None
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert float(_state(hass, entry, "active_demand_import").state) == 286.2


async def test_missing_registers_do_not_break_the_meter(hass, gateway) -> None:
    """A variant without demand registers keeps working."""
    entry = await _add(hass, gateway)
    registry = er.async_get(hass)
    key = f"{entry.unique_id}_active_demand_import"
    registry.async_update_entity(
        registry.async_get_entity_id("sensor", DOMAIN, key), disabled_by=None
    )
    gateway.illegal.add(0x0176)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    for _ in range(2):
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    assert _state(hass, entry, "active_demand_import").state == "unknown"
    assert _state(hass, entry, "voltage").state == "229.84"
    assert [address for _, address, _ in gateway.requests].count(0x0176) == 1


async def test_two_meters_share_one_connection(hass, gateway) -> None:
    """The form suggests the next address, and the gateway sees a single link."""
    gateway.add_meter(32, "0012 3456 7891 0020 0065 0065")
    first = await _add(hass, gateway)
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    suggested = {
        str(marker): marker.default()
        for marker in flow["data_schema"].schema
        if str(marker) != "name"
    }
    assert suggested == _input(gateway, 32)
    hass.config_entries.flow.async_abort(flow["flow_id"])

    before = gateway.connections
    second = await _add(hass, gateway, 32, "Server")
    assert gateway.connections == before
    assert first.unique_id != second.unique_id

    assert await hass.config_entries.async_unload(first.entry_id)
    await second.runtime_data.async_refresh()
    assert second.runtime_data.last_update_success


async def test_a_lost_answer_is_asked_again(hass, gateway) -> None:
    """One lost frame is not even noticed."""
    entry = await _add(hass, gateway)
    gateway.set(31, 0x0104, "0000 0001")
    gateway.lose = 1
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert float(_state(hass, entry, "active_power").state) == 1


async def test_outage_and_recovery(hass, gateway) -> None:
    """Two failed polls keep the values, the third shows the outage."""
    entry = await _add(hass, gateway)
    gateway.silent = True
    seen = []
    for _ in range(3):
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        seen.append(_state(hass, entry, "voltage").state)
    assert seen == ["229.84", "229.84", "unavailable"]
    gateway.silent = False
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, entry, "voltage").state == "229.84"


async def test_gateway_restart(hass, gateway) -> None:
    """The link comes back by itself after the gateway was gone."""
    entry = await _add(hass, gateway)
    await gateway.stop()
    await entry.runtime_data.async_refresh()
    await gateway.start()
    for _ in range(3):
        await entry.runtime_data.async_refresh()
    assert entry.runtime_data.last_update_success
    assert entry.runtime_data._failed_polls == 0


async def test_flow_errors(hass, gateway) -> None:
    """Every mistake is named, and the same meter is not added twice."""
    result = await _submit(hass, _input(gateway, 99, name="x"))
    assert result["errors"] == {"base": "cannot_connect"}

    gateway.add_meter(40, "0000 0000 0000 0000 0000 0000")
    result = await _submit(hass, _input(gateway, 40, name="x"))
    assert result["errors"] == {"base": "not_ws100"}

    # Correcting the address in the same form works.
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], _input(gateway, 31, name="x")
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()

    result = await _submit(hass, _input(gateway, 31, name="y"))
    assert (result["type"], result["reason"]) == ("abort", "already_configured")


async def test_a_replaced_meter_does_not_take_over_the_history(hass, gateway) -> None:
    """Another serial number at the same address stops the entry."""
    entry = await _add(hass, gateway)
    gateway.set(31, 0x1000, "0099 9999 9999")
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "wrong_meter"


async def test_reconfigure_and_options(hass, gateway) -> None:
    """A new Modbus address is accepted for the same meter only."""
    entry = await _add(hass, gateway)
    gateway.add_meter(50)
    gateway.add_meter(51, "0099 9999 9999 0033 0065 0065")

    async def reconfigure(unit):
        context = {"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
        flow = await hass.config_entries.flow.async_init(DOMAIN, context=context)
        result = await hass.config_entries.flow.async_configure(
            flow["flow_id"], _input(gateway, unit)
        )
        await hass.async_block_till_done()
        return result["reason"]

    assert await reconfigure(51) == "wrong_meter"
    assert await reconfigure(50) == "reconfigure_successful"
    assert entry.data["unit_id"] == 50
    assert entry.state is ConfigEntryState.LOADED

    flow = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        flow["flow_id"], {"scan_interval": 10}
    )
    await hass.async_block_till_done()
    assert entry.runtime_data.update_interval.total_seconds() == 10


def test_translations_are_complete() -> None:
    """German and English have the same keys, and every sensor key has a name."""
    folder = Path(__file__).parents[1] / "custom_components" / DOMAIN / "translations"

    def keys(node, prefix=""):
        if not isinstance(node, dict):
            assert node
            return {prefix}
        return {k for name, sub in node.items() for k in keys(sub, f"{prefix}.{name}")}

    de, en = (
        json.loads((folder / f"{lang}.json").read_text("utf-8"))
        for lang in ("de", "en")
    )
    assert keys(de) == keys(en)

    from custom_components.bg_ws100.sensor import SENSORS

    assert {s.translation_key for s in SENSORS if s.translation_key} == set(
        en["entity"]["sensor"]
    )
