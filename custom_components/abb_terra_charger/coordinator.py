"""DataUpdateCoordinator for ABB Terra Charger."""

import asyncio
import logging
import time
from datetime import timedelta

from modbus_connection import ModbusError, ModbusTcpParams

from homeassistant.components import modbus
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_UNIT_ID, DOMAIN
from .vendor.modern import TerraCharger, UpdateReport

_LOGGER = logging.getLogger(__name__)

FIRST_CONNECT_TIMEOUT = 20  # seconds, only until the link has worked once
FALLBACK_LIMIT_INVALID = 255.0
FALLBACK_REPAIR_INTERVAL = 300  # seconds between repair attempts

_CONNECTION_ERRORS = (HomeAssistantError, ModbusError, TimeoutError, OSError)

type TerraChargerConfigEntry = ConfigEntry[TerraDataUpdateCoordinator]


class TerraDataUpdateCoordinator(DataUpdateCoordinator[TerraCharger]):
    """Class to manage fetching data from the ABB Terra Charger."""

    config_entry: TerraChargerConfigEntry

    def __init__(self, hass: HomeAssistant, entry: TerraChargerConfigEntry) -> None:
        """Initialize."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=8),
        )
        self.charger: TerraCharger | None = None
        self._connected = False
        self._ever_connected = False
        self._fallback_repair_next_attempt = 0.0
        self._fallback_repair_logged = False

    @property
    def endpoint(self) -> str:
        """Return the configured Modbus endpoint for log messages."""
        data = self.config_entry.data
        return f"{data[CONF_HOST]}:{data[CONF_PORT]}"

    def _connection_failed(self, err: Exception) -> UpdateFailed:
        """Log a lost connection once and return the error to raise."""
        self._connected = False
        self._fallback_repair_next_attempt = 0.0
        self._fallback_repair_logged = False
        reason = str(err) or f"no answer within {FIRST_CONNECT_TIMEOUT} seconds"
        # Log the first failure of an outage only, so a charger that stays
        # offline does not fill the log every update interval.
        if self.last_update_success:
            _LOGGER.error(
                "Cannot connect to the ABB Terra Charger at %s: %s",
                self.endpoint,
                reason,
            )
        return UpdateFailed(
            f"Cannot connect to the ABB Terra Charger at {self.endpoint}: {reason}"
        )

    def _raise_for_failed_report(self, report: UpdateReport) -> None:
        """Raise for a failed readings block, log the non-critical ones."""
        if "readings" in report.failed:
            if not self._connected:
                raise report.failed["readings"]
            raise UpdateFailed(f"Failed parsing blocks: {report.failed}")
        if report.failed:
            _LOGGER.debug("Non-critical Modbus read failures: %s", report.failed)

    async def _async_repair_fallback_limit(self) -> None:
        """Rewrite an unexpected 255 A fallback limit to the safe 0 A.

        The charger can report 255 after a communication recovery. Writing
        0 A keeps it paused instead of applying an unlimited fallback.
        """
        if self.charger is None:
            return

        now = time.monotonic()
        if now < self._fallback_repair_next_attempt:
            return

        self._fallback_repair_next_attempt = now + FALLBACK_REPAIR_INTERVAL
        if not self._fallback_repair_logged:
            self._fallback_repair_logged = True
            _LOGGER.warning(
                "ABB Terra Charger at %s reports fallback current limit 255 A; "
                "rewriting it to 0 A",
                self.endpoint,
            )

        try:
            await self.charger.async_write_fallback_limit(0.0)
        except _CONNECTION_ERRORS as err:
            _LOGGER.warning(
                "Could not rewrite the fallback current limit at %s: %s",
                self.endpoint,
                err,
            )

    async def _async_update_data(self) -> TerraCharger:
        """Update data via library."""
        data = self.config_entry.data
        try:
            charger = self.charger
            if charger is None:
                params = ModbusTcpParams(
                    host=data[CONF_HOST],
                    port=data[CONF_PORT],
                )
                unit = modbus.async_get_unit(
                    self.hass, self.config_entry, params, data[CONF_UNIT_ID]
                )
                charger = TerraCharger(unit)
                self.charger = charger

            if self._connected:
                report = await charger.async_update()
            else:
                # Without a working link yet, bound the attempt so an
                # unreachable host errors out instead of hanging in silence.
                async with asyncio.timeout(FIRST_CONNECT_TIMEOUT):
                    report = await charger.async_update()

            # The device library stores read failures in the report instead of
            # raising them, so a connection that was never made ends up here.
            self._raise_for_failed_report(report)
        except UpdateFailed:
            raise
        except _CONNECTION_ERRORS as err:
            raise self._connection_failed(err) from err

        self._connected = True
        if not self._ever_connected:
            self._ever_connected = True
            _LOGGER.info("Connected to the ABB Terra Charger at %s", self.endpoint)
        elif not self.last_update_success:
            _LOGGER.info(
                "Connection to the ABB Terra Charger at %s restored", self.endpoint
            )

        if charger.settings.fallback_limit == FALLBACK_LIMIT_INVALID:
            await self._async_repair_fallback_limit()
        else:
            self._fallback_repair_next_attempt = 0.0
            self._fallback_repair_logged = False
        return charger
