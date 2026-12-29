"""Main values (core_values.py): in line with the register table and the protocol."""
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "ampere_modbus"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


core = _load("core_values")
regs = _load("registers")

BY_ADDRESS = {}
for _reg in regs.iter_all_documented():
    BY_ADDRESS.setdefault(_reg.address, _reg)


class Table(unittest.TestCase):
    def test_values_lie_in_their_block(self):
        for block in core.ALL_BLOCKS:
            for v in block.values:
                need = 2 if v.kind == "u32" else v.length
                self.assertGreaterEqual(v.address, block.start, v.key)
                self.assertLessEqual(v.address + need, block.start + block.count, v.key)

    def test_keys_are_unique(self):
        keys = [v.key for b in core.ALL_BLOCKS for v in b.values]
        self.assertEqual(len(keys), len(set(keys)))

    def test_matches_register_table(self):
        """Address, scale and word size of every value agree with registers.py."""
        size = {"u16": 1, "i16": 1, "u32": 2}
        for block in core.ALL_BLOCKS:
            for v in block.values:
                reg = BY_ADDRESS.get(v.address)
                self.assertIsNotNone(reg, f"{v.key}: 0x{v.address:04X} missing in registers.py")
                if v.kind == "text":
                    self.assertEqual(reg.dtype, "str", v.key)
                    self.assertEqual(reg.length, v.length, v.key)
                    continue
                self.assertAlmostEqual(reg.scale, v.scale, msg=v.key)
                self.assertEqual(max(reg.length, 2 if reg.dtype in ("u32", "i32") else 1), size[v.kind], v.key)

    def test_blocks_keep_the_proven_ranges(self):
        """Start and length of the read blocks must not change (coexistence with other clients)."""
        ranges = {(b.start, b.count) for b in core.ALL_BLOCKS}
        self.assertEqual(ranges, {(0x8F00, 29), (0x4004, 7), (0x4031, 15), (0x4069, 17), (0x4095, 19),
                                  (0x40BF, 24), (0x4167, 16), (0xA000, 0x12)})


class Conversion(unittest.TestCase):
    def test_numbers(self):
        dc = {v.key: v for v in core.DC.values}
        self.assertEqual(core.convert(dc["batteryvoltage"], [5120]), 512.0)
        self.assertEqual(core.convert(dc["batterycurrent"], [0xFB1E]), -12.5)
        self.assertEqual(core.convert(dc["batterypower"], [0xFF9C]), -100)
        self.assertIsInstance(core.convert(dc["batterypower"], [0xFF9C]), int)
        self.assertEqual(core.convert(dc["batterypercent"], [8550]), 86.0)
        energy = core.ENERGY.values[0]
        self.assertEqual(core.convert(energy, [0x0001, 0x0000]), 655.36)

    def test_text(self):
        info = {v.key: v for v in core.INFO.values}
        words = [int.from_bytes(b"AB", "big"), int.from_bytes(b"C\0", "big")] + [0] * 8
        self.assertEqual(core.convert(info["serialnumber"], words), "ABC")

    def test_invalid_only_in_bms_block(self):
        soc = {v.key: v for v in core.BMS.values}["battery_1_soc"]
        self.assertIsNone(core.convert(soc, [0xFFFF], skip_invalid=True))
        self.assertIsNone(core.convert(soc, [0x7FFF], skip_invalid=True))
        self.assertEqual(core.convert(soc, [8550], skip_invalid=True), 85.5)

    def test_short_answer_skips_missing_values(self):
        self.assertEqual(set(core.decode(core.FLOW, [1, 0, 0xFFFF])), {"pvflow", "batteryflow", "gridflow"})


class Derived(unittest.TestCase):
    def test_status_flows_and_pv_total(self):
        out = core.derive({"devicestatus_raw": 3, "pvflow": 1, "batteryflow": -1, "gridflow": 7,
                           "pv1power": 1200, "pv2power": 800})
        self.assertEqual(out["devicestatus"], "Offnet mode, used for energy storage")
        self.assertTrue(out["island_mode"])
        self.assertFalse(out["grid_mode"])
        self.assertEqual(out["batteryflowtext"], "Battery charge")
        self.assertEqual(out["gridflowtext"], "Unknown")
        self.assertEqual(out["totalpvpower"], 2000)

    def test_fault_text_and_numbering(self):
        # Display bit 0, master bit 5 (reserved = overall bit 6), master 2 bit 16 (reserved = bit 49).
        out = core.derive({"_fault_display": 1, "_fault_master": 1 << 5, "_fault_master2": (1 << 16) | 1})
        self.assertEqual(out["deviceerror"], "Lost Com.H<->M Err, Reserved (bit 6), Master Relay Error, Reserved (bit 49)")
        self.assertNotIn("_fault_display", out)

    def test_fault_tables_have_32_bits(self):
        for _key, _first, table in core.FAULT_WORDS:
            self.assertEqual(len(table), 32)

    def test_fault_text_is_limited(self):
        out = core.derive({"_fault_display": 0xFFFFFFFF, "_fault_master": 0xFFFFFFFF, "_fault_master2": 0xFFFFFFFF})
        self.assertLessEqual(len(out["deviceerror"]), core.FAULT_TEXT_MAX)

    def test_grid_plausibility(self):
        good = {"grid_voltage_l1": 230.0, "grid_voltage_l2": 231.0, "grid_voltage_l3": 229.0, "grid_frequency": 50.0}
        self.assertTrue(core.grid_ac_plausible(good))
        self.assertFalse(core.grid_ac_plausible({**good, "grid_frequency": 0.0}))
        self.assertTrue(core.grid_ac_all_zero({k: 0.0 for k in good}))


if __name__ == "__main__":
    unittest.main()
