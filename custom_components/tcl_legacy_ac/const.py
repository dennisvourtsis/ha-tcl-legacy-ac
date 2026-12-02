"""Constants for TCL Legacy AC."""

DOMAIN = "tcl_legacy_ac"
DEVTYPE = 0x4E2E
DEFAULT_SCAN_INTERVAL = 30

MIN_TEMP = 16
MAX_TEMP = 31

# Status frame (byte 7, bits 0-3) -> mode name
STATUS_MODE = {1: "cool", 2: "fan_only", 3: "dry", 4: "heat", 5: "auto"}
# Set frame (byte 8) mode codes
SET_MODE = {"cool": 0x03, "heat": 0x01, "dry": 0x07, "fan_only": 0x02, "auto": 0x08}

FAN_MODES = ["auto", "1", "2", "3", "4", "5"]
# Status frame fan value (byte 8, bits 4-6) -> fan mode
STATUS_FAN = {0: "auto", 1: "1", 4: "2", 2: "3", 5: "4", 3: "5"}
# Set frame fan code (byte 10, bits 0-2)
SET_FAN = {"auto": 0x00, "1": 0x02, "2": 0x03, "3": 0x05, "4": 0x06, "5": 0x07}
