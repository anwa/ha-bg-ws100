"""Read one WS100 over a Modbus unit handed out by Home Assistant."""

from __future__ import annotations

import logging

from modbus_connection import (
    ClientClosedError,
    ModbusConnectionError,
    ModbusProtocolError,
    ModbusTimeoutError,
    ModbusUnit,
)

from .registers import (
    IDENTITY_ADDRESS,
    IDENTITY_COUNT,
    Block,
    MeterInfo,
    decode_identity,
)

_LOGGER = logging.getLogger(__name__)

REQUEST_TIMEOUT = 2.0
# RS-485 gateways need a short pause between two requests.
MESSAGE_SPACING = 0.05

# A lost or garbled frame. An exception response means the meter did answer.
_LOST_FRAME = (ModbusTimeoutError, ModbusConnectionError, ModbusProtocolError)


class NotAWS100Error(Exception):
    """The device answered, but not like a WS100."""


class WS100Meter:
    """A WS100. Only ever reads, never writes to the meter."""

    def __init__(self, unit: ModbusUnit) -> None:
        """Wrap the unit; no I/O happens here."""
        self._unit = unit
        unit.require_timeout(REQUEST_TIMEOUT)
        unit.set_message_spacing(MESSAGE_SPACING)

    async def async_identify(self) -> MeterInfo:
        """Read serial number and versions."""
        words = await self._async_read(IDENTITY_ADDRESS, IDENTITY_COUNT)
        if (info := decode_identity(words)) is None:
            raise NotAWS100Error
        return info

    async def async_read_block(self, block: Block) -> dict[str, float]:
        """Read all values of a block."""
        return block.decode(await self._async_read(block.address, block.count))

    async def _async_read(self, address: int, count: int) -> list[int]:
        """Read registers, asking once more if the answer got lost."""
        try:
            return await self._unit.read_holding_registers(address, count)
        except ClientClosedError:
            raise
        except _LOST_FRAME as err:
            _LOGGER.debug("Asking again for 0x%04X: %s", address, err)
        return await self._unit.read_holding_registers(address, count)
