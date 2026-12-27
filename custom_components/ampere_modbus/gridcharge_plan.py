"""Planung der Speicherladung aus dem Netz (reine Logik, ohne Home Assistant).

Idee: Der Planer rechnet aus, wie viel Energie bis zum Ziel-Ladezustand fehlt,
und wählt dafür die günstigsten Preisintervalle (Stunde oder Viertelstunde)
aus den bekannten Day-Ahead-Preisen.

Betriebsarten
- off:   keine Netzladung
- limit: nur Intervalle bis zur eigenen Preisgrenze, davon die günstigsten
- auto:  nur Intervalle, die sich lohnen: Preis <= Referenzpreis × Wirkungsgrad
         − Mindestabstand. Referenz = 75-%-Quantil der kommenden Preise,
         also das Niveau der teuren Stunden, die der Speicher später ersetzt.

Eine PV-Prognose (kWh) kann den Ziel-Ladezustand absenken, damit Platz für
Solarstrom bleibt.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Iterable, Optional

MODES = ("off", "limit", "auto")
MIN_SLOT_REST = timedelta(minutes=5)   # angebrochenes Intervall nur, wenn noch ≥ 5 min übrig
FULL_EPSILON_KWH = 0.05


@dataclass(frozen=True)
class PriceSlot:
    start: datetime
    end: datetime
    price: float  # ct/kWh brutto

    def contains(self, t: datetime) -> bool:
        return self.start <= t < self.end


@dataclass
class PlanInput:
    now: datetime
    slots: list[PriceSlot]
    mode: str = "off"
    soc: Optional[float] = None          # %
    capacity_kwh: Optional[float] = None
    target_soc: float = 80.0             # %
    charge_kw: float = 3.0
    price_limit: float = 20.0            # ct/kWh
    min_spread: float = 5.0              # ct/kWh
    efficiency: float = 0.90             # Wirkungsgrad Netz → Speicher → Haus
    pv_forecast_kwh: Optional[float] = None
    pv_credit: float = 50.0              # % der Prognose, die angerechnet wird
    floor_soc: float = 0.0


@dataclass
class PlanResult:
    status: str                      # off | no_prices | no_data | full | waiting | planned | charging
    message: str
    selected: list[PriceSlot] = field(default_factory=list)
    need_kwh: float = 0.0            # fehlende Energie im Speicher
    grid_kwh: float = 0.0            # geplanter Netzbezug
    est_cost_eur: float = 0.0
    avg_price: Optional[float] = None
    reference_price: Optional[float] = None
    threshold: Optional[float] = None
    target_eff: Optional[float] = None
    current_price: Optional[float] = None
    current_block: Optional[tuple[datetime, datetime]] = None
    next_block: Optional[tuple[datetime, datetime]] = None

    @property
    def charging_now(self) -> bool:
        return self.current_block is not None


def de(v: float, digits: int = 1) -> str:
    """Zahl im deutschen Format (Komma)."""
    return f"{v:.{digits}f}".replace(".", ",")


def quantile(values: list[float], q: float) -> float:
    s = sorted(values)
    if not s:
        raise ValueError("empty")
    pos = (len(s) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def merge_blocks(slots: Iterable[PriceSlot]) -> list[tuple[datetime, datetime]]:
    blocks: list[list[datetime]] = []
    for s in sorted(slots, key=lambda x: x.start):
        if blocks and blocks[-1][1] == s.start:
            blocks[-1][1] = s.end
        else:
            blocks.append([s.start, s.end])
    return [(a, b) for a, b in blocks]


def slots_from_entries(entries: list[dict[str, Any]], offset_ct: float = 0.0,
                       parse=datetime.fromisoformat) -> list[PriceSlot]:
    """Preisliste (start_time, price in €/kWh) in Intervalle umwandeln.

    Die Intervalllänge ergibt sich aus dem Abstand der Startzeiten
    (Stunde oder Viertelstunde); das letzte Intervall erbt die Länge des vorigen.
    """
    rows = []
    for e in entries:
        try:
            rows.append((parse(str(e["start_time"])), float(e["price"])))
        except (KeyError, TypeError, ValueError):
            continue
    rows.sort(key=lambda r: r[0])
    out: list[PriceSlot] = []
    step = timedelta(hours=1)
    for i, (start, price) in enumerate(rows):
        if i + 1 < len(rows):
            gap = rows[i + 1][0] - start
            if timedelta(0) < gap <= timedelta(hours=1):
                step = gap
        out.append(PriceSlot(start, start + step, round(price * 100 + offset_ct, 3)))
    return out


def _slot_hours(s: PriceSlot, now: datetime) -> float:
    return max(0.0, (s.end - max(s.start, now)).total_seconds() / 3600.0)


def plan(inp: PlanInput) -> PlanResult:
    now = inp.now
    future = [s for s in inp.slots if s.end - max(s.start, now) >= MIN_SLOT_REST]
    current = next((s for s in inp.slots if s.contains(now)), None)
    res = PlanResult(status="off", message="Netzladen ist aus.",
                     current_price=current.price if current else None)

    if inp.mode not in MODES or inp.mode == "off":
        return res
    if not future:
        res.status, res.message = "no_prices", "Keine Preise für die nächsten Stunden verfügbar."
        return res
    if inp.soc is None or not inp.capacity_kwh:
        res.status, res.message = "no_data", "Ladezustand oder Kapazität des Speichers unbekannt."
        return res

    target = float(inp.target_soc)
    if inp.pv_forecast_kwh and inp.pv_credit > 0:
        target -= inp.pv_forecast_kwh * inp.pv_credit / 100.0 / inp.capacity_kwh * 100.0
    target = round(max(inp.floor_soc, min(100.0, target)), 1)
    res.target_eff = target

    need = max(0.0, (target - inp.soc) / 100.0 * inp.capacity_kwh)
    res.need_kwh = round(need, 2)
    if need <= FULL_EPSILON_KWH:
        res.status = "full"
        res.message = f"Speicher hat das Ziel von {de(target, 0)} % erreicht – keine Netzladung nötig."
        return res

    eta_charge = math.sqrt(max(0.5, min(1.0, inp.efficiency)))
    grid_needed = need / eta_charge

    if inp.mode == "limit":
        threshold = float(inp.price_limit)
        why = f"unter der Preisgrenze von {de(threshold, 1)} ct/kWh"
    else:
        ref = quantile([s.price for s in future], 0.75)
        res.reference_price = round(ref, 2)
        threshold = ref * inp.efficiency - inp.min_spread
        why = (f"mindestens {de(inp.min_spread, 1)} ct/kWh unter dem Niveau der teuren Stunden "
               f"({de(ref, 1)} ct/kWh, Wirkungsgrad eingerechnet)")
    res.threshold = round(threshold, 2)

    if inp.mode == "limit":
        ok = [s for s in future if s.price <= threshold]
    else:
        # Lohnt sich nur gegenüber den Stunden, die danach kommen (die der Speicher ersetzt)
        ok = []
        per_slot: dict[datetime, float] = {}
        for s in future:
            later = [x.price for x in future if x.start > s.start]
            if len(later) < 4:
                continue
            thr = quantile(later, 0.75) * inp.efficiency - inp.min_spread
            per_slot[s.start] = thr
            if s.price <= thr:
                ok.append(s)
    candidates = sorted(ok, key=lambda s: (s.price, s.start))
    if not candidates:
        res.status = "waiting"
        res.message = f"Kein Preisintervall liegt {why}. Es wird nicht aus dem Netz geladen."
        return res

    chosen: list[PriceSlot] = []
    energy = cost = 0.0
    for s in candidates:
        if energy >= grid_needed - 1e-9:
            break
        e = min(inp.charge_kw * _slot_hours(s, now), grid_needed - energy)
        chosen.append(s)
        energy += e
        cost += e * s.price / 100.0

    res.selected = sorted(chosen, key=lambda s: s.start)
    if inp.mode == "auto" and chosen:
        # angezeigte Schwelle = höchste Schwelle der gewählten Intervalle
        res.threshold = round(max(per_slot[s.start] for s in chosen), 2)
    res.grid_kwh = round(energy, 2)
    res.est_cost_eur = round(cost, 2)
    res.avg_price = round(cost / energy * 100.0, 2) if energy > 0 else None

    for a, b in merge_blocks(res.selected):
        if a <= now < b and res.current_block is None:
            res.current_block = (a, b)
        elif a > now and res.next_block is None:
            res.next_block = (a, b)

    short = energy < grid_needed - 0.05
    if res.current_block:
        res.status = "charging"
        res.message = f"Lädt aus dem Netz bis {res.current_block[1]:%H:%M} Uhr ({why})."
    else:
        res.status = "planned"
        a, b = res.next_block
        res.message = f"Nächste Netzladung {a:%H:%M}–{b:%H:%M} Uhr ({why})."
    if short:
        res.message += (f" Die günstigen Intervalle decken nur {de(energy, 1)} von "
                        f"{de(grid_needed, 1)} kWh.")
    return res


def write_window(block: tuple[datetime, datetime], now: datetime) -> tuple[str, str]:
    """Ladefenster für den Wechselrichter (hh:mm, innerhalb des heutigen Tages).

    Der Wechselrichter kennt nur Uhrzeiten; ein Block über Mitternacht wird bis
    23:59 geschrieben und nach Mitternacht neu gesetzt.
    """
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)
    a = max(block[0], day_start)
    b = min(block[1], day_end)
    end = "23:59" if b >= day_end else f"{b:%H:%M}"
    return f"{a:%H:%M}", end
