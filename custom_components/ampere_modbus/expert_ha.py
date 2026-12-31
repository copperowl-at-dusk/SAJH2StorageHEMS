"""Actions to unlock and lock expert mode (administrators only).

``ampere_modbus.unlock_expert`` checks the expert password and unlocks the expert
registers of all (or the chosen) systems for ``UNLOCK_MINUTES``.  The expert
dashboard calls it; a wrong password counts against the limit of attempts.
``ampere_modbus.lock_expert`` locks again at once.  Both are logged.
"""

from __future__ import annotations

import logging
import time

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .expert_lock import UNLOCK_MINUTES
from .i18n import language_of, t

_LOGGER = logging.getLogger(__name__)
SERVICE_UNLOCK = "unlock_expert"
SERVICE_LOCK = "lock_expert"


def _hubs(hass: HomeAssistant, wanted: str | None):
    for entry_id, v in (hass.data.get(DOMAIN) or {}).items():
        if isinstance(v, dict) and v.get("hub") is not None and (not wanted or entry_id == wanted):
            yield entry_id, v["hub"]


def _log(hass: HomeAssistant, entry_id: str, kind: str, **data) -> None:
    try:
        from .activity import SRC_SYSTEM, activity_for

        log = activity_for(hass, entry_id)
        if log is not None:
            log.add(SRC_SYSTEM, kind, **data)
    except Exception:  # noqa: BLE001
        _LOGGER.debug("Activity event could not be recorded", exc_info=True)


async def _require_admin(hass: HomeAssistant, call: ServiceCall) -> str | None:
    lang = language_of(hass)
    user_id = call.context.user_id
    if not user_id:
        # Automations cannot unlock expert mode: the password is for people.
        raise HomeAssistantError(t(lang, "admin_only"), translation_domain=DOMAIN, translation_key="admin_only")
    user = await hass.auth.async_get_user(user_id)
    if user is None or not user.is_admin:
        raise HomeAssistantError(t(lang, "admin_only"), translation_domain=DOMAIN, translation_key="admin_only")
    return user_id


def async_register_expert_services(hass: HomeAssistant) -> None:
    """Register the two actions once."""
    if hass.services.has_service(DOMAIN, SERVICE_UNLOCK):
        return

    async def _unlock(call: ServiceCall) -> ServiceResponse:
        lang = language_of(hass)
        user_id = await _require_admin(hass, call)
        now = time.monotonic()
        results = {}
        for entry_id, hub in _hubs(hass, call.data.get("config_entry_id")):
            if not hub.expert_enabled:
                continue
            res = hub.expert_lock.unlock(call.data["password"], now, user_id)
            results[entry_id] = res
            _log(hass, entry_id, "expert_unlock" if res == "ok" else "expert_unlock_failed", result=res)
        if not results or all(r == "no_password" for r in results.values()):
            raise ServiceValidationError(t(lang, "expert_no_password"), translation_domain=DOMAIN,
                                         translation_key="expert_no_password")
        if "ok" in results.values():
            for _, hub in _hubs(hass, call.data.get("config_entry_id")):
                hub.async_update_listeners()
            return {"unlocked": True, "seconds": UNLOCK_MINUTES * 60}
        if "blocked" in results.values():
            wait = max(h.expert_lock.blocked_s(now) for _, h in _hubs(hass, call.data.get("config_entry_id")))
            raise ServiceValidationError(t(lang, "expert_blocked", m=max(1, round(wait / 60))), translation_domain=DOMAIN,
                                         translation_key="expert_blocked",
                                         translation_placeholders={"m": str(max(1, round(wait / 60)))})
        raise ServiceValidationError(t(lang, "expert_wrong_password"), translation_domain=DOMAIN,
                                     translation_key="expert_wrong_password")

    async def _lock(call: ServiceCall) -> None:
        await _require_admin(hass, call)
        for entry_id, hub in _hubs(hass, call.data.get("config_entry_id")):
            if hub.expert_lock.unlocked(time.monotonic()):
                hub.expert_lock.lock()
                _log(hass, entry_id, "expert_lock")
                hub.async_update_listeners()

    hass.services.async_register(
        DOMAIN, SERVICE_UNLOCK, _unlock,
        schema=vol.Schema({vol.Required("password"): cv.string, vol.Optional("config_entry_id"): cv.string}),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_LOCK, _lock, schema=vol.Schema({vol.Optional("config_entry_id"): cv.string}),
    )
