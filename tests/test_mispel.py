"""R07: shadow balance of the battery (grid and PV energy apart)."""
import importlib.util
import pathlib
import sys
import unittest
from datetime import date, datetime, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ampere_modbus"
spec = importlib.util.spec_from_file_location("mispel", ROOT / "mispel.py")
mp = importlib.util.module_from_spec(spec)
sys.modules["mispel"] = mp
spec.loader.exec_module(mp)

T0 = datetime(2027, 1, 10, 0, 0)


def run(sb, minutes, battery_w, grid_w, soc_start, cap=20.0, start=T0, soc_rate=0.0):
    """Polls every 15 s with constant flows; returns the end time."""
    t = start
    soc = soc_start
    for i in range(minutes * 4):
        sb.sample(t, battery_w, grid_w, soc, cap)
        t += timedelta(seconds=15)
        soc += soc_rate / 4
    return t, soc


class Shadow(unittest.TestCase):
    def test_grid_charge_then_house(self):
        sb = mp.ShadowBalance()
        # Night: 2 kW from the grid into the battery for 1 h (import 2.4 kW incl. 0.4 kW house).
        t, soc = run(sb, 60, 2000, 2400, 20.0, soc_rate=10 / 60)
        # Evening: battery 1 kW to the house for 1 h, nothing from the grid.
        t, soc = run(sb, 60, -1000, 0, soc, start=t, soc_rate=-5 / 60)
        sb.sample(t + timedelta(minutes=16), 0, 0, soc, 20.0)   # close the last quarter
        day = sb.period(T0.date(), T0.date())
        self.assertAlmostEqual(day["grid_to_bat"], 2.0, delta=0.05)
        self.assertAlmostEqual(day["pv_to_bat"], 0.0, delta=0.01)
        self.assertAlmostEqual(day["bat_to_grid"], 0.0, delta=0.001)
        self.assertGreater(day["bat_to_house_grid"], 0.3)    # part of the evening came from grid-charged energy
        self.assertAlmostEqual(day["bat_to_house_grid"] + day["bat_to_house_pv"], 1.0, delta=0.05)

    def test_pv_charge_is_pv(self):
        sb = mp.ShadowBalance()
        # Noon: battery charges 3 kW while 1 kW is exported (PV surplus).
        t, soc = run(sb, 60, 3000, -1000, 40.0, start=T0.replace(hour=12), soc_rate=15 / 60)
        sb.sample(t + timedelta(minutes=16), 0, 0, soc, 20.0)
        day = sb.period(T0.date(), T0.date())
        self.assertAlmostEqual(day["pv_to_bat"], 3.0, delta=0.05)
        self.assertAlmostEqual(day["grid_to_bat"], 0.0, delta=0.01)
        # Export while charging is not battery output.
        self.assertAlmostEqual(day["bat_to_grid"], 0.0, delta=0.001)
        self.assertEqual(sb.grid_share, 0.0)

    def test_grid_full_then_pv_surplus_is_pv(self):
        # Battery charged full from the grid at night, then PV surplus exported at noon.
        sb = mp.ShadowBalance()
        t, soc = run(sb, 60, 2000, 2000, 90.0, start=T0.replace(hour=3), soc_rate=10 / 60)
        t, soc = run(sb, 120, 0, -3000, 100.0, start=T0.replace(hour=12))
        sb.sample(t + timedelta(minutes=16), 0, 0, 100.0, 20.0)
        day = sb.period(T0.date(), T0.date())
        self.assertAlmostEqual(day["bat_to_grid"], 0.0, delta=0.001)   # the export is PV only
        self.assertAlmostEqual(day["export"], 6.0, delta=0.05)
        self.assertAlmostEqual(day["pv_to_grid"], 6.0, delta=0.05)
        self.assertAlmostEqual(day["grid_to_bat"], 2.0, delta=0.05)
        self.assertGreater(sb.grid_share, 0.05)                         # grid energy stays in the battery

    def test_same_quarter_not_mixed(self):
        # Within one quarter: 5 min battery to the house, then 5 min export with the battery idle.
        sb = mp.ShadowBalance()
        t, soc = run(sb, 5, -1000, 0, 50.0, start=T0.replace(hour=12))
        t, soc = run(sb, 5, 0, -2000, soc, start=t)
        sb.sample(t + timedelta(minutes=16), 0, 0, soc, 20.0)
        self.assertAlmostEqual(sb.period(T0.date(), T0.date())["bat_to_grid"], 0.0, delta=0.001)

    def test_battery_to_grid_is_detected(self):
        sb = mp.ShadowBalance()
        t, soc = run(sb, 30, -2000, -1500, 60.0, start=T0.replace(hour=18), soc_rate=-5 / 30)
        sb.sample(t + timedelta(minutes=16), 0, 0, soc, 20.0)
        self.assertAlmostEqual(sb.period(T0.date(), T0.date())["bat_to_grid"], 0.75, delta=0.05)

    def test_pool_follows_measured_content(self):
        sb = mp.ShadowBalance()
        t, soc = run(sb, 60, 2000, 2000, 20.0, soc_rate=10 / 60)
        sb.sample(t + timedelta(minutes=16), 0, 0, 30.0, 20.0)
        self.assertAlmostEqual(sb.pool_grid + sb.pool_pv, 6.0, delta=0.01)   # 30 % of 20 kWh

    def test_gap_not_bridged_and_store(self):
        sb = mp.ShadowBalance()
        sb.sample(T0, 2000, 2000, 20, 20)
        sb.sample(T0 + timedelta(hours=2), 2000, 2000, 20, 20)            # 2 h gap: nothing counted
        self.assertAlmostEqual(sum(sb.totals.values()), 0.0)
        t, _ = run(sb, 30, 1000, 1000, 20, start=T0 + timedelta(hours=3))
        sb.sample(t + timedelta(minutes=16), 0, 0, 22, 20)
        again = mp.ShadowBalance.from_store(sb.to_store())
        self.assertEqual(again.period(T0.date(), T0.date()), sb.period(T0.date(), T0.date()))
        self.assertIsInstance(mp.ShadowBalance.from_store("broken"), mp.ShadowBalance)

    def test_summary_flat_limit(self):
        sb = mp.ShadowBalance()
        t, soc = run(sb, 60, 0, -3000, 50, start=T0.replace(hour=12))
        sb.sample(t + timedelta(minutes=16), 0, 0, soc, 20)
        s = sb.summary(T0.date(), 7.6)
        self.assertEqual(s["flat_limit_kwh"], 3800)
        self.assertAlmostEqual(s["flat_used_pct"], 3.0 / 3800 * 100, delta=0.05)


if __name__ == "__main__":
    unittest.main()


class LiveAndReplay(unittest.TestCase):
    def test_live_counts_running_quarter(self):
        sb = mp.ShadowBalance()
        # 5 minutes of grid charging (3 kW), quarter still running
        for i in range(21):
            sb.sample(T0 + timedelta(seconds=15 * i), 3000.0, 3000.0, 50.0, 20.0)
        self.assertEqual(sb.totals["grid_to_bat"], 0.0)           # not closed yet
        live = sb.live()
        self.assertAlmostEqual(live.totals["grid_to_bat"], 0.25, places=2)
        self.assertEqual(sb.totals["grid_to_bat"], 0.0)           # original untouched
        # after closing, the figures equal the live ones (they only grow)
        for i in range(21, 61):
            sb.sample(T0 + timedelta(seconds=15 * i), 3000.0, 3000.0, 50.0, 20.0)
        sb.sample(T0 + timedelta(minutes=15, seconds=15), 0.0, 0.0, 51.0, 20.0)
        self.assertGreaterEqual(sb.totals["grid_to_bat"], live.totals["grid_to_bat"])

    def test_replay_holds_values_across_long_gaps(self):
        # Constant 500 W discharge to the house for 2 h: recorded only once (no change)
        changes = [(T0, "battery", -500.0), (T0, "grid", 0.0), (T0, "soc", 80.0)]
        end = T0 + timedelta(hours=2)
        sb = mp.rebuild(mp.replay_points(changes, end), 20.0)
        self.assertTrue(sb.backfilled)
        live = sb.live()
        self.assertAlmostEqual(live.totals["discharge"], 1.0, places=2)
        self.assertAlmostEqual(live.totals["bat_to_house_pv"], 1.0, places=2)   # unknown origin counted as PV
        self.assertEqual(live.totals["bat_to_grid"], 0.0)

    def test_replay_gap_from_unavailable(self):
        changes = [(T0, "battery", 1000.0), (T0, "grid", 1000.0),
                   (T0 + timedelta(minutes=30), "battery", None),
                   (T0 + timedelta(hours=1), "battery", 1000.0)]
        sb = mp.rebuild(mp.replay_points(changes, T0 + timedelta(hours=1, minutes=30)), 20.0)
        live = sb.live()
        self.assertAlmostEqual(live.totals["grid_to_bat"], 1.0, places=2)   # 2 × 30 min at 1 kW, unavailable hour skipped

    def test_backfilled_flag_stored(self):
        sb = mp.ShadowBalance(backfilled=True)
        self.assertTrue(mp.ShadowBalance.from_store(sb.to_store()).backfilled)
        self.assertFalse(mp.ShadowBalance.from_store({"pool": [0, 0]}).backfilled)


class Tolerance(unittest.TestCase):
    def test_small_overshoot_is_tolerance_not_battery_to_grid(self):
        sb = mp.ShadowBalance(deadband_w=100.0)
        # 2 kW discharge, 60 W export at the same time (regulation overshoot) for 15 min
        run(sb, 15, -2000.0, -60.0, 60.0)
        sb.sample(T0 + timedelta(minutes=15, seconds=15), 0.0, 0.0, 59.0, 20.0)
        self.assertEqual(sb.totals["bat_to_grid"], 0.0)
        self.assertAlmostEqual(sb.totals["bat_to_grid_tol"], 0.015, places=3)
        self.assertEqual(sb.totals["pv_to_grid"], 0.0)          # the overshoot is not PV either

    def test_large_export_counts_and_events(self):
        sb = mp.ShadowBalance(deadband_w=100.0)
        run(sb, 2, -3000.0, -500.0, 60.0)                       # 2 min: 500 W from the battery into the grid
        run(sb, 2, -3000.0, 0.0, 60.0, start=T0 + timedelta(minutes=2))
        run(sb, 1, -3000.0, -400.0, 60.0, start=T0 + timedelta(minutes=4))
        sb.sample(T0 + timedelta(minutes=15, seconds=15), 0.0, 0.0, 59.0, 20.0)
        day = sb.days[T0.date().isoformat()]
        self.assertGreater(sb.totals["bat_to_grid"], 0.0)
        self.assertEqual(day["b2g_events"], 2)
        self.assertGreaterEqual(day["b2g_longest_s"], 105)

    def test_over_tolerance_needs_energy_and_share(self):
        sb = mp.ShadowBalance()
        self.assertFalse(sb.over_tolerance({"bat_to_grid": 0.2, "discharge": 30.0}, 0.1, 1.0))   # 0.7 % only
        self.assertTrue(sb.over_tolerance({"bat_to_grid": 0.4, "discharge": 30.0}, 0.1, 1.0))
        self.assertFalse(sb.over_tolerance({"bat_to_grid": 0.05, "discharge": 1.0}, 0.1, 1.0))   # below 0.1 kWh

    def test_old_store_has_no_deadband(self):
        self.assertEqual(mp.ShadowBalance.from_store({"pool": [0, 0]}).deadband_w, -1.0)
        sb = mp.ShadowBalance(deadband_w=150.0)
        self.assertEqual(mp.ShadowBalance.from_store(sb.to_store()).deadband_w, 150.0)
