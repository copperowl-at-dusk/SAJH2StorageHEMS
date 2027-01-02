"""Activity log of the planned charging power per block (needs Home Assistant)."""
import pathlib
import sys
from datetime import datetime, timedelta, timezone

import pytest

pytest.importorskip("homeassistant.helpers.storage")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "custom_components"))
from ampere_modbus import gridcharge as gc  # noqa: E402
from ampere_modbus.gridcharge_plan import PlanResult, PriceSlot  # noqa: E402

T0 = datetime(2027, 1, 2, 1, 0, tzinfo=timezone.utc)


def ctl(slot_kw, prices, shape=True):
    c = object.__new__(gc.GridChargeController)
    c.settings = {"shape_power": shape, "mode": "price", "charge_kw": 10.0}
    c.min_charge_kw = lambda: 2.0
    slots = [PriceSlot(T0 + timedelta(hours=i), T0 + timedelta(hours=i + 1), p) for i, p in enumerate(prices)]
    c.result = PlanResult(status="planned", message="", selected=slots,
                          slot_kw={s.start: k for s, k in zip(slots, slot_kw)}, grid_kwh=sum(slot_kw))
    c.logged = []
    c._log = lambda kind, *parts, **data: c.logged.append((kind, data))
    return c


def test_blocks_with_power_energy_and_price():
    c = ctl([10.0, 4.5, 4.5], [20.0, 22.0, 22.4])
    rows = c._power_plan()
    assert [r[2] for r in rows] == [10.0, 4.5]
    assert rows[0][3] == 10.0 and rows[1][3] == 9.0          # kWh = kW × hours
    assert rows[1][4] == 22.2                                 # mean price of the block


def test_logged_once_and_again_on_change_not_when_a_block_ends():
    c = ctl([10.0, 4.5, 4.5], [20.0, 22.0, 22.4])
    c._log_power_plan(T0)
    c._log_power_plan(T0 + timedelta(minutes=1))
    assert [k for k, _ in c.logged] == ["power_plan"]
    assert c.logged[0][1]["power_plan"][0][2] == 10.0 and c.logged[0][1]["shaped"] is True
    for h in (1, 2):                                          # power only: at most every 15 min
        c.result.slot_kw[T0 + timedelta(hours=h)] = 6.0
    c._log_power_plan(T0 + timedelta(minutes=5))
    assert len(c.logged) == 1
    c._log_power_plan(T0 + timedelta(minutes=20))
    assert len(c.logged) == 2
    c._log_power_plan(T0 + timedelta(hours=1, minutes=1))    # first block ended: no new entry
    assert len(c.logged) == 2

def test_nothing_logged_with_adapt_power_off():
    c = ctl([10.0, 10.0], [20.0, 21.0], shape=False)
    c._log_power_plan(T0)
    assert c.logged == []


def test_activity_log_keeps_180_days_and_serves_a_period():
    from ampere_modbus import activity as act
    from homeassistant.util import dt as dt_util
    log = object.__new__(act.ActivityLog)
    now = dt_util.now()
    log.events = [{"t": (now - timedelta(days=d)).isoformat(timespec="seconds"), "src": "grid", "kind": "start"}
                  for d in (200, 179, 100, 40, 1)]
    log._trim()
    assert len(log.events) == 4                                   # 200 days old is gone
    got = log.between(now - timedelta(days=101), now - timedelta(days=39))
    assert [e["t"] for e in got] == [log.events[1]["t"], log.events[2]["t"]]
    assert len(log.view()) == 1                                   # the sensor carries the last 3 days


def test_signal_recorder_records_actual_states_and_forecasts():
    from types import SimpleNamespace as NS
    from ampere_modbus import signals_ha as sh
    from ampere_modbus.gridcharge_plan import PriceSlot as PS

    t0 = datetime(2027, 1, 4, 6, 0, tzinfo=timezone.utc)
    slots = [PS(t0 + timedelta(hours=i), t0 + timedelta(hours=i + 1), 30.0 + i) for i in range(30)]
    gc = NS(slots=slots, auto_target=70.0, _reserve_level=None, caution=lambda: 1.0, _auto_on=lambda: True,
            settings={"charge_kw": 10.0},
            result=NS(status="charging", soc_forecast=[(t0 + timedelta(minutes=15 * i), 20.0 + i) for i in range(200)],
                      selected=slots[:2], slot_kw={slots[0].start: 10.0, slots[1].start: 4.5}))
    prof = NS(load=[0.5] * 24, absent_load=None)
    balance = NS(profile=prof, load_at=lambda t: (False, 1.2), absent_now=lambda: False, info={"type": "surplus"})
    hass = NS(data={"ampere_modbus": {"e": {"gridcharge": gc, "balance": balance}}})
    hub = NS(data={"totalpvpower": 2000, "batterypower": 1000, "batteryflow": -1, "gridpower": 500,
                   "gridflow": -1, "battery_1_soc": 55})
    rec = object.__new__(sh.SignalRecorder)
    rec.hass, rec.entry, rec.hub = hass, NS(entry_id="e"), hub
    rec.archive, rec.acc, rec._listeners = sh.SignalArchive(), sh.Accumulator(), []
    rec._save = lambda: None
    orig = sh.dt_util.utcnow
    sh.dt_util.utcnow = lambda: t0 + timedelta(minutes=3)
    rec._tick()
    sh.dt_util.utcnow = lambda: t0 + timedelta(minutes=15, seconds=5)
    rec._tick()
    a = rec.archive
    assert a.get("pv", t0) == 2.0 and a.get("house", t0) == 1.5 and a.get("soc", t0) == 55.0
    assert a.get("plan_state", t0) == sh.code("charging", sh.PLAN_STATES) and a.get("day_type", t0) == 2
    assert a.get("price", t0) == 30.0
    q = t0 + timedelta(minutes=15)
    assert a.get("house@1h", q + timedelta(hours=1)) == 0.6                  # profile × calendar factor
    assert a.get("charge@1h", q + timedelta(hours=1)) == 4.5
    assert a.get("price@24h", q + timedelta(hours=24)) == 54.0
    out = rec.query(t0, t0 + timedelta(days=2))
    assert "pv" in out["series"] and out["groups"]["price"]["band"] == "price"
    fut = rec.future()
    sh.dt_util.utcnow = orig
    assert fut["price"][0][1] == 30.0 and fut["charge"][0][1] == 10.0
