"""Collect every English UI text of the integration into one list.

Why: the app supports more languages than the four the sources hold inline
(English, German, Simplified Chinese, Japanese).  Further languages are kept
as catalogues ``tools/lang/<code>.json`` that map each English text to its
translation.  This script lists the English texts, so a catalogue can be
checked for missing or stale entries.

    python3 tools/i18n_catalog.py            # writes tools/lang/en.json
    python3 tools/i18n_catalog.py --check nl # lists missing / unused entries
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PKG = ROOT / "custom_components" / "ampere_modbus"
LANG_DIR = ROOT / "tools" / "lang"
# Text tables of the cards: file → names of the tables keyed by language.
CARD_TABLES = {
    "saj-balance-card.js": ["BL_TEXT", "BL_LEARN_TEXT"],
    "saj-battery-card.js": ["TEXT"],
    "saj-clock-card.js": ["CK_TEXT"],
    "saj-signal-card.js": ["SG_TEXT"],
    "saj-grid-charge-card.js": ["GC_TEXT", "GC_LEARN_TEXT"],
    "saj-house-card.js": ["HC_TEXT"],
    "saj-overview-card.js": ["OV_TEXT"],
    "saj-shift-card.js": ["SH_TEXT", "SH_LEARN_TEXT"],
    "saj-solar-card.js": ["SO_TEXT", "SO_LEARN_TEXT"],
    "saj-wall-card.js": ["WC_TEXT"],
    "saj-expert-card.js": ["EX_TEXT"],
}


def _load(name: str, path: pathlib.Path):
    """Import a module from a file path (registered, so dataclasses work)."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def card_tables() -> dict:
    """Return {file: {table: {lang: {key: text}}}} read with node from the card sources."""
    js = r"""
const fs = require("fs"), vm = require("vm");
const [file, ...names] = process.argv.slice(1);
let src = fs.readFileSync(file, "utf8");
const out = {};
for (const n of names) {
  const start = src.indexOf(`const ${n} = {`);
  let i = src.indexOf("{", start), depth = 0, j = i, q = null;
  for (; j < src.length; j++) {
    const c = src[j];
    if (q) { if (c === "\\") { j++; continue; } if (c === q) q = null; continue; }
    if (c === '"' || c === "'" || c === "`") { q = c; continue; }
    if (c === "/" && src[j + 1] === "/") { j = src.indexOf("\n", j); continue; }
    if (c === "{") depth++;
    if (c === "}") { depth--; if (depth === 0) break; }
  }
  out[n] = vm.runInNewContext("(" + src.slice(i, j + 1) + ")");
}
const strip = (o) => typeof o === "function" ? { __fn__: o.toString() } : o;
console.log(JSON.stringify(out, (k, v) => strip(v)));
"""
    result = {}
    for file, names in CARD_TABLES.items():
        raw = subprocess.run(["node", "-e", js, str(PKG / "www" / file), *names],
                             check=True, capture_output=True, text=True).stdout
        result[file] = json.loads(raw)
    return result


def english_texts() -> list[str]:
    """Return every distinct English text (sorted)."""
    texts: set[str] = set()
    # Translation tables (first element of every tuple is English).
    bt = _load("build_translations", ROOT / "tools" / "build_translations.py")

    def walk(v):
        if isinstance(v, tuple) and v and all(isinstance(x, str) for x in v) and len(v) == len(bt.LANGS):
            texts.add(v[0])
        elif isinstance(v, (tuple, list)):
            for x in v:
                walk(x)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
    for name, value in vars(bt).items():
        if name.isupper() and name not in ("LANGS",):
            walk(value)
    for t in ("API key", "Remove Solcast", "Rooftop"):
        texts.add(t)
    # Runtime messages.
    i18n = bt.I18N
    for entry in i18n.TEXTS.values():
        texts.add(entry["en"])
    # Cards.
    for tables in card_tables().values():
        for table in tables.values():
            for key, value in table.get("en", {}).items():
                if isinstance(value, str):
                    texts.add(value)
                elif isinstance(value, list):
                    texts.update(x for x in value if isinstance(x, str))
    return sorted(t for t in texts if t.strip())


def main() -> None:
    """Write the English list, or check a catalogue."""
    texts = english_texts()
    if len(sys.argv) > 2 and sys.argv[1] == "--check":
        cat = json.loads((LANG_DIR / f"{sys.argv[2]}.json").read_text(encoding="utf-8"))
        missing = [t for t in texts if t not in cat]
        unused = [t for t in cat if t not in texts]
        print(f"{len(texts)} texts, {len(missing)} missing, {len(unused)} unused")
        for t in missing[:50]:
            print("missing:", t)
        sys.exit(1 if missing else 0)
    (LANG_DIR / "en.json").write_text(json.dumps(texts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(len(texts), "texts,", sum(len(t) for t in texts), "chars")


if __name__ == "__main__":
    main()
