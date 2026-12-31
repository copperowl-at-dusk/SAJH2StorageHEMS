"""Constants: configuration keys, defaults and value tables of the main sensors."""

DOMAIN = "ampere_modbus"
ATTR_MANUFACTURER = "SAJ"   # maker of the inverter (also inside the Ampere.StoragePro)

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
CONF_EXPERT_PW_HASH = "expert_password_hash"   # PBKDF2 hash, never the password itself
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

# The text tables of the main sensors (working mode, flow directions, fault codes) are in core_values.py.
# Options of the grid charging, forecast and absence features.
CONF_TIBBER_HOME = "tibber_home"
CONF_PV_FORECAST_ENTITY = "pv_forecast_entity"
CONF_ABSENCE_CALENDAR = "absence_calendar"
CONF_EXTRA_CALENDAR = "extra_calendar"   # periods of higher demand (parties, preparations)
# Own solar forecast (Open-Meteo, Forecast.Solar, Solcast; see solar_ha.py).
CONF_SOLAR_ENABLED = "solar_forecast_enabled"
CONF_SOLAR_NN = "solar_nn_correction"        # R06: neural correction of the solar forecast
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

# Shadow balance tolerance (regulation overshoot of a zero-export control is not "battery into the grid").
CONF_SHADOW_DEADBAND_KW = "shadow_deadband_kw"        # simultaneous export + discharge up to this power per poll
CONF_SHADOW_TOL_KWH = "shadow_tolerance_kwh"          # warn only above this daily energy …
CONF_SHADOW_TOL_PCT = "shadow_tolerance_pct"          # … and above this share of the day's discharge
DEFAULT_SHADOW_DEADBAND_KW = 0.1
DEFAULT_SHADOW_TOL_KWH = 0.1
DEFAULT_SHADOW_TOL_PCT = 1.0
