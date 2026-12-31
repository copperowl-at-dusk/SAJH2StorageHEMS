"""Every variable the activity log records is listed in the inventory (tools/log_variables.py)."""
import ast
import importlib.util
import pathlib
import sys
import unittest

REPO = pathlib.Path(__file__).resolve().parents[1]
PKG = REPO / "custom_components" / "ampere_modbus"
spec = importlib.util.spec_from_file_location("log_variables", REPO / "tools" / "log_variables.py")
lv = importlib.util.module_from_spec(spec)
sys.modules["log_variables"] = lv
spec.loader.exec_module(lv)


def _tree(name):
    return ast.parse((PKG / name).read_text(encoding="utf-8"))


def _dict_keys(node):
    return {k.value for k in node.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)}


def logged_names() -> set:
    """Names passed as keywords to the log, plus the keys of the dicts spread into it."""
    out = set()
    for name in ("gridcharge.py", "reserve_ha.py", "shift_ha.py", "balance_ha.py", "solar_ha.py",
                 "control_entity.py", "expert_ha.py"):
        for n in ast.walk(_tree(name)):
            if isinstance(n, ast.Call) and ((isinstance(n.func, ast.Attribute) and n.func.attr in ("_log", "add"))
                                            or (isinstance(n.func, ast.Name) and n.func.id == "_log")):
                out |= {k.arg for k in n.keywords if k.arg}
            # _plan_data(): the dict it returns is spread into the grid charging events.
            if isinstance(n, ast.FunctionDef) and n.name == "_plan_data":
                for r in ast.walk(n):
                    if isinstance(r, ast.Return) and isinstance(r.value, ast.Dict):
                        out |= _dict_keys(r.value)
    # Tracker.judge(): the change dict of the caution event.
    for n in ast.walk(_tree("misload.py")):
        if isinstance(n, ast.FunctionDef) and n.name == "judge":
            for r in ast.walk(n):
                if isinstance(r, ast.Return) and isinstance(r.value, ast.Dict):
                    out |= _dict_keys(r.value)
    # The reason dict of the automatic target (literals and why["…"] = …).
    for n in ast.walk(_tree("gridcharge_plan.py")):
        if isinstance(n, ast.FunctionDef) and n.name in ("auto_target_why", "_cheapest_target"):
            for r in ast.walk(n):
                if isinstance(r, ast.Dict):
                    out |= _dict_keys(r)
                if isinstance(r, ast.Subscript) and isinstance(r.value, ast.Name) and r.value.id == "why" \
                        and isinstance(r.slice, ast.Constant):
                    out.add(r.slice.value)
    return out


class Inventory(unittest.TestCase):
    def test_every_logged_name_is_listed(self):
        missing = sorted(logged_names() - lv.names())
        self.assertEqual(missing, [], "add these to tools/log_variables.py")

    def test_texts_complete(self):
        for name, unit, events, text in lv.VARIABLES:
            self.assertEqual(len(text), len(lv.LANGS), name)
            self.assertTrue(all(e in lv.EVENTS for e in events), name)

    def test_guides_hold_the_current_table(self):
        # tools/build_docs.py writes the table into every guide; this fails if it was not run.
        for lang in lv.LANGS:
            md = (REPO / "docs" / "guide" / f"user-guide.{lang}.md").read_text(encoding="utf-8")
            self.assertIn(lv.table(lang), md, lang)


if __name__ == "__main__":
    unittest.main()
