"""Tests für die Solar-Ladeverschiebung (reine Logik)."""

import importlib.util
import pathlib
import sys
import unittest
from datetime import datetime, time, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ampere_modbus"
sys.path.insert(0, str(ROOT))  # lets the module import i18n directly
spec = importlib.util.spec_from_file_location("shift", ROOT / "shift.py")
sh = importlib.util.module_from_spec(spec)
sys.modules["shift"] = sh
spec.loader.exec_module(sh)

TZ = timezone(timedelta(hours=2))
D = datetime(2027, 6, 15, tzinfo=TZ)


def inp(hour, minute=0, **kw):
    d = dict(now=D.replace(hour=hour, minute=minute), mode="auto",
             balance={"type": "surplus", "surplus_kwh": 30.0, "night_kwh": 8.0},
             pv_start=time(6, 0), pv_end=time(20, 0), soc=40.0, capacity_kwh=20.0, max_charge_kw=6.0,
             pv_w=1500, export_w=500, export_limit_w=6000, latest_release=14.0, lang="de")
    d.update(kw)
    return sh.ShiftInput(**d)


class ShiftTests(unittest.TestCase):
    def test_english_and_reason_codes(self):
        r = sh.step(inp(12, lang="en"), None)
        self.assertEqual(r.state.release_reason, "time")
        self.assertIn("release time reached", r.message)
        r = sh.step(inp(7, lang="fr", balance={"type": "deficit", "surplus_kwh": 3}), None)
        self.assertIn("deficit", r.message)  # unsupported language falls back to English
        self.assertIn("平衡", "".join(sh.t("zh-Hans", "learn_no_balance")))

    def test_decides_and_brakes(self):
        r = sh.step(inp(7), None)
        self.assertEqual(r.status, "braking")
        self.assertTrue(r.want_brake)
        # Mitte 13:00 − 90 min = 11:30
        self.assertEqual(r.release_at.strftime("%H:%M"), "11:30")

    def test_release_at_time_and_stays(self):
        st = sh.step(inp(7), None).state
        r = sh.step(inp(11, 31), st)
        self.assertEqual(r.status, "released")
        self.assertIn("Freigabezeit", r.message)
        r2 = sh.step(inp(12, export_w=0), r.state)
        self.assertEqual(r2.status, "released")
        self.assertFalse(r2.want_brake)

    def test_release_on_export_limit(self):
        st = sh.step(inp(7), None).state
        r = sh.step(inp(9, export_w=5800), st)
        self.assertEqual(r.status, "released")
        self.assertIn("Einspeisegrenze", r.message)

    def test_release_when_falling_behind(self):
        st = sh.step(inp(7), None).state
        # 17:30 wäre nach der Freigabe; Test mit später Freigabe: Rückstand
        st.release_at = D.replace(hour=18).isoformat()
        r = sh.step(inp(17, 30, soc=40.0), st)   # 12 kWh frei, 1,5 h × 3 kW = 4,5 kWh
        self.assertIn("Tagesziel", r.message)

    def test_not_today(self):
        self.assertEqual(sh.step(inp(7, balance={"type": "deficit", "surplus_kwh": 3}), None).status, "not_today")
        r = sh.step(inp(7, balance={"type": "surplus", "surplus_kwh": 15}), None)   # 15 < 1,5 × 12
        self.assertEqual(r.status, "not_today")
        self.assertIn("1,5", r.message)

    def test_waiting_and_off(self):
        self.assertEqual(sh.step(inp(5, pv_w=0), None).status, "waiting_pv")
        self.assertEqual(sh.step(inp(7, mode="off"), None).status, "off")
        self.assertEqual(sh.step(inp(21), None).status, "done")

    def test_release_bounds_and_offset(self):
        r = sh.step(inp(7, offset_min=180), None)              # 11:30 + 3 h → begrenzt auf 14:00
        self.assertEqual(r.release_at.strftime("%H:%M"), "14:00")
        self.assertEqual(sh.adapt_offset(0, True, "13:00", "20:00")[0], 30)
        self.assertEqual(sh.adapt_offset(0, True, None, "20:00")[0], -60)
        self.assertEqual(sh.adapt_offset(0, True, "18:30", "20:00")[0], 0)
        self.assertEqual(sh.adapt_offset(170, True, "12:00", "20:00")[0], 180)


if __name__ == "__main__":
    unittest.main()


class SanitizeTests(unittest.TestCase):
    def test_clean_store_passes(self):
        data = {"offset_min": 30, "state": {"day": "2027-06-15", "decided": True}, "saved_limit": 100.0,
                "history": [{"day": "2027-06-14"}], "pending": [{"day": "2027-06-14"}]}
        out, dropped = sh.sanitize_store(data, D)
        self.assertEqual(dropped, [])
        self.assertEqual(out["offset_min"], 30)

    def test_broken_parts_are_reset(self):
        data = {"offset_min": 999, "state": {"day": "2030-01-01"}, "saved_limit": "x",
                "history": ["bad", {"day": "2027-06-10"}], "pending": [{"day": "2027-05-01"}]}
        out, dropped = sh.sanitize_store(data, D)
        self.assertEqual(sorted(dropped), ["history", "offset_min", "pending", "saved_limit", "state"])
        self.assertEqual((out["offset_min"], out["state"], out["saved_limit"]), (0, None, None))
        self.assertEqual(out["history"], [{"day": "2027-06-10"}])
        self.assertEqual(out["pending"], [])

    def test_unknown_state_field(self):
        out, dropped = sh.sanitize_store({"state": {"day": "2027-06-15", "nonsense": 1}}, D)
        self.assertIsNone(out["state"])
