"""Main values of the inverter: which registers are read in which block and how they become values.

These are the values behind the main sensors (status, battery, PV, flows, energy counters,
device information, BMS summary).  The table is written for this project from the SAJ
protocol "H2-36K-S2 single phase communication protocol" (2022-12-02): addresses, types and
scales match ``registers.py`` (a test keeps both in line), the fault texts are the code names
of section 4.6.  No Home Assistant dependency, standard library only.

The read blocks keep the start addresses and lengths that have proved stable next to other
Modbus clients (KiwiGrid): they leave out the reserved ranges around 0x4087 and
0x40D7–0x4166, which some SAJ H2 answer with errors.  The keys of the values are the keys of
the sensors and must not change, otherwise entity IDs, history and dashboards break.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

# ----------------------------------------------------------------------
# Data model
# ----------------------------------------------------------------------


@dataclass(frozen=True)
class Value:
    """One value inside a block."""

    key: str                      # key in the data of the hub = key of the sensor
    address: int                  # Modbus address (holding register)
    kind: str = "u16"             # u16 | i16 | u32 | text
    scale: float = 1.0            # factor on the raw value
    digits: Optional[int] = None  # rounding after scaling (None: as delivered)
    length: int = 1               # number of registers (text: 10 = 20 characters)


@dataclass(frozen=True)
class CoreBlock:
    """A contiguous range read in one request."""

    name: str
    start: int
    count: int
    values: tuple[Value, ...]
    skip_invalid: bool = False    # raw 0xFFFF / 0x7FFF -> None (BMS block)
    retries: Optional[int] = None  # None: default retries of the hub


def _v(key: str, address: int, kind: str = "u16", scale: float = 1.0, digits: Optional[int] = None,
       length: int = 1) -> Value:
    return Value(key, address, kind, scale, digits, length)


def _counters(start: int, names: list[str]) -> tuple[Value, ...]:
    """Energy counters: one 32-bit value (0.01 kWh) per name, one after the other."""
    return tuple(_v(name, start + 2 * i, "u32", 0.01, 2) for i, name in enumerate(names))


def _periods(base: str) -> list[str]:
    return [f"daily{base}", f"month{base}", f"year{base}", f"total{base}"]


# ----------------------------------------------------------------------
# Blocks
# ----------------------------------------------------------------------
# Device information (read once; the software and hardware versions are given in thousandths).
INFO = CoreBlock("inverter_data", 0x8F00, 29, (
    _v("devicetype", 0x8F00),
    _v("subtype", 0x8F01),
    _v("commver", 0x8F02, scale=0.001, digits=3),
    _v("serialnumber", 0x8F03, "text", length=10),
    _v("productcode", 0x8F0D, "text", length=10),
    *(_v(key, 0x8F17 + i, scale=0.001, digits=3) for i, key in enumerate(
        ("dv", "mcv", "scv", "disphwversion", "ctrlhwversion", "powerhwversion"))),
))

# Working mode and the three fault words (display board, master, master 2).
STATUS = CoreBlock("device_data", 0x4004, 7, (
    _v("devicestatus_raw", 0x4004),
    _v("_fault_display", 0x4005, "u32"),
    _v("_fault_master", 0x4007, "u32"),
    _v("_fault_master2", 0x4009, "u32"),
))

# Grid voltage of the three phases and the frequency (checked for plausibility, see grid_ac()).
GRID_AC = CoreBlock("grid_ac_data", 0x4031, 15, (
    _v("grid_voltage_l1", 0x4031, scale=0.1, digits=1),
    _v("grid_frequency", 0x4033, scale=0.01, digits=2),
    _v("grid_voltage_l2", 0x4038, scale=0.1, digits=1),
    _v("grid_voltage_l3", 0x403F, scale=0.1, digits=1),
))

# Battery and PV strings 1 and 2 (0x406B/0x406C and 0x4070 lie in the block but are not used).
DC = CoreBlock("realtime_data", 0x4069, 17, (
    _v("batteryvoltage", 0x4069, scale=0.1, digits=1),
    _v("batterycurrent", 0x406A, "i16", 0.01, 2),
    _v("batterypower", 0x406D, "i16", digits=0),
    _v("batterytemperature", 0x406E, "i16", 0.1, 0),
    _v("batterypercent", 0x406F, scale=0.01, digits=0),
    *(_v(f"pv{n}{field}", 0x4071 + 3 * (n - 1) + i, scale=scale, digits=digits)
      for n in (1, 2)
      for i, (field, scale, digits) in enumerate((("volt", 0.1, 1), ("curr", 0.01, 2), ("power", 1.0, 0)))),
))

# Energy flow directions and the grid power measured by the internal CT (0x40A1).
FLOW = CoreBlock("realtime_data", 0x4095, 19, (
    _v("pvflow", 0x4095, "i16"),
    _v("batteryflow", 0x4096, "i16"),
    _v("gridflow", 0x4097, "i16"),
    _v("gridpower", 0x40A1, "i16"),
))

# Energy counters: PV, battery charge and discharge (0x40BF), grid import and export (0x4167).
ENERGY = CoreBlock("longterm_data", 0x40BF, 24, _counters(
    0x40BF, _periods("pvgeneration") + _periods("chargebattery") + _periods("dischargebattery")))
GRID_ENERGY = CoreBlock("longterm_data", 0x4167, 16, _counters(
    0x4167, _periods("gridimportenergy") + _periods("gridexportenergy")))

# BMS summary and the first battery module (SOC, SOH, voltage, current, temperature, cycles).
BMS = CoreBlock("battery_health_data", 0xA000, 0x12, (
    _v("battery_module_count", 0xA000),
    _v("battery_capacity_ah", 0xA001),
    _v("battery_available_capacity", 0xA00A),
    _v("battery_online_mask", 0xA00B),
    _v("battery_1_soc", 0xA00C, scale=0.01, digits=2),
    _v("battery_1_soh", 0xA00D, scale=0.01, digits=2),
    _v("battery_1_voltage", 0xA00E, scale=0.1, digits=1),
    _v("battery_1_current", 0xA00F, "i16", 0.01, 2),
    _v("battery_1_temperature", 0xA010, "i16", 0.1, 1),
    _v("battery_1_cycles", 0xA011),
), skip_invalid=True, retries=0)

#: Read order within one poll (groups of blocks that form one read step).
STEPS: tuple[tuple[str, tuple[CoreBlock, ...]], ...] = (
    ("device_data", (STATUS,)),
    ("realtime_data", (DC, FLOW)),
    ("grid_ac_data", (GRID_AC,)),
    ("longterm_data", (ENERGY, GRID_ENERGY)),
    ("battery_health_data", (BMS,)),
)
ALL_BLOCKS: tuple[CoreBlock, ...] = (INFO, STATUS, GRID_AC, DC, FLOW, ENERGY, GRID_ENERGY, BMS)

# ----------------------------------------------------------------------
# Texts (SAJ protocol, register 4004H, 4095H–4097H and section 4.6)
# ----------------------------------------------------------------------
WORKING_MODES = {   # wording of register 4004H in the protocol (kept, automations may compare it)
    0: "Initialization", 1: "Waiting", 2: "Running", 3: "Offnet mode, used for energy storage",
    4: "Grid on-load mode, used for energy storage",
    5: "Fault", 6: "Update", 7: "Test", 8: "Self-checking", 9: "Reset",
}
PV_FLOW = {1: "PV energy flow", 0: "PV no output"}
BATTERY_FLOW = {1: "Battery discharge", 0: "No battery energy flow", -1: "Battery charge"}
GRID_FLOW = {1: "Grid output", 0: "No grid energy flow", -1: "Grid input"}

# Fault code names per bit 0–31 (None = reserved).  The protocol numbers all 96 bits through:
# master word bits 1–32, master word 2 bits 33–64, display board word bits 65–96.
_DISPLAY = (
    "Lost Com.H<->M Err", "Meter Lost Com Warn", "HMI Eeprom Err", "HMI RTC Err", "BMS Device Err",
    "BMS Lost.Conn Warn", None, None, None, None, None,
    "RVoltHighFault", "RVoltLowFault", "SVoltHighFault", "SVoltLowFault", "TVoltHighFault",
    # Bit 16: the protocol writes "SVoltLowFault" a second time; it is the low voltage of phase T.
    "TVoltLowFault", "FreqHighFault", "FreqLowFault", None, None, None, None, "NoGridFault",
    "PVInputModeFault", "HWPVCurrHighFault", "PVVolHighFault", "HWBusVoltHighFault", None, None, None, None,
)
_MASTER = (
    "Master Bus Voltage High", "Master Bus Voltage Low", "Master Grid Phase Error",
    "Master PV Voltage High Error", "Master Islanding Error", None, "Master PVInput Error",
    "Communication between DSP and PC lost", "Master HW Bus Voltage High", "Master HW PV Current High",
    None, "Master HW Inv Current High", None, None, "Master Grid NE Voltage Error", "Master DRM0 Error",
    "Master Fan1 Error", "Master Fan2 Error", "Master Fan3 Error", "Master Fan4 Error", "Master Arc Error",
    "Master SW PV Current High", "Master Battery Voltage High", "Master Battery Current High",
    "Master Battery Charge Voltage High", "Master Battery OverLoad", "Master Battery SoftConnet TimeOut",
    "Master Output OverLoad", "Master Battery Open Circuit Error", "Master Battery Discharge Voltage Low",
    "Authority expires", "Lost Communication D<->C",
)
_MASTER2 = (
    "Master Relay Error", "Master EEPROM Error", "Master Temperature High Error",
    "Master Temperature Low Error", "Master Lost Communication M<->S", "Master GFCI Device Error",
    "Master DCI Device Error", "Master Current Sensor Error", "Master Phase1 Voltage High",
    "Master Phase1 Voltage Low", "Master Phase2 Voltage High", "Master Phase2 Voltage Low",
    "Master Phase3 Voltage High", "Master Phase3 Voltage Low", "Master Voltage 10Min High",
    "Master OffGrid Voltage Low", None, "Master Grid Frequency High", "Master Grid Frequency Low", None,
    "Master Phase1 DCV Error", "Master Phase2 DCV Error", "Master Phase3 DCV Error", "Master No Grid Error",
    None, None, "Master GFCI Error", "Master Phase1 DCI Error", "Master Phase2 DCI Error",
    "Master Phase3 DCI Error", "Master ISO Error", "Master Bus Voltage Balance Error",
)
#: (key of the fault word, first overall bit number, names) in the order of the text.
FAULT_WORDS = (("_fault_display", 65, _DISPLAY), ("_fault_master", 1, _MASTER), ("_fault_master2", 33, _MASTER2))
FAULT_TEXT_MAX = 254   # Home Assistant limits a state to 255 characters

# Plausible grid values; outside them a reading counts as a measuring gap.
GRID_VOLTAGE_RANGE = (100.0, 300.0)
GRID_FREQUENCY_RANGE = (45.0, 55.0)


# ----------------------------------------------------------------------
# Conversion
# ----------------------------------------------------------------------
def _raw(kind: str, words: list[int]) -> Any:
    w0 = int(words[0]) & 0xFFFF
    if kind == "u16":
        return w0
    if kind == "i16":
        return w0 - 0x10000 if w0 & 0x8000 else w0
    if kind == "u32":
        return (w0 << 16) | (int(words[1]) & 0xFFFF)
    if kind == "text":
        data = b"".join((int(w) & 0xFFFF).to_bytes(2, "big") for w in words)
        return data.split(b"\x00", 1)[0].decode("ascii", errors="replace").strip()
    raise ValueError(f"unknown kind {kind}")


def convert(value: Value, words: list[int], skip_invalid: bool = False) -> Any:
    """Value from its register words (scaled and rounded as given in the table)."""
    if skip_invalid and (int(words[0]) & 0xFFFF) in (0xFFFF, 0x7FFF):
        return None
    raw = _raw(value.kind, words)
    if value.kind == "text":
        return raw
    number = raw * value.scale if value.scale != 1 else raw
    return round(number, value.digits) if value.digits is not None else number


def decode(block: CoreBlock, words: list[int]) -> dict[str, Any]:
    """All values of a block from its words; values beyond a short answer stay out."""
    out: dict[str, Any] = {}
    for value in block.values:
        offset = value.address - block.start
        need = 2 if value.kind == "u32" else value.length
        chunk = words[offset: offset + need]
        if len(chunk) < need:
            continue
        out[value.key] = convert(value, chunk, block.skip_invalid)
    return out


def fault_text(values: dict[str, Any]) -> str:
    """Names of all set fault bits, display board first (as the inverter reports them)."""
    names: list[str] = []
    for key, first_bit, table in FAULT_WORDS:
        word = int(values.get(key) or 0)
        for bit, name in enumerate(table):
            if word & (1 << bit):
                names.append(name or f"Reserved (bit {first_bit + bit})")
    return ", ".join(names).strip()[:FAULT_TEXT_MAX]


def derive(values: dict[str, Any]) -> dict[str, Any]:
    """Values that follow from others: status texts, operating mode, PV total, fault text."""
    out = {k: v for k, v in values.items() if not k.startswith("_")}
    if "devicestatus_raw" in values:
        mode = values["devicestatus_raw"]
        out["devicestatus"] = WORKING_MODES.get(mode, "Unknown")
        out["island_mode"] = mode == 3
        out["grid_mode"] = mode == 4
    if any(key in values for key, _, _ in FAULT_WORDS):
        out["deviceerror"] = fault_text(values)
    for key, texts in (("pvflow", PV_FLOW), ("batteryflow", BATTERY_FLOW), ("gridflow", GRID_FLOW)):
        if key in values:
            out[f"{key}text"] = texts.get(values[key], "Unknown")
    if "pv1power" in values and "pv2power" in values:
        out["totalpvpower"] = values["pv1power"] + values["pv2power"]
    return out


def grid_ac_plausible(values: dict[str, Any]) -> bool:
    """All three voltages and the frequency lie in their plausible ranges."""
    lo, hi = GRID_VOLTAGE_RANGE
    flo, fhi = GRID_FREQUENCY_RANGE
    try:
        return (all(lo <= float(values[k]) <= hi for k in ("grid_voltage_l1", "grid_voltage_l2", "grid_voltage_l3"))
                and flo <= float(values["grid_frequency"]) <= fhi)
    except (KeyError, TypeError, ValueError):
        return False


def grid_ac_all_zero(values: dict[str, Any]) -> bool:
    """A reading of only zeros (the inverter answers like this for a moment now and then)."""
    return all(values.get(k) in (0, 0.0) for k in ("grid_voltage_l1", "grid_voltage_l2", "grid_voltage_l3", "grid_frequency"))
