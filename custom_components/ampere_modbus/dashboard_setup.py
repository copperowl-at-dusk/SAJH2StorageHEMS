"""Own dashboard "PV-Anlage" in the sidebar, created by the integration itself.

Home Assistant has no public interface for integrations to create dashboards.  This module uses
the same parts the frontend uses for a dashboard kept in storage (``LovelaceStorage`` plus a
built-in ``lovelace`` panel), with its own storage file ``.storage/lovelace.ampere-modbus-pv``.
Dashboards of the user are never touched:

* The dashboard is created only when it does not exist yet.
* A new layout of a later version is taken over only while the user has not changed the
  dashboard (the integration remembers a fingerprint of the layout it wrote last).
* The action ``ampere_modbus.rebuild_dashboard`` (administrators) sets it back on purpose.
* If anything inside Home Assistant has changed, the error is logged and the integration runs on;
  the dashboard can then still be pasted by hand from ``dashboards/pv-anlage.yaml``.
"""
from __future__ import annotations

import asyncio
import copy
import hashlib
import json
import logging
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.storage import Store

from .const import (
    CONF_DASHBOARD,
    CONF_DASHBOARD_ADMIN,
    DEFAULT_DASHBOARD,
    DEFAULT_DASHBOARD_ADMIN,
    DOMAIN,
)
from .i18n import language_of, t

_LOGGER = logging.getLogger(__name__)

URL_PATH = "ampere-pv"                     # address of the dashboard: /ampere-pv
STORAGE_ID = "ampere-modbus-pv"            # layout in .storage/lovelace.ampere-modbus-pv (a hyphen: dashboards
                                           # made in the UI get slugified ids with "_", so no clash)
ICON = "mdi:solar-power-variant"
TEMPLATE = Path(__file__).parent / "dashboard.yaml"
SERVICE_REBUILD = "rebuild_dashboard"
_STATE_KEY = f"{DOMAIN}.dashboard"         # fingerprint of the layout written last
_DATA = f"{DOMAIN}_dashboard"              # runtime state in hass.data

# Sidebar title and the texts of the layout (tabs and headings) in the language of Home Assistant.
TITLE = {"de": "PV-Anlage", "en": "PV system", "zh": "光伏系统", "ja": "太陽光システム"}
TEXTS = {
    "Übersicht": {"en": "Overview", "zh": "概览", "ja": "概要"},
    "Parametrierung": {"en": "Settings", "zh": "参数设置", "ja": "設定"},
    "Netzladen": {"en": "Grid charging", "zh": "电网充电", "ja": "系統充電"},
    "Tagesbilanz": {"en": "Daily balance", "zh": "每日平衡", "ja": "日次収支"},
    "Solarverschiebung": {"en": "Solar shift", "zh": "光伏充电延后", "ja": "太陽光シフト"},
    "Solarprognose": {"en": "Solar forecast", "zh": "光伏预测", "ja": "太陽光予測"},
    "Wartung": {"en": "Maintenance", "zh": "维护", "ja": "メンテナンス"},
    "Batteriespeicher": {"en": "Battery storage", "zh": "电池储能", "ja": "蓄電池"},
    "Uhrzeit": {"en": "Clock", "zh": "时钟", "ja": "時計"},
}


def _short_lang(hass: HomeAssistant) -> str:
    """Language of Home Assistant reduced to de/en/zh/ja (English for all others)."""
    lang = (hass.config.language or "en").lower()
    for code in ("de", "zh", "ja"):
        if lang.startswith(code):
            return code
    return "en"


def localize(layout: dict[str, Any], lang: str) -> dict[str, Any]:
    """Copy of the layout with tab titles and headings in ``lang`` (the template is German)."""
    out = copy.deepcopy(layout)
    if lang == "de":
        return out

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for key in ("title", "heading"):
                text = node.get(key)
                if isinstance(text, str) and text in TEXTS:
                    node[key] = TEXTS[text].get(lang, TEXTS[text]["en"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(out)
    return out


def digest(layout: dict[str, Any] | None) -> str | None:
    """Fingerprint of a layout (independent of key order)."""
    if layout is None:
        return None
    return hashlib.sha256(json.dumps(layout, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _load_template() -> dict[str, Any]:
    """The shipped layout (runs in the executor: file access)."""
    from homeassistant.util.yaml import load_yaml_dict

    return dict(load_yaml_dict(TEMPLATE))


def _dashboards(hass: HomeAssistant) -> dict | None:
    """The dashboards known to the frontend, in old and new Home Assistant versions."""
    try:
        from homeassistant.components.lovelace.const import LOVELACE_DATA

        data = hass.data.get(LOVELACE_DATA)
        if data is not None:
            return data.dashboards
    except ImportError:
        pass
    data = hass.data.get("lovelace")
    if isinstance(data, dict):
        return data.get("dashboards")
    return getattr(data, "dashboards", None)


def _wanted(hass: HomeAssistant) -> tuple[bool, bool]:
    """(dashboard wanted, only for administrators) from the options of the loaded systems."""
    entries = [e for e in hass.config_entries.async_entries(DOMAIN) if e.entry_id in hass.data.get(DOMAIN, {})]
    want = any(e.data.get(CONF_DASHBOARD, DEFAULT_DASHBOARD) for e in entries)
    admin = any(e.data.get(CONF_DASHBOARD_ADMIN, DEFAULT_DASHBOARD_ADMIN)
                for e in entries if e.data.get(CONF_DASHBOARD, DEFAULT_DASHBOARD))
    return want, admin


def _state(hass: HomeAssistant) -> dict[str, Any]:
    """Runtime state: lock, whether the panel is ours, the fingerprint store."""
    state = hass.data.get(_DATA)
    if state is None:
        state = hass.data[_DATA] = {"lock": asyncio.Lock(), "ours": False,
                                    "store": Store(hass, 1, _STATE_KEY)}
    return state


def _storage_class():
    """LovelaceStorage that keeps its own file but stays out of Settings → Dashboards.

    That list shows every dashboard with a ``config``; its edit and delete dialogs only work for
    dashboards of Home Assistant's own collection, so ours is managed through the options instead.
    """
    from homeassistant.components.lovelace.dashboard import LovelaceStorage

    class AmpereDashboard(LovelaceStorage):
        def __init__(self, hass: HomeAssistant, item: dict[str, Any]) -> None:
            super().__init__(hass, item)   # sets the storage key from item["id"]
            self.config = None             # not listed; url_path below keeps the update events right

        @property
        def url_path(self) -> str:
            return URL_PATH

    return AmpereDashboard


async def _current(store: Any) -> dict[str, Any] | None:
    """Saved layout of the dashboard, None if there is none yet."""
    try:
        return await store.async_load(False)
    except Exception:  # ConfigNotFound: nothing saved yet
        return None


async def _write(hass: HomeAssistant, store: Any, layout: dict[str, Any]) -> None:
    """Save the layout and remember its fingerprint."""
    await store.async_save(layout)
    await _state(hass)["store"].async_save({"digest": digest(layout)})


async def async_sync_dashboard(hass: HomeAssistant) -> None:
    """Create, update or remove the dashboard after the options of the loaded systems.

    Called when a system is set up or unloaded.  Never raises: the dashboard is a convenience.
    """
    state = _state(hass)
    async with state["lock"]:
        try:
            await _async_sync(hass, state)
        except Exception:  # internals of Home Assistant changed: keep running without the dashboard
            _LOGGER.warning("Could not set up the dashboard %s; paste dashboards/pv-anlage.yaml by hand instead.",
                            URL_PATH, exc_info=True)


async def _async_sync(hass: HomeAssistant, state: dict[str, Any]) -> None:
    from homeassistant.components import frontend

    want, admin = _wanted(hass)
    dashboards = _dashboards(hass)
    if not want:
        if state["ours"]:
            frontend.async_remove_panel(hass, URL_PATH, warn_if_unknown=False)
            if dashboards is not None:
                dashboards.pop(URL_PATH, None)
            state["ours"] = False
            _LOGGER.info("Dashboard %s removed from the sidebar (its layout stays saved)", URL_PATH)
        return
    if dashboards is None:
        _LOGGER.warning("Dashboards are not available; the dashboard %s was not created.", URL_PATH)
        return
    if URL_PATH in dashboards and not state["ours"]:
        _LOGGER.info("A dashboard at /%s exists already; it is left as it is.", URL_PATH)
        return

    panels = hass.data.get(getattr(frontend, "DATA_PANELS", "frontend_panels"), {})
    if URL_PATH in panels and not state["ours"]:
        _LOGGER.info("Another panel uses /%s; the dashboard is not created.", URL_PATH)
        return

    lang = _short_lang(hass)
    item = {"id": STORAGE_ID, "url_path": URL_PATH, "title": TITLE[lang], "icon": ICON,
            "show_in_sidebar": True, "require_admin": admin, "mode": "storage"}
    store = dashboards.get(URL_PATH) or _storage_class()(hass, item)

    template = localize(await hass.async_add_executor_job(_load_template), lang)
    current = await _current(store)
    known = (await state["store"].async_load() or {}).get("digest")
    if current is None:
        await _write(hass, store, template)
        _LOGGER.info("Dashboard %s created", URL_PATH)
    elif digest(current) == known and digest(template) != known:
        # Unchanged by the user: take over the layout of this version.
        await _write(hass, store, template)
        _LOGGER.info("Dashboard %s updated to the layout of this version", URL_PATH)
    elif digest(current) == digest(template):
        if known != digest(current):                 # same as shipped: remember it as unchanged
            await state["store"].async_save({"digest": digest(current)})
    elif digest(current) != known:
        _LOGGER.info("Dashboard %s was changed by hand and is kept; the action %s.%s sets it back.",
                     URL_PATH, DOMAIN, SERVICE_REBUILD)

    dashboards[URL_PATH] = store
    frontend.async_register_built_in_panel(
        hass, "lovelace", frontend_url_path=URL_PATH, require_admin=admin, config={"mode": "storage"},
        sidebar_title=TITLE[lang], sidebar_icon=ICON, update=URL_PATH in panels,
    )
    state["ours"] = True


async def async_rebuild_dashboard(hass: HomeAssistant) -> None:
    """Set the dashboard back to the shipped layout (overwrites changes made by hand)."""
    state = _state(hass)
    lang = language_of(hass)
    dashboards = _dashboards(hass)
    if not state["ours"] or dashboards is None or URL_PATH not in dashboards:
        raise ServiceValidationError(t(lang, "dashboard_off"), translation_domain=DOMAIN,
                                     translation_key="dashboard_off")
    async with state["lock"]:
        template = localize(await hass.async_add_executor_job(_load_template), _short_lang(hass))
        await _write(hass, dashboards[URL_PATH], template)
    _LOGGER.info("Dashboard %s set back to the shipped layout", URL_PATH)


def async_register_dashboard_service(hass: HomeAssistant) -> None:
    """Register the action ``ampere_modbus.rebuild_dashboard`` once (administrators only)."""
    if hass.services.has_service(DOMAIN, SERVICE_REBUILD):
        return
    from homeassistant.helpers.service import async_register_admin_service

    async def _handle(call: ServiceCall) -> None:
        await async_rebuild_dashboard(hass)

    async_register_admin_service(hass, DOMAIN, SERVICE_REBUILD, _handle)
