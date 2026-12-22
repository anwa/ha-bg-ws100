"""Decoding, checked against values read from real meters."""

import pytest

from custom_components.bg_ws100.registers import (
    ACTIVE_ENERGY,
    BLOCKS,
    INSTANT,
    decode_identity,
)

from .conftest import words


def test_instant_values_of_a_real_meter() -> None:
    """Voltage 0x0100 to power factor 0x010B, with a negative reactive power."""
    raw = words("0003 81d0 0000 06fb 0000 0115 0000 019a ffff fef6 01f4 029e")
    assert INSTANT.decode(raw) == {
        "voltage": 229.84,
        "current": 1.787,
        "active_power": 277,
        "apparent_power": 410,
        "reactive_power": -266,
        "frequency": 50.0,
        "power_factor": 0.67,
    }


def test_energy_is_taken_from_the_right_registers() -> None:
    """Tariff registers between the totals are skipped."""
    raw = [0] * ACTIVE_ENERGY.count
    raw[0:2] = [0x0009, 0xD725]
    raw[10:12] = [0, 100]
    raw[20:22] = [0xFFFF, 0xFFFF]
    assert ACTIVE_ENERGY.decode(raw) == {
        "active_energy_import": 6449.01,
        "active_energy_export": 1.0,
        "active_energy_total": -0.01,
    }


def test_blocks_are_small_and_do_not_share_keys() -> None:
    """Short requests get lost less often on a busy gateway."""
    keys = [register.key for block in BLOCKS for register in block.registers]
    assert len(keys) == len(set(keys))
    assert [(b.address, b.count) for b in BLOCKS] == [
        (0x0100, 12),
        (0x010E, 22),
        (0x012C, 22),
        (0x0176, 8),
    ]


def test_a_short_answer_is_refused() -> None:
    """Never publish values from a truncated answer."""
    with pytest.raises(ValueError, match="Expected 12"):
        INSTANT.decode([0] * 11)


def test_identity() -> None:
    """The serial number is stored as twelve decimal digits."""
    info = decode_identity(words("0012 3456 7890 001f 0065 0066"))
    assert info
    assert (info.serial_number, info.firmware, info.hardware) == (
        "001234567890",
        "101",
        "102",
    )


@pytest.mark.parametrize(
    "raw", ["0000 0000 0000 0001 0065 0065", "00ab 3456 7890 0001 0065 0065", "0012"]
)
def test_other_devices_are_not_a_ws100(raw: str) -> None:
    """Zeros, letters or too few registers are no serial number."""
    assert decode_identity(words(raw)) is None
