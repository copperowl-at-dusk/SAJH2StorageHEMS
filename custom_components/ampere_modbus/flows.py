"""Signed energy flows from the hub data (pure module, no Home Assistant imports).

The inverter reports power magnitudes plus direction words.  The overview
card needs signed values: battery + charging / − discharging, grid + import /
− export, and the house consumption from the balance at the inverter.
"""
from __future__ import annotations

from typing import Any, Optional


def signed_flows(data: dict[str, Any]) -> dict[str, Optional[float]]:
    """Signed power flows in W from the hub data.

    The inverter reports magnitudes plus a direction word, so the sign is taken
    from the direction:

    Returns:
        ``pv`` (≥ 0), ``battery`` (+ charging, − discharging), ``grid``
        (+ import, − export) and ``house`` (consumption, ≥ 0).  A value is
        None while the inverter does not report it.
    """
    def num(key: str) -> Optional[float]:
        """Numeric value of one hub key, None if missing."""
        value = data.get(key)
        return float(value) if isinstance(value, (int, float)) else None

    pv = num("totalpvpower")
    bat, bat_dir = num("batterypower"), data.get("batteryflow")
    grid, grid_dir = num("gridpower"), data.get("gridflow")
    # Direction words: battery -1 = charge, 1 = discharge; grid -1 = import, 1 = export.
    battery = None if bat is None else (abs(bat) if bat_dir == -1 else -abs(bat) if bat_dir == 1 else 0.0)
    grid_w = None if grid is None else (abs(grid) if grid_dir == -1 else -abs(grid) if grid_dir == 1 else 0.0)
    house = None
    if None not in (pv, battery, grid_w):
        # Energy balance at the inverter: what comes in minus what goes into the battery.
        house = max(0.0, pv + grid_w - battery)
    return {"pv": pv, "battery": battery, "grid": grid_w, "house": house}
