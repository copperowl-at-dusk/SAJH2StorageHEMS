"""Lernmodell Tagesbilanz (Teil 2a, reine Logik).

Grundlage sind Stundenwerte aus der Langzeitstatistik von Home Assistant:
PV-Erzeugung, Netzbezug, Einspeisung, Batterieladung und -entladung (kWh je
Stunde) sowie der höchste Ladezustand der Stunde.

Je Tag D:
- Tag (PV aktiv): Stunden mit PV-Erzeugung ≥ PV_HOUR_KWH
- Solarüberschuss: Einspeisung + Batterieladung in den PV-Stunden
  (Netzladung in der Nacht zählt damit nicht mit)
- Nachtbedarf: Hausverbrauch vom Ende der PV-Erzeugung an D bis zu ihrem
  Beginn an D+1; Hausverbrauch = PV + Bezug + Entladung − Einspeisung − Ladung
- Speicher voll: erste PV-Stunde mit Ladezustand ≥ FULL_SOC (Netzladung nachts zählt nicht)
- Verhältnis = Überschuss ÷ Nachtbedarf → Tagestyp

Abwesenheiten (Kalender) werden getrennt ausgewertet: Ein Tag gilt als
abwesend, wenn ein Termin mindestens die Hälfte seiner Nacht (sonst des Tages)
abdeckt. Die normalen Mittel nutzen nur Tage mit Anwesenheit.

Gleitende Mittel über die letzten Tage folgen den Jahreszeiten von selbst;
einzelne Stunden werden nicht vorhergesagt.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from typing import Any, Optional

PV_HOUR_KWH = 0.05      # Stunde zählt als PV-Stunde
MAX_KWH_PER_HOUR = 20.0  # mehr ist ein Zählersprung (Fehllesung), kein Energiefluss
FULL_SOC = 98.0
WINDOW = 7              # Tage für gleitende Mittel
KEEP = 28               # Tage, die gezeigt werden

TYPES = ("surplus", "tight", "deficit", "dark")


@dataclass
class Hour:
    start: datetime
    pv: float = 0.0
    imp: float = 0.0
    exp: float = 0.0
    chg: float = 0.0
    dis: float = 0.0
    soc_max: Optional[float] = None
    has_energy: bool = False   # mindestens ein Energiewert vorhanden
    bad: bool = False          # unplausibler Wert (Zählersprung) → Tag verwerfen

    @property
    def load(self) -> float:
        return max(0.0, self.pv + self.imp + self.dis - self.exp - self.chg)

    @property
    def solar_surplus(self) -> float:
        """Einspeisung + Batterieladung ohne den Anteil aus dem Netz."""
        return self.exp + max(0.0, self.chg - self.imp)


@dataclass
class DayBalance:
    day: str
    pv_kwh: float
    load_kwh: float
    surplus_kwh: float
    night_kwh: Optional[float]
    night_hours: Optional[float]
    pv_start: Optional[str]
    pv_end: Optional[str]
    full_time: Optional[str]
    ratio: Optional[float]
    type: Optional[str]
    absent: bool = False

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def classify(ratio: Optional[float], surplus: float, night: Optional[float]) -> Optional[str]:
    if ratio is None or not night:
        return None
    if surplus < 0.2 * night:
        return "dark"        # Dunkelflaute: kaum Überschuss
    if ratio >= 1.5:
        return "surplus"     # deutlich mehr Überschuss als Nachtbedarf → Verschiebung möglich
    if ratio >= 1.0:
        return "tight"
    return "deficit"


def _pv_window(hours: list[Hour]) -> tuple[Optional[datetime], Optional[datetime]]:
    pv = [h for h in hours if h.pv >= PV_HOUR_KWH]
    if not pv:
        return None, None
    return pv[0].start, pv[-1].start + timedelta(hours=1)


def _covered(a: datetime, b: datetime, absences: list[tuple[datetime, datetime]]) -> float:
    """Anteil des Zeitraums a–b, der von Abwesenheiten abgedeckt ist (0…1)."""
    total = b.timestamp() - a.timestamp()
    if total <= 0:
        return 0.0
    cov = 0.0
    for s, e in absences:
        cov += max(0.0, min(e.timestamp(), b.timestamp()) - max(s.timestamp(), a.timestamp()))
    return min(1.0, cov / total)


def daily_balances(hours: list[Hour], today: date,
                   absences: Optional[list[tuple[datetime, datetime]]] = None) -> list[DayBalance]:
    """Tagesbilanzen bis gestern (heute ist noch nicht abgeschlossen)."""
    absences = absences or []
    by_day: dict[date, list[Hour]] = {}
    for h in sorted(hours, key=lambda x: x.start):
        by_day.setdefault(h.start.date(), []).append(h)
    days = sorted(d for d in by_day if d < today)
    out: list[DayBalance] = []
    for d in days:
        hs = by_day[d]
        if sum(1 for h in hs if h.has_energy) < 20 or any(h.bad for h in hs):
            continue         # lückenhafter oder gestörter Tag
        a, b = _pv_window(hs)
        pv = sum(h.pv for h in hs)
        load = sum(h.load for h in hs)
        surplus = sum(h.solar_surplus for h in hs if a and a <= h.start < b) if a else 0.0
        night = night_h = None
        nxt = by_day.get(d + timedelta(days=1), [])
        a2, _ = _pv_window(nxt)
        if b and a2:
            span = [h for h in hs + nxt if b <= h.start < a2]
            hours_real = (a2.timestamp() - b.timestamp()) / 3600   # Zeitumstellung beachten
            if len(span) >= 0.8 * hours_real and not any(h.bad for h in span):
                night = sum(h.load for h in span)
                night_h = hours_real
        # nur in den PV-Stunden: voll durch Netzladung in der Nacht zählt nicht
        full = next((h.start for h in hs if a and a <= h.start < b
                     and h.soc_max is not None and h.soc_max >= FULL_SOC), None)
        ratio = round(surplus / night, 2) if night else None
        if b and a2:
            absent = _covered(b, a2, absences) >= 0.5
        else:
            day0 = hs[0].start.replace(hour=0, minute=0, second=0, microsecond=0)
            absent = _covered(day0, day0 + timedelta(days=1), absences) >= 0.5
        out.append(DayBalance(
            day=d.isoformat(), pv_kwh=round(pv, 2), load_kwh=round(load, 2), surplus_kwh=round(surplus, 2),
            night_kwh=round(night, 2) if night is not None else None,
            night_hours=round(night_h, 1) if night_h is not None else None,
            pv_start=f"{a:%H:%M}" if a else None, pv_end=f"{b:%H:%M}" if b else None,
            full_time=f"{full:%H:%M}" if full else None,
            ratio=ratio, type=classify(ratio, surplus, night), absent=absent,
        ))
    return out[-KEEP:]


def _mean(vals: list[float]) -> Optional[float]:
    vals = [v for v in vals if v is not None]
    return round(sum(vals) / len(vals), 2) if vals else None


def summary(days: list[DayBalance], window: int = WINDOW) -> dict[str, Any]:
    home = [d for d in days if not d.absent]
    away = [d for d in days if d.absent]
    recent = home[-window:]
    nights = [d for d in recent if d.night_kwh is not None and d.night_hours]
    night = _mean([d.night_kwh for d in nights])
    surplus = _mean([d.surplus_kwh for d in recent])
    per_hour = _mean([d.night_kwh / d.night_hours for d in nights])
    full_minutes = [int(d.full_time[:2]) * 60 + int(d.full_time[3:]) for d in recent if d.full_time]
    full_mean = None
    if full_minutes:
        m = round(sum(full_minutes) / len(full_minutes))
        full_mean = f"{m // 60:02d}:{m % 60:02d}"
    ratio = round(surplus / night, 2) if night and surplus is not None else None
    return {
        "learned_days": len(days),
        "window_days": len(recent),
        "night_kwh": night,
        "night_hours": _mean([d.night_hours for d in nights]),
        "night_kw": per_hour,
        "need_12h_kwh": round(per_hour * 12, 2) if per_hour else None,
        "surplus_kwh": surplus,
        "load_kwh": _mean([d.load_kwh for d in recent]),
        "pv_kwh": _mean([d.pv_kwh for d in recent]),
        "ratio": ratio,
        "type": classify(ratio, surplus or 0.0, night) if len(recent) >= 3 else "learning",
        "full_days": len(full_minutes),
        "full_time_mean": full_mean,
        "absent_days": len(away),
        "absent_night_kwh": _mean([d.night_kwh for d in away[-window:] if d.night_kwh is not None]),
        "absent_night_kw": _mean([d.night_kwh / d.night_hours for d in away[-window:]
                                  if d.night_kwh is not None and d.night_hours]),
    }


def stored_days_valid(days: list[DayBalance], today: date) -> bool:
    """Plausibility check of restored days; False means: drop them and learn again.

    Checks: finished days only (before today), no duplicates, ascending order,
    energies within physical limits, "HH:MM" times and known day types.
    """
    seen: set[str] = set()
    previous = ""
    for d in days:
        try:
            day = date.fromisoformat(d.day)
        except (TypeError, ValueError):
            return False
        # Only finished days, each once, in ascending order.
        if day >= today or d.day in seen or d.day < previous:
            return False
        seen.add(d.day)
        previous = d.day
        # A home system cannot move more than MAX_KWH_PER_HOUR in every hour of a day.
        for value in (d.pv_kwh, d.load_kwh, d.surplus_kwh, d.night_kwh):
            if value is not None and not 0 <= float(value) <= 24 * MAX_KWH_PER_HOUR:
                return False
        for text in (d.pv_start, d.pv_end, d.full_time):
            if text is not None and not (len(text) == 5 and text[2] == ":" and text[:2].isdigit() and text[3:].isdigit()):
                return False
        if d.type is not None and d.type not in TYPES:
            return False
    return True
