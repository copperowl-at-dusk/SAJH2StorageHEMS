"""Options flow: the expert password is asked only when needed; power fields in kW (needs Home Assistant)."""
import asyncio
import pathlib
import sys
import types

import pytest

pytest.importorskip("voluptuous")
pytest.importorskip("homeassistant.helpers.selector")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "custom_components"))
from ampere_modbus import config_flow as cf  # noqa: E402
from ampere_modbus.expert_lock import hash_password, verify_password  # noqa: E402

BASE = {"name": "PV", "host": "192.168.1.10", "port": 502, "unit": 1}
HASH = hash_password("geheim123", iterations=1000)


def _flow(data, saved):
    entry = types.SimpleNamespace(data=data, options={}, title="PV", entry_id="e1")
    f = cf.SajOptionsFlow(entry)
    f.hass = types.SimpleNamespace(data={}, config_entries=types.SimpleNamespace(
        async_update_entry=lambda e, title=None, data=None, options=None: saved.update(data)))
    f.async_show_form = lambda step_id, data_schema=None, errors=None, **k: ("form", step_id, errors)
    f.async_create_entry = lambda title, data: ("saved",)
    return f


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def test_existing_password_saves_directly_and_kw_converted():
    saved = {}
    f = _flow({**BASE, "expert_write": True, "expert_password_hash": HASH}, saved)
    assert run(f.async_step_general({**BASE, "expert_write": True, "inverter_nominal_power_kw": 10,
                                     "max_storage_charge_power_kw": 8})) == ("saved",)
    assert saved["inverter_nominal_power_kw"] == 10.0 and saved["max_storage_charge_power_w"] == 8000.0
    assert saved["expert_password_hash"] == HASH


def test_off_keeps_password_and_on_again_asks_nothing():
    saved = {}
    f = _flow({**BASE, "expert_write": True, "expert_password_hash": HASH}, saved)
    run(f.async_step_general({**BASE, "expert_write": False}))
    assert saved["expert_password_hash"] == HASH
    f = _flow(dict(saved), saved)
    assert run(f.async_step_general({**BASE, "expert_write": True})) == ("saved",)


def test_first_time_asks_password():
    f = _flow({**BASE, "expert_write": False}, {})
    assert run(f.async_step_general({**BASE, "expert_write": True}))[1] == "expert_password"


def test_change_needs_current_password():
    saved = {}
    f = _flow({**BASE, "expert_write": True, "expert_password_hash": HASH}, saved)
    assert run(f.async_step_general({**BASE, "expert_write": True, "expert_password_change": True}))[1] == \
        "expert_password_change"
    new = {"expert_password": "neuespw12", "expert_password_repeat": "neuespw12"}
    assert run(f.async_step_expert_password_change({"expert_password_current": "falsch", **new}))[2] == \
        {"base": "expert_wrong_current"}
    assert run(f.async_step_expert_password_change({"expert_password_current": "geheim123", **new})) == ("saved",)
    assert verify_password("neuespw12", saved["expert_password_hash"])


def test_schema_shows_kw():
    keys = {str(k): (k.default() if callable(k.default) else None)
            for k in cf._data_schema({"max_storage_charge_power_w": 6000}, options=True).schema}
    assert keys["max_storage_charge_power_kw"] == 6.0 and "max_storage_charge_power_w" not in keys
    assert "expert_password_change" in keys and "expert_password_change" not in {str(k) for k in cf.DATA_SCHEMA.schema}
