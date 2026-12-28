"""Tests for the state-of-charge forecast and predictive grid charging."""

import importlib.util
import pathlib
import sys
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ampere_modbus"
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("gridcharge_plan", ROOT / "gridcharge_plan.py")
gp = importlib.util.module_from_spec(spec)
sys.modules["gridcharge_plan"] = gp
spec.loader.exec_module(gp)
import soc_forecast as sf  # noqa: E402

TZ = timezone(timedelta(hours=1))
NOW = datetime(2026, 12, 28, 14, 0, tzinfo=TZ)


def flat(load=1.0, pv=0.0):
    """Profile with the same consumption and PV in every hour."""
    return sf.Profile(load=[load] * 24, pv=[pv] * 24, days=7)


def prices(start, values):
    """Hourly price intervals from ``start``."""
    return [gp.PriceSlot(start + timedelta(hours=i), start + timedelta(hours=i + 1), p) for i, p in enumerate(values)]


def night_cheap():
    """14:00 → 14:00 next day: 30 ct, cheap 15 ct from 02:00 to 05:00."""
    vals = [15.0 if (14 + i) % 24 in (2, 3, 4) else 30.0 for i in range(24)]
    return prices(NOW, vals)


class SimulateTests(unittest.TestCase):
    """The battery simulation."""

    def sim(self, **kw):
        d = dict(now=NOW, end=NOW + timedelta(hours=24), soc=60.0, capacity_kwh=20.0, floor_soc=10.0,
                 target_soc=90.0, profile=flat(), efficiency=0.9, margin=0.1)
        d.update(kw)
        return sf.SimInput(**d)

    def test_runs_empty_and_counts_unserved(self):
        """10 kWh above the floor at 1.1 kWh/h → empty after about 8.6 h; the rest is unserved."""
        r = sf.simulate(self.sim())
        self.assertIsNotNone(r.first_empty)
        self.assertEqual(r.first_empty.hour, 22)
        self.assertAlmostEqual(r.min_soc, 10.0, places=1)
        # 24 h × 1.1 kWh minus what the battery delivered (10 kWh × √0.9)
        self.assertAlmostEqual(sum(r.unserved), 26.4 - 10 * 0.9 ** 0.5, places=1)

    def test_pv_surplus_charges_up_to_full(self):
        """PV above the load fills the battery, at most to 100 %."""
        r = sf.simulate(self.sim(profile=flat(load=0.5, pv=3.0), soc=90.0))
        self.assertEqual(r.soc_end, 100.0)
        self.assertIsNone(r.first_empty)

    def test_forecast_pv_overrides_profile(self):
        """A PV forecast replaces the PV profile."""
        r = sf.simulate(self.sim(profile=flat(load=1.0, pv=0.0), pv_at=lambda t: 1.0))
        self.assertIsNone(r.first_empty)

    def test_grid_charge_stops_at_target(self):
        """Grid charging never goes above the target state of charge."""
        t = NOW.replace(minute=0)
        r = sf.simulate(self.sim(soc=85.0, profile=flat(load=0.0)), {t: 5.0})
        self.assertAlmostEqual(r.soc_end, 90.0, places=1)

    def test_absence_profile(self):
        """During an absence the absence profile is used."""
        prof = sf.Profile(load=[1.0] * 24, pv=[0.0] * 24, days=7, absent_load=[0.1] * 24, absent_days=3)
        self.assertIsNone(sf.simulate(self.sim(profile=prof, absent=True)).first_empty)
        self.assertIsNotNone(sf.simulate(self.sim(profile=prof, absent=False)).first_empty)


class ProfileTests(unittest.TestCase):
    """Profile from hourly statistics."""

    def hours(self, days, load=1.0, pv=0.0):
        out = []
        for d in range(days):
            day = datetime(2026, 12, 1, tzinfo=TZ) + timedelta(days=d)
            for h in range(24):
                out.append(SimpleNamespace(start=day + timedelta(hours=h), load=load + (0.5 if h == 19 else 0),
                                           pv=pv, has_energy=True, bad=False))
        return out

    def test_mean_by_hour_and_minimum_days(self):
        """Mean per hour of day; fewer than MIN_DAYS days give no profile."""
        p = sf.hourly_profile(self.hours(10), datetime(2026, 12, 20).date())
        self.assertEqual(p.days, 10)
        self.assertAlmostEqual(p.load[19], 1.5)
        self.assertAlmostEqual(p.load[3], 1.0)
        self.assertIsNone(sf.hourly_profile(self.hours(2), datetime(2026, 12, 20).date()))

    def test_absence_days_separate(self):
        """Absence days do not count for the normal profile."""
        hs = self.hours(6)
        away = {"2026-12-05", "2026-12-06"}
        p = sf.hourly_profile(hs, datetime(2026, 12, 20).date(), away)
        self.assertEqual(p.days, 4)
        self.assertEqual(p.absent_days, 2)

    def test_round_trip_dict(self):
        """Stored profiles are read back; broken ones are rejected."""
        p = sf.Profile(load=[1.0] * 24, pv=[0.5] * 24, days=5)
        self.assertEqual(sf.Profile.from_dict(p.as_dict()).load, p.load)
        self.assertIsNone(sf.Profile.from_dict({"load": [1.0] * 23, "pv": [0.0] * 24}))
        self.assertIsNone(sf.Profile.from_dict(None))


class PredictivePlanTests(unittest.TestCase):
    """Grid charging with the forecast."""

    def inp(self, **kw):
        d = dict(now=NOW, slots=night_cheap(), mode="auto", soc=60.0, capacity_kwh=20.0, target_soc=90.0,
                 charge_kw=3.0, min_spread=5.0, efficiency=0.9, predictive=True, profile=flat(),
                 discharge_floor=10.0, margin=0.1)
        d.update(kw)
        return gp.PlanInput(**d)

    def test_charges_cheap_night_when_battery_would_run_empty(self):
        """Battery empty at 22:xx → charge 02:00–05:00 at 15 ct (replaces 30 ct later)."""
        r = gp.plan(self.inp())
        self.assertTrue(r.predictive)
        self.assertEqual(sorted({s.start.hour for s in r.selected}), [2, 3, 4])
        self.assertIsNotNone(r.empty_at)
        self.assertGreater(r.grid_kwh, 5.0)
        self.assertIn(r.status, ("planned", "charging"))
        self.assertTrue(r.soc_forecast and r.soc_forecast_base)

    def test_classic_would_charge_less(self):
        """Classic: only the gap from 60 % to 90 % now; predictive sees the evening consumption."""
        classic = gp.plan(self.inp(predictive=False))
        pred = gp.plan(self.inp())
        self.assertLess(classic.grid_kwh, pred.grid_kwh + 1e-6)

    def test_enough_battery_no_charging(self):
        """A full battery and a small load last until the end of the prices."""
        r = gp.plan(self.inp(soc=95.0, target_soc=100.0, profile=flat(load=0.2)))
        self.assertEqual(r.status, "enough")
        self.assertFalse(r.selected)

    def test_no_charging_when_later_price_too_low(self):
        """Cheap hours that do not beat the later prices by the spread are not used."""
        vals = [21.0 if (14 + i) % 24 in (2, 3, 4) else 24.0 for i in range(24)]
        r = gp.plan(self.inp(slots=prices(NOW, vals)))
        self.assertFalse(r.selected)
        self.assertEqual(r.status, "waiting")

    def test_quarter_hours_form_a_block(self):
        """15-minute prices: a cheap night block is charged as a whole (one quarter hour alone is useless)."""
        vals = []
        for i in range(96):
            hour = (14 + i // 4) % 24
            vals.append(17.0 + (i % 4) * 0.1 if hour in (2, 3, 4) else 30.0)
        slots = [gp.PriceSlot(NOW + timedelta(minutes=15 * i), NOW + timedelta(minutes=15 * i + 15), p)
                 for i, p in enumerate(vals)]
        r = gp.plan(self.inp(slots=slots))
        self.assertGreaterEqual(len(r.selected), 8)
        self.assertEqual(r.selected[0].start.hour, 2)

    def test_without_profile_falls_back_to_target_charging(self):
        """No profile yet: classic target charging with a note."""
        r = gp.plan(self.inp(profile=None))
        self.assertFalse(r.predictive)
        self.assertTrue(any(isinstance(p, list) and p[0] == "gc_pred_no_profile" for p in r.parts))

    def test_slot_thresholds_exposed(self):
        """Each interval carries its own "pays off up to" price."""
        r = gp.plan(self.inp(predictive=False))
        self.assertTrue(r.slot_thresholds)
        self.assertTrue(all(isinstance(v, float) for v in r.slot_thresholds.values()))


if __name__ == "__main__":
    unittest.main()
