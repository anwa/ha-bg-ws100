"""Constants for the B+G E-Tech WS100 integration."""

from typing import Final

DOMAIN: Final = "bg_ws100"
MANUFACTURER: Final = "B+G E-Tech"
MODEL: Final = "WS100"

CONF_UNIT_ID: Final = "unit_id"

DEFAULT_PORT: Final = 502
DEFAULT_SCAN_INTERVAL: Final = 5
MIN_SCAN_INTERVAL: Final = 2
MAX_SCAN_INTERVAL: Final = 300

# Polls in a row that may fail before the entities become unavailable.
MAX_FAILED_POLLS: Final = 3
