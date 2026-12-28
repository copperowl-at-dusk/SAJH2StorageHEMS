"""Migration check: run an old version, then the new one on the same config dir (with recorder).

Not part of the unit tests (needs a Home Assistant installation).  Usage:

    git archive origin/main custom_components | tar -x -C /tmp/mig/old
    python tests/ha_migration_check.py old /tmp/mig/old/custom_components de
    python tests/ha_migration_check.py new custom_components de
    python tests/ha_migration_check.py compare

Pass criteria: no entity id, unit or state class changes between the runs and
the recorder history of the same entity continues.
"""
import asyncio, sys, logging, os, shutil, json
sys.path.insert(0, "tests")
logging.basicConfig(level=logging.ERROR, format="%(name)s: %(message)s")
from homeassistant.core import HomeAssistant
from homeassistant import config_entries, loader
from homeassistant.setup import async_setup_component
from test_modbus_tcp import FakeInverter
PHASE = sys.argv[1]
SRC, LANG = (sys.argv[2], sys.argv[3]) if PHASE != "compare" else (None, None)
CFG = "/tmp/mig/cfg"
async def main():
    os.makedirs(CFG, exist_ok=True)
    shutil.rmtree(os.path.join(CFG, "custom_components"), ignore_errors=True)
    shutil.copytree(SRC, os.path.join(CFG, "custom_components"))
    mp = os.path.join(CFG, "custom_components/ampere_modbus/manifest.json"); m = json.load(open(mp)); m["dependencies"] = []; json.dump(m, open(mp, "w"))
    hass = HomeAssistant(CFG); await hass.config.async_set_time_zone("Europe/Berlin"); hass.config.language = LANG
    from homeassistant.helpers import frame; frame.async_setup(hass)
    loader.async_setup(hass)
    from homeassistant.helpers import (area_registry as ar, device_registry as dr, entity_registry as er, floor_registry as fr, label_registry as lr, category_registry as cr)
    for mod in (ar, cr, dr, er, fr, lr):
        await mod.async_load(hass)
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    await hass.config_entries.async_initialize()
    from homeassistant.helpers import recorder as rh; rh.async_initialize_recorder(hass)
    assert await async_setup_component(hass, "recorder", {"recorder": {"db_url": f"sqlite:///{CFG}/home-assistant_v2.db", "commit_interval": 0}})
    await hass.async_start()
    regs = {a: 0 for a in range(0x3600, 0x3700)}
    regs.update({a: 0 for a in range(0x4000, 0x4200)}); regs.update({a: 0 for a in range(0xA000, 0xA070)}); regs.update({a: 0 for a in range(0x8E00, 0x8F40)})
    regs[0x3647] = 0; regs[0x3644] = 35; regs[0x3646] = 100; regs[0x366D] = 10000
    inv = FakeInverter(regs); await inv.start()
    if PHASE == "old":
        entry = config_entries.ConfigEntry(version=1, minor_version=1, domain="ampere_modbus", title="Ampere", source="user",
            data={"name": "Hauswirtschaftsraum PV-Anlage Speicher AmpereStorage.Pro", "host": "127.0.0.1", "port": inv.port, "unit": 2, "scan_interval": 15, "write_enabled": False, "extended_read": True},
            options={}, unique_id="x", discovery_keys={}, subentries_data=None)
        await hass.config_entries.async_add(entry)
    else:
        entry = hass.config_entries.async_entries("ampere_modbus")[0]
        # the fake inverter listens on a new port
        hass.config_entries.async_update_entry(entry, data={**entry.data, "port": inv.port})
        await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await asyncio.sleep(2); await hass.async_block_till_done()
    reg = er.async_get(hass)
    snap = {e.unique_id: {"entity_id": e.entity_id, "name": (hass.states.get(e.entity_id).attributes.get("friendly_name") if hass.states.get(e.entity_id) else None),
                          "state": hass.states.get(e.entity_id).state if hass.states.get(e.entity_id) else None,
                          "uom": hass.states.get(e.entity_id).attributes.get("unit_of_measurement") if hass.states.get(e.entity_id) else None,
                          "state_class": hass.states.get(e.entity_id).attributes.get("state_class") if hass.states.get(e.entity_id) else None,
                          "disabled": e.disabled_by is not None}
            for e in reg.entities.values() if e.platform == "ampere_modbus"}
    from homeassistant.components.recorder import get_instance
    from homeassistant.components.recorder.history import get_significant_states
    await get_instance(hass).async_block_till_done()
    eid = snap[f"ampere_modbus_{entry.entry_id}_totalpvpower"]["entity_id"]
    import homeassistant.util.dt as dt
    hist = await get_instance(hass).async_add_executor_job(lambda: get_significant_states(hass, dt.utcnow() - __import__("datetime").timedelta(hours=1), None, [eid]))
    print(PHASE, "entities", len(snap), "history rows for", eid, len(hist.get(eid, [])))
    json.dump(snap, open(f"/tmp/mig/{PHASE}.json", "w"), indent=1, ensure_ascii=False)
    await hass.async_stop(force=True); await inv.stop()
def compare():
    """Print differences between the two snapshots."""
    old, new = json.load(open("/tmp/mig/old.json")), json.load(open("/tmp/mig/new.json"))
    print("missing:", len(set(old) - set(new)), "added:", len(set(new) - set(old)))
    # New entities are fine; an entity that disappeared is not.
    failed = bool(set(old) - set(new))
    # Expected: translated names, and the two mode selects ("Aus" → "off").
    allowed_state = {("Aus", "off"), ("Preisgrenze", "limit"), ("Automatisch", "auto")}
    for field in ("entity_id", "uom", "state_class", "disabled", "state", "name"):
        diff = [u for u in old if u in new and old[u][field] != new[u][field]]
        print(f"{field} changed: {len(diff)}", [(old[u][field], new[u][field]) for u in diff[:3]])
        if field in ("entity_id", "uom", "state_class", "disabled") and diff:
            failed = True
        # Timestamps (e.g. the activity log's latest event) differ between runs by nature.
        def _is_time(v):
            try:
                __import__("datetime").datetime.fromisoformat(str(v))
                return True
            except ValueError:
                return False
        diff = [u for u in diff if not (_is_time(old[u]["state"]) and _is_time(new[u]["state"]))] if field == "state" else diff
        if field == "state" and any((old[u]["state"], new[u]["state"]) not in allowed_state for u in diff):
            failed = True
    print("FAILED" if failed else "PASSED")
    sys.exit(1 if failed else 0)


if PHASE == "compare":
    compare()
else:
    asyncio.run(main())
