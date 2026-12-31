"""R06: residual analysis and neural correction of the solar forecast."""
import importlib.util
import math
import pathlib
import random
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ampere_modbus"
spec = importlib.util.spec_from_file_location("solar_residual", ROOT / "solar_residual.py")
res = importlib.util.module_from_spec(spec)
sys.modules["solar_residual"] = res
spec.loader.exec_module(res)


def days(n, per_day=24, bias_midday=0.12, noise=0.05, seed=1):
    """Synthetic quarters: the forecast misses midday by bias_midday of clear sky."""
    rnd = random.Random(seed)
    k = 29_000_000
    for d in range(n):
        for q in range(per_day):
            hour = 7 + q * 10 / per_day             # 7 … 17 h
            elev = 10 + 45 * math.sin(math.pi * (hour - 7) / 10)
            f_cs = rnd.uniform(0.1, 1.0)
            bias = bias_midday if 11 <= hour < 14 else 0.0
            y_cs = max(0.0, f_cs + bias + rnd.gauss(0, noise))
            yield k, d, hour, elev, f_cs, y_cs
            k += 15
        k += 24 * 60 - per_day * 15


class Residuals(unittest.TestCase):
    def test_midday_hint(self):
        r = res.Residuals()
        for k, d, hour, elev, f, y in days(20):
            r.update(k, y - f, res.bins_of(int(hour), elev, 6, f, 20.0))
        hints = r.hints()
        hours = {h["bin"] for h in hints if h["group"] == "hour"}
        self.assertTrue({"11", "12", "13"} & hours)
        self.assertFalse({"08", "16"} & hours)            # no hint where the forecast is right
        self.assertTrue(all(h["mean_pct"] > 0 for h in hints if h["group"] == "hour"))

    def test_no_hint_without_bias(self):
        r = res.Residuals()
        for k, d, hour, elev, f, y in days(20, bias_midday=0.0):
            r.update(k, y - f, res.bins_of(int(hour), elev, 6, f, 20.0))
        self.assertEqual(r.hints(), [])

    def test_bins(self):
        b = res.bins_of(12, 33.0, 7, 0.8, None)
        self.assertEqual(b, {"hour": "12", "month": "07", "elev": "30-45", "sky": "clear"})
        self.assertEqual(res.bins_of(9, 50.0, 1, 0.1, -3.0)["temp"], "<5")


class Correction(unittest.TestCase):
    def _train(self, n_days, bias):
        c = res.Correction()
        for k, d, hour, elev, f, y in days(n_days, bias_midday=bias):
            x = res.features(f, elev, 0.0, 170, hour, 20.0)
            c.learn(k, x, f, y, f"2026-{1 + d // 28:02d}-{1 + d % 28:02d}")
        return c

    def test_learns_and_becomes_useful(self):
        c = self._train(70, 0.15)
        raw, cor = c.mae()
        self.assertGreaterEqual(c.day_count, res.NN_DAYS)
        self.assertLess(cor, (1 - res.GAIN_MIN) * raw)
        self.assertTrue(c.useful)
        # It corrects midday upwards, clearly more than the morning.
        mid = c.predict(res.features(0.5, 50.0, 0.0, 170, 12.5, 20.0))
        morning = c.predict(res.features(0.5, 15.0, 0.0, 170, 8.0, 20.0))
        self.assertGreater(mid, 0.03)
        self.assertGreater(mid - morning, 0.03)

    def test_not_useful_without_pattern(self):
        c = self._train(70, 0.0)
        self.assertFalse(c.useful)

    def test_not_before_enough_days(self):
        c = self._train(30, 0.15)
        self.assertFalse(c.useful)

    def test_store_round_trip_and_limits(self):
        c = self._train(5, 0.15)
        d = res.Correction(c.as_dict())
        x = res.features(0.4, 40.0, 10.0, 100, 12.0, None)
        self.assertAlmostEqual(c.predict(x), d.predict(x), places=4)
        q = res.apply({"p10": 0.1, "p50": 0.2, "p90": 0.3}, 0.3, 0.25)
        self.assertTrue(all(0.0 <= v <= 1.3 * 0.25 for v in q.values()))
        self.assertAlmostEqual(res.apply({"p50": 0.1}, -0.5, 0.2)["p50"], 0.0)


if __name__ == "__main__":
    unittest.main()
