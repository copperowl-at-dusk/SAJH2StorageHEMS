"""Own price forecast (R05): KNN, tariff relation, fallbacks, quality."""
from __future__ import annotations

import importlib.util
import pathlib
import random
import unittest
from datetime import date, datetime, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("price_model", ROOT / "custom_components" / "ampere_modbus" / "price_model.py")
pm = importlib.util.module_from_spec(_spec)
import sys  # noqa: E402
sys.modules["price_model"] = pm
_spec.loader.exec_module(pm)

T0 = datetime(2026, 11, 1)


def spot_of(t: datetime, wind: float, solar: float) -> float:
    """Synthetic market: wind and sun push the price down, the evening peak up."""
    peak = 6.0 if 17 <= t.hour <= 20 else 0.0
    return max(-2.0, 14.0 - 1.1 * wind - solar / 90.0 + peak)


class Calendar(unittest.TestCase):
    def test_easter_and_holidays(self):
        self.assertEqual(pm._easter(2027), date(2027, 3, 28))
        self.assertEqual(pm._easter(2026), date(2026, 4, 5))
        self.assertIn(date(2027, 3, 26), pm.holidays_de(2027))      # Good Friday
        self.assertEqual(pm.day_type(date(2027, 1, 1)), 2)          # New Year
        self.assertEqual(pm.day_type(date(2027, 1, 2)), 1)          # Saturday
        self.assertEqual(pm.day_type(date(2027, 1, 4)), 0)          # Monday


class Model(unittest.TestCase):
    def setUp(self):
        rnd = random.Random(3)
        self.knn = pm.Knn()
        for h in range(24 * 40):
            t = T0 + timedelta(hours=h)
            wx = pm.Weather(wind=rnd.uniform(1, 12), solar=max(0.0, 400 * (1 - abs(t.hour - 12) / 6)), temp=5)
            self.knn.add(t, pm.features(t, wx), spot_of(t, wx.wind, wx.solar) + rnd.gauss(0, 0.8))

    def test_knn_learns_wind(self):
        t = datetime(2026, 12, 20, 3)
        calm = self.knn.predict(pm.features(t, pm.Weather(1.5, 0, 5)))
        windy = self.knn.predict(pm.features(t, pm.Weather(11.0, 0, 5)))
        self.assertGreater(calm[1], windy[1] + 5)
        self.assertLessEqual(calm[0], calm[1])
        self.assertLessEqual(calm[1], calm[2])

    def test_estimate_uses_model_then_fallbacks(self):
        tmap = pm.TariffMap()
        t = datetime(2026, 12, 20, 19)
        e = pm.estimate(t, t.date(), {}, self.knn, tmap, pm.Weather(2, 0, 5))
        self.assertEqual(e[3], "model")
        a, b = pm.MAP_DEFAULT
        self.assertAlmostEqual(e[1], a + b * self.knn.predict(pm.features(t, pm.Weather(2, 0, 5)))[1], places=1)
        # no weather (no internet): own recorded prices
        hist = {(t - timedelta(days=d)).replace(minute=0).isoformat(): 30.0 + d % 3 for d in range(1, 15)}
        e = pm.estimate(t, t.date(), hist, self.knn, tmap, None)
        self.assertEqual(e[3], "profile")
        self.assertTrue(29.0 <= e[1] <= 33.0)
        # only one day of own prices: tomorrow like today
        one = {(t - timedelta(days=1)).isoformat(): 27.5}
        # (with the minimum band of ±8 %: no estimate is certain)
        self.assertEqual(pm.estimate(t, t.date(), one, pm.Knn(), tmap, None), (25.3, 27.5, 29.7, "yesterday"))
        # several known days at that hour widen the band to their range
        week = {(t - timedelta(days=d)).isoformat(): v for d, v in ((1, 27.5), (2, 20.0), (3, 40.0))}
        self.assertEqual(pm.estimate(t, t.date(), week, pm.Knn(), tmap, None)[:3], (20.0, 27.5, 40.0))
        # nothing at all
        self.assertIsNone(pm.estimate(t, t.date(), {}, pm.Knn(), tmap, None))

    def test_tariff_map_learns(self):
        tmap = pm.TariffMap()
        for h in range(60):
            s = 5 + h % 20
            tmap.add(T0 + timedelta(hours=h), s, 20.0 + 1.19 * s)
        a, b = tmap.coef()
        self.assertAlmostEqual(a, 20.0, places=1)
        self.assertAlmostEqual(b, 1.19, places=2)


class QualityAndValue(unittest.TestCase):
    def test_quality_needs_days_and_beating_baseline(self):
        q = pm.Quality()
        for d in range(15):
            for h in range(24):
                iso = (T0 + timedelta(days=d, hours=h)).isoformat()
                q.remember(iso, 25.0, "model")
                q.score(iso, 26.0, 30.0)         # estimate 1 ct off, baseline 4 ct off
        s = q.summary()
        self.assertEqual(s["days"], 15)
        self.assertTrue(s["ok"])
        self.assertAlmostEqual(s["mae"], 1.0)
        q2 = pm.Quality()
        q2.remember("x", 20.0, "model")
        q2.score("x", 26.0, 25.0)
        self.assertFalse(q2.summary()["ok"])

    def test_end_value_is_cautious_mean(self):
        t = datetime(2027, 1, 2, 0)
        pts = [(t + timedelta(hours=h), 20.0 + h, 25.0 + h, 30.0 + h, "model") for h in range(24)]
        self.assertAlmostEqual(pm.end_value(pts, t, 12), 20.0 + 5.5)
        self.assertIsNone(pm.end_value([], t))


if __name__ == "__main__":
    unittest.main()


class Backtest(unittest.TestCase):
    """Backtest on the learned days and the combined quality."""

    @staticmethod
    def knn_with(days, price):
        rnd = random.Random(7)
        k = pm.Knn()
        wind_of = {d: rnd.uniform(0, 12) for d in range(days)}       # weather changes from day to day
        for h in range(days * 24):
            t = T0 + timedelta(hours=h)
            w = pm.Weather(wind_of[h // 24] + rnd.uniform(-0.5, 0.5), 0.0, 5.0)
            k.add(t, pm.features(t, w), price(t, w, rnd))
        return k

    def test_model_beats_like_today_when_weather_matters(self):
        k = self.knn_with(90, lambda t, w, r: spot_of(t, w.wind, w.solar))
        bt = pm.backtest(k, slope=1.19)
        self.assertGreaterEqual(bt["days"], 28)
        self.assertLess(bt["mae"], bt["mae_base"])
        self.assertTrue(bt["ok"])

    def test_no_pass_when_prices_follow_a_drifting_level(self):
        """Weather does not matter, the price level drifts: "like today" is better, the model fails."""
        lvl = {}

        def price(t, w, r):
            d = (t - T0).days
            if d not in lvl:
                lvl[d] = lvl.get(d - 1, 20.0) + r.uniform(-3, 3)
            return lvl[d] + r.uniform(-0.3, 0.3)

        k = self.knn_with(60, price)
        bt = pm.backtest(k)
        self.assertGreater(bt["mae"], bt["mae_base"])
        self.assertFalse(bt["ok"])

    def test_too_few_days(self):
        k = self.knn_with(15, lambda t, w, r: spot_of(t, w.wind, w.solar))
        self.assertFalse(pm.backtest(k)["ok"])

    def test_summary_uses_backtest_until_live_vetoes(self):
        q = pm.Quality()
        q.backtest = {"days": 30, "mae": 2.0, "mae_base": 4.0, "ok": True}
        s = q.summary()
        self.assertTrue(s["ok"]) and self.assertEqual(s["basis"], "backtest")
        # three live days, worse than "like today": the backtest no longer counts
        # three live days of the fallback "like today" (equal to the baseline): no veto
        for d in range(3):
            q.errors.append((f"2027-01-0{d + 1}T09:00:00+00:00", 3.0, 3.0, "yesterday"))
        self.assertTrue(q.summary()["ok"])
        # three live days of the model, worse than "like today": veto
        for d in range(3):
            q.errors.append((f"2027-01-0{d + 1}T10:00:00+00:00", 5.0, 3.0, "model"))
        s = q.summary()
        self.assertFalse(s["ok"])
        self.assertTrue(s["veto"])
        self.assertEqual(s["basis"], "none")


class LevelAndDays(unittest.TestCase):
    def test_reduced_demand_days(self):
        self.assertTrue(pm.reduced_demand(date(2026, 12, 28)))     # between the years
        self.assertTrue(pm.reduced_demand(date(2027, 1, 1)))
        self.assertTrue(pm.reduced_demand(date(2027, 5, 7)))       # Friday after Ascension (6 May 2027)
        self.assertFalse(pm.reduced_demand(date(2027, 1, 12)))     # an ordinary Tuesday
        self.assertFalse(pm.reduced_demand(date(2027, 5, 8)))      # the Saturday itself is already a Saturday
        self.assertEqual(len(pm.features(datetime(2027, 1, 12, 8), pm.Weather(3, 0, 2))), 8)

    def test_level_offset_median_cap_and_minimum(self):
        self.assertEqual(pm.level_offset([(30.0, 25.0)] * 11), (0.0, 11))          # too few hours
        off, n = pm.level_offset([(30.0, 25.0)] * 20 + [(30.0, 60.0)])            # one spike
        self.assertEqual((off, n), (-5.0, 21))
        self.assertEqual(pm.level_offset([(10.0, 40.0)] * 20)[0], 15.0)            # capped

    def test_offset_moves_only_the_model(self):
        rnd = random.Random(1)
        k = pm.Knn()
        for h in range(24 * 20):
            t = T0 + timedelta(hours=h)
            w = pm.Weather(rnd.uniform(0, 10), 0.0, 4.0)
            k.add(t, pm.features(t, w), spot_of(t, w.wind, w.solar))
        t = datetime(2026, 11, 25, 3)
        w = pm.Weather(4.0, 0.0, 4.0)
        a = pm.estimate(t, t.date(), {}, k, pm.TariffMap(), w)
        b = pm.estimate(t, t.date(), {}, k, pm.TariffMap(), w, offset=-6.0)
        self.assertAlmostEqual(b[1], a[1] - 6.0, places=1)
        hist = {(t - timedelta(days=d)).isoformat(): 25.0 for d in range(1, 8)}
        self.assertEqual(pm.estimate(t, t.date(), hist, k, pm.TariffMap(), None, offset=-6.0)[1], 25.0)
