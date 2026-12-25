"""Button platform for ABB Terra Charger."""

from homeassistant.components.button import ButtonEntity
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
    """Set up the button platform."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            TerraStartChargingButton(coordinator),
            TerraStopChargingButton(coordinator),
        ]
    )


class TerraStartChargingButton(TerraChargerEntity, ButtonEntity):
    """Representation of a Terra Charger start button."""

    def __init__(self, coordinator: TerraDataUpdateCoordinator) -> None:
        """Initialize the button."""
        super().__init__(coordinator)
        self._attr_name = "Start Charging Session"
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_start_charging"

    async def async_press(self) -> None:
        """Handle the button press."""
        await self.coordinator.data.async_start_charging()


class TerraStopChargingButton(TerraChargerEntity, ButtonEntity):
    """Representation of a Terra Charger stop button."""

    def __init__(self, coordinator: TerraDataUpdateCoordinator) -> None:
        """Initialize the button."""
        super().__init__(coordinator)
        self._attr_name = "Stop Charging Session"
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_stop_charging"

    async def async_press(self) -> None:
        """Handle the button press."""
        await self.coordinator.data.async_stop_charging()
