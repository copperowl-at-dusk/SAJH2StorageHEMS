"""The dashboard the integration creates: template, texts and cards stay in line."""
import ast
import pathlib
import re

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
COMP = ROOT / "custom_components" / "ampere_modbus"


def _module_value(path: pathlib.Path, name: str):
    """Literal value of a top-level assignment, read without importing Home Assistant."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def _texts(node, found):
    """All tab titles and headings of a layout."""
    if isinstance(node, dict):
        for key in ("title", "heading"):
            if isinstance(node.get(key), str):
                found.add(node[key])
        for value in node.values():
            _texts(value, found)
    elif isinstance(node, list):
        for value in node:
            _texts(value, found)
    return found


def test_template_equals_repo_dashboard():
    """The shipped template is the same file as dashboards/pv-anlage.yaml."""
    assert (COMP / "dashboard.yaml").read_bytes() == (ROOT / "dashboards" / "pv-anlage.yaml").read_bytes()


def test_every_text_is_translated():
    """Each tab title and heading has an English, Chinese and Japanese text."""
    layout = yaml.safe_load((COMP / "dashboard.yaml").read_text(encoding="utf-8"))
    texts = _module_value(COMP / "dashboard_setup.py", "TEXTS")
    for text in _texts(layout, set()):
        assert text in texts, text
        assert {"en", "zh", "ja"} <= set(texts[text]), text


def test_cards_are_shipped():
    """Every custom card in the layout is served by the integration."""
    layout = (COMP / "dashboard.yaml").read_text(encoding="utf-8")
    cards = _module_value(COMP / "__init__.py", "CARDS")
    for card in set(re.findall(r"custom:([a-z-]+)", layout)):
        assert f"{card}.js" in cards, card


def test_wall_template_equals_repo_dashboard():
    """The shipped wall layout is the same file as dashboards/wanddisplay.yaml."""
    assert (COMP / "dashboard_wall.yaml").read_bytes() == (ROOT / "dashboards" / "wanddisplay.yaml").read_bytes()


def test_wall_pages_match_card():
    """Every wall view shows one page of the wall card, and the card knows each page."""
    layout = yaml.safe_load((COMP / "dashboard_wall.yaml").read_text(encoding="utf-8"))
    card = (COMP / "www" / "saj-wall-card.js").read_text(encoding="utf-8")
    cards = _module_value(COMP / "__init__.py", "CARDS")
    assert "saj-wall-card.js" in cards
    for view in layout["views"]:
        assert view["type"] == "panel" and len(view["cards"]) == 1
        c = view["cards"][0]
        assert c["type"] == "custom:saj-wall-card" and c["page"] == view["path"]
        assert f'path: "{view["path"]}"' in card


def test_old_card_names_still_defined():
    """Card types up to 3.8.0 (custom:ampere-…) stay defined as aliases; the new ones are the default."""
    for path in (COMP / "www").glob("saj-*-card.js"):
        js = path.read_text(encoding="utf-8")
        name = path.stem
        assert f'customElements.define("{name}"' in js, name
        if name not in ("saj-expert-card", "saj-signal-card"):   # new since 3.9.0, never had an old name
            old = name.replace("saj-", "ampere-", 1)
            assert f'customElements.define("{old}", class extends' in js, name
    assert not list((COMP / "www").glob("ampere-*.js"))


def test_layouts_use_new_card_names():
    for path in (COMP / "dashboard.yaml", COMP / "dashboard_wall.yaml"):
        assert "custom:ampere-" not in path.read_text(encoding="utf-8"), path.name


def test_migrate_tags():
    # Load only the helper (no Home Assistant needed): exec the function's source.
    src = (COMP / "dashboard_setup.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    ns: dict = {"json": __import__("json"), "Any": object}
    for node in tree.body:
        if isinstance(node, ast.Assign) and "OLD_TAG" in ast.unparse(node.targets[0]):
            exec(compile(ast.Module([node], []), "x", "exec"), ns)
        if isinstance(node, ast.FunctionDef) and node.name == "migrate_tags":
            exec(compile(ast.Module([node], []), "x", "exec"), ns)
    mig = ns["migrate_tags"]
    layout = {"views": [{"cards": [{"type": "custom:ampere-wall-card", "page": "jetzt"}, {"type": "entities"}]}]}
    out = mig(layout)
    assert out["views"][0]["cards"][0]["type"] == "custom:saj-wall-card"
    assert out["views"][0]["cards"][1]["type"] == "entities"
    same = {"views": []}
    assert mig(same) is same and mig(None) is None
