"""Common entity base for ABB Terra Charger."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import TerraDataUpdateCoordinator


class TerraChargerEntity(CoordinatorEntity[TerraDataUpdateCoordinator]):
    """Base entity for the ABB Terra Charger device."""

    _attr_has_entity_name = True

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device information with live firmware and serial number."""
        data = self.coordinator.data_or_none
        readings = data.readings if data else None
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.config_entry.entry_id)},
            name="ABB Terra Charger",
            manufacturer="ABB",
            model="Terra Charger",
            sw_version=(
                readings.firmware_version
                if readings and readings.firmware_version != "UNKNOWN"
                else None
            ),
            serial_number=(
                readings.serial_number
                if readings and readings.serial_number != "UNKNOWN"
                else None
            ),
        )
