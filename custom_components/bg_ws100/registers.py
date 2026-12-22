"""Register map of the WS100, from the manufacturer's manual for the WS100 series.

All registers are holding registers, high word first. Nothing here does any I/O.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class Register:
    """One measured value: a signed integer times 10^-decimals."""

    key: str
    address: int
    decimals: int
    words: int = 2


@dataclass(frozen=True, kw_only=True)
class Block:
    """Registers that are read with a single request."""

    name: str
    registers: tuple[Register, ...]
    interval: float
    """Seconds between two reads; 0 reads the block on every poll."""

    @property
    def address(self) -> int:
        """First register of the block."""
        return min(register.address for register in self.registers)

    @property
    def count(self) -> int:
        """Number of registers from the first to the last value."""
        return max(r.address + r.words for r in self.registers) - self.address

    def decode(self, words: Sequence[int]) -> dict[str, float]:
        """Turn the raw words of this block into values."""
        if len(words) != self.count:
            raise ValueError(f"Expected {self.count} registers, got {len(words)}")
        values = {}
        for register in self.registers:
            start = register.address - self.address
            raw = b"".join(
                word.to_bytes(2) for word in words[start : start + register.words]
            )
            number = int.from_bytes(raw, signed=True)
            values[register.key] = round(
                number / 10**register.decimals, register.decimals
            )
        return values


INSTANT = Block(
    name="instant",
    interval=0,
    registers=(
        Register(key="voltage", address=0x0100, decimals=3),
        Register(key="current", address=0x0102, decimals=3),
        Register(key="active_power", address=0x0104, decimals=0),
        Register(key="apparent_power", address=0x0106, decimals=0),
        Register(key="reactive_power", address=0x0108, decimals=0),
        Register(key="frequency", address=0x010A, decimals=1, words=1),
        Register(key="power_factor", address=0x010B, decimals=3, words=1),
    ),
)

ACTIVE_ENERGY = Block(
    name="active_energy",
    interval=60,
    registers=(
        Register(key="active_energy_import", address=0x010E, decimals=2),
        Register(key="active_energy_export", address=0x0118, decimals=2),
        Register(key="active_energy_total", address=0x0122, decimals=2),
    ),
)

REACTIVE_ENERGY = Block(
    name="reactive_energy",
    interval=60,
    registers=(
        Register(key="reactive_energy_import", address=0x012C, decimals=2),
        Register(key="reactive_energy_export", address=0x0136, decimals=2),
        Register(key="reactive_energy_total", address=0x0140, decimals=2),
    ),
)

DEMAND = Block(
    name="demand",
    interval=60,
    registers=(
        Register(key="active_demand_import", address=0x0176, decimals=1),
        Register(key="active_demand_import_max", address=0x0178, decimals=1),
        Register(key="active_demand_export", address=0x017A, decimals=1),
        Register(key="active_demand_export_max", address=0x017C, decimals=1),
    ),
)

BLOCKS = (INSTANT, ACTIVE_ENERGY, REACTIVE_ENERGY, DEMAND)

# Serial number (3 registers), Modbus ID, firmware version, hardware version.
IDENTITY_ADDRESS = 0x1000
IDENTITY_COUNT = 6


@dataclass(frozen=True, kw_only=True)
class MeterInfo:
    """Identity of a meter."""

    serial_number: str
    firmware: str
    hardware: str


def decode_identity(words: Sequence[int]) -> MeterInfo | None:
    """Return the identity, or None if this is not the answer of a WS100.

    The serial number is twelve decimal digits, one per hexadecimal digit.
    """
    if len(words) != IDENTITY_COUNT:
        return None
    serial = "".join(f"{word:04x}" for word in words[:3])
    if not serial.isdecimal() or not int(serial):
        return None
    return MeterInfo(
        serial_number=serial, firmware=str(words[4]), hardware=str(words[5])
    )
