"""Upgrade helper: find configuration that still uses the old mode option texts.

Up to version 1.9.0b3 the mode selects of grid charging and solar shift had
the German options "Aus", "Preisgrenze" and "Automatisch".  Since 1.9.0b4 they
use the language-neutral values off / limit / auto, which Home Assistant shows
translated.  Automations, scripts or dashboards that still set or compare the
old texts would fail silently, so on start the integration looks for them and
raises a repair issue listing the files.  Nothing is changed automatically.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

ISSUE_ID = "legacy_mode_options"
# Old option texts, matched as whole words.
LEGACY = re.compile(r"\b(Aus|Preisgrenze|Automatisch)\b")
# Files that hold user configuration (YAML in the config folder, UI dashboards).
PATTERNS = ("*.yaml", "packages/**/*.yaml", ".storage/lovelace*")


def _scan(config_dir: str, entity_ids: list[str]) -> list[str]:
    """Files that mention one of the mode selects together with an old option text."""
    hits = []
    root = Path(config_dir)
    for pattern in PATTERNS:
        for path in root.glob(pattern):
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            # Both the entity and an old text must appear in the same file.
            if any(eid in text for eid in entity_ids) and LEGACY.search(text):
                hits.append(str(path.relative_to(root)))
    return sorted(set(hits))


async def async_check_legacy_options(hass: HomeAssistant, entry_id: str) -> None:
    """Create (or clear) the repair issue for old mode option texts."""
    # Entity ids of the two mode selects of this entry.
    reg = er.async_get(hass)
    entity_ids = [eid for eid in (
        reg.async_get_entity_id("select", DOMAIN, f"{DOMAIN}_{entry_id}_gridcharge_mode"),
        reg.async_get_entity_id("select", DOMAIN, f"{DOMAIN}_{entry_id}_shift_mode"),
    ) if eid]
    if not entity_ids:
        return
    try:
        files = await hass.async_add_executor_job(_scan, hass.config.config_dir, entity_ids)
    except Exception:  # the check is only a hint and must never break the setup
        _LOGGER.debug("Legacy option scan failed", exc_info=True)
        return
    if files:
        ir.async_create_issue(
            hass, DOMAIN, f"{ISSUE_ID}_{entry_id}", is_fixable=False, severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_ID,
            translation_placeholders={"files": ", ".join(files), "entities": ", ".join(entity_ids)},
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, f"{ISSUE_ID}_{entry_id}")
