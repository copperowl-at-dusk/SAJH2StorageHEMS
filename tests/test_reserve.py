"""Tests für Backup-Reserve und Tagesverbrauch (reine Logik)."""

import importlib.util
import pathlib
import sys
import unittest
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ampere_modbus"
sys.path.insert(0, str(ROOT))  # lets the module import i18n directly
spec = importlib.util.spec_from_file_location("reserve", ROOT / "reserve.py")
rs = importlib.util.module_from_spec(spec)
sys.modules["reserve"] = rs
spec.loader.exec_module(rs)


class ReserveTests(unittest.TestCase):
    def test_backup_kwh(self):
        self.assertEqual(rs.backup_kwh(35, 0, 21.3), 7.46)
        self.assertEqual(rs.backup_kwh(35, 10, 20.0), 5.0)
        self.assertIsNone(rs.backup_kwh(None, 0, 20))

    def test_need(self):
        # 16 kWh/Tag → 8 kWh in 12 h × 1,2 = 9,6 kWh
        self.assertEqual(rs.need_kwh([16.0] * 7, None), 9.6)
        self.assertEqual(rs.need_kwh([], 10.0), 6.0)
        self.assertIsNone(rs.need_kwh([], None))

    def test_reserve_soc_bounded(self):
        self.assertEqual(rs.reserve_soc_for(9.6, 21.3, 0, 100), 45.1)
        self.assertEqual(rs.reserve_soc_for(30, 21.3, 0, 100), 95.0)

    def test_reserve_never_below_minimum(self):
        # small need: at least 10 % (floor of the integration), or the set minimum if higher
        self.assertEqual(rs.reserve_soc_for(0.5, 20.0, 0, 100), 10.0)
        self.assertEqual(rs.reserve_soc_for(0.5, 20.0, 0, 100, floor=25), 25.0)
        self.assertEqual(rs.reserve_soc_for(0.5, 20.0, 0, 100, floor=5), 10.0)    # below 10 % never
        self.assertEqual(rs.MIN_SOC_FLOOR, 10.0)

    def test_forecast_points(self):
        pts = rs.forecast_points([["a", 0.2], ["b", 0.6]], 0.5, 7.0, 9.6)
        self.assertEqual(pts, [["a", 7.0], ["b", 9.6]])
        self.assertEqual(rs.forecast_points([["a", 0.9]], 0.5, 12.0, 9.6), [["a", 12.0]])

    def test_learner(self):
        l = rs.DailyLoadLearner()
        l.update(date(2026, 12, 26), 3.0)
        l.update(date(2026, 12, 26), 15.2)
        l.update(date(2026, 12, 27), 0.1)   # Zähler springt zurück → Vortag abgeschlossen
        self.assertEqual(l.values, [15.2])
        back = rs.DailyLoadLearner(l.to_store())
        self.assertEqual(back.current_day, "2026-12-27")


if __name__ == "__main__":
    unittest.main()
