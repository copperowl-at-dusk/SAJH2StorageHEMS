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
    card = (COMP / "www" / "ampere-wall-card.js").read_text(encoding="utf-8")
    cards = _module_value(COMP / "__init__.py", "CARDS")
    assert "ampere-wall-card.js" in cards
    for view in layout["views"]:
        assert view["type"] == "panel" and len(view["cards"]) == 1
        c = view["cards"][0]
        assert c["type"] == "custom:ampere-wall-card" and c["page"] == view["path"]
        assert f'path: "{view["path"]}"' in card
