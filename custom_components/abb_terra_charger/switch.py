"""Switch platform for ABB Terra Charger."""

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import TerraChargerConfigEntry, TerraDataUpdateCoordinator
from .entity import TerraChargerEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TerraChargerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the switch platform."""
    coordinator = entry.runtime_data
    async_add_entities([TerraChargingSwitch(coordinator)])


class TerraChargingSwitch(TerraChargerEntity, SwitchEntity):
    """Representation of a Terra Charger on/pause switch."""

    def __init__(self, coordinator: TerraDataUpdateCoordinator) -> None:
        """Initialize the switch."""
        super().__init__(coordinator)
        self._attr_name = "Charging"
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_charging_switch"

    @property
    def is_on(self) -> bool | None:
        """Return true if charger is not paused (current limit > 0)."""
        data = self.coordinator.data_or_none
        return None if data is None else data.settings.current_limit > 0

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Start charging."""
        await self.coordinator.data.async_start_charging()
        if self.coordinator.data.settings.current_limit == 0:
            await self.coordinator.data.async_write_current_limit(6)
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Pause charging by setting current limit to 0."""
        await self.coordinator.data.async_write_current_limit(0)
        await self.coordinator.async_request_refresh()
