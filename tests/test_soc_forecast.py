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

    def test_estimated_prices_after_known_make_charging_pay(self):
        """Known prices end soon and are flat: only dear estimated prices after them (own price
        forecast, R05) make charging now worthwhile; cheap estimates change nothing."""
        slots = prices(NOW, [17.0] * 6)
        base = gp.plan(self.inp(slots=slots, soc=40.0, profile=flat(load=0.3)))
        est = prices(NOW + timedelta(hours=6), [30.0] * 30)
        more = gp.plan(self.inp(slots=slots, soc=40.0, profile=flat(load=0.3), est_slots=est))
        self.assertEqual(len(base.selected), 0)
        self.assertGreater(len(more.selected), 0)
        self.assertIn("estimated prices", more.message)
        self.assertNotIn("estimated prices", base.message)
        # cheap estimates after the known prices change nothing
        low = gp.plan(self.inp(slots=slots, soc=40.0, profile=flat(load=0.3),
                               est_slots=prices(NOW + timedelta(hours=6), [12.0] * 30)))
        self.assertEqual(len(low.selected), 0)

    def test_auto_target_is_lowest_that_covers(self):
        """Automatic target: no shortfall with it, a shortfall one step lower; never above the maximum."""
        kw = dict(now=NOW, slots=night_cheap(), mode="auto", soc=30.0, capacity_kwh=20.0, target_soc=95.0,
                  charge_kw=3.0, min_spread=5.0, efficiency=0.9, predictive=True, profile=flat(),
                  discharge_floor=10.0, margin=0.1)
        t = gp.auto_target(kw)
        def short(x):
            r = gp.plan(gp.PlanInput(**{**kw, "target_soc": x}))
            return r.shortfall_after_kwh if r.shortfall_after_kwh is not None else r.shortfall_kwh
        self.assertTrue(35.0 <= t <= 95.0)
        self.assertLessEqual(short(t), short(95.0) + 0.05)          # as good as the maximum
        if t > 35.0:
            self.assertGreater(short(t - 5), short(95.0) + 0.05)    # one step lower is worse

    def test_forecast_reaches_next_day_pv(self):
        """The forecast looks 36 h ahead even when prices end tonight, and PV of the next day raises the SOC."""
        prof = sf.Profile(load=[0.4] * 24, pv=[0.0] * 8 + [3.0] * 8 + [0.0] * 8, days=7)
        r = gp.plan(self.inp(profile=prof, soc=50.0, target_soc=90.0))
        times = [t for t, _ in r.soc_forecast_base]
        self.assertGreaterEqual((times[-1] - NOW).total_seconds() / 3600, 35.5)
        socs = [v for _, v in r.soc_forecast_base]
        low = min(socs)
        self.assertGreater(max(socs[socs.index(low):]), low + 10)

    def test_auto_target_floor_above_max(self):
        """A maximum at or below floor + 5 % is used as it is."""
        kw = dict(now=NOW, slots=night_cheap(), mode="auto", soc=30.0, capacity_kwh=20.0, target_soc=20.0,
                  charge_kw=3.0, min_spread=5.0, efficiency=0.9, predictive=True, profile=flat(), discharge_floor=20.0)
        self.assertEqual(gp.auto_target(kw), 20.0)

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


class CalendarPerStepTests(unittest.TestCase):
    """Absence and higher demand apply only to the steps they cover."""

    def sim(self, **kw):
        prof = sf.Profile(load=[1.0] * 24, pv=[0.0] * 24, days=7, absent_load=[0.1] * 24, absent_days=3)
        d = dict(now=NOW, end=NOW + timedelta(hours=24), soc=60.0, capacity_kwh=20.0, floor_soc=10.0,
                 target_soc=90.0, profile=prof, efficiency=0.9, margin=0.0)
        d.update(kw)
        return sf.SimInput(**d)

    def test_extra_demand_empties_earlier(self):
        """Double consumption from 18:00 brings the empty battery forward."""
        base = sf.simulate(self.sim())
        party = sf.simulate(self.sim(load_at=lambda t: (False, 2.0 if t >= NOW.replace(hour=18) else 1.0)))
        self.assertLess(party.first_empty, base.first_empty)

    def test_absence_only_where_it_applies(self):
        """An absence starting tomorrow does not change today; a global flag would."""
        tomorrow = (NOW + timedelta(days=1)).replace(hour=0)
        later = sf.simulate(self.sim(load_at=lambda t: (t >= tomorrow, 1.0)))
        now_away = sf.simulate(self.sim(absent=True))
        self.assertIsNotNone(later.first_empty)
        self.assertIsNone(now_away.first_empty)

    def test_hold_keeps_energy_and_house_runs_on_grid(self):
        """Holding steps: no discharge, the house load counts as grid energy."""
        steps = {NOW + timedelta(minutes=15 * i) for i in range(8)}
        r = sf.simulate(self.sim(), holds=steps)
        self.assertAlmostEqual(r.soc[8], 60.0, places=1)
        self.assertAlmostEqual(sum(r.unserved[:8]), 2.0, places=2)


class ReservePlanTests(unittest.TestCase):
    """Reserve charging after the reserve was raised."""

    def inp(self, **kw):
        d = dict(now=NOW, slots=night_cheap(), mode="limit", price_limit=5.0, soc=30.0, capacity_kwh=20.0,
                 target_soc=90.0, charge_kw=3.0, efficiency=0.9, reserve_soc=60.0,
                 reserve_deadline=NOW + timedelta(hours=12))
        d.update(kw)
        return gp.PlanInput(**d)

    def test_charges_reserve_whatever_the_price(self):
        """No interval is below the price limit, the reserve is charged anyway (now, the cheapest in 12 h)."""
        r = gp.plan(self.inp())
        self.assertAlmostEqual(r.reserve_need_kwh, 6.0, places=1)
        self.assertEqual(r.status, "charging")
        self.assertEqual(r.block_kind, "reserve")
        self.assertEqual([s.start.hour for s in r.selected], [14, 15, 16])
        self.assertIn("reach the reserve of 60 %", r.message)

    def test_later_deadline_takes_the_cheap_night(self):
        """With 18 h the cheap night hours are inside the window."""
        r = gp.plan(self.inp(reserve_deadline=NOW + timedelta(hours=18)))
        self.assertEqual(sorted(s.start.hour for s in r.selected), [2, 3, 4])
        self.assertEqual(r.status, "planned")

    def test_price_cap(self):
        """A cap below all prices: nothing is charged and the text says why."""
        r = gp.plan(self.inp(reserve_max_price=20.0))
        self.assertFalse(r.selected)
        self.assertTrue(any(isinstance(p, list) and p[0] == "gc_reserve_wait" for p in r.parts))

    def test_reached_reserve_needs_nothing(self):
        """At or above the reserve no reserve interval is chosen."""
        r = gp.plan(self.inp(soc=61.0))
        self.assertFalse(r.reserve_slots)
        self.assertFalse(r.selected)

    def test_small_drift_below_a_reached_reserve_waits(self):
        """2 % below the reserve: no new window (hysteresis); a running reserve window goes on."""
        self.assertFalse(gp.plan(self.inp(soc=58.0)).reserve_slots)
        self.assertTrue(gp.plan(self.inp(soc=58.0, reserve_active=True)).reserve_slots)

    def test_slot_also_paying_off_is_not_reserve_only(self):
        """A reserve interval below the price limit counts as a price interval (runs on to the target)."""
        r = gp.plan(self.inp(price_limit=40.0))
        self.assertEqual(r.block_kind, "price")

    def test_mode_off_never_charges(self):
        """Mode off switches reserve charging off too."""
        self.assertFalse(gp.plan(self.inp(mode="off")).selected)

    def test_predictive_reaches_the_reserve(self):
        """Predictive: the reserve intervals are charged and the forecast reaches the reserve."""
        r = gp.plan(self.inp(mode="auto", predictive=True, profile=flat(), discharge_floor=60.0,
                             reserve_deadline=NOW + timedelta(hours=18)))
        self.assertEqual(sorted({s.start.hour for s in r.reserve_slots}), [2, 3, 4])
        self.assertGreaterEqual(max(v for _, v in r.soc_forecast), 59.0)


class HoldPlanTests(unittest.TestCase):
    """Holding the charge in cheap intervals (predictive mode)."""

    def inp(self, **kw):
        # Cheap now (10 ct, 14–17), dear evening and night (40 ct).
        vals = [10.0 if i < 3 else 40.0 for i in range(24)]
        d = dict(now=NOW, slots=prices(NOW, vals), mode="auto", soc=60.0, capacity_kwh=20.0, target_soc=60.0,
                 charge_kw=3.0, min_spread=5.0, efficiency=0.9, predictive=True, profile=flat(),
                 discharge_floor=10.0, margin=0.1, hold=True)
        d.update(kw)
        return gp.PlanInput(**d)

    def test_holds_in_the_cheap_hours(self):
        """The battery would run empty in the dear night: it holds while the grid is cheap."""
        r = gp.plan(self.inp())
        self.assertEqual(sorted(s.start.hour for s in r.holds), [14, 15, 16])
        self.assertEqual(r.status, "holding")
        self.assertIsNotNone(r.current_hold)

    def test_target_reached_without_hold_is_full(self):
        """At the target with nothing to hold, the status is "full" (a running window ends)."""
        vals = [30.0] * 24
        r = gp.plan(self.inp(slots=prices(NOW, vals)))
        self.assertEqual(r.status, "full")

    def test_plan_stays_fast_with_quarter_hours_and_calendar(self):
        """192 quarter hours, holding, reserve and a calendar lookup: well under a second."""
        import time
        slots = [gp.PriceSlot(NOW + timedelta(minutes=15 * i), NOW + timedelta(minutes=15 * i + 15),
                              10.0 + (i % 96) / 4) for i in range(192)]
        calls = []
        def load_at(t):
            calls.append(t)
            return (False, 1.5 if t.hour in (18, 19) else 1.0)
        t0 = time.perf_counter()
        gp.plan(self.inp(slots=slots, target_soc=90.0, reserve_soc=40.0, soc=35.0,
                         reserve_deadline=NOW + timedelta(hours=12), load_at=load_at))
        self.assertLess(time.perf_counter() - t0, 1.0)
        self.assertLessEqual(len(calls), 200)

    def test_no_hold_when_off(self):
        """Holding switched off: no hold."""
        self.assertFalse(gp.plan(self.inp(hold=False)).holds)

    def test_no_hold_when_the_battery_lasts(self):
        """Enough energy for the whole horizon: holding saves nothing."""
        r = gp.plan(self.inp(soc=95.0, target_soc=95.0, profile=flat(load=0.2)))
        self.assertFalse(r.holds)


if __name__ == "__main__":
    unittest.main()


class AutoTargetReason(unittest.TestCase):
    """The automatic target comes with a reason for the activity log."""

    def kw(self, **over):
        d = dict(now=NOW, slots=night_cheap(), mode="auto", soc=30.0, capacity_kwh=20.0, target_soc=95.0,
                 charge_kw=3.0, min_spread=5.0, efficiency=0.9, predictive=True, profile=flat(),
                 discharge_floor=10.0, margin=0.1, pv_forecast_kwh=7.6)
        d.update(over)
        return d

    def test_reason_matches_target(self):
        t, why = gp.auto_target_why(self.kw())
        self.assertEqual(t, gp.auto_target(self.kw()))
        self.assertIn(why["case"], ("covered", "partial", "max"))
        self.assertEqual(why["max"], 95.0)
        if t > 35.0:
            self.assertEqual(why["below"], t - 5)
            self.assertGreater(why["short_below"], why["short"])   # one step lower costs grid energy

    def test_reason_soc_at_maximum(self):
        t, why = gp.auto_target_why(self.kw(soc=96.0))
        self.assertEqual((t, why["case"]), (95.0, "soc"))

    def test_reason_renders_in_all_languages(self):
        import i18n
        _, why = gp.auto_target_why(self.kw())
        texts = i18n.render_all(*gp.target_why_parts(why))
        for lang, text in texts.items():
            self.assertTrue(text and "{" not in text, (lang, text))
        for case in ("soc", "covered", "partial", "max"):
            parts = gp.target_why_parts({"case": case, "max": 90.0, "short": 0.0, "short_max": 1.2,
                                         "pv_kwh": 7.6, "below": 60.0, "short_below": 2.3})
            for lang, text in i18n.render_all(*parts).items():
                self.assertTrue(text and "{" not in text, (case, lang, text))
