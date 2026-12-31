"""Tests der Registertabelle: Vollständigkeit, Dekodierung, Kodierung, Regeln."""

from __future__ import annotations

import collections
import importlib.util
import pathlib
import sys
import unittest
from datetime import datetime, time

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "registers", ROOT / "custom_components" / "ampere_modbus" / "registers.py"
)
R = importlib.util.module_from_spec(_spec)
sys.modules["registers"] = R
_spec.loader.exec_module(R)


class TableTest(unittest.TestCase):
    def test_keys_unique(self) -> None:
        keys = [x.key for x in R.ALL_READ + R.CONTROL + R.COMMANDS]
        dups = [k for k, c in collections.Counter(keys).items() if c > 1]
        self.assertEqual(dups, [])

    def test_blocks_contain_their_registers(self) -> None:
        for b in R.BLOCKS:
            self.assertLessEqual(b.count, 125, b.name)
            for x in b.regs:
                self.assertGreaterEqual(x.address, b.start, (b.name, x.key))
                self.assertLessEqual(x.address + x.length, b.start + b.count, (b.name, x.key))

    def test_no_block_crosses_reserved_gap(self) -> None:
        # SAJ antwortet zwischen 0x40FF und 0x4136 mit Illegal Data Address
        for b in R.BLOCKS:
            end = b.start + b.count - 1
            self.assertFalse(b.start <= 0x40FF and end >= 0x4136, b.name)

    def test_complete_control_area(self) -> None:
        documented = {x.address for x in R.CONTROL}
        # Implemented control area (the battery never feeds the grid: registers for that are not part of it).
        expected = (set(range(0x3604, 0x3636)) | {0x3637, 0x3639, 0x363B} | set(range(0x3642, 0x3648))
                    | set(range(0x364D, 0x3660)) | set(range(0x3661, 0x3678)))
        # Not part of it: PV/MPPT parameters 0x3678–0x367C (string design, installer).
        self.assertFalse(documented & set(range(0x3678, 0x367D)))
        self.assertEqual(expected - documented, set())

    def test_app_mode_3_not_writable(self) -> None:
        self.assertNotIn(3, R.CONTROL_BY_KEY["app_mode"].options)

    def test_every_control_register_is_read(self) -> None:
        read = {x.key for b in R.BLOCKS for x in b.regs}
        missing = [x.key for x in R.CONTROL if x.key not in read]
        self.assertEqual(missing, [])

    def test_protection_registers_locked(self) -> None:
        for key in ("function_word_1", "function_word_2", "max_dci", "max_iso", "max_gfci",
                    "grid_type", "power_rated", "rs485_addr", "anti_reflux_role", "inverter_stop",
                    "return_freq_hysteresis", "meter_enable", "meter_addr", "bat_input_mode", "pv_input_mode"):
            self.assertFalse(R.CONTROL_BY_KEY[key].writable, key)
        for key in ("cmd_factory_reset", "cmd_clear_energy"):
            self.assertFalse(R.CONTROL_BY_KEY[key].writable, key)

    def test_grid_operator_settings_need_confirmation(self) -> None:
        # Feed-in limit (§ 9 EEG) and grid draw limit (§ 14a EnWG): adjustable, but every change is confirmed.
        spec = importlib.util.spec_from_file_location(
            "expert_lock", ROOT / "custom_components" / "ampere_modbus" / "expert_lock.py")
        el = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(el)
        GRID_RULES = el.GRID_RULES
        rules = {"export_limit_power": "eeg9", "export_limit_current": "eeg9", "export_limit_mode": "eeg9",
                 "grid_max_discharge_power": "eeg9", "grid_max_charge_power": "14a"}
        self.assertEqual(GRID_RULES, rules)
        for key in rules:
            self.assertEqual(R.CONTROL_BY_KEY[key].tier, "op", key)
            self.assertTrue(R.CONTROL_BY_KEY[key].writable, key)

    def test_app_mode_excludes_aging_mode(self) -> None:
        with self.assertRaises(R.RegisterValueError):
            R.encode_reg(R.CONTROL_BY_KEY["app_mode"], 14)


class CodecTest(unittest.TestCase):
    def reg(self, key):
        return R.REGISTERS_BY_KEY[key]

    def test_percent_permille(self) -> None:
        reg = self.reg("bat_charge_power_limit")
        self.assertEqual(R.encode_reg(reg, 50), [500])
        self.assertEqual(R.decode_reg(reg, [1100]), 110.0)
        with self.assertRaises(R.RegisterValueError):
            R.encode_reg(reg, 111)

    def test_time_slot(self) -> None:
        reg = self.reg("charge1_start")
        self.assertEqual(R.encode_reg(reg, time(23, 59)), [0x173B])
        self.assertEqual(R.decode_reg(reg, [0x173B]), "23:59")
        self.assertIsNone(R.decode_reg(reg, [0x1800]))

    def test_day_mask_and_power_share_register(self) -> None:
        days, power = self.reg("charge1_days"), self.reg("charge1_power")
        word = 0x7F32  # alle Tage, 50 %
        self.assertEqual(R.decode_reg(days, [word]), 0x7F)
        self.assertEqual(R.decode_reg(power, [word]), 50)
        self.assertEqual(R.encode_reg(days, 0b0000100, word), [0x0432])  # nur Mittwoch
        self.assertEqual(R.encode_reg(power, 80, word), [0x7F50])
        with self.assertRaises(R.RegisterValueError):
            R.encode_reg(power, 80)  # ohne aktuellen Wert nicht erlaubt

    def test_datetime_example_from_protocol(self) -> None:
        reg = self.reg("cmd_set_time")
        self.assertEqual(R.encode_reg(reg, datetime(2015, 1, 2, 10, 11, 12)), [0x07DF, 0x0102, 0x0A0B, 0x0C00])
        self.assertEqual(R.decode_reg(self.reg("inverter_time"), [0x07DF, 0x0102, 0x0A0B, 0x0C00]),
                         "2015-01-02T10:11:12")

    def test_signed_and_invalid(self) -> None:
        self.assertEqual(R.decode_reg(self.reg("bms_bat2_curr"), [(-1250) & 0xFFFF]), -12.5)
        self.assertIsNone(R.decode_reg(self.reg("iso_pv3"), [0xFFFF]))
        self.assertEqual(R.decode_reg(self.reg("bms_bat3_discharge_total"), [0x0001, 0x0002]), 65538)

    def test_bms_current_limits_scale(self) -> None:
        # an der Anlage: Rohwerte 1380 / 3000 -> 13,8 A / 30 A
        self.assertEqual(R.decode_reg(self.reg("bms_charge_curr_limit"), [1380]), 13.8)
        self.assertEqual(R.decode_reg(self.reg("bms_discharge_curr_limit"), [3000]), 30.0)

    def test_strings(self) -> None:
        words = [int.from_bytes(b"B2"[i:i + 2], "big") for i in (0,)] + [0] * 7
        self.assertEqual(R.decode_reg(self.reg("bat1_serial"), words), "B2")


class ModuleFilterTest(unittest.TestCase):
    def test_module_helpers(self) -> None:
        self.assertEqual(R.module_index("bms_bat3_soc"), 3)
        self.assertIsNone(R.module_index("bms_bat_count"))
        self.assertEqual(R.reported_module_count({"battery_module_count": 1}), 1)
        self.assertEqual(R.reported_module_count({"battery_module_count": 9}), 4)
        self.assertEqual(R.reported_module_count({}), 4)


class RulesTest(unittest.TestCase):
    def test_soc_rules(self) -> None:
        data = {"charge_upper_limit": 100, "ongrid_discharge_depth": 20, "offgrid_discharge_depth": 10}
        self.assertIsNone(R.check_soc_rules("ongrid_discharge_depth", 30, data))
        self.assertIsNotNone(R.check_soc_rules("ongrid_discharge_depth", 96, data))
        self.assertIsNotNone(R.check_soc_rules("offgrid_discharge_depth", 16, data))
        self.assertIsNotNone(R.check_soc_rules("charge_upper_limit", 25, data))
        self.assertIsNone(R.check_soc_rules("app_mode", 1, data))

    def test_weekdays(self) -> None:
        self.assertEqual(R.weekdays_text(0b0000100), "Mi")
        self.assertEqual(R.weekdays_text(0x7F), "Mo,Di,Mi,Do,Fr,Sa,So")


if __name__ == "__main__":
    unittest.main()


class BatteryLimitsReadOnly(unittest.TestCase):
    def test_battery_limits_and_offgrid_are_read_only(self) -> None:
        # 0x3652–0x3659, 0x3664/0x3665: battery limits (BMS/installer); 0x3668–0x366A: off-grid, meaning unclear.
        for a in list(range(0x3652, 0x365A)) + [0x3664, 0x3665, 0x3668, 0x3669, 0x366A]:
            regs = [r for r in R.CONTROL if r.address == a]
            self.assertTrue(regs, hex(a))
            for r in regs:
                self.assertEqual(r.tier, "locked", hex(a))
                self.assertFalse(r.writable, hex(a))
        self.assertFalse([k for k in R.CONTROL_BY_KEY if k.startswith("leadacid")])

    def test_ranges_fit_high_voltage_battery(self) -> None:
        # Values of an ASP 10KW-3P-X E2 with four HV packs (from the SAJ app) are inside the ranges.
        for key, value in (("bat_equalize_voltage", 460.8), ("bat_undervoltage_warning", 180.0),
                           ("bat_ongrid_cutoff_voltage", 384.0), ("bat_charge_current_limit", 14.2),
                           ("bat_discharge_current_limit", 29.4), ("bat_capacity_setting", 50)):
            r = R.CONTROL_BY_KEY[key]
            self.assertTrue(r.min <= value <= r.max, key)


class ExpertView(unittest.TestCase):
    def test_view_keys_are_read_only_and_known(self) -> None:
        for key in R.EXPERT_VIEW_KEYS:
            reg = R.CONTROL_BY_KEY[key]
            self.assertFalse(reg.writable, key)
            self.assertTrue(reg.enabled, key)


class MinimumCharge(unittest.TestCase):
    def test_discharge_limits_at_least_ten_percent(self) -> None:
        self.assertEqual(R.CONTROL_BY_KEY["ongrid_discharge_depth"].min, 10)
        off = R.CONTROL_BY_KEY["offgrid_discharge_depth"]
        self.assertEqual((off.min, off.max), (10, 80))
