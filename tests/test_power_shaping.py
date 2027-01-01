"""Power shaping: charging power per interval (full power in the cheapest, shared power in equally priced ones)."""

import importlib.util
import pathlib
import sys
import unittest
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ampere_modbus"
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("gridcharge_plan", ROOT / "gridcharge_plan.py")
gp = importlib.util.module_from_spec(spec)
sys.modules["gridcharge_plan"] = gp
spec.loader.exec_module(gp)
import soc_forecast as sf  # noqa: E402

TZ = timezone(timedelta(hours=1))
NOW = datetime(2026, 12, 28, 14, 0, tzinfo=TZ)


def hourly(start, values):
    return [gp.PriceSlot(start + timedelta(hours=i), start + timedelta(hours=i + 1), p) for i, p in enumerate(values)]


class ShapeTests(unittest.TestCase):
    """The shaping function itself."""

    def test_one_cheap_interval_gets_full_power(self):
        s = hourly(NOW, [10.0, 20.0, 20.0])
        kw, _e = gp.shape_power({s[0]: 10.0}, 10.0, 2.0, NOW)
        self.assertEqual(kw, {s[0].start: 10.0})

    def test_equal_prices_share_the_power(self):
        s = hourly(NOW, [15.0, 15.2, 15.1, 15.3])          # within 0.5 ct: one price level
        energy = {x: 3.0 for x in s}                          # 12 kWh in a 4 h block (planned at max power)
        kw, _e = gp.shape_power(energy, 10.0, 2.0, NOW)
        self.assertEqual(sorted(kw.values()), [3.0] * 4)      # 12 kWh / 4 h = 3 kW each
        self.assertAlmostEqual(sum(kw[x.start] * 1.0 for x in s), 12.0)

    def test_cheapest_full_then_rest_shared(self):
        s = hourly(NOW, [10.0, 15.0, 15.0, 15.0])
        energy = {s[0]: 10.0, s[1]: 10.0, s[2]: 1.0}          # 21 kWh in the block
        kw, _e = gp.shape_power(energy, 10.0, 2.0, NOW, pool=s)    # s[3] passes its threshold too
        self.assertEqual(kw[s[0].start], 10.0)               # cheapest at full power
        # 11 kWh left on three equal hours → 3.67 kW, rounded up to 4.0 kW
        self.assertEqual([kw[x.start] for x in s[1:]], [4.0, 4.0, 4.0])

    def test_small_rest_goes_to_the_latest_intervals_not_below_minimum(self):
        s = hourly(NOW, [15.0, 15.0, 15.0, 15.0])
        before = NOW - timedelta(hours=1)                     # nothing running yet
        kw, _e = gp.shape_power({s[0]: 3.0}, 10.0, 2.0, before, pool=s)   # 3 kWh: 4 × 0.75 kW is below 2 kW
        self.assertEqual(kw, {s[3].start: 3.0})                # the latest hour only, 3 kW (2 × 1.5 < 2)

    def test_block_grows_into_equally_priced_neighbours_only(self):
        s = hourly(NOW, [20.0, 15.0, 15.2, 15.0, 18.0])
        kw, _e = gp.shape_power({s[1]: 8.0}, 10.0, 2.0, NOW, pool=s)
        self.assertEqual(set(kw), {s[1].start, s[2].start, s[3].start})   # not the dearer 20 / 18 ct
        self.assertAlmostEqual(sum(kw.values()), 9.0)          # 8 kWh / 3 h = 2.67 → 3.0 kW each

    def test_energy_never_moves_between_blocks(self):
        a = hourly(NOW, [15.0, 15.0])
        b = hourly(NOW + timedelta(hours=5), [15.0, 15.0])
        kw, _e = gp.shape_power({a[0]: 8.0, b[0]: 2.0}, 10.0, 2.0, NOW)
        self.assertEqual(kw[a[0].start] + kw.get(a[1].start, 0), 8.0)   # 8 kWh stay in block a
        self.assertEqual(kw[b[0].start], 2.0)

    def test_running_interval_stays_first_in_its_level(self):
        s = hourly(NOW, [15.0, 15.0, 15.0, 15.0])              # NOW lies in s[0]
        kw, _e = gp.shape_power({s[0]: 3.0}, 10.0, 2.0, NOW + timedelta(minutes=10), pool=s)
        self.assertIn(s[0].start, kw)                          # a started block is not dropped

    def test_reserve_block_keeps_full_power_and_does_not_grow(self):
        s = hourly(NOW, [15.0, 15.0, 15.0])
        kw, e = gp.shape_power({s[0]: 2.0}, 10.0, 2.0, NOW - timedelta(hours=1), pool=s, fixed=[s[0]])
        self.assertEqual(kw, {s[0].start: 10.0})
        self.assertEqual(e, {s[0].start: 2.0})

    def test_energy_per_block_is_kept_exactly(self):
        s = hourly(NOW, [10.0, 15.0, 15.0, 15.0])
        kw, e = gp.shape_power({s[0]: 10.0, s[1]: 1.0}, 10.0, 2.0, NOW - timedelta(hours=1), pool=s)
        self.assertAlmostEqual(sum(e.values()), 11.0)          # rounding raises power, not energy

    def test_off_means_full_power_everywhere(self):
        s = hourly(NOW, [15.0, 15.0])
        kw, _e = gp.shape_power({s[0]: 10.0, s[1]: 1.0}, 10.0, 2.0, NOW, shaping=False)
        self.assertEqual(kw, {s[0].start: 10.0, s[1].start: 10.0})


class PlanTests(unittest.TestCase):
    """The plan with shaping on and off."""

    def inp(self, **kw):
        vals = [15.0 if (14 + i) % 24 in (1, 2, 3, 4) else 30.0 for i in range(24)]
        d = dict(now=NOW, slots=hourly(NOW, vals), mode="auto", soc=60.0, capacity_kwh=20.0, target_soc=90.0,
                 charge_kw=10.0, min_spread=5.0, efficiency=0.9, min_charge_kw=2.0)
        d.update(kw)
        return gp.PlanInput(**d)

    def test_gap_mode_spreads_over_the_cheap_night(self):
        off = gp.plan(self.inp(shape_power=False))
        on = gp.plan(self.inp(shape_power=True))
        # 6 kWh battery energy / 0.9 ≈ 6.7 kWh from the grid; without shaping one hour at 10 kW
        self.assertEqual(set(off.slot_kw.values()), {10.0})
        self.assertTrue(all(2.0 <= v < 10.0 for v in on.slot_kw.values()))
        self.assertGreaterEqual(len(on.selected), len(off.selected))
        self.assertAlmostEqual(on.grid_kwh, off.grid_kwh, places=1)
        # equal prices: the later hours are used first
        self.assertEqual(on.selected[-1].start.hour, 4)

    def test_predictive_keeps_block_energy(self):
        prof = sf.Profile(load=[0.5] * 24, pv=[0.0] * 24, days=7)
        prof = sf.Profile(load=[1.0] * 24, pv=[0.0] * 24, days=7)
        base = dict(predictive=True, profile=prof, discharge_floor=10.0, margin=0.1, soc=20.0)
        off = gp.plan(self.inp(shape_power=False, **base))
        on = gp.plan(self.inp(shape_power=True, **base))
        self.assertAlmostEqual(on.grid_kwh, off.grid_kwh, places=1)
        self.assertLessEqual(max(on.slot_kw.values()), 10.0)
        self.assertGreaterEqual(min(on.slot_kw.values()), 2.0)

    def test_reserve_reached_before_its_deadline(self):
        """Reserve slots keep full power and never move past the reserve deadline."""
        slots = hourly(NOW.replace(hour=10), [25.0, 20.0, 20.0] + [40.0] * 10)
        base = dict(now=NOW.replace(hour=10), slots=slots, mode="limit", price_limit=21.0, soc=20.0,
                    target_soc=30.0, reserve_soc=60.0, reserve_deadline=NOW.replace(hour=12))
        for sp in (False, True):
            r = gp.plan(self.inp(shape_power=sp, **base))
            before = sum(r.slot_kw[x.start] * 1.0 for x in r.selected if x.end <= NOW.replace(hour=12))
            self.assertGreaterEqual(before, 8.0 / 0.9 - 0.01, f"shaping={sp}")

    def test_predictive_cost_unchanged_when_off(self):
        prof = sf.Profile(load=[1.0] * 24, pv=[0.0] * 24, days=7)
        base = dict(predictive=True, profile=prof, discharge_floor=10.0, margin=0.1, soc=20.0)
        off = gp.plan(self.inp(shape_power=False, **base))
        self.assertAlmostEqual(off.est_cost_eur, off.grid_kwh * 0.15, places=2)   # all at 15 ct

    def test_running_block_reports_its_power(self):
        r = gp.plan(self.inp(shape_power=True, now=NOW.replace(hour=1) + timedelta(days=1), slots=hourly(
            NOW.replace(hour=1) + timedelta(days=1), [15.0, 15.0, 15.0, 30.0, 30.0, 30.0, 30.0, 30.0])))
        self.assertIsNotNone(r.current_block)
        self.assertEqual(r.current_kw, r.slot_kw[r.current_block[0]])


if __name__ == "__main__":
    unittest.main()
