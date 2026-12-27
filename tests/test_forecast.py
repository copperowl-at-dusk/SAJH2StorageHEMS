"""Tests für den Prognose-Eingang (reine Logik)."""

import importlib.util
import pathlib
import sys
import unittest
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ampere_modbus"
sys.path.insert(0, str(ROOT))  # lets the module import i18n directly
spec = importlib.util.spec_from_file_location("forecast", ROOT / "forecast.py")
fc = importlib.util.module_from_spec(spec)
sys.modules["forecast"] = fc
spec.loader.exec_module(fc)

TZ = timezone(timedelta(hours=1))
NOW = datetime(2026, 12, 27, 18, 40, tzinfo=TZ)
START = "2026-12-28T00:00:00+01:00"


class ForecastTests(unittest.TestCase):
    def test_parse_both(self):
        out = fc.parse_forecast({"start": START, "pv_kw": [1.0] * 192, "dunkelflaute": [0.2] * 192,
                                 "source": "Modell"}, NOW)
        self.assertEqual(set(out), {"pv_kw", "dunkelflaute"})
        pv = out["pv_kw"]
        self.assertEqual(pv.end - pv.start, timedelta(days=2))
        self.assertTrue(pv.fresh(NOW))
        self.assertEqual(pv.source, "Modell")

    def test_only_one_series(self):
        out = fc.parse_forecast({"start": START, "dunkelflaute": [0.5, 0.9]}, NOW)
        self.assertEqual(list(out), ["dunkelflaute"])

    def test_rejects(self):
        bad = [
            {"pv_kw": [1]},
            {"start": "2026-12-28T00:00:00", "pv_kw": [1]},
            {"start": START},
            {"start": START, "dunkelflaute": [1.2]},
            {"start": START, "pv_kw": [-1]},
            {"start": START, "pv_kw": ["x"]},
            {"start": START, "pv_kw": [float("nan")]},
            {"start": START, "pv_kw": [1] * 300},
            {"start": START, "step_minutes": 7, "pv_kw": [1]},
            {"start": "2027-01-05T00:00:00+01:00", "pv_kw": [1]},
        ]
        for d in bad:
            with self.assertRaises(fc.ForecastError, msg=str(d)[:60]):
                fc.parse_forecast(d, NOW)

    def test_energy_and_max(self):
        start = "2026-12-27T18:00:00+01:00"
        s = fc.parse_forecast({"start": start, "pv_kw": [4.0] * 8, "dunkelflaute": [0.1, 0.1, 0.7, 0.2]}, NOW)
        pv = s["pv_kw"]
        # 18:40–20:00 = 80 min × 4 kW = 5,33 kWh
        self.assertAlmostEqual(pv.integral_h(NOW, NOW + timedelta(hours=5)), 4.0 * 80 / 60, places=3)
        self.assertEqual(pv.at(NOW), 4.0)
        df = s["dunkelflaute"]
        self.assertEqual(df.max_between(NOW, NOW + timedelta(hours=1)), 0.7)
        self.assertEqual(len(df.points(NOW)), 2)  # 18:30 (läuft) und 18:45

    def test_store_roundtrip(self):
        s = fc.parse_forecast({"start": START, "pv_kw": [1.5, 2.5]}, NOW)["pv_kw"]
        back = fc.Series.from_store(s.to_store())
        self.assertEqual(back.values, [1.5, 2.5])
        self.assertEqual(back.start, s.start)
        self.assertIsNone(fc.Series.from_store({"start": "x"}))

    def test_stale(self):
        s = fc.parse_forecast({"start": START, "pv_kw": [1.0] * 192}, NOW)["pv_kw"]
        self.assertFalse(s.fresh(NOW + timedelta(hours=37)))


if __name__ == "__main__":
    unittest.main()
