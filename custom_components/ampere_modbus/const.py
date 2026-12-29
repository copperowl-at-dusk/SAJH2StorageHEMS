"""Constants: configuration keys, defaults and value tables of the main sensors."""

DOMAIN = "ampere_modbus"
ATTR_MANUFACTURER = "Ampere"

CONF_UNIT = "unit"

# Technical system configuration keys
CONF_BATTERY_NOMINAL_CAPACITY_KWH = "battery_nominal_capacity_kwh"
CONF_PV_NOMINAL_POWER_KW = "pv_nominal_power_kw"
CONF_INVERTER_NOMINAL_POWER_KW = "inverter_nominal_power_kw"
CONF_PV_FEED_IN_LIMIT_PERCENT = "pv_feed_in_limit_percent"
CONF_BASE_LOAD_W = "base_load_w"
CONF_FLEXIBLE_LOAD_AVAILABLE_W = "flexible_load_available_w"
CONF_MAX_STORAGE_CHARGE_POWER_W = "max_storage_charge_power_w"
CONF_CLIPPING_SAFETY_RESERVE_W = "clipping_safety_reserve_w"

# Reading/writing of the complete register table
CONF_WRITE_ENABLED = "write_enabled"
CONF_EXPERT_WRITE = "expert_write"
CONF_WRITE_ADMIN_ONLY = "write_admin_only"   # changes that write to the inverter only by administrators
DEFAULT_WRITE_ADMIN_ONLY = True
CONF_DASHBOARD = "dashboard_auto"              # own dashboard "PV-Anlage" in the sidebar
DEFAULT_DASHBOARD = True
CONF_DASHBOARD_ADMIN = "dashboard_admin_only"  # show that dashboard to administrators only
DEFAULT_DASHBOARD_ADMIN = False
CONF_EXTENDED_READ = "extended_read"
DEFAULT_WRITE_ENABLED = False
DEFAULT_EXPERT_WRITE = False
DEFAULT_EXTENDED_READ = True

DEFAULT_NAME = "SAJ H2"   # new set-ups only; existing entities keep their names
DEFAULT_SCAN_INTERVAL = 15
DEFAULT_PORT = 502
DEFAULT_UNIT = 2

# Technical system defaults
DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH = 16.0
DEFAULT_PV_NOMINAL_POWER_KW = 8.0
DEFAULT_INVERTER_NOMINAL_POWER_KW = 6.0
DEFAULT_PV_FEED_IN_LIMIT_PERCENT = 60.0
DEFAULT_BASE_LOAD_W = 300.0
DEFAULT_FLEXIBLE_LOAD_AVAILABLE_W = 1700.0
DEFAULT_MAX_STORAGE_CHARGE_POWER_W = 6000.0
DEFAULT_CLIPPING_SAFETY_RESERVE_W = 500.0

# Text tables of the main sensors (values as delivered by the inverter).
DEVICE_STATUSSES = {
    0: "Initialization",
    1: "Waiting",
    2: "Running",
    3: "Offnet mode, used for energy storage",
    4: "Grid on-load mode, used for energy storage",
    5: "Fault",
    6: "Update",
    7: "Test",
    8: "Self-checking",
    9: "Reset",
}

PV_DIRECTION = {
    0: "No output",
    1: "Output",
}

BATTERY_DIRECTION = {
    1: "Battery discharge",
    0: "No battery flow",
    -1: "Battery charge",
}

GRID_DIRECTION = {
    1: "Grid output",
    0: "No grid flow",
    -1: "Grid input",
}

FAULT_MESSAGES = {
    0: {
        0x00000001: "Lost Com. H ↔ M Err",
        0x00000002: "Meter lost communication warning",
        0x00000004: "HIMI Eeprom error",
        0x00000008: "HMI RTC Err",
        0x00000010: "BMS Device Error",
        0x00000020: "BMS lost communication warning",
        0x00000040: "Reserved (bit 71)",
        0x00000080: "Reserved (bit 72)",
        0x00000100: "Reserved (bit 73)",
        0x00000200: "Reserved (bit 74)",
        0x00000400: "Reserved (bit 75)",
        0x00000800: "R Phase voltage high fault",
        0x00001000: "R Phase voltage low fault",
        0x00002000: "S Phase voltage high fault",
        0x00004000: "S Phase voltage low fault",
        0x00008000: "T Phase voltage high fault",
        0x00010000: "T Phase voltage low fault (PDF: SVoltLowFault)",
        0x00020000: "Frequency High Fault",
        0x00040000: "Frequency Low Fault ",
        0x00080000: "Reserved (bit 84)",
        0x00100000: "Reserved (bit 85)",
        0x00200000: "Reserved (bit 86)",
        0x00400000: "Reserved (bit 87)",
        0x00800000: "No Grid Fault",
        0x01000000: "PV Input Mode Fault",
        0x02000000: "Hardware HW PV Curr High Fault",
        0x04000000: "PV Voltage High Fault",
        0x08000000: "Hardware HW Bus Volt High Fault",
        0x10000000: "Reserved (bit 93)",
        0x20000000: "Reserved (bit 94)",
        0x40000000: "Reserved (bit 95)",
        0x80000000: "Reserved (bit 96)",
    },
    1: {
        0x00000001: "Master Bus Voltage High",
        0x00000002: "Master Bus Voltage Low",
        0x00000004: "Master Grid Phase Error",
        0x00000008: "Master PV Voltage High Error",
        0x00000010: "Master Islanding Error",
        0x00000020: "Reserved (bit 6)",
        0x00000040: "Master PV Input Error",
        0x00000080: "Communication between DSP and PC lost",
        0x00000100: "Master HW Bus Voltage High",
        0x00000200: "Master HW PV Current High",
        0x00000400: "Reserved (bit 11)",
        0x00000800: "Master HW Inv Current High",
        0x00001000: "Reserved (bit 13)",
        0x00002000: "Reserved (bit 14)",
        0x00004000: "Master Grid NE Voltage Error",
        0x00008000: "Master DRM0 Error",
        0x00010000: "Master Fan 1 Error",
        0x00020000: "Master Fan 2 Error",
        0x00040000: "Master Fan 3 Error",
        0x00080000: "Master Fan 4 Error",
        0x00100000: "Master Arc Error",
        0x00200000: "Master SW PV Current High",
        0x00400000: "Master Battery Voltage High",
        0x00800000: "Master Battery Current High",
        0x01000000: "Master Battery Charge Voltage High",
        0x02000000: "Master Battery Overload",
        0x04000000: "Master Battery Soft Connect Timeout",
        0x08000000: "Master Output Overload",
        0x10000000: "Master Battery Open Circuit Error",
        0x20000000: "Master Battery Discharge Voltage Low",
        0x40000000: "Authority expires",
        0x80000000: "Lost Communication D <-> C",
    },
    2: {
        0x80000000: "Bus Voltage Balance Error",
        0x40000000: "ISO Error",
        0x20000000: "Phase 3 DCI Error",
        0x10000000: "Phase 2 DCI Error",
        0x08000000: "Phase 1 DCI Error",
        0x04000000: "GFCI Error",
        0x02000000: "Reserved (bit 58)",
        0x01000000: "Reserved (bit 57)",
        0x00800000: "No Grid Error",
        0x00400000: "Phase 3 DCV Error",
        0x00200000: "Phase 2 DCV Error",
        0x00100000: "Phase 1 DCV Error",
        0x00080000: "Reserved (bit 52)",
        0x00040000: "Grid Frequency Low",
        0x00020000: "Grid Frequency High",
        0x00010000: "Reserved (bit 49)",
        0x00008000: "OffGrid Voltage Low",
        0x00004000: "Master Voltage 10 Min High",
        0x00002000: "Phase 3 Voltage Low",
        0x00001000: "Phase 3 Voltage High",
        0x00000800: "Phase 2 Voltage Low",
        0x00000400: "Phase 2 Voltage High",
        0x00000200: "Phase 1 Voltage Low",
        0x00000100: "Phase 1 Voltage High",
        0x00000080: "Current Sensor Error",
        0x00000040: "DCI Device Error",
        0x00000020: "GFCI Device Error",
        0x00000010: "Communication Error M <-> S",
        0x00000008: "Temperature Low Error",
        0x00000004: "Temperature High Error",
        0x00000002: "EEPROM Error",
        0x00000001: "Relay Error",
    },
}
# Options of the grid charging, forecast and absence features.
CONF_TIBBER_HOME = "tibber_home"
CONF_PV_FORECAST_ENTITY = "pv_forecast_entity"
CONF_ABSENCE_CALENDAR = "absence_calendar"
CONF_EXTRA_CALENDAR = "extra_calendar"   # periods of higher demand (parties, preparations)
# Own solar forecast (Open-Meteo, Forecast.Solar, Solcast; see solar_ha.py).
CONF_SOLAR_ENABLED = "solar_forecast_enabled"
CONF_PV_TILT = "pv_tilt"
CONF_PV_AZIMUTH = "pv_azimuth"
CONF_SOLCAST_API_KEY = "solcast_api_key"
CONF_SOLCAST_SITE = "solcast_site_id"
DEFAULT_SOLAR_ENABLED = False
DEFAULT_PV_TILT = 35.0
DEFAULT_PV_AZIMUTH = 0.0    # 0 = south, −90 = east, +90 = west
CONF_USE_OPEN_METEO = "solar_use_open_meteo"
CONF_USE_FORECAST_SOLAR = "solar_use_forecast_solar"
CONF_PV_LINK_PENDING = "pv_forecast_link_pending"     # enter the own solar sensor as PV forecast sensor at its first start
