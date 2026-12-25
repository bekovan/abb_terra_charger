"""Binary sensor platform for ABB Terra Charger."""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import TerraChargerConfigEntry, TerraDataUpdateCoordinator
from .entity import TerraChargerEntity

PARALLEL_UPDATES = 0

CHARGING_STATES = (4, 132)
PLUGGED_IN_STATES = (1, 2, 3, 4, 129, 130, 132, 133)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TerraChargerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensor platform."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            TerraBinarySensor(
                coordinator,
                "Charging",
                "charging",
                CHARGING_STATES,
            ),
            TerraBinarySensor(
                coordinator,
                "Plugged In",
                "plugged_in",
                PLUGGED_IN_STATES,
            ),
        ]
    )


class TerraBinarySensor(TerraChargerEntity, BinarySensorEntity):
    """Representation of a Terra Charger charging state binary sensor."""

    def __init__(
        self,
        coordinator: TerraDataUpdateCoordinator,
        name: str,
        key: str,
        active_states: tuple[int, ...],
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator)
        self._attr_name = name
        self._active_states = active_states
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"

    @property
    def is_on(self) -> bool | None:
        """Return True when the charging state is one of the active states."""
        if self.coordinator.data is None:
            return None
        value = self.coordinator.data.readings.charging_state
        if isinstance(value, int):
            value = value >> 8 & 0xFF
        return value in self._active_states
