"""A real Home Assistant core against a fake Modbus TCP gateway.

The helper package pytest-homeassistant-custom-component lags behind the Home
Assistant release this integration needs, so the core is set up here.
"""

import asyncio
from pathlib import Path
import struct
import sys

import pytest

from homeassistant import bootstrap, config_entries, loader
from homeassistant.core import HomeAssistant

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))


def words(hex_words: str) -> list[int]:
    """Parse registers written as hexadecimal words."""
    return [int(word, 16) for word in hex_words.split()]


# Values read from a real meter, except for the made-up serial number.
IDENTITY = "0012 3456 7890 001f 0065 0065"
INSTANT = "0003 81d0 0000 06fb 0000 0115 0000 019a ffff fef6 01f4 029e"


class FakeGateway:
    """A Modbus TCP gateway with WS100 meters behind it."""

    def __init__(self) -> None:
        """Start with one meter at address 31."""
        self.meters: dict[int, dict[int, int]] = {}
        self.requests: list[tuple[int, int, int]] = []
        self.functions: set[int] = set()
        self.connections = 0
        self.lose = 0
        self.silent = False
        self.illegal: set[int] = set()
        self.port = 0
        self._server: asyncio.Server | None = None
        self._writers: set[asyncio.StreamWriter] = set()
        self.add_meter(31)

    def add_meter(self, unit: int, identity: str = IDENTITY) -> None:
        """Add a meter."""
        registers = dict.fromkeys(range(0x0100, 0x0188), 0)
        self.meters[unit] = registers
        self.set(unit, 0x0100, INSTANT)
        self.set(unit, 0x010E, "0009 d725")
        self.set(unit, 0x0118, "0000 0064")
        self.set(unit, 0x0122, "0009 d725")
        self.set(unit, 0x0136, "000c cb27")
        self.set(unit, 0x0176, "0000 0b2e 0000 1445")
        self.set(unit, 0x1000, identity)

    def set(self, unit: int, address: int, hex_words: str) -> None:
        """Write registers of a meter."""
        for offset, word in enumerate(words(hex_words)):
            self.meters[unit][address + offset] = word

    async def start(self) -> None:
        """Listen on a free port."""
        self._server = await asyncio.start_server(self._serve, "127.0.0.1", self.port)
        self.port = self._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        """Drop all links."""
        assert self._server
        self._server.close()
        for writer in list(self._writers):
            writer.close()
        await asyncio.sleep(0)

    async def _serve(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        self.connections += 1
        self._writers.add(writer)
        try:
            while True:
                header = await reader.readexactly(7)
                transaction, _, length, unit = struct.unpack(">HHHB", header)
                pdu = await reader.readexactly(length - 1)
                function, address, count = struct.unpack(">BHH", pdu[:5])
                self.requests.append((unit, address, count))
                self.functions.add(function)
                if self.silent or unit not in self.meters:
                    continue
                if self.lose:
                    self.lose -= 1
                    continue
                registers = self.meters[unit]
                asked = range(address, address + count)
                if address in self.illegal or any(a not in registers for a in asked):
                    answer = struct.pack(">BB", function | 0x80, 2)
                else:
                    data = b"".join(registers[a].to_bytes(2) for a in asked)
                    answer = struct.pack(">BB", function, len(data)) + data
                writer.write(
                    struct.pack(">HHHB", transaction, 0, len(answer) + 1, unit) + answer
                )
                await writer.drain()
        except asyncio.IncompleteReadError, ConnectionError:
            pass
        finally:
            self._writers.discard(writer)
            writer.close()


@pytest.fixture
async def gateway():
    """A running gateway."""
    fake = FakeGateway()
    await fake.start()
    yield fake
    await fake.stop()


@pytest.fixture(autouse=True)
def fast_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    """Do not wait two seconds for every lost answer."""
    monkeypatch.setattr("custom_components.bg_ws100.meter.REQUEST_TIMEOUT", 0.2)
    monkeypatch.setattr("modbus_connection.tmodbus.DEFAULT_TIMEOUT", 0.2, raising=False)


@pytest.fixture
async def hass(tmp_path: Path):
    """A running Home Assistant that finds the integration."""
    hass = HomeAssistant(str(tmp_path))
    hass.config.skip_pip = True
    loader.async_setup(hass)
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    await bootstrap.async_load_base_functionality(hass)
    integration = loader.Integration.resolve_from_root(
        hass, sys.modules["custom_components"], "bg_ws100"
    )
    assert integration
    hass.data[loader.DATA_CUSTOM_COMPONENTS] = {"bg_ws100": integration}
    yield hass
    await hass.async_stop(force=True)
