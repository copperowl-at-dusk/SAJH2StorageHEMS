"""Price forecast in Home Assistant (R05): parsing, fallback without internet, plan gate (needs Home Assistant)."""
import asyncio
import pathlib
import sys
import types
from datetime import datetime, timedelta, timezone

import pytest

pytest.importorskip("homeassistant.helpers.storage")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "custom_components"))
from ampere_modbus import price_ha as ph  # noqa: E402
from ampere_modbus.gridcharge_plan import PriceSlot  # noqa: E402


class FakeStore:
    def __init__(self, *a, **k):
        self.saved = None

    async def async_load(self):
        return None

    async def async_save(self, data):
        self.saved = data

    def async_delay_save(self, fn, delay):
        self.saved = fn()


class FakeHass:
    data = {}

    async def async_add_executor_job(self, fn, *args):
        return fn(*args)


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def _model(slots):
    ph.Store = FakeStore
    entry = types.SimpleNamespace(entry_id="e1", async_create_background_task=lambda *a, **k: None)
    return ph.PriceForecastModel(FakeHass(), entry, types.SimpleNamespace(slots=slots))


def _slots(start, prices):
    return [PriceSlot(start + timedelta(hours=i), start + timedelta(hours=i + 1), p) for i, p in enumerate(prices)]


def test_parse_weather_and_spot():
    loc = {"hourly": {"time": ["2026-12-30T10:00", "2026-12-30T11:00"], "wind_speed_80m": [36.0, 18.0],
                      "shortwave_radiation": [100.0, 200.0], "temperature_2m": [2.0, 4.0]}}
    wx = ph.parse_weather([loc, loc])
    w = wx["2026-12-30T10:00:00+00:00"]
    assert abs(w.wind - 10.0) < 1e-6 and w.solar == 100.0 and w.temp == 2.0
    t0 = int(datetime(2026, 12, 30, 10, tzinfo=timezone.utc).timestamp())
    spot = ph.parse_spot({"unix_seconds": [t0, t0 + 900, t0 + 3600], "price": [100.0, 120.0, 50.0]})
    assert spot["2026-12-30T10:00:00+00:00"] == pytest.approx(11.0)
    assert spot["2026-12-30T11:00:00+00:00"] == pytest.approx(5.0)
    assert ph.parse_weather({"error": True}) == {} and ph.parse_spot(None) == {}
    assert ph.parse_spot({"unix_seconds": [t0], "price": [100.0], "unit": "EUR / kWh"}) == {}
    assert ph.spot_license({"license_info": "CC BY 4.0 (creativecommons.org/licenses/by/4.0) from Bundesnetzagentur | SMARD.de"}).startswith("CC BY")
    assert ph.spot_license({}) is None


def test_no_internet_falls_back_to_own_prices_and_retries_later():
    now = ph.dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    m = _model(_slots(now - timedelta(hours=24), [20.0 + (i % 24) * 0.5 for i in range(30)]))
    calls = []

    async def offline(url, params):
        calls.append(url)
        raise RuntimeError("no route to host")

    m._get_json = offline
    run(m._async_tick())
    assert m.internet_ok is False and m._retry_at is not None
    assert m.points, "the fallback must still estimate"
    assert m.source() in ("profile", "yesterday")
    n = len(calls)
    run(m._async_tick())            # within the retry pause: no new request
    assert len(calls) == n
    # Quality not yet proven: nothing reaches the plan, even with the switch on.
    m.use_in_plan = True
    assert m.plan_est_slots(now + timedelta(hours=6)) == []
    assert "Open-Meteo" in m.attribution() and m.attributes()["weather_link"] == "https://open-meteo.com/"


def test_internet_switch_off_makes_no_request():
    m = _model(_slots(ph.dt_util.utcnow(), [25.0] * 10))
    m.use_internet = False

    async def boom(url, params):
        raise AssertionError("must not fetch")

    m._get_json = boom
    run(m._async_tick())
    assert m.internet_ok is None


def test_plan_gets_estimates_only_with_switch_and_quality():
    now = ph.dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    m = _model([])
    m.points = [(now + timedelta(hours=h), 30.0, 32.0, 35.0, "profile") for h in range(6, 30)]
    m.quality.summary = lambda: {"days": 20, "mae": 2.0, "mae_base": 3.0, "ok": True}
    assert m.plan_est_slots(now + timedelta(hours=6)) == []      # switch off
    m.use_in_plan = True
    est = m.plan_est_slots(now + timedelta(hours=6))
    assert len(est) == 24 and est[0].price == 30.0 and est[0].end - est[0].start == timedelta(hours=1)
    m.quality.summary = lambda: {"days": 20, "mae": 4.0, "mae_base": 3.0, "ok": False}
    assert m.plan_est_slots(now + timedelta(hours=6)) == []      # worse than "tomorrow like today"


def _wx_answer(start, hours):
    t = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(hours)]
    loc = {"hourly": {"time": t, "wind_speed_80m": [20.0] * hours, "shortwave_radiation": [0.0] * hours,
                      "temperature_2m": [3.0] * hours}}
    return [loc] * 10


def test_timeout_is_named_with_step_and_type():
    m = _model([])

    async def slow(url, params, timeout=ph.TIMEOUT_S):
        if "energy-charts" in url:
            raise asyncio.TimeoutError()          # str() is empty
        return _wx_answer(ph.dt_util.utcnow().replace(minute=0, second=0, microsecond=0), 24)

    m._get_json = slow
    run(m._async_tick())
    assert m.internet_ok is False
    assert m.last_error.startswith("Energy-Charts prices: TimeoutError"), m.last_error
    assert m.weather, "the weather forecast is kept even though training failed"


def test_training_in_portions_keeps_progress():
    m = _model([])
    calls = []

    async def fake(url, params, timeout=ph.TIMEOUT_S):
        calls.append((url, params.get("start_date") or params.get("start"), timeout))
        if "energy-charts" in url:
            s, e = int(params["start"]), int(params["end"])
            secs = list(range(s, e, 3600))
            return {"unix_seconds": secs, "price": [80.0] * len(secs), "unit": "EUR / MWh"}
        if "historical" in url:
            d0 = datetime.fromisoformat(params["start_date"]).replace(tzinfo=timezone.utc)
            d1 = datetime.fromisoformat(params["end_date"]).replace(tzinfo=timezone.utc)
            if len([c for c in calls if "historical" in c[0]]) == 3:
                raise asyncio.TimeoutError()      # the third portion fails
            return _wx_answer(d0, int((d1 - d0).total_seconds() // 3600) + 24)
        return _wx_answer(ph.dt_util.utcnow().replace(minute=0, second=0, microsecond=0), 24)

    m._get_json = fake
    run(m._async_tick())
    hist = [c for c in calls if "historical" in c[0]]
    assert len(hist) == 3 and all(c[2] == ph.TIMEOUT_HISTORY_S for c in hist)
    assert m.trained_until is not None                       # two portions (30 days) kept
    assert m.knn.days >= 28
    assert m.last_error.startswith("Open-Meteo history: TimeoutError")
