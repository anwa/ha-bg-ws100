"""Sensors of a WS100."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    UnitOfApparentPower,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfReactiveEnergy,
    UnitOfReactivePower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import WS100ConfigEntry, WS100Coordinator
from .registers import ACTIVE_ENERGY, DEMAND, INSTANT, REACTIVE_ENERGY, Block

# The coordinator does all the reading.
PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class WS100SensorDescription(SensorEntityDescription):
    """A sensor and the block its value comes from."""

    block: Block


def _energy(
    key: str,
    *,
    enabled: bool,
    state_class: SensorStateClass = SensorStateClass.TOTAL_INCREASING,
) -> WS100SensorDescription:
    return WS100SensorDescription(
        key=key,
        translation_key=key,
        block=ACTIVE_ENERGY,
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=state_class,
        suggested_display_precision=2,
        entity_registry_enabled_default=enabled,
    )


def _reactive_energy(
    key: str, state_class: SensorStateClass = SensorStateClass.TOTAL_INCREASING
) -> WS100SensorDescription:
    return WS100SensorDescription(
        key=key,
        translation_key=key,
        block=REACTIVE_ENERGY,
        device_class=SensorDeviceClass.REACTIVE_ENERGY,
        native_unit_of_measurement=UnitOfReactiveEnergy.KILO_VOLT_AMPERE_REACTIVE_HOUR,
        state_class=state_class,
        suggested_display_precision=2,
        entity_registry_enabled_default=False,
    )


def _demand(key: str) -> WS100SensorDescription:
    return WS100SensorDescription(
        key=key,
        translation_key=key,
        block=DEMAND,
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_registry_enabled_default=False,
    )


SENSORS: tuple[WS100SensorDescription, ...] = (
    WS100SensorDescription(
        key="voltage",
        block=INSTANT,
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    WS100SensorDescription(
        key="current",
        block=INSTANT,
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
    ),
    WS100SensorDescription(
        key="active_power",
        block=INSTANT,
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
    ),
    WS100SensorDescription(
        key="apparent_power",
        block=INSTANT,
        device_class=SensorDeviceClass.APPARENT_POWER,
        native_unit_of_measurement=UnitOfApparentPower.VOLT_AMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_registry_enabled_default=False,
    ),
    WS100SensorDescription(
        key="reactive_power",
        block=INSTANT,
        device_class=SensorDeviceClass.REACTIVE_POWER,
        native_unit_of_measurement=UnitOfReactivePower.VOLT_AMPERE_REACTIVE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_registry_enabled_default=False,
    ),
    WS100SensorDescription(
        key="frequency",
        block=INSTANT,
        device_class=SensorDeviceClass.FREQUENCY,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        entity_registry_enabled_default=False,
    ),
    WS100SensorDescription(
        key="power_factor",
        block=INSTANT,
        device_class=SensorDeviceClass.POWER_FACTOR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        entity_registry_enabled_default=False,
    ),
    _energy("active_energy_import", enabled=True),
    _energy("active_energy_export", enabled=True),
    # The meter can be set to import - export, so the total may go down.
    _energy("active_energy_total", enabled=False, state_class=SensorStateClass.TOTAL),
    _reactive_energy("reactive_energy_import"),
    _reactive_energy("reactive_energy_export"),
    _reactive_energy("reactive_energy_total", SensorStateClass.TOTAL),
    _demand("active_demand_import"),
    _demand("active_demand_import_max"),
    _demand("active_demand_export"),
    _demand("active_demand_export_max"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WS100ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors of one meter."""
    async_add_entities(
        WS100Sensor(entry.runtime_data, description) for description in SENSORS
    )


class WS100Sensor(CoordinatorEntity[WS100Coordinator], SensorEntity):
    """One measured value."""

    _attr_has_entity_name = True
    entity_description: WS100SensorDescription

    def __init__(
        self, coordinator: WS100Coordinator, description: WS100SensorDescription
    ) -> None:
        """Set up the sensor; the context tells the coordinator which block to read."""
        super().__init__(coordinator, context=description.block.name)
        self.entity_description = description
        info = coordinator.info
        self._attr_unique_id = f"{info.serial_number}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, info.serial_number)},
            manufacturer=MANUFACTURER,
            model=MODEL,
            name=coordinator.config_entry.title,
            serial_number=info.serial_number,
            sw_version=info.firmware,
            hw_version=info.hardware,
        )

    @property
    def native_value(self) -> float | None:
        """Return the last value read."""
        return self.coordinator.data.get(self.entity_description.key)
