#!/usr/bin/env python3
"""Move history and references from an old installation to a new one.

Use case: the integration was removed and set up again. The new entities have
new entity IDs (for example ``sensor.pv_anlage_...`` instead of
``sensor.ampere_storagepro_...``). This script

1. maps every old entity ID to its new one through the entity registry
   (same platform, same unique-ID key after the config-entry ID),
2. moves the recorder history (states) and the long-term and short-term
   statistics of each old entity onto the new one; energy sums are shifted so
   that the series continues without a jump,
3. renames the energy cost sensors (``..._cost``, ``..._compensation``) the same way,
4. replaces the old entity IDs in dashboards, the energy dashboard, helper
   options, voice exposure and all YAML files (automations, scripts, scenes ...).

Only the standard SQLite database is supported. Home Assistant must be stopped
(``ha core stop``). Without ``--apply`` the script only shows what it would do.
Every changed file and the database are copied to a backup folder first.

Usage (in the Terminal & SSH add-on):
    ha core stop
    python3 migrate_entity_ids.py            # dry run
    python3 migrate_entity_ids.py --apply    # do it
    ha core start

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import sys
import time

PLATFORM = "ampere_modbus"
UID_RE = re.compile(r"^" + PLATFORM + r"_[0-9A-Za-z]{26}_")
COST_SUFFIXES = ("_cost", "_compensation")
STORAGE_PREFIXES = ("lovelace", "energy", "core.config_entries", "homeassistant.exposed_entities")
SKIP_DIRS = {".storage", "custom_components", "deps", "tts", "backups", ".cloud", "node_modules", ".git"}


def find_config(arg: str | None) -> str:
    for cand in ([arg] if arg else ["/config", "/homeassistant"]):
        if cand and os.path.isfile(os.path.join(cand, ".storage", "core.entity_registry")):
            return cand
    sys.exit("Home Assistant configuration folder not found (tried /config, /homeassistant). Use --config.")


def key_of(entry: dict) -> tuple[str, str] | None:
    if entry.get("platform") != PLATFORM:
        return None
    uid = str(entry.get("unique_id", ""))
    if not UID_RE.match(uid):
        return None
    return entry["entity_id"].split(".", 1)[0], UID_RE.sub("", uid)


def build_mapping(cfg: str) -> dict[str, str]:
    with open(os.path.join(cfg, ".storage", "core.entity_registry"), encoding="utf-8") as f:
        data = json.load(f)["data"]
    current = {}
    for e in data.get("entities", []):
        k = key_of(e)
        if k:
            current[k] = e["entity_id"]
    mapping = {}
    for e in data.get("deleted_entities", []):
        k = key_of(e)
        if k and k in current and e["entity_id"] != current[k]:
            mapping[e["entity_id"]] = current[k]
    # energy cost sensors follow their source sensor
    for old, new in list(mapping.items()):
        if old.startswith("sensor."):
            for suf in COST_SUFFIXES:
                for extra in ("", "_2"):
                    mapping.setdefault(old + suf + extra, new + suf)
    return mapping


# ---------------------------------------------------------------- recorder
def migrate_db(db: sqlite3.Connection, mapping: dict[str, str], log) -> None:
    cur = db.cursor()

    def one(sql, *a):
        r = cur.execute(sql, a).fetchone()
        return r[0] if r else None

    def latest(eid):
        """Newest timestamp of an entity, so that several old generations are merged newest first."""
        t1 = one("SELECT MAX(t.start_ts) FROM statistics t JOIN statistics_meta m ON t.metadata_id=m.id "
                 "WHERE m.statistic_id=?", eid)
        t2 = one("SELECT MAX(s.last_updated_ts) FROM states s JOIN states_meta m ON s.metadata_id=m.metadata_id "
                 "WHERE m.entity_id=?", eid)
        return max(t1 or 0, t2 or 0)

    order = sorted(mapping.items(), key=lambda kv: (kv[1], -latest(kv[0])))
    for old, new in order:
        # --- states
        o = one("SELECT metadata_id FROM states_meta WHERE entity_id=?", old)
        if o is not None:
            n = one("SELECT metadata_id FROM states_meta WHERE entity_id=?", new)
            if n is None:
                cur.execute("UPDATE states_meta SET entity_id=? WHERE metadata_id=?", (new, o))
                log(f"  states     {old} -> {new} (renamed)")
            else:
                cnt = cur.execute("UPDATE states SET metadata_id=? WHERE metadata_id=?", (n, o)).rowcount
                cur.execute("DELETE FROM states_meta WHERE metadata_id=?", (o,))
                log(f"  states     {old} -> {new} ({cnt} rows merged)")
        # --- statistics
        om = cur.execute("SELECT id, unit_of_measurement, has_sum FROM statistics_meta WHERE statistic_id=?", (old,)).fetchone()
        if om is None:
            continue
        nm = cur.execute("SELECT id, unit_of_measurement, has_sum FROM statistics_meta WHERE statistic_id=?", (new,)).fetchone()
        if nm is None:
            cur.execute("UPDATE statistics_meta SET statistic_id=? WHERE id=?", (new, om[0]))
            log(f"  statistics {old} -> {new} (renamed)")
            continue
        if (om[1] or "") != (nm[1] or ""):
            log(f"  statistics {old} -> {new} SKIPPED: unit {om[1]!r} differs from {nm[1]!r}")
            continue
        oid, nid, has_sum = om[0], nm[0], bool(nm[2])
        moved = 0
        for table in ("statistics", "statistics_short_term"):
            first = one(f"SELECT MIN(start_ts) FROM {table} WHERE metadata_id=?", nid)
            if first is not None:
                cur.execute(f"DELETE FROM {table} WHERE metadata_id=? AND start_ts>=?", (oid, first))
                if has_sum:
                    last_old = one(f"SELECT sum FROM {table} WHERE metadata_id=? AND start_ts<? "
                                   f"ORDER BY start_ts DESC LIMIT 1", oid, first)
                    first_new = one(f"SELECT sum FROM {table} WHERE metadata_id=? AND start_ts=?", nid, first)
                    if last_old is not None and first_new is not None:
                        cur.execute(f"UPDATE {table} SET sum=sum+? WHERE metadata_id=?", (last_old - first_new, nid))
            moved += cur.execute(f"UPDATE OR IGNORE {table} SET metadata_id=? WHERE metadata_id=?", (nid, oid)).rowcount
            cur.execute(f"DELETE FROM {table} WHERE metadata_id=?", (oid,))
        cur.execute("DELETE FROM statistics_meta WHERE id=?", (oid,))
        log(f"  statistics {old} -> {new} ({moved} rows merged{', sums continued' if has_sum else ''})")


# ---------------------------------------------------------------- files
def target_files(cfg: str) -> list[str]:
    out = []
    st = os.path.join(cfg, ".storage")
    for name in sorted(os.listdir(st)):
        if name.startswith(STORAGE_PREFIXES) and os.path.isfile(os.path.join(st, name)):
            out.append(os.path.join(st, name))
    for root, dirs, files in os.walk(cfg):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        out += [os.path.join(root, f) for f in sorted(files) if f.endswith((".yaml", ".yml")) and f != "secrets.yaml"]
    return out


def rewrite_text(text: str, mapping: dict[str, str]) -> tuple[str, int]:
    olds = sorted(mapping, key=len, reverse=True)
    pat = re.compile(r"(?<![\w.])(" + "|".join(map(re.escape, olds)) + r")(?![\w])")
    return pat.subn(lambda m: mapping[m.group(1)], text)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--config", help="configuration folder (default: /config or /homeassistant)")
    ap.add_argument("--apply", action="store_true", help="make the changes (default: dry run)")
    args = ap.parse_args()

    cfg = find_config(args.config)
    mapping = build_mapping(cfg)
    db_path = os.path.join(cfg, "home-assistant_v2.db")
    print(f"Configuration: {cfg}")
    if not mapping:
        sys.exit("No old entities found that match a new one. Nothing to do.")
    print(f"{sum(1 for o in mapping if not o.endswith(COST_SUFFIXES) and not o.endswith(tuple(s + '_2' for s in COST_SUFFIXES)))} entities mapped:")
    for o, n in sorted(mapping.items()):
        print(f"  {o}  ->  {n}")

    # files: dry run shows counts
    changes = []
    for path in target_files(cfg):
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except (UnicodeDecodeError, OSError):
            continue
        new_text, n = rewrite_text(text, mapping)
        if n:
            changes.append((path, new_text, n))
    print("\nReferences:")
    for path, _, n in changes:
        print(f"  {os.path.relpath(path, cfg)}: {n}")
    if not changes:
        print("  none")

    if not os.path.isfile(db_path):
        sys.exit("\nDatabase home-assistant_v2.db not found (MariaDB/PostgreSQL are not supported).")

    if not args.apply:
        db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        print("\nRecorder (dry run):")
        for o in sorted(mapping):
            s = db.execute("SELECT COUNT(*) FROM states s JOIN states_meta m ON s.metadata_id=m.metadata_id "
                           "WHERE m.entity_id=?", (o,)).fetchone()[0]
            st = db.execute("SELECT COUNT(*) FROM statistics t JOIN statistics_meta m ON t.metadata_id=m.id "
                            "WHERE m.statistic_id=?", (o,)).fetchone()[0]
            if s or st:
                print(f"  {o}: {s} states, {st} hourly statistics")
        db.close()
        print("\nDry run only. Stop Home Assistant (ha core stop) and run again with --apply.")
        return

    # ---- apply
    backup = os.path.join(cfg, "backup_migrate_" + time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(backup)
    print(f"\nBackup folder: {os.path.relpath(backup, cfg)}")
    for suffix in ("", "-wal", "-shm"):
        if os.path.isfile(db_path + suffix):
            shutil.copy2(db_path + suffix, backup)

    db = sqlite3.connect(db_path, timeout=5)
    try:
        db.execute("BEGIN EXCLUSIVE")
    except sqlite3.OperationalError:
        sys.exit("The database is in use. Stop Home Assistant first: ha core stop")
    print("Recorder:")
    try:
        migrate_db(db, mapping, print)
        db.commit()
    except Exception:
        db.rollback()
        raise
    ok = db.execute("PRAGMA integrity_check").fetchone()[0]
    db.close()
    print(f"  integrity check: {ok}")

    print("Files:")
    for path, new_text, n in changes:
        rel = os.path.relpath(path, cfg)
        dst = os.path.join(backup, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(path, dst)
        with open(path, "w", encoding="utf-8") as f:
            f.write(new_text)
        print(f"  {rel}: {n} replaced")
    print("\nDone. Start Home Assistant again: ha core start")


if __name__ == "__main__":
    main()
