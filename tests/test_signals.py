"""Signal archive: quarter hours, UTC days, trimming, accumulator, serialisation."""
import pathlib
import sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ampere_modbus"))
import signals as sg  # noqa: E402

T0 = datetime(2027, 3, 28, 0, 0, tzinfo=timezone.utc)   # daylight saving change in Europe


def test_quarters_are_utc_and_96_per_day():
    assert sg.quarter_of(T0) == ("2027-03-28", 0)
    assert sg.quarter_of(T0 + timedelta(hours=23, minutes=59)) == ("2027-03-28", 95)
    local = datetime(2027, 3, 28, 3, 7, tzinfo=timezone(timedelta(hours=2)))
    assert sg.quarter_of(local) == ("2027-03-28", 4)


def test_put_series_keep_and_trim():
    a = sg.SignalArchive()
    for i in range(8):
        a.put("pv", T0 + timedelta(minutes=15 * i), i * 1.23456)
    a.put("pv", T0, 9.0, keep=True)                      # backfill never overwrites
    s = a.series(["pv", "house"], T0, T0 + timedelta(hours=1))
    assert [v for _, v in s["pv"]] == [0.0, 1.235, 2.469, 3.704] and s["house"] == []
    assert s["pv"][1][0] == int((T0 + timedelta(minutes=15)).timestamp() * 1000)
    a.put("pv", T0 - timedelta(days=200), 1.0)
    assert a.trim(date(2027, 3, 28)) == 1 and a.oldest() == "2027-03-28"
    b = sg.SignalArchive.from_dict(a.as_dict())
    assert b.get("pv", T0 + timedelta(minutes=30)) == 2.469


def test_accumulator_gives_the_mean_when_a_new_quarter_begins():
    acc = sg.Accumulator()
    assert acc.add(T0 + timedelta(minutes=1), {"pv": 1.0, "soc": None}) is None
    assert acc.add(T0 + timedelta(minutes=2), {"pv": 3.0}) is None
    q, means = acc.add(T0 + timedelta(minutes=15), {"pv": 5.0})
    assert q == T0 and means == {"pv": 2.0}


def test_lead_targets_and_codes():
    t = sg.lead_targets(T0 + timedelta(minutes=16))
    assert t["1h"] == T0 + timedelta(minutes=75) and t["24h"] == T0 + timedelta(hours=24, minutes=15)
    assert sg.code("charging", sg.PLAN_STATES) == 8 and sg.code("nope", sg.PLAN_STATES) is None
