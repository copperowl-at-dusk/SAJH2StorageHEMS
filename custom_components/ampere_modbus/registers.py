"""Complete register table SAJ H2 / HS2 (also sold as Ampere.StoragePro).

Single source of truth for reading, writing and documentation.
Basis: SAJ "H2-36K-S2 single phase communication protocol" (2022-12-02, EN)
and the community table saj-modbus-h2.xlsx.  Deviations are recorded in the
field ``note``.  No Home Assistant dependency, standard library only.

The ``desc`` and ``note`` texts are German register descriptions (data, shown
as attributes); the ``name`` is the technical English name of the protocol.

Terms:
    dtype   u16, i16, u32, i32, str, time (hh:mm), hi/lo (one byte of a register),
            datetime (4 registers yyyy|MMdd|HHmm|sszz), raw (not evaluated)
    scale   factor on the raw value (ratio -1 -> 0.1).  Percentages with ratio -3
            are kept as percent with factor 0.1 (1000 = 100 %).
    access  R (read), RW (read/write), W (write only, command)
    tier    op      = operation (writable when "Allow writing" is on)
            expert  = expert (additionally needs "Expert mode")
            locked  = locked (never written: communication, protection,
                      grid-code rules, firmware, factory reset)
    group   read cadence: fast | medium | slow | config | static | none
"""

from __future__ import annotations

import math

import re
from dataclasses import dataclass, field, replace
from datetime import datetime, time
from typing import Any, Callable, Iterable, Optional

# ----------------------------------------------------------------------
# Data model
# ----------------------------------------------------------------------


@dataclass(frozen=True)
class Reg:
    """One register (or byte/field of a register) with everything needed to read and write it."""

    key: str
    address: int
    name: str
    desc: str = ""
    dtype: str = "u16"
    scale: float = 1.0
    unit: Optional[str] = None
    length: int = 1
    access: str = "R"
    tier: str = "locked"
    min: Optional[float] = None
    max: Optional[float] = None
    step: Optional[float] = None
    default: Optional[float] = None
    options: Optional[dict[int, str]] = None
    enabled: bool = False  # entity enabled by default in HA
    note: str = ""
    source: str = "PDF"

    @property
    def writable(self) -> bool:
        """Writable at all (access RW/W and tier op or expert)."""
        return self.access in ("RW", "W") and self.tier in ("op", "expert")

    @property
    def decimals(self) -> int:
        """Decimal places that follow from the scale (0.01 → 2)."""
        s = f"{self.scale:.6f}".rstrip("0")
        return len(s.split(".")[1]) if "." in s else 0


@dataclass(frozen=True)
class Block:
    """A contiguous range read in one request, with its read cadence group."""

    name: str
    start: int
    count: int
    group: str
    regs: tuple[Reg, ...] = field(default_factory=tuple)
    note: str = ""


# ----------------------------------------------------------------------
# Helpers to build the table
# ----------------------------------------------------------------------
def r(key, address, name, desc="", **kw) -> Reg:
    """Short constructor for table rows."""
    return Reg(key=key, address=address, name=name, desc=desc, **kw)


def _phase(prefix: str, base: int, fields: Iterable[tuple], label: str) -> list[Reg]:
    """The same fields for phases R, S and T, one block of fields after the other."""
    out: list[Reg] = []
    for p_index, phase in enumerate(("r", "s", "t")):
        flist = list(fields)
        for i, (suffix, nm, dt, sc, un, ds) in enumerate(flist):
            addr = base + p_index * len(flist) + i
            out.append(
                r(
                    f"{prefix}_{phase}_{suffix}",
                    addr,
                    f"{label} {phase.upper()} {nm}",
                    f"{label} Phase {phase.upper()}: {ds}",
                    dtype=dt,
                    scale=sc,
                    unit=un,
                )
            )
    return out


# Percent with 0.1 resolution (raw 1000 = 100 %).
PCT_PERMILLE = dict(scale=0.1, unit="%", min=0, max=110, step=0.1)

# Option tables (values as in the SAJ protocol).
# Writable app modes. Passive (3) is left out on purpose: in passive mode the battery can be
# discharged into the grid (0x3636/0x3638/0x363A), and this integration never lets the battery
# feed the grid (decision 31.12.2026). The value is still shown when the inverter reports it.
APP_MODES = {0: "Self-use", 1: "Time mode", 2: "Backup"}  # 3: "Passive" – commented out, see above
APP_MODES_READ = {**APP_MODES, 3: "Passive", 14: "Old/aging mode"}
DEVICE_TYPES = {
    0x55: "AS2 3-6K S (single phase HV AC coupled)",
    0x56: "AS2 5-10K S (single phase HV AC coupled)",
    0x5A: "H2 3-6K S2 (single phase hybrid)",
    0x5B: "H2 5-10K S3 (single phase hybrid, 3 MPPT)",
    0x5C: "HS2 3-6K S2 (single phase HV hybrid, 2 MPPT)",
    0x5D: "HS2 5-10K S3 (single phase HV hybrid, 3 MPPT)",
}
MPV_MODES = {
    0: "Initialization", 1: "Waiting", 2: "Running", 3: "Off-grid",
    4: "On-grid", 5: "Fault", 6: "Update", 7: "Test", 8: "Self-checking", 9: "Reset",
}
BAT_PROTOCOLS = {
    0: "No battery", 1: "Zheng Tai 485 (deleted)", 2: "Lead-acid", 3: "SAJ-CAN",
    4: "DYNESS-48V", 5: "Guo Neng 485 (deleted)", 6: "GH_485", 7: "GH_CAN",
    8: "Pai Neng CAN", 9: "WECO", 10: "UZ_CAN", 11: "easyLi-CAN", 12: "DYNESS-51V",
    13: "SAJ_B2", 20: "DYNESS-H (Da Qing)", 21: "Pylon SC0500 (Pai Neng)", 22: "SAJ CAN / B2_can",
}
BMS_TYPES = {0: "Not used", 2: "Lead-acid", 20: "DYNESS-H", 21: "Pylon SC0500", 22: "B2_can"}
BAT_TYPES = {1: "50 Ah", 2: "80 Ah", 3: "100 Ah"}
WEEKDAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")

# ----------------------------------------------------------------------
# 1. Device information 0x8F00 (static)
# ----------------------------------------------------------------------
DEVICE_INFO = [
    r("dev_type", 0x8F00, "Device Type", "Gerätetyp", options=DEVICE_TYPES, enabled=True),
    r("dev_subtype", 0x8F01, "Sub Type", "Leistungsklasse"),
    r("dev_comm_version", 0x8F02, "Comms Protocol Version", "Protokollversion", scale=0.001),
    r("dev_serial", 0x8F03, "Serial Number", "Seriennummer (20 Zeichen)", dtype="str", length=10),
    r("dev_product_code", 0x8F0D, "Product Code", "Produktcode (20 Zeichen)", dtype="str", length=10),
    r("dev_display_sw", 0x8F17, "Display Software Version", "Software Anzeige", scale=0.001),
    r("dev_master_sw", 0x8F18, "Master Ctrl Software Version", "Software Master-Regler", scale=0.001),
    r("dev_slave_sw", 0x8F19, "Slave Ctrl Software Version", "Software Slave-Regler", scale=0.001),
    r("dev_display_hw", 0x8F1A, "Display Board Hardware Version", "Hardware Anzeige", scale=0.001),
    r("dev_ctrl_hw", 0x8F1B, "Control Board Hardware Version", "Hardware Steuerplatine", scale=0.001),
    r("dev_power_hw", 0x8F1C, "Power Board Hardware Version", "Hardware Leistungsteil", scale=0.001),
]

# ----------------------------------------------------------------------
# 2. BMS/pack information 0x8E00 (static), 20 registers per BMS
# ----------------------------------------------------------------------
BMS_INFO: list[Reg] = []
for n in range(5):
    b = 0x8E00 + n * 0x14
    i = n + 1
    BMS_INFO += [
        r(f"bms{i}_type", b, f"BMS {i} Type", f"BMS {i} Typ", options=BMS_TYPES, enabled=(i == 1)),
        r(f"bms{i}_serial", b + 1, f"BMS {i} Serial", f"BMS {i} Seriennummer", dtype="str", length=8, enabled=(i == 1)),
        r(f"bms{i}_sw", b + 9, f"BMS {i} Software Version", f"BMS {i} Softwareversion", scale=0.001, enabled=(i == 1)),
        r(f"bms{i}_hw", b + 10, f"BMS {i} Hardware Version", f"BMS {i} Hardwareversion", scale=0.001, enabled=(i == 1)),
        r(f"bat{i}_type", b + 11, f"Battery Pack {i} Type", f"Batteriepack {i} Typ", options=BAT_TYPES),
        r(f"bat{i}_serial", b + 12, f"Battery Pack {i} Serial", f"Batteriepack {i} Seriennummer", dtype="str", length=8, enabled=(i == 1)),
    ]

# ----------------------------------------------------------------------
# 3. Real time 0x4000–0x4030
# ----------------------------------------------------------------------
STATUS = [
    r("inverter_time", 0x4000, "Inverter Time", "Uhrzeit des Wechselrichters", dtype="datetime", length=4, enabled=True),
    r("mpv_mode", 0x4004, "Inverter Working Mode", "Betriebszustand", options=MPV_MODES, note="im Hub bereits als devicestatus gelesen"),
    r("fault_display", 0x4005, "Fault Display Board", "Fehlerwort Anzeige/Slave (Bits s. Fehlertabelle 1)", dtype="u32", length=2),
    r("fault_master", 0x4007, "Fault Master", "Fehlerwort Master (Bits s. Fehlertabelle 2)", dtype="u32", length=2),
    r("fault_master2", 0x4009, "Fault Master 2", "Fehlerwort Master 2 (Bits s. Fehlertabelle 3)", dtype="u32", length=2),
    r("fault_bms", 0x400B, "BMS Fault Word", "BMS-Fehlerwort (im XLSX 'Reserve')", dtype="u32", length=2, enabled=True),
    r("error_count", 0x400F, "Error Count", "Anzahl Fehler-/Warnmeldungen", enabled=True),
    r("sink_temperature", 0x4010, "Heat Sink Temperature", "Kühlkörpertemperatur", dtype="i16", scale=0.1, unit="°C", enabled=True),
    r("ambient_temperature", 0x4011, "Internal Ambient Temperature", "Umgebungstemperatur laut Protokoll; misst im Gehäuse (an der Anlage über Kühlkörpertemperatur)", dtype="i16", scale=0.1, unit="°C", enabled=True),
    r("gfci", 0x4012, "GFCI Leakage Current", "Fehlerstrom gegen Erde", dtype="i16", unit="mA", enabled=True),
    r("iso_pv1", 0x4013, "PV1+ Isolation Resistance", "Isolationswiderstand PV1+", unit="kΩ"),
    r("iso_pv2", 0x4014, "PV2+ Isolation Resistance", "Isolationswiderstand PV2+", unit="kΩ"),
    r("iso_pv3", 0x4015, "PV3+ Isolation Resistance", "Isolationswiderstand PV3+ (0xFFFF = nicht vorhanden)", unit="kΩ"),
    r("iso_pv4", 0x4016, "PV- Isolation Resistance", "Isolationswiderstand PV-", unit="kΩ"),
    r("drm_hw_status", 0x4017, "DRM Hardware Status", "DRM-Hardwarestatus (Bit1 = DRM1 ausgelöst …)",
      source="PDF (chin. Teil)", note="im englischen Teil und in der XLSX als reserviert geführt"),
    r("drm_sw_status", 0x4018, "DRM Software Status", "DRM-Softwarestatus",
      source="PDF (chin. Teil)", note="im englischen Teil und in der XLSX als reserviert geführt"),
    r("grid_connect_countdown", 0x4019, "Grid Connection Countdown", "Countdown bis Netzzuschaltung", unit="s"),
    r("error_record_sn", 0x401A, "Fault Record Counter", "Laufnummer Fehlerspeicher (+1 je Fehler, max. 60000)"),
    r("setting_record_sn", 0x401B, "Settings Change Counter", "Laufnummer Parameterbereich (+1 je Änderung)", enabled=True,
      note="an der Anlage dauerhaft 0 – Gerät zählt nicht; Steuerbereich wird dann alle 5 min neu gelesen"),
    r("running_data", 0x401C, "Running Data", "Durchreichdaten Steuerplatine (6 Register)", dtype="raw", length=6),
    r("set_app_mode", 0x4022, "Active App Mode", "aktiver Anwendungsmodus", dtype="i16", options=APP_MODES_READ, enabled=True),
    r("bat_status", 0x4027, "Battery Status", "Batteriestatus (normal, Laden gesperrt, Entladen gesperrt …)"),
    r("bat_protocol", 0x4028, "Battery Protocol", "Batterieprotokoll", dtype="i16", options=BAT_PROTOCOLS),
    r("bat_soc_high", 0x4029, "Battery SOC High Limit", "eingestellte SOC-Obergrenze", dtype="i16", unit="%"),
    r("bat_soc_low", 0x402A, "Battery SOC Low Limit", "eingestellte SOC-Untergrenze", dtype="i16", unit="%"),
    r("bat_dod", 0x402B, "Battery DOD", "eingestellte Entladetiefe", dtype="i16", unit="%"),
    r("bat_reserved_soc", 0x402C, "Battery Reserved SOC", "reservierter SOC", dtype="i16", unit="%"),
    r("meter_mode", 0x4030, "Meter Mode", "Zählermodus (0 aus, 1 einphasig, 2 dreiphasig)", dtype="i16", options={0: "Off", 1: "Single phase", 2: "Three phase"}),
]

GRID_FIELDS = [
    ("volt", "Voltage", "u16", 0.1, "V", "Netzspannung"),
    ("curr", "Current", "i16", 0.01, "A", "Netzstrom"),
    ("freq", "Frequency", "u16", 0.01, "Hz", "Netzfrequenz"),
    ("dci", "DC Component", "i16", 1, "mA", "Gleichanteil"),
    ("power", "Power", "i16", 1, "W", "Wirkleistung"),
    ("va", "Apparent Power", "u16", 1, "VA", "Scheinleistung"),
    ("pf", "Power Factor", "i16", 0.001, None, "Leistungsfaktor"),
]
INV_FIELDS = [
    ("volt", "Voltage", "u16", 0.1, "V", "Spannung"),
    ("curr", "Current", "i16", 0.01, "A", "Strom"),
    ("freq", "Frequency", "u16", 0.01, "Hz", "Frequenz"),
    ("power", "Power", "i16", 1, "W", "Wirkleistung"),
    ("va", "Apparent Power", "u16", 1, "VA", "Scheinleistung"),
]
OUT_FIELDS = [
    ("volt", "Voltage", "u16", 0.1, "V", "Spannung"),
    ("curr", "Current", "u16", 0.01, "A", "Strom"),
    ("freq", "Frequency", "u16", 0.01, "Hz", "Frequenz"),
    ("dcv", "DC Component", "i16", 1, "mV", "Gleichanteil Spannung"),
    ("power", "Power", "u16", 1, "W", "Wirkleistung"),
    ("va", "Apparent Power", "u16", 1, "VA", "Scheinleistung"),
]
GRID_PHASES = [
    replace(x, note="PDF/XLSX nennen Einheit W; als Scheinleistung in VA geführt") if x.key.endswith("_va") else x
    for x in _phase("grid", 0x4031, GRID_FIELDS, "Grid")
]
INV_PHASES = _phase("inv", 0x4046, INV_FIELDS, "Inverter")
OUT_PHASES = _phase("backup", 0x4055, OUT_FIELDS, "Backup Output")

DC_SIDE = [
    r("bus_volt_master", 0x4067, "Bus Voltage Master", "Zwischenkreisspannung Master", scale=0.1, unit="V"),
    r("bus_volt_slave", 0x4068, "Bus Voltage Slave", "Zwischenkreisspannung Slave", scale=0.1, unit="V"),
    r("bat_volt", 0x4069, "Battery Voltage", "Batteriespannung", scale=0.1, unit="V", note="im Hub als batteryvoltage"),
    r("bat_curr", 0x406A, "Battery Current", "Batteriestrom", dtype="i16", scale=0.01, unit="A", note="im Hub als batterycurrent"),
    r("bat_curr_ctrl1", 0x406B, "Battery Controller 1 Current", "Strom Batteriesteller 1", dtype="i16", scale=0.01, unit="A"),
    r("bat_curr_ctrl2", 0x406C, "Battery Controller 2 Current", "Strom Batteriesteller 2", dtype="i16", scale=0.01, unit="A"),
    r("bat_power", 0x406D, "Battery Power (DC)", "Batterieleistung", dtype="i16", unit="W", note="im Hub als batterypower"),
    r("bat_temp", 0x406E, "Battery Temperature", "Batterietemperatur", dtype="i16", scale=0.1, unit="°C", note="im Hub als batterytemperature"),
    r("bat_energy_percent", 0x406F, "Battery SOC", "Ladezustand", scale=0.01, unit="%", note="im Hub als batterypercent"),
]
for n in range(4):
    a = 0x4071 + n * 3
    DC_SIDE += [
        r(f"pv{n+1}_volt", a, f"PV{n+1} Voltage", f"PV{n+1} Spannung", scale=0.1, unit="V", enabled=n < 2),
        r(f"pv{n+1}_curr", a + 1, f"PV{n+1} Current", f"PV{n+1} Strom", scale=0.01, unit="A", enabled=n < 2),
        r(f"pv{n+1}_power", a + 2, f"PV{n+1} Power", f"PV{n+1} Leistung", unit="W", enabled=n < 2),
    ]

SIDE_NET = [
    r("ongrid_r_volt", 0x408D, "On-Grid Side R Voltage", "netzseitige Spannung R", scale=0.1, unit="V"),
    r("ongrid_r_curr", 0x408E, "On-Grid Side R Current", "netzseitiger Strom R", scale=0.01, unit="A"),
    r("ongrid_r_freq", 0x408F, "On-Grid Side R Frequency", "netzseitige Frequenz R", scale=0.01, unit="Hz"),
    r("ongrid_r_power", 0x4090, "On-Grid Side R Power", "netzseitige Leistung R", unit="W"),
    r("ongrid_s_volt", 0x4091, "On-Grid Side S Voltage", "netzseitige Spannung S", scale=0.1, unit="V", note="Tabelle nennt Ratio -2/A (Tippfehler), Name sagt Spannung"),
    r("ongrid_s_power", 0x4092, "On-Grid Side S Power", "netzseitige Leistung S", unit="W"),
    r("ongrid_t_volt", 0x4093, "On-Grid Side T Voltage", "netzseitige Spannung T", scale=0.1, unit="V", note="wie 4091H"),
    r("ongrid_t_power", 0x4094, "On-Grid Side T Power", "netzseitige Leistung T", unit="W"),
    r("dir_pv", 0x4095, "PV Direction", "Energierichtung PV (1 Erzeugung, 0 keine)", note="im Hub als pvflow"),
    r("dir_battery", 0x4096, "Battery Direction", "1 Entladen, 0 kein Fluss, -1 Laden", dtype="i16", note="im Hub als batteryflow"),
    r("dir_grid", 0x4097, "Grid Direction", "1 Einspeisung, 0 kein Fluss, -1 Bezug", dtype="i16", note="im Hub als gridflow"),
    r("dir_output", 0x4098, "Output Direction", "1 Ausgang versorgt Last, 0 kein Fluss"),
]

POWER = [
    r("sys_total_load", 0x40A0, "Total Load Power", "Gesamtlast im System", dtype="i16", unit="W", enabled=True),
    r("ct_grid_power", 0x40A1, "CT Grid Power", "interner CT Netz Wirkleistung", dtype="i16", unit="W", note="im Hub als gridpower"),
    r("ct_grid_va", 0x40A2, "CT Grid Apparent Power", "interner CT Netz Scheinleistung", dtype="i16", unit="VA"),
    r("ct_pv_power", 0x40A3, "CT PV Power", "interner CT PV Wirkleistung", dtype="i16", unit="W"),
    r("ct_pv_va", 0x40A4, "CT PV Apparent Power", "interner CT PV Scheinleistung", dtype="i16", unit="VA"),
    r("total_pv_power", 0x40A5, "Total PV Power (Inverter)", "PV-Gesamtleistung", dtype="i16", unit="W", enabled=True),
    r("total_battery_power", 0x40A6, "Total Battery Power", "Batterie-Gesamtleistung", dtype="i16", unit="W", enabled=True),
    r("total_grid_power", 0x40A7, "Total Grid Power", "Netz-Gesamtwirkleistung", dtype="i16", unit="W", enabled=True),
    r("total_grid_va", 0x40A8, "Total Grid Apparent Power", "Netz-Gesamtscheinleistung", dtype="i16", unit="VA"),
    r("total_inv_power", 0x40A9, "Total Inverter Power", "Wechselrichter-Gesamtwirkleistung", dtype="i16", unit="W", enabled=True),
    r("total_inv_va", 0x40AA, "Total Inverter Apparent Power", "Wechselrichter-Gesamtscheinleistung", dtype="i16", unit="VA"),
    r("backup_load_power", 0x40AB, "Backup Load Power", "Leistung Backup-Lasten", unit="W", enabled=True),
    r("backup_load_va", 0x40AC, "Backup Load Apparent Power", "Scheinleistung Backup-Lasten", unit="VA"),
    r("sys_grid_power", 0x40AD, "System Grid Power", "System-Netzwirkleistung", dtype="i16", unit="W"),
]


def _energy(base: int, keys_names: list[tuple[str, str, str]], **kw) -> list[Reg]:
    """Consecutive UInt32 energy counters (0.01 kWh) starting at ``base``."""
    out = []
    for i, (key, nm, ds) in enumerate(keys_names):
        out.append(r(key, base + 2 * i, nm, ds, dtype="u32", length=2, scale=0.01, unit="kWh", **kw))
    return out


def _periods(prefix: str, name: str, desc: str) -> list[tuple[str, str, str]]:
    """Today/month/year/total variants of one energy counter."""
    return [
        (f"{prefix}_today", f"{name} Today", f"{desc} heute"),
        (f"{prefix}_month", f"{name} Month", f"{desc} Monat"),
        (f"{prefix}_year", f"{name} Year", f"{desc} Jahr"),
        (f"{prefix}_total", f"{name} Total", f"{desc} gesamt"),
    ]


ENERGY_HOURS = [
    r("pv_hours_today", 0x40BC, "PV Generation Hours Today", "Einspeisestunden heute", scale=0.1, unit="h"),
    r("pv_hours_total", 0x40BD, "PV Generation Hours Total", "Einspeisestunden gesamt", dtype="u32", length=2, scale=0.1, unit="h"),
]
ENERGY_1 = _energy(
    0x40BF,
    _periods("e_pv", "PV Energy", "PV-Erzeugung (PV1 bzw. Summe)")
    + _periods("e_bat_charge", "Battery Charge Energy", "Batterieladung")
    + _periods("e_bat_discharge", "Battery Discharge Energy", "Batterieentladung"),
)
ENERGY_2 = _energy(
    0x40D7,
    _periods("e_inverter", "Inverter Energy", "Wechselrichter-Erzeugung")
    + _periods("e_load", "Load Energy", "Gesamtverbrauch")
    + _periods("e_backup_load", "Backup Load Energy", "Backup-Verbrauch")
    + _periods("e_sell_r", "Export Energy R", "Einspeisung (verkauft) Phase R")
    + _periods("e_buy_r", "Import Energy R", "Bezug (gekauft) Phase R"),
)
ENERGY_3 = _energy(
    0x4137,
    _periods("e_pv2", "PV2 Energy", "PV2-Erzeugung")
    + _periods("e_pv3", "PV3 Energy", "PV3-Erzeugung")
    + _periods("e_sell_s", "Export Energy S", "Einspeisung Phase S")
    + _periods("e_sell_t", "Export Energy T", "Einspeisung Phase T")
    + _periods("e_buy_s", "Import Energy S", "Bezug Phase S")
    + _periods("e_buy_t", "Import Energy T", "Bezug Phase T"),
)
ENERGY_SUM = _energy(
    0x4167,
    _periods("e_buy_sum", "Import Energy Sum", "Bezug Summe aller Phasen")
    + _periods("e_sell_sum", "Export Energy Sum", "Einspeisung Summe aller Phasen"),
    source="XLSX",
    note="nicht im offiziellen PDF; im Hub als grid import/export gelesen",
)

# ----------------------------------------------------------------------
# 4. BMS block 0xA000–0xA037 and meters 0xA03C–0xA065
# ----------------------------------------------------------------------
BMS = [
    r("bms_bat_count", 0xA000, "BMS Battery Count", "Anzahl Batterien", note="im Hub als battery_module_count", enabled=True),
    r("bms_capacity", 0xA001, "BMS Battery Capacity", "Batteriekapazität", unit="Ah"),
]
for n in range(4):
    BMS += [
        r(f"bms_bat{n+1}_fault", 0xA002 + 2 * n, f"Battery {n+1} Fault", f"Batterie {n+1} Fehlerwort", enabled=True),
        r(f"bms_bat{n+1}_warning", 0xA003 + 2 * n, f"Battery {n+1} Warning", f"Batterie {n+1} Warnwort", enabled=True),
    ]
BMS += [
    r("bms_user_capacity", 0xA00A, "BMS Available Capacity", "verfügbare Kapazität"),
    r("bms_online_mask", 0xA00B, "BMS Online Mask", "Bitmaske online gemeldeter Batterien"),
]
for n in range(4):
    a = 0xA00C + 6 * n
    i = n + 1
    BMS += [
        r(f"bms_bat{i}_soc", a, f"Battery {i} SOC", f"Batterie {i} Ladezustand", scale=0.01, unit="%", enabled=True),
        r(f"bms_bat{i}_soh", a + 1, f"Battery {i} SOH", f"Batterie {i} Gesundheitszustand", scale=0.01, unit="%", enabled=True),
        r(f"bms_bat{i}_volt", a + 2, f"Battery {i} Voltage", f"Batterie {i} Spannung", scale=0.1, unit="V", enabled=True),
        r(f"bms_bat{i}_curr", a + 3, f"Battery {i} Current", f"Batterie {i} Strom", dtype="i16", scale=0.01, unit="A", enabled=True),
        r(f"bms_bat{i}_temp", a + 4, f"Battery {i} Temperature", f"Batterie {i} Temperatur", dtype="i16", scale=0.1, unit="°C", enabled=True),
        r(f"bms_bat{i}_cycles", a + 5, f"Battery {i} Cycles", f"Batterie {i} Zyklen", enabled=True),
    ]
for n in range(4):
    BMS.append(
        r(f"bms_bat{n+1}_discharge_total", 0xA02A + 2 * n, f"Battery {n+1} Discharge Energy Total",
          f"Batterie {n+1} Entladeenergie gesamt (High/Low)", dtype="u32", length=2, unit="kWh", enabled=True)
    )
BMS += [
    r("bms_prot_high", 0xA032, "Battery High Voltage Protection", "Überspannungs-Schutzpunkt", scale=0.1, unit="V"),
    r("bms_prot_low", 0xA033, "Battery Low Voltage Warning", "Unterspannungs-Warnpunkt", scale=0.1, unit="V"),
    r("bms_charge_volt", 0xA034, "Battery Charge Voltage", "Ladeschlussspannung", scale=0.1, unit="V"),
    r("bms_discharge_cutoff", 0xA035, "Battery Discharge Cut-off", "Entladeschlussspannung", scale=0.1, unit="V"),
    r("bms_discharge_curr_limit", 0xA036, "Battery Discharge Current Limit", "Entladestromgrenze BMS", scale=0.01, unit="A", enabled=True,
      note="PDF nennt Ratio -1; an der Anlage gemessen (Rohwert 3000) ist nur 0,01 plausibel (30 A, passt zum Bereich von 3657H)"),
    r("bms_charge_curr_limit", 0xA037, "Battery Charge Current Limit", "Ladestromgrenze BMS", scale=0.01, unit="A", enabled=True,
      note="PDF nennt Ratio -1; an der Anlage gemessen (Rohwert 1380) ist nur 0,01 plausibel (13,8 A)"),
]


def _meter(prefix: str, label: str, status_addr: int, first: int, phases: int, src3: str) -> list[Reg]:
    """Registers of one external meter: status and 6 values per phase."""
    out = [r(f"{prefix}_status", status_addr, f"{label} Status", f"{label} Status (0 offline, 1 online)", options={0: "Offline", 1: "Online"})]
    for p in range(phases):
        b = first + 6 * p
        i = p + 1
        src = "PDF" if (p == 0 or src3 == "PDF") else "Community"
        out += [
            r(f"{prefix}_volt{i}", b, f"{label} Voltage {i}", f"{label} Spannung L{i}", scale=0.1, unit="V", source=src),
            r(f"{prefix}_curr{i}", b + 1, f"{label} Current {i}", f"{label} Strom L{i}", dtype="i16", scale=0.01, unit="A", source=src),
            r(f"{prefix}_power{i}", b + 2, f"{label} Power {i}", f"{label} Wirkleistung L{i}", dtype="i16", unit="W", source=src),
            r(f"{prefix}_va{i}", b + 3, f"{label} Apparent Power {i}", f"{label} Scheinleistung L{i}", unit="VA", source=src),
            r(f"{prefix}_pf{i}", b + 4, f"{label} Power Factor {i}", f"{label} Leistungsfaktor L{i}", dtype="i16", scale=0.001, source=src),
            r(f"{prefix}_freq{i}", b + 5, f"{label} Frequency {i}", f"{label} Frequenz L{i}", scale=0.01, unit="Hz", source=src),
        ]
    return out


METER_A = _meter("meter_a", "Meter A", 0xA03C, 0xA03D, 3, "Community")
METER_B = _meter("meter_b", "Meter B", 0xA053, 0xA054, 3, "PDF")

# ----------------------------------------------------------------------
# 5. Control area 0x3604–0x367C (read/write)
# ----------------------------------------------------------------------
CONTROL: list[Reg] = [
    r("charge_slot_enable", 0x3604, "Charge Slots Enable Mask", "Bitmaske Ladefenster (Bit0 = Fenster 1 …)",
      access="RW", tier="op", min=0, max=127, step=1, default=0, enabled=True),
    r("discharge_slot_enable", 0x3605, "Discharge Slots Enable Mask", "Bitmaske Entladefenster",
      access="RW", tier="op", min=0, max=127, step=1, default=0, enabled=True),
]
for kind, base, label, de in (("charge", 0x3606, "Charge", "Lade"), ("discharge", 0x361B, "Discharge", "Entlade")):
    for s in range(7):
        a = base + 3 * s
        i = s + 1
        CONTROL += [
            r(f"{kind}{i}_start", a, f"{label} Slot {i} Start", f"{de}fenster {i} Beginn (hh:mm)", dtype="time",
              access="RW", tier="op", enabled=(i <= 2)),
            r(f"{kind}{i}_end", a + 1, f"{label} Slot {i} End", f"{de}fenster {i} Ende (hh:mm)", dtype="time",
              access="RW", tier="op", enabled=(i <= 2)),
            r(f"{kind}{i}_days", a + 2, f"{label} Slot {i} Weekdays", f"{de}fenster {i} Wochentage (High-Byte, Bit0 = Montag)",
              dtype="hi", access="RW", tier="op", min=0, max=127, step=1, enabled=(i <= 2)),
            r(f"{kind}{i}_power", a + 2, f"{label} Slot {i} Power", f"{de}fenster {i} Leistung in % der Nennleistung (Low-Byte)",
              dtype="lo", unit="%", access="RW", tier="op", min=0, max=100, step=1, enabled=(i <= 2)),
        ]
CONTROL += [
    r("meter_enable", 0x3630, "Meter Wiring Mode", "Zähler-Anschlussart", access="RW", tier="locked",
      options={0: "Off", 1: "Single phase", 2: "3P3W", 3: "3P4W"}, default=0,
      note="gesperrt: Zähleranbindung für Einspeiseregelung (KiwiGrid)"),
    r("meter_addr", 0x3631, "Meter Address", "Kommunikationsadresse des Zählers", access="RW", tier="locked",
      min=1, max=255, step=1, default=1, note="gesperrt: Zählerkommunikation"),
    r("buzzer", 0x3632, "Buzzer", "Summer", access="RW", tier="op", options={0: "Enabled", 1: "Disabled"}, default=1),
    r("rs485_addr", 0x3633, "RS485 Address", "RS485-Adresse", access="RW", tier="locked", min=1, max=127, default=1,
      note="gesperrt: Änderung kann die eigene Kommunikation trennen"),
    r("rs485_baud", 0x3634, "RS485 Baud Rate", "RS485-Baudrate", access="RW", tier="locked",
      options={0: "115200", 1: "57600", 2: "38400", 3: "19200", 4: "9600", 5: "4800", 6: "2400", 7: "1200"}, default=0,
      note="gesperrt: Kommunikation"),
    r("anti_reflux_role", 0x3635, "Prevent Reverse Flow Master/Slave", "Einspeisebegrenzung: 0 aus, 1 Master (liest Zähler), 2 Slave (externes Modul schreibt)",
      access="RW", tier="locked", options={0: "Off", 1: "Master", 2: "Slave"}, default=1,
      note="gesperrt: Rolle des externen EMS (KiwiGrid) – Änderung kann Einspeiseregelung brechen"),
    # --- Battery to grid: commented out on purpose (decision 31.12.2026) ---------------------------
    # The battery must never discharge into the grid. These registers would allow it (passive mode
    # discharge, passive grid feed-in power, passive battery discharge power, time mode battery to grid),
    # so they are not part of the implementation: no entity, no write. Kept here for reference.
    # r("passive_mode", 0x3636, "Passive Charge/Discharge", "Passivbetrieb: 0 Standby, 1 Entladen, 2 Laden (wirkt nur bei AppMode 3)",
    #   access="RW", tier="op", options={0: "Standby", 1: "Discharge", 2: "Charge"}, default=0, enabled=True),
    r("passive_grid_charge_power", 0x3637, "Passive Grid Charge Power", "Passiv: Netzbezugsleistung", access="RW", tier="op", default=110, enabled=True, **PCT_PERMILLE),
    # r("passive_grid_discharge_power", 0x3638, "Passive Grid Discharge Power", "Passiv: Einspeiseleistung", access="RW", tier="op", default=110, enabled=True, **PCT_PERMILLE),
    r("passive_bat_charge_power", 0x3639, "Passive Battery Charge Power", "Passiv: Batterieladeleistung", access="RW", tier="op", default=110, enabled=True, **PCT_PERMILLE),
    # r("passive_bat_discharge_power", 0x363A, "Passive Battery Discharge Power", "Passiv: Batterieentladeleistung", access="RW", tier="op", default=110, enabled=True, **PCT_PERMILLE),
    r("battery_protocol_set", 0x363B, "Battery Protocol Setting", "Batterieprotokoll/Marke", access="RW", tier="locked",
      options={0: "Not used", 2: "Lead-acid", 20: "DYNESS-H", 21: "Pylon SC0500", 22: "B2_can"}, default=0,
      note="gesperrt: falsche Einstellung trennt die Batterie"),
    r("return_freq_hysteresis", 0x3642, "Return Frequency Hysteresis", "Rückkehr-Frequenzhysterese (Australien FCAS)",
      scale=0.01, unit="Hz", access="RW", tier="locked", min=0, max=0.15, step=0.01, default=0.15,
      note="gesperrt: Netzanschlussregel (Frequenzschutz)"),
    r("bat_auto_wake", 0x3643, "Battery Auto Wake-up", "automatisches Wecken der Batterie", access="RW", tier="expert",
      options={0: "Off", 1: "On"}, default=0),
    r("ongrid_discharge_depth", 0x3644, "On-Grid Discharge Limit", "Entladegrenze netzparallel (SOC)", unit="%",
      access="RW", tier="op", min=5, max=100, step=1, default=20, enabled=True,
      note="Regel der Integration (aus Community-Doku, nicht im PDF): Ladegrenze 3646H > dieser Wert + 5 und dieser Wert > Inselgrenze 3645H + 5"),
    r("offgrid_discharge_depth", 0x3645, "Off-Grid Discharge Limit", "Entladegrenze Inselbetrieb (SOC)", unit="%",
      access="RW", tier="op", min=5, max=100, step=1, default=10, enabled=True,
      note="an der Anlage steht 0 (außerhalb des PDF-Bereichs, vermutlich vom EKD-HEMS gesetzt); geschrieben werden nur 5–100"),
    r("charge_upper_limit", 0x3646, "Charge Upper Limit", "obere Ladegrenze (SOC)", unit="%",
      access="RW", tier="op", min=20, max=100, step=1, default=100, enabled=True),
    r("app_mode", 0x3647, "App Mode", "Betriebsart: 0 Eigenverbrauch, 1 Zeitsteuerung, 2 Backup, 3 Passiv",
      access="RW", tier="op", options=APP_MODES, default=14, enabled=True,
      note="Werksdefault laut PDF 14 (0x0E, Alterungsmodus); dieser Wert wird nicht angeboten"),
    r("bat_charge_power_limit", 0x364D, "Battery Charge Power Limit", "Ladeleistungsgrenze Batterie", access="RW", tier="op", default=110, enabled=True, **PCT_PERMILLE),
    r("bat_discharge_power_limit", 0x364E, "Battery Discharge Power Limit", "Entladeleistungsgrenze Batterie", access="RW", tier="op", default=110, enabled=True, **PCT_PERMILLE),
    r("grid_max_charge_power", 0x364F, "Grid Max Import Power", "max. Netzbezug", access="RW", tier="op", default=110, enabled=True, **PCT_PERMILLE),
    r("grid_max_discharge_power", 0x3650, "Grid Max Export Power", "max. Einspeisung", access="RW", tier="expert", default=110,
      note="Experte: kann eine Einspeisevorgabe des Netzbetreibers berühren", **PCT_PERMILLE),
    r("backup_reserve_soc", 0x3651, "Backup Reserve SOC", "Reserve-SOC im Backup-Modus", unit="%", access="RW", tier="op",
      min=20, max=100, step=1, default=100, enabled=True),
    r("leadacid_offgrid_cutoff", 0x3652, "Lead-Acid Off-Grid Cut-off Voltage", "Blei: Inselbetrieb Entladeschluss",
      scale=0.1, unit="V", access="RW", tier="expert", min=85, max=450, step=0.1, default=85,
      note="nur Blei-Säure; PDF nennt Einheit %, gemeint ist Spannung"),
    r("leadacid_charge_voltage", 0x3653, "Lead-Acid Charge Voltage", "Blei: Ladeschlussspannung", scale=0.1, unit="V",
      access="RW", tier="expert", min=85, max=450, step=0.1, default=450, note="nur Blei-Säure"),
    r("leadacid_ongrid_cutoff", 0x3654, "Lead-Acid On-Grid Cut-off Voltage", "Blei: netzparallel Entladeschluss", scale=0.1, unit="V",
      access="RW", tier="expert", min=85, max=450, step=0.1, default=85, note="nur Blei-Säure"),
    r("leadacid_prot_high", 0x3655, "Lead-Acid High Voltage Protection", "Blei: Überspannungsschutz", scale=0.1, unit="V",
      access="RW", tier="expert", min=85, max=450, step=0.1, default=450, note="nur Blei-Säure"),
    r("leadacid_prot_low", 0x3656, "Lead-Acid Low Voltage Warning", "Blei: Unterspannungswarnung", scale=0.1, unit="V",
      access="RW", tier="expert", min=85, max=450, step=0.1, default=85, note="nur Blei-Säure"),
    r("leadacid_discharge_curr", 0x3657, "Lead-Acid Discharge Current Limit", "Blei: Entladestromgrenze", scale=0.1, unit="A",
      access="RW", tier="expert", min=0, max=30, step=0.1, default=30, note="nur Blei-Säure"),
    r("leadacid_charge_curr", 0x3658, "Lead-Acid Charge Current Limit", "Blei: Ladestromgrenze", scale=0.1, unit="A",
      access="RW", tier="expert", min=0, max=30, step=0.1, default=30, note="nur Blei-Säure"),
    r("leadacid_capacity", 0x3659, "Lead-Acid Total Capacity", "Blei: Gesamtkapazität", unit="Ah",
      access="RW", tier="expert", min=0, max=1000, step=1, default=100, note="nur Blei-Säure"),
    r("export_limit_power", 0x365A, "Export Limit Power", "Einspeisebegrenzung Leistung (wirkt mit 3635H/365CH)",
      access="RW", tier="expert", default=0, note="Experte: Einspeisevorgabe des Netzbetreibers, überschneidet sich mit KiwiGrid", **PCT_PERMILLE),
    r("export_limit_current", 0x365B, "Export Limit Current", "Einspeisebegrenzung Strom", scale=0.01, unit="A",
      access="RW", tier="expert", min=0, max=30, step=0.01, default=0, note="Experte: Einspeisevorgabe"),
    r("export_limit_mode", 0x365C, "Export Limit Mode", "Einspeisebegrenzung Modus", access="RW", tier="expert",
      options={0: "Off", 1: "Total power", 2: "Phase current", 3: "Phase power"}, default=0, note="Experte: Einspeisevorgabe"),
    r("bms_update_id", 0x365D, "BMS Update ID", "BMS-Firmware-Update Ziel (0x1F Broadcast)", access="RW", tier="locked",
      note="gesperrt: Firmware"),
    r("bms_update_mode", 0x365E, "BMS Update Mode", "BMS-Firmware-Update Chipcode", access="RW", tier="locked", note="gesperrt: Firmware"),
    r("tou_outside_mode", 0x365F, "Outside Time Slots Mode", "außerhalb der Zeitfenster: 0 Standby, 1 Eigenverbrauch",
      access="RW", tier="op", options={0: "Standby", 1: "Self-use"}, default=0, enabled=True),
    # --- Battery to grid: commented out on purpose (decision 31.12.2026) ---------------------------
    # The battery must never discharge into the grid. These registers would allow it (passive mode
    # discharge, passive grid feed-in power, passive battery discharge power, time mode battery to grid),
    # so they are not part of the implementation: no entity, no write. Kept here for reference.
    # r("tou_allow_grid_discharge", 0x3660, "Time Mode Battery To Grid", "im Zeitmodus Entladung ins Netz: 0 nein, 1 ja",
    #   access="RW", tier="op", options={0: "Not allowed", 1: "Allowed"}, default=0, enabled=True),
    r("parallel_role", 0x3661, "Parallel Master/Slave", "Parallelbetrieb Rolle", access="RW", tier="locked", note="gesperrt: Parallelbetrieb"),
    r("parallel_count", 0x3662, "Parallel Number", "Anzahl Geräte im Verbund", access="RW", tier="locked", note="gesperrt"),
    r("parallel_mode", 0x3663, "Parallel Mode", "Parallelmodus", access="RW", tier="locked",
      options={0: "Off", 1: "On-grid", 2: "Off-grid", 3: "On/Off-grid"}, note="gesperrt"),
    r("bat_float_voltage", 0x3664, "Battery Float Voltage", "Erhaltungsladespannung", scale=0.1, unit="V",
      access="RW", tier="expert", min=85, max=450, step=0.1, default=450),
    r("bat_equalize_voltage", 0x3665, "Battery Equalize Voltage", "Ausgleichsladespannung", scale=0.1, unit="V",
      access="RW", tier="expert", min=85, max=450, step=0.1, default=450),
    r("bat_input_mode", 0x3666, "Battery Input Mode", "Batterieeingang", access="RW", tier="locked",
      options={1: "Independent", 2: "Parallel"}, default=1, note="gesperrt: hängt an der Verkabelung"),
    r("pv_input_mode", 0x3667, "PV Input Mode", "PV-Eingang", access="RW", tier="locked",
      options={0: "Auto", 1: "Independent", 2: "Parallel"}, default=0, note="gesperrt: hängt an der Verkabelung"),
    r("offgrid_enable", 0x3668, "Off-Grid Mode", "Inselbetrieb erlauben", access="RW", tier="expert",
      options={0: "Off", 1: "On"}, default=1),
    r("offgrid_voltage", 0x3669, "Off-Grid Voltage", "Inselnetz-Spannung", scale=0.1, unit="V",
      access="RW", tier="expert", min=220, max=240, step=0.1, default=220),
    r("offgrid_frequency", 0x366A, "Off-Grid Frequency", "Inselnetz-Frequenz", scale=0.01, unit="Hz",
      access="RW", tier="expert", min=50, max=60, step=0.01, default=50),
    r("motor_enable", 0x366B, "Motor Enable", "Motor-Freigabebit", access="RW", tier="locked", note="gesperrt: undokumentiert"),
    r("machine_model", 0x366C, "Machine Model", "Gerätemodell (90–96)", access="RW", tier="locked", note="gesperrt: Gerätekennung"),
    r("power_rated", 0x366D, "Rated Power", "Nennleistung", unit="W", access="RW", tier="locked", note="gesperrt: Gerätekennung, Zertifikat"),
    r("function_word_1", 0x366E, "Function Word 1", "Schutz-/Prüffunktionen (Relais, ISO, Fehlerstrom, DCI, Inselnetz, Lüfter …)",
      access="RW", tier="locked", note="gesperrt: Netzanschluss-/Schutzfunktionen (Einheitenzertifikat)"),
    r("function_word_2", 0x366F, "Function Word 2", "erweiterte Funktionen (Alterungstest, Erdschluss, Lichtbogen, Temperaturschutz …)",
      access="RW", tier="locked", note="gesperrt: Schutzfunktionen"),
    r("max_dci", 0x3670, "Max DC Current Component", "Grenzwert DC-Anteil Strom", scale=0.001, unit="A", access="RW", tier="locked", note="gesperrt: Schutz"),
    r("max_dcv", 0x3671, "Max DC Voltage Component", "Grenzwert DC-Anteil Spannung", scale=0.1, unit="V", access="RW", tier="locked", note="gesperrt: Schutz"),
    r("max_iso", 0x3672, "ISO Limit", "Isolationsgrenzwert", unit="kΩ", access="RW", tier="locked", note="gesperrt: Schutz"),
    r("max_gfci", 0x3673, "Max GFCI Current", "Fehlerstromgrenzwert", scale=0.001, unit="A", access="RW", tier="locked", note="gesperrt: Schutz"),
    r("grid_type", 0x3674, "Grid Type", "Netzform", access="RW", tier="locked",
      options={0: "Single phase", 1: "Split phase", 2: "3P3W", 3: "3P4W"}, note="gesperrt: Netzanschluss"),
    r("led_mode", 0x3675, "LED Ring", "LED-Ring", access="RW", tier="op",
      options={0: "All off", 1: "Outer on", 2: "Inner on", 3: "All on"}, default=0,
      note="PDF widersprüchlich (Default 0, Min 3); alle Werte 0–3 zugelassen"),
    r("forced_charge_power", 0x3676, "Forced Charge Power", "Zwangs-/Ausgleichsladeleistung aus dem Netz", scale=0.1, unit="%",
      access="RW", tier="op", min=10, max=100, step=0.1, default=20),
    r("inverter_stop", 0x3677, "Inverter Stop", "Wechselrichter abschalten (1 = aus)", access="RW", tier="locked",
      note="gesperrt: Wiedereinschalten per Modbus nicht dokumentiert"),
    r("pv_start_voltage", 0x3678, "PV Start Voltage", "PV-Startspannung", scale=0.1, unit="V", access="RW", tier="expert", min=0, max=650, step=0.1, default=120),
    r("pv_shutdown_voltage", 0x3679, "PV Cut-off Voltage", "PV-Abschaltspannung", scale=0.1, unit="V", access="RW", tier="expert", min=0, max=650, step=0.1, default=70),
    r("mppt_voltage_high", 0x367A, "MPPT Max Voltage", "MPPT-Maximalspannung", scale=0.1, unit="V", access="RW", tier="expert", min=90, max=500, step=0.1, default=500),
    r("mppt_voltage_low", 0x367B, "MPPT Min Voltage", "MPPT-Minimalspannung", scale=0.1, unit="V", access="RW", tier="expert", min=90, max=500, step=0.1, default=90),
    r("mppt_scan_interval", 0x367C, "MPPT Scan Interval", "MPPT-Suchintervall", unit="min", access="RW", tier="expert", min=3, max=30000, step=1, default=30),
]

# ----------------------------------------------------------------------
# 6. Commands (write only)
# ----------------------------------------------------------------------
COMMANDS = [
    r("cmd_clear_faults", 0x8015, "Clear Faults", "1 Fehlerhistorie löschen, 2 aktuellen Fehler quittieren", access="W", tier="op",
      options={1: "Clear history", 2: "Clear current fault"}),
    r("cmd_restart", 0x801A, "Restart Inverter", "1 Neustart", access="W", tier="expert", options={1: "Restart"}),
    r("cmd_clear_energy", 0x801B, "Clear Energy Counters", "1 Energiezähler löschen", access="W", tier="locked",
      note="gesperrt: unwiderruflich"),
    r("cmd_factory_reset", 0x801C, "Factory Reset", "1 Werkseinstellungen", access="W", tier="locked", note="gesperrt: unwiderruflich"),
    r("cmd_set_time", 0x8020, "Set Inverter Time", "Uhrzeit setzen (yyyy|MMdd|HHmm|ss00)", dtype="datetime", length=4,
      access="W", tier="op", note="wichtig für Zeitfenster; Kontrolle über 4000H"),
]

# ----------------------------------------------------------------------
# Read blocks (order = read order).  Never span gaps that the SAJ answers
# with Illegal Data Address (e.g. 0x40FF–0x4136).
# ----------------------------------------------------------------------
def _sel(regs: list[Reg], lo: int, hi: int) -> tuple[Reg, ...]:
    """Registers with an address in lo..hi."""
    return tuple(x for x in regs if lo <= x.address <= hi)


ALL_READ = DEVICE_INFO + BMS_INFO + STATUS + GRID_PHASES + INV_PHASES + OUT_PHASES + DC_SIDE + SIDE_NET + POWER \
    + ENERGY_HOURS + ENERGY_1 + ENERGY_2 + ENERGY_3 + ENERGY_SUM + BMS + METER_A + METER_B

BLOCKS: tuple[Block, ...] = (
    Block("bms_info", 0x8E00, 0x64, "static", tuple(BMS_INFO)),
    Block("status_ext", 0x400B, 0x11, "medium", _sel(STATUS, 0x400B, 0x401B)),
    Block("phases_ext", 0x4032, 0x37, "medium",
          tuple(x for x in GRID_PHASES + INV_PHASES + OUT_PHASES + DC_SIDE if 0x4032 <= x.address <= 0x4068
                and x.key not in ("grid_s_volt", "grid_t_volt", "grid_r_freq"))),
    Block("dc_ext", 0x406B, 0x02, "medium", _sel(DC_SIDE, 0x406B, 0x406C)),
    Block("pv34", 0x4077, 0x06, "medium", _sel(DC_SIDE, 0x4077, 0x407C)),
    Block("side_net", 0x408D, 0x0C, "medium", tuple(x for x in SIDE_NET if x.address in (0x408D, 0x408E, 0x408F, 0x4090, 0x4091, 0x4092, 0x4093, 0x4094, 0x4098))),
    Block("power_ext", 0x40A0, 0x0E, "medium", tuple(x for x in POWER if x.key != "ct_grid_power")),
    Block("bms_ext", 0xA002, 0x22, "medium", tuple(x for x in BMS if 0xA002 <= x.address <= 0xA023 and x.key not in (
        "bms_user_capacity", "bms_online_mask", "bms_bat1_soc", "bms_bat1_soh", "bms_bat1_volt",
        "bms_bat1_curr", "bms_bat1_temp", "bms_bat1_cycles"))),
    Block("bms_ext2", 0xA02A, 0x0E, "medium", _sel(BMS, 0xA02A, 0xA037)),
    Block("time", 0x4000, 0x04, "medium", _sel(STATUS, 0x4000, 0x4000)),
    Block("app_mode_active", 0x4022, 0x01, "slow", _sel(STATUS, 0x4022, 0x4022)),
    Block("bat_settings", 0x4027, 0x06, "slow", _sel(STATUS, 0x4027, 0x402C)),
    Block("meter_mode", 0x4030, 0x01, "slow", _sel(STATUS, 0x4030, 0x4030)),
    Block("energy_hours", 0x40BC, 0x03, "slow", tuple(ENERGY_HOURS)),
    Block("energy_2", 0x40D7, 0x28, "slow", tuple(ENERGY_2)),
    Block("energy_3", 0x4137, 0x30, "slow", tuple(ENERGY_3)),
    Block("meter_a", 0xA03C, 0x07, "slow", _sel(METER_A, 0xA03C, 0xA042)),
    Block("meter_a_l23", 0xA043, 0x0C, "slow", _sel(METER_A, 0xA043, 0xA04E), note="nur Community-Tabelle"),
    Block("meter_b", 0xA053, 0x13, "slow", tuple(METER_B)),
    Block("control_1", 0x3604, 0x38, "config", _sel(CONTROL, 0x3604, 0x363B)),
    Block("control_2", 0x3642, 0x06, "config", _sel(CONTROL, 0x3642, 0x3647)),
    Block("control_3", 0x364D, 0x30, "config", _sel(CONTROL, 0x364D, 0x367C)),
)

# Lookup tables by key.
CONTROL_BY_KEY = {x.key: x for x in CONTROL + COMMANDS}
REGISTERS_BY_KEY = {x.key: x for x in ALL_READ + CONTROL + COMMANDS}


# ----------------------------------------------------------------------
# Decoding / encoding
# ----------------------------------------------------------------------
def _s16(v: int) -> int:
    """Register word as signed 16 bit."""
    return v - 0x10000 if v & 0x8000 else v


def decode_reg(reg: Reg, words: list[int]) -> Any:
    """Convert the raw words of a register into a value.

    Returns:
        Scaled number, option code, text, time or datetime; None for invalid
        or unavailable raw values (never raises).
    """
    w0 = words[0] & 0xFFFF
    dt = reg.dtype
    if dt == "str":
        raw = b"".join(int(x & 0xFFFF).to_bytes(2, "big") for x in words)
        text = raw.split(b"\x00", 1)[0].decode("ascii", errors="replace").strip()
        return text or None
    if dt == "raw":
        return " ".join(f"{x & 0xFFFF:04X}" for x in words)
    if dt in ("datetime",):
        year, md, hm, sz = (x & 0xFFFF for x in words[:4])
        try:
            return datetime(year, md >> 8, md & 0xFF, hm >> 8, hm & 0xFF, sz >> 8).isoformat()
        except ValueError:
            return None
    if dt == "time":
        h, m = w0 >> 8, w0 & 0xFF
        return f"{h:02d}:{m:02d}" if h <= 23 and m <= 59 else None
    if dt == "hi":
        return w0 >> 8
    if dt == "lo":
        return w0 & 0xFF
    if dt == "u16":
        if w0 == 0xFFFF:
            return None
        value: int = w0
    elif dt == "i16":
        value = _s16(w0)
    elif dt == "u32":
        value = (w0 << 16) | (words[1] & 0xFFFF)
        if value == 0xFFFFFFFF:
            return None
    elif dt == "i32":
        value = (w0 << 16) | (words[1] & 0xFFFF)
        value = value - 0x1_0000_0000 if value & 0x8000_0000 else value
    else:
        raise ValueError(f"unknown dtype {dt}")
    if reg.scale == 1:
        return value
    return round(value * reg.scale, reg.decimals)


def decode_block(block: Block, words: list[int]) -> dict[str, Any]:
    """Decode every register of a block from its words (short answers skip missing registers)."""
    out: dict[str, Any] = {}
    for reg in block.regs:
        off = reg.address - block.start
        chunk = words[off : off + reg.length]
        if len(chunk) < reg.length:
            continue
        out[reg.key] = decode_reg(reg, chunk)
    return out


class RegisterValueError(ValueError):
    """The value violates the range or the options."""


def encode_reg(reg: Reg, value: Any, current_word: Optional[int] = None) -> list[int]:
    """Convert a value into register words; checks range and options.

    Args:
        reg: the register.
        value: value in engineering units (time, datetime, option code or number).
        current_word: current register word, needed for hi/lo registers (read-modify-write).

    Returns:
        The register words to write.

    Raises:
        RegisterValueError: value outside min/max, unknown option or byte/word overflow.
    """
    dt = reg.dtype
    if dt == "time":
        if isinstance(value, time):
            h, m = value.hour, value.minute
        else:
            h, m = (int(x) for x in str(value).split(":")[:2])
        if not (0 <= h <= 23 and 0 <= m <= 59):
            raise RegisterValueError(f"{reg.key}: invalid time {value}")
        return [(h << 8) | m]
    if dt == "datetime":
        v: datetime = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
        return [v.year, (v.month << 8) | v.day, (v.hour << 8) | v.minute, v.second << 8]
    if reg.options is not None:
        iv = int(value)
        if iv not in reg.options:
            raise RegisterValueError(f"{reg.key}: value {value} not in {sorted(reg.options)}")
        raw = iv
    else:
        fv = float(value)
        if not math.isfinite(fv):
            raise RegisterValueError(f"{reg.key}: not a finite number")
        if reg.min is not None and fv < reg.min - 1e-9:
            raise RegisterValueError(f"{reg.key}: {fv} < min {reg.min}")
        if reg.max is not None and fv > reg.max + 1e-9:
            raise RegisterValueError(f"{reg.key}: {fv} > max {reg.max}")
        raw = int(round(fv / reg.scale))
    if dt in ("hi", "lo"):
        if current_word is None:
            raise RegisterValueError(f"{reg.key}: needs current register value")
        if not 0 <= raw <= 0xFF:
            raise RegisterValueError(f"{reg.key}: byte out of range")
        cw = current_word & 0xFFFF
        return [((raw << 8) | (cw & 0xFF)) if dt == "hi" else ((cw & 0xFF00) | raw)]
    if dt == "i16":
        if not -0x8000 <= raw <= 0x7FFF:
            raise RegisterValueError(f"{reg.key}: int16 out of range")
        return [raw & 0xFFFF]
    if not 0 <= raw <= 0xFFFF:
        raise RegisterValueError(f"{reg.key}: uint16 out of range")
    return [raw]


# The three state-of-charge limits checked together (0x3644 on-grid, 0x3645 off-grid, 0x3646 upper).
SOC_RULE_KEYS = ("ongrid_discharge_depth", "offgrid_discharge_depth", "charge_upper_limit")
SOC_RULE_START = 0x3644


def check_soc_rules(key: str, value: float, data: dict[str, Any]) -> Optional[tuple[str, dict[str, Any]]]:
    """Plausibility rules for 3644H/3645H/3646H.

    Source: community documentation (stanus74/home-assistant-saj-h2-modbus),
    not in the official SAJ PDF; implemented as a protective rule.

    charge upper limit > on-grid discharge limit + 5 and
    on-grid discharge limit > off-grid discharge limit + 5.
    Returns (text key, parameters) of the violated rule for ``i18n.t``, or None.
    """
    upper = data.get("charge_upper_limit")
    ongrid = data.get("ongrid_discharge_depth")
    offgrid = data.get("offgrid_discharge_depth")
    if key == "charge_upper_limit":
        upper = value
    elif key == "ongrid_discharge_depth":
        ongrid = value
    elif key == "offgrid_discharge_depth":
        offgrid = value
    else:
        return None
    if upper is not None and ongrid is not None and not upper > ongrid + 5:
        return "soc_rule_upper", {"upper": upper, "ongrid": ongrid}
    if ongrid is not None and offgrid is not None and not ongrid > offgrid + 5:
        return "soc_rule_ongrid", {"ongrid": ongrid, "offgrid": offgrid}
    return None


def weekdays_text(mask: Optional[int]) -> str:
    """Weekday bit mask (bit 0 = Monday) as short names, e.g. "Mo,Di"."""
    if mask is None:
        return ""
    return ",".join(d for i, d in enumerate(WEEKDAYS) if mask & (1 << i)) or "–"


def iter_all_documented() -> list[Reg]:
    """All registers (unique per key) sorted by address – for the documentation."""
    regs = list(REGISTERS_BY_KEY.values())
    return sorted(regs, key=lambda x: (x.address, x.dtype != "lo"))


_MODULE_KEY = re.compile(r"^bms_bat(\d)_")


def module_index(key: str) -> Optional[int]:
    """Battery module number (1–4) for keys bms_batN_…, else None."""
    m = _MODULE_KEY.match(key)
    return int(m.group(1)) if m else None


def reported_module_count(data: Optional[dict[str, Any]]) -> int:
    """Number of battery modules reported by the inverter (0xA000), limited to 1–4.

    Unknown (no data yet): 4, so nothing is hidden by mistake.
    """
    raw = (data or {}).get("battery_module_count")
    try:
        n = int(raw)
    except (TypeError, ValueError):
        return 4
    return min(max(n, 1), 4)
