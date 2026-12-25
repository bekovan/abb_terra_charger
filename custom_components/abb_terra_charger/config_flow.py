"""Config flow for ABB Terra Charger."""

import asyncio
import logging
from typing import Any

from modbus_connection import ModbusError, ModbusTcpParams
import probatio

from homeassistant import config_entries
from homeassistant.components import modbus
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.exceptions import HomeAssistantError

from .const import CONF_UNIT_ID, DOMAIN
from .vendor.modern import decode_serial_number

_LOGGER = logging.getLogger(__name__)

CONNECT_TIMEOUT = 20

STEP_USER_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_HOST): str,
        probatio.Required(CONF_PORT, default=502): int,
        probatio.Required(CONF_UNIT_ID, default=1): int,
    }
)


class TerraChargerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for ABB Terra Charger."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                serial_number = await self._async_test_connection(user_input)
            except (HomeAssistantError, ModbusError, TimeoutError, OSError) as err:
                # Connection failures are reported to the user as a form error.
                _LOGGER.debug(
                    "Cannot connect to the ABB Terra Charger at %s:%s: %s",
                    user_input[CONF_HOST],
                    user_input[CONF_PORT],
                    err,
                )
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(serial_number)
                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=f"ABB Terra Charger ({serial_number})",
                    data=user_input,
                )

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_SCHEMA, errors=errors
        )

    async def _async_test_connection(self, user_input: dict[str, Any]) -> str:
        """Prove the connection and return the charger serial number."""
        params = ModbusTcpParams(
            host=user_input[CONF_HOST],
            port=user_input[CONF_PORT],
        )
        async with asyncio.timeout(CONNECT_TIMEOUT):
            async with modbus.async_get_temporary_unit(
                self.hass, params, user_input[CONF_UNIT_ID]
            ) as unit:
                regs = await unit.read_input_registers(address=16384, count=4)
                if len(regs) < 4:
                    raise HomeAssistantError("Could not read the charger serial number")
                await unit.read_input_registers(address=16396, count=1)
                return decode_serial_number(regs)
