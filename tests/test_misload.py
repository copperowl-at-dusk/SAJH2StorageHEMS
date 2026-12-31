"""Mis-charge metric, learned caution and the cost criterion of the automatic target."""
import importlib.util
import pathlib
import sys
import unittest
from datetime import date, datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ampere_modbus"
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("misload", ROOT / "misload.py")
ml = importlib.util.module_from_spec(spec)
sys.modules["misload"] = ml
spec.loader.exec_module(ml)

TZ = timezone(timedelta(hours=1))


def run(tr, start, hours, battery_w, grid_w, soc, floor=10.0, step_s=60):
    """Feed constant flows for ``hours``."""
    t = start
    tr.sample(t, battery_w, grid_w, soc, floor)
    for _ in range(int(hours * 3600 / step_s)):
        t += timedelta(seconds=step_s)
        tr.sample(t, battery_w, grid_w, soc, floor)
    tr._last = None          # next block starts fresh
    return t


class Tracker(unittest.TestCase):
    def test_night_charge_then_full_export_is_mis_charge(self):
        tr = ml.Tracker()
        # 01:00–03:00 on Dec 30: 3 kW from the grid into the battery → night of Dec 30.
        run(tr, datetime(2026, 12, 30, 1, 0, tzinfo=TZ), 2, 3000, 3000, 60)
        # 12:00–14:00: battery full, 2 kW fed in → 4 kWh spilled PV.
        run(tr, datetime(2026, 12, 30, 12, 0, tzinfo=TZ), 2, 0, -2000, 99)
        d = tr.days[date(2026, 12, 30)]
        self.assertAlmostEqual(d.grid_kwh, 6.0, places=1)
        self.assertAlmostEqual(d.spill_kwh, 4.0, places=1)
        self.assertAlmostEqual(d.mis_kwh, 4.0, places=1)

    def test_evening_charge_counts_for_the_next_day(self):
        tr = ml.Tracker()
        run(tr, datetime(2026, 12, 29, 22, 0, tzinfo=TZ), 1, 2000, 2500, 40)
        self.assertIn(date(2026, 12, 30), tr.days)
        self.assertAlmostEqual(tr.days[date(2026, 12, 30)].grid_kwh, 2.0, places=1)

    def test_pv_charging_is_not_grid_charging(self):
        tr = ml.Tracker()
        run(tr, datetime(2026, 12, 30, 11, 0, tzinfo=TZ), 1, 3000, -500, 70)   # battery charges, grid exports
        self.assertAlmostEqual(tr.days.get(date(2026, 12, 30), ml.Day()).grid_kwh, 0.0)

    def test_caution_drops_after_mis_charge_and_rises_after_shortfall(self):
        tr = ml.Tracker()
        tr.days[date(2026, 12, 30)] = ml.Day(grid_kwh=5, spill_kwh=3, empty_kwh=0)
        ch = tr.judge(date(2026, 12, 31))
        self.assertEqual((ch["why"], tr.caution), ("mis", 0.9))
        self.assertIsNone(tr.judge(date(2026, 12, 31)))          # once per day
        tr.days[date(2026, 12, 31)] = ml.Day(grid_kwh=0, spill_kwh=0, empty_kwh=2.5)
        ch = tr.judge(date(2027, 1, 1))
        self.assertEqual((ch["why"], tr.caution), ("short", 1.0))

    def test_caution_stays_within_limits(self):
        tr = ml.Tracker()
        for i in range(20):
            d = date(2026, 12, 1) + timedelta(days=i)
            tr.days[d] = ml.Day(grid_kwh=5, spill_kwh=5)
            tr.judge(d + timedelta(days=1))
        self.assertEqual(tr.caution, ml.CAUTION_MIN)

    def test_store_round_trip_and_damage(self):
        tr = ml.Tracker()
        tr.days[date(2026, 12, 30)] = ml.Day(1, 2, 3)
        tr.caution = 0.7
        back = ml.Tracker.from_store(tr.to_store())
        self.assertEqual(back.caution, 0.7)
        self.assertEqual(back.days[date(2026, 12, 30)].as_list(), [1, 2, 3])
        self.assertEqual(ml.Tracker.from_store({"days": {"x": [1]}}).caution, 1.0)

    def test_blend_pv(self):
        self.assertEqual(ml.blend_pv(1.0, 2.0, 1.0), 1.0)
        self.assertAlmostEqual(ml.blend_pv(1.0, 2.0, ml.CAUTION_MIN), 2.0)
        self.assertEqual(ml.blend_pv(None, 2.0, 0.5), 2.0)


class CostCriterion(unittest.TestCase):
    def test_cost_case_picks_cheapest(self):
        import test_soc_forecast as T
        import i18n
        kw = T.AutoTargetReason().kw()
        t, why = T.gp.auto_target_why(kw, feedin_price=8.0)
        self.assertEqual(why["case"], "cost")
        self.assertLessEqual(why["cost_eur"], why["cost_max_eur"] + 1e-9)
        if "cost_below_eur" in why:
            self.assertGreaterEqual(why["cost_below_eur"], why["cost_eur"] - 0.005)
        for lang, text in i18n.render_all(*T.gp.target_why_parts(why)).items():
            self.assertTrue(text and "{" not in text, (lang, text))

    def test_spill_counted_when_full(self):
        """The simulation counts PV that no longer fits into the full battery as fed in."""
        import test_soc_forecast as T
        sf = T.sf
        prof = sf.Profile(load=[0.2] * 24, pv=[0.0] * 8 + [4.0] * 8 + [0.0] * 8, days=7)
        inp = sf.SimInput(now=T.NOW, end=T.NOW + timedelta(hours=30), soc=90.0, capacity_kwh=10.0,
                          floor_soc=10.0, target_soc=90.0, profile=prof)
        res = sf.simulate(inp)
        self.assertGreater(sum(res.spilled), 5.0)
        self.assertEqual(len(res.spilled), len(res.times))

if __name__ == "__main__":
    unittest.main()
