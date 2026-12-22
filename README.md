# B+G E-Tech WS100 for Home Assistant

**English** | [Deutsch](https://github.com/anwa/ha-bg-ws100/blob/main/README.de.md)

Reads single-phase energy meters of the B+G E-Tech WS100 series (e.g.
WS100-1943) through a Modbus TCP gateway. Everything is set up in the UI, no
YAML needed. The integration uses Home Assistant's shared Modbus connections:
all meters behind one gateway share a single connection.

This is an unofficial project, not affiliated with B+G E-Tech.

## Requirements

- Home Assistant 2026.12 or newer
- Meters with RS485 set to the Modbus protocol, each with its own Modbus
  address
- A gateway from RS485 to Modbus TCP (e.g. Waveshare). Baud rate and parity
  are set on the gateway and must match the meter. Serial adapters connected
  directly and "RTU over TCP" are not supported.

## Installation

**Marketplace:** Open *Settings → Marketplace*, select *Add from link* and
enter `https://github.com/anwa/ha-bg-ws100`. Then open the repository in the
list and install it.

**Manually:** Copy the folder `custom_components/bg_ws100` to
`<config>/custom_components/` and restart Home Assistant.

## Setup

*Settings → Devices & services → Add integration → B+G E-Tech WS100*

Add one entry per meter: a name, the host and port of the gateway, and the
Modbus address. From the second meter on, the gateway and the next address
are already filled in. A meter is identified by its serial number.

- **Reconfigure** changes the host, port or Modbus address.
- **Configure** changes the reading interval (5 s, from 2 to 300 s).

**Moving from YAML:** A Modbus hub in the YAML configuration keeps a
connection of its own and does not share it. It is best to move all devices
behind a gateway at once and then remove the hub from the YAML file.

## Sensors

| Sensor | Enabled by default | Read |
|---|---|---|
| Voltage, current, power | yes | every interval |
| Apparent power, reactive power, frequency, power factor | no | every interval |
| Energy import, energy export | yes | every 60 s |
| Energy total | no | every 60 s |
| Reactive energy import, export, total | no | every 60 s |
| Import and export demand, each with its maximum | no | every 60 s |

"Energy total" depends on a setting of the meter (import only, export only,
sum or difference). For the energy dashboard, use "Energy import" and "Energy
export". The tariff counters (T1 to T4) are not read.

## When something goes wrong

- A lost answer is asked for again right away.
- If polls fail, the last values are kept for up to two polls. From the third
  one on, the sensors are unavailable.
- If a meter with a different serial number answers at the address, the entry
  does not start. This keeps the histories of two meters apart after a meter
  was replaced.
- The integration only reads. It never writes to the meter.

## Development

The registers come from the [manual of the WS100 series](https://data.xn--stromzhler-v5a.eu/manuals/bg_ws100serie_de.pdf)
(in German). The tests run a real Home Assistant core against a fake Modbus
gateway and need Python 3.14:

```
pip install -r requirements-test.txt
pytest
```

## License

[MIT](LICENSE)
