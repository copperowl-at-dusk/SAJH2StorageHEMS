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
    CONF_EXPERT_WRITE,
    DEFAULT_DASHBOARD,
    DEFAULT_EXPERT_WRITE,
    DEFAULT_DASHBOARD_ADMIN,
    DOMAIN,
)
from .i18n import language_of, t

_LOGGER = logging.getLogger(__name__)

URL_PATH = "saj-pv"                        # address of the dashboard: /saj-pv
OLD_URL_PATH = "ampere-pv"                 # address up to 3.8.0, kept as hidden alias (bookmarks)
STORAGE_ID = "ampere-modbus-pv"            # layout in .storage/lovelace.ampere-modbus-pv (a hyphen: dashboards
                                           # made in the UI get slugified ids with "_", so no clash)
ICON = "mdi:solar-power-variant"
TEMPLATE = Path(__file__).parent / "dashboard.yaml"
SERVICE_REBUILD = "rebuild_dashboard"
_STATE_KEY = f"{DOMAIN}.dashboard"         # fingerprint of the layout written last
_DATA = f"{DOMAIN}_dashboard"              # runtime state in hass.data

# Second dashboard: one full screen per page for small wall displays (for example the Shelly Wall Display).
WALL_URL_PATH = "saj-wall"
WALL_OLD_URL_PATH = "ampere-wall"
WALL_STORAGE_ID = "ampere-modbus-wall"
WALL_ICON = "mdi:tablet-dashboard"
WALL_TEMPLATE = Path(__file__).parent / "dashboard_wall.yaml"
# Third dashboard: device settings behind the expert password, only with expert mode and only for administrators.
EXPERT_URL_PATH = "saj-expert"
EXPERT_STORAGE_ID = "saj-h2-expert"
EXPERT_ICON = "mdi:shield-key-outline"
EXPERT_TEMPLATE = Path(__file__).parent / "dashboard_expert.yaml"
EXPERT_TITLE = {"de": "Experte", "en": "Expert", "zh": "专家", "ja": "エキスパート", "nl": "Expert"}
WALL_TITLE = {"de": "Wanddisplay", "en": "Wall display", "zh": "墙面显示屏", "ja": "壁面ディスプレイ", "nl": "Wanddisplay"}

# Sidebar title and the texts of the layout (tabs and headings) in the language of Home Assistant.
TITLE = {"de": "PV-Anlage", "en": "PV system", "zh": "光伏系统", "ja": "太陽光システム", "nl": "PV-installatie"}
TEXTS = {
    "Übersicht": {"en": "Overview", "zh": "概览", "ja": "概要", "nl": "Overzicht"},
    "Parametrierung": {"en": "Settings", "zh": "参数设置", "ja": "設定", "nl": "Instellingen"},
    "Netzladen": {"en": "Grid charging", "zh": "电网充电", "ja": "系統充電", "nl": "Laden uit het net"},
    "Tagesbilanz": {"en": "Daily balance", "zh": "每日平衡", "ja": "日次収支", "nl": "Dagbalans"},
    "Solarverschiebung": {"en": "Solar shift", "zh": "光伏充电延后", "ja": "太陽光シフト", "nl": "Zonneverschuiving"},
    "Solarprognose": {"en": "Solar forecast", "zh": "光伏预测", "ja": "太陽光予測", "nl": "Zonneprognose"},
    "Wartung": {"en": "Maintenance", "zh": "维护", "ja": "メンテナンス", "nl": "Onderhoud"},
    "Batteriespeicher": {"en": "Battery storage", "zh": "电池储能", "ja": "蓄電池", "nl": "Thuisbatterij"},
    "Uhrzeit": {"en": "Clock", "zh": "时钟", "ja": "時計", "nl": "Klok"},
    "Experte": {"en": "Expert", "zh": "专家", "ja": "エキスパート", "nl": "Expert"},
    "Protokoll": {"en": "Activity log", "zh": "日志", "ja": "アクティビティログ", "nl": "Activiteitenlogboek"},
    "Signalanalyse": {"en": "Signal analysis", "zh": "信号分析", "ja": "シグナル分析", "nl": "Signaalanalyse"},
}


def _short_lang(hass: HomeAssistant) -> str:
    """Language of Home Assistant reduced to de/en/zh/ja/nl (English for all others)."""
    lang = (hass.config.language or "en").lower()
    for code in ("de", "zh", "ja", "nl"):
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


OLD_TAG, NEW_TAG = "custom:ampere-", "custom:saj-"


def migrate_tags(layout: dict[str, Any] | None) -> dict[str, Any] | None:
    """Layout with the card types up to 3.8.0 (custom:ampere-…) renamed to custom:saj-…; None stays None."""
    if layout is None:
        return None
    text = json.dumps(layout, ensure_ascii=False)
    if OLD_TAG not in text:
        return layout
    return json.loads(text.replace(OLD_TAG, NEW_TAG))


def digest(layout: dict[str, Any] | None) -> str | None:
    """Fingerprint of a layout (independent of key order)."""
    if layout is None:
        return None
    return hashlib.sha256(json.dumps(layout, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class _Spec:
    """One dashboard of the integration: address, storage, layout file, sidebar title and icon."""

    def __init__(self, url: str, storage_id: str, template: Path, title: dict[str, str], icon: str,
                 state_key: str, old_url: str | None = None, expert: bool = False) -> None:
        self.url, self.storage_id, self.template = url, storage_id, template
        self.title, self.icon, self.state_key = title, icon, state_key
        self.old_url = old_url   # former address, served as a hidden alias (not in the sidebar)
        self.expert = expert     # only with expert mode, always for administrators only


DASHBOARDS = (
    _Spec(URL_PATH, STORAGE_ID, TEMPLATE, TITLE, ICON, _STATE_KEY, OLD_URL_PATH),
    _Spec(WALL_URL_PATH, WALL_STORAGE_ID, WALL_TEMPLATE, WALL_TITLE, WALL_ICON, f"{DOMAIN}.dashboard_wall",
          WALL_OLD_URL_PATH),
    _Spec(EXPERT_URL_PATH, EXPERT_STORAGE_ID, EXPERT_TEMPLATE, EXPERT_TITLE, EXPERT_ICON,
          f"{DOMAIN}.dashboard_expert", expert=True),
)


def _load_template(path: Path = TEMPLATE) -> dict[str, Any]:
    """A shipped layout (runs in the executor: file access)."""
    from homeassistant.util.yaml import load_yaml_dict

    return dict(load_yaml_dict(path))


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


def _wanted(hass: HomeAssistant, spec: "_Spec | None" = None) -> tuple[bool, bool]:
    """(dashboard wanted, only for administrators) from the options of the loaded systems."""
    entries = [e for e in hass.config_entries.async_entries(DOMAIN) if e.entry_id in hass.data.get(DOMAIN, {})]
    if spec is not None and spec.expert:
        return any(e.data.get(CONF_EXPERT_WRITE, DEFAULT_EXPERT_WRITE) and e.data.get(CONF_DASHBOARD, DEFAULT_DASHBOARD)
                   for e in entries), True
    want = any(e.data.get(CONF_DASHBOARD, DEFAULT_DASHBOARD) for e in entries)
    admin = any(e.data.get(CONF_DASHBOARD_ADMIN, DEFAULT_DASHBOARD_ADMIN)
                for e in entries if e.data.get(CONF_DASHBOARD, DEFAULT_DASHBOARD))
    return want, admin


def _state(hass: HomeAssistant, spec: "_Spec" = DASHBOARDS[0]) -> dict[str, Any]:
    """Runtime state of one dashboard: lock, whether the panel is ours, the fingerprint store."""
    states = hass.data.setdefault(_DATA, {})
    state = states.get(spec.url)
    if state is None:
        state = states[spec.url] = {"lock": asyncio.Lock(), "ours": False,
                                    "store": Store(hass, 1, spec.state_key)}
    return state


def _storage_class(url: str = URL_PATH):
    """LovelaceStorage that keeps its own file but stays out of Settings → Dashboards.

    That list shows every dashboard with a ``config``; its edit and delete dialogs only work for
    dashboards of Home Assistant's own collection, so ours is managed through the options instead.
    """
    from homeassistant.components.lovelace.dashboard import LovelaceStorage

    class SajDashboard(LovelaceStorage):
        def __init__(self, hass: HomeAssistant, item: dict[str, Any]) -> None:
            super().__init__(hass, item)   # sets the storage key from item["id"]
            self.config = None             # not listed; url_path below keeps the update events right

        @property
        def url_path(self) -> str:
            return url

    return SajDashboard


async def _current(store: Any) -> dict[str, Any] | None:
    """Saved layout of the dashboard, None if there is none yet."""
    try:
        return await store.async_load(False)
    except Exception:  # ConfigNotFound: nothing saved yet
        return None


async def _write(hass: HomeAssistant, store: Any, layout: dict[str, Any], spec: "_Spec" = DASHBOARDS[0]) -> None:
    """Save the layout and remember its fingerprint."""
    await store.async_save(layout)
    await _state(hass, spec)["store"].async_save({"digest": digest(layout)})


async def async_sync_dashboard(hass: HomeAssistant) -> None:
    """Create, update or remove the dashboards after the options of the loaded systems.

    Called when a system is set up or unloaded.  Never raises: the dashboards are a convenience.
    """
    for spec in DASHBOARDS:
        state = _state(hass, spec)
        async with state["lock"]:
            try:
                await _async_sync(hass, state, spec)
            except Exception:  # internals of Home Assistant changed: keep running without the dashboard
                _LOGGER.warning("Could not set up the dashboard %s; paste it by hand from the folder dashboards.",
                                spec.url, exc_info=True)


async def _async_sync(hass: HomeAssistant, state: dict[str, Any], spec: "_Spec" = DASHBOARDS[0]) -> None:
    from homeassistant.components import frontend

    URL = spec.url
    want, admin = _wanted(hass, spec)
    dashboards = _dashboards(hass)
    if not want:
        if state["ours"]:
            for path in (URL, spec.old_url):
                if path and (path == URL or state.get("alias")):
                    frontend.async_remove_panel(hass, path, warn_if_unknown=False)
                    if dashboards is not None:
                        dashboards.pop(path, None)
            state["alias"] = False
            state["ours"] = False
            _LOGGER.info("Dashboard %s removed from the sidebar (its layout stays saved)", URL)
        return
    if dashboards is None:
        _LOGGER.warning("Dashboards are not available; the dashboard %s was not created.", URL)
        return
    if URL in dashboards and not state["ours"]:
        _LOGGER.info("A dashboard at /%s exists already; it is left as it is.", URL)
        return

    panels = hass.data.get(getattr(frontend, "DATA_PANELS", "frontend_panels"), {})
    if URL in panels and not state["ours"]:
        _LOGGER.info("Another panel uses /%s; the dashboard is not created.", URL)
        return

    lang = _short_lang(hass)
    item = {"id": spec.storage_id, "url_path": URL, "title": spec.title[lang], "icon": spec.icon,
            "show_in_sidebar": True, "require_admin": admin, "mode": "storage"}
    store = dashboards.get(URL) or _storage_class(URL)(hass, item)

    template = localize(await hass.async_add_executor_job(_load_template, spec.template), lang)
    current = await _current(store)
    known = (await state["store"].async_load() or {}).get("digest")
    migrated = migrate_tags(current)
    if migrated is not current:
        # Card types renamed in 3.9.0: also in a layout changed by hand (the old types stay defined as aliases).
        await store.async_save(migrated)
        if digest(current) == known:
            known = digest(migrated)
            await state["store"].async_save({"digest": known})
        current = migrated
        _LOGGER.info("Dashboard %s: card types renamed to %s…", URL, NEW_TAG)
    if current is None:
        await _write(hass, store, template, spec)
        _LOGGER.info("Dashboard %s created", URL)
    elif digest(current) == known and digest(template) != known:
        # Unchanged by the user: take over the layout of this version.
        await _write(hass, store, template, spec)
        _LOGGER.info("Dashboard %s updated to the layout of this version", URL)
    elif digest(current) == digest(template):
        if known != digest(current):                 # same as shipped: remember it as unchanged
            await state["store"].async_save({"digest": digest(current)})
    elif digest(current) != known:
        _LOGGER.info("Dashboard %s was changed by hand and is kept; the action %s.%s sets it back.",
                     URL, DOMAIN, SERVICE_REBUILD)

    if spec.expert and current is None:          # first time only
        # Tell the administrator where the expert dashboard is (it appears only with expert mode).
        try:
            from homeassistant.components import persistent_notification

            persistent_notification.async_create(
                hass, t(language_of(hass), "expert_dashboard_ready", url=f"/{URL}"),
                title="SAJ H2 Storage HEMS", notification_id=f"{DOMAIN}_expert_dashboard")
        except Exception:  # noqa: BLE001 - the notice is a convenience
            _LOGGER.debug("Expert dashboard notice failed", exc_info=True)
        _LOGGER.info("Expert dashboard registered at /%s (administrators only)", URL)
    dashboards[URL] = store
    frontend.async_register_built_in_panel(
        hass, "lovelace", frontend_url_path=URL, require_admin=admin, config={"mode": "storage"},
        sidebar_title=spec.title[lang], sidebar_icon=spec.icon, update=URL in panels,
    )
    state["ours"] = True
    # Former address as hidden alias, only while nothing else uses it.
    old = spec.old_url
    if old and (state.get("alias") or (old not in dashboards and old not in panels)):
        dashboards[old] = store
        frontend.async_register_built_in_panel(
            hass, "lovelace", frontend_url_path=old, require_admin=admin, config={"mode": "storage"},
            update=old in panels,
        )
        state["alias"] = True


async def async_rebuild_dashboard(hass: HomeAssistant) -> None:
    """Set the dashboards back to the shipped layouts (overwrites changes made by hand)."""
    lang = language_of(hass)
    dashboards = _dashboards(hass)
    done = 0
    for spec in DASHBOARDS:
        state = _state(hass, spec)
        if not state["ours"] or dashboards is None or spec.url not in dashboards:
            continue
        async with state["lock"]:
            template = localize(await hass.async_add_executor_job(_load_template, spec.template), _short_lang(hass))
            await _write(hass, dashboards[spec.url], template, spec)
        done += 1
        _LOGGER.info("Dashboard %s set back to the shipped layout", spec.url)
    if not done:
        raise ServiceValidationError(t(lang, "dashboard_off"), translation_domain=DOMAIN,
                                     translation_key="dashboard_off")


def async_register_dashboard_service(hass: HomeAssistant) -> None:
    """Register the action ``ampere_modbus.rebuild_dashboard`` once (administrators only)."""
    if hass.services.has_service(DOMAIN, SERVICE_REBUILD):
        return
    from homeassistant.helpers.service import async_register_admin_service

    async def _handle(call: ServiceCall) -> None:
        await async_rebuild_dashboard(hass)

    async_register_admin_service(hass, DOMAIN, SERVICE_REBUILD, _handle)
