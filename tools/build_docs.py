"""Build the user guide: diagrams (SVG, three languages) and the help pages served in Home Assistant.

Sources: ``docs/guide/user-guide.<lang>.md`` (de, en, zh-Hans). Outputs:

- ``docs/images/diagram-blocks.<lang>.svg``, ``docs/images/diagram-flow.<lang>.svg`` (also used on GitHub),
- ``custom_components/ampere_modbus/www/help/<lang>.html`` plus the diagrams and ``index.html``
  (picks the viewer's language), served by the integration under ``/ampere_modbus/help/``.

Own small Markdown converter (headings, paragraphs, lists, tables, code, emphasis, links,
images) – no third-party libraries. Run: ``python3 tools/build_docs.py``.
"""

from __future__ import annotations

import html
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from house_svg import house_svg  # noqa: E402  (tools/ is not a package)

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs" / "guide"
IMAGES = ROOT / "docs" / "images"
HELP = ROOT / "custom_components" / "ampere_modbus" / "www" / "help"
LANGS = ("de", "en", "zh-Hans", "nl")

# ------------------------------------------------------------------ diagrams
# Colours: inputs blue, own logic orange, inverter green, outputs grey (readable on white and dark).
C_IN, C_LOGIC, C_INV, C_OUT, C_LINE = "#1e6fd9", "#c25e00", "#1b7f3a", "#5a5f66", "#444a52"

L = {  # labels per language
    "de": {
        "c_in": "Eingangsgrößen", "c_learn": "Lernen und Prognose", "c_dec": "Entscheiden", "c_out": "Ausgangsgrößen",
        "f_wx": "Wetterdienste|Einstrahlung W/m², PV kW", "f_ext": "Externes Modell|pv_kw kW, Dunkelflaute 0…1",
        "f_rec": "Langzeitstatistik|PV, Haus, Batterie, Netz kWh/h", "f_cal": "Kalender|Abwesenheit, Mehrbedarfe",
        "f_tib": "Tibber|Preis je Intervall ct/kWh", "f_live": "Wechselrichter live|SOC %, Leistungen kW, Grenzen %",
        "f_sol": "Solarprognose|P10 … P90 je 15 min (kW)", "f_fi": "Prognose-Schnittstelle|pv_kw, Dunkelflaute",
        "f_bal": "Tagesbilanz|Profil, Tagestyp, Nachtbedarf",
        "f_gc": "Netzladen|Preis, Reserve füllen, Halten", "f_sh": "Solarverschiebung|Bremse, Freigabezeit",
        "f_res": "Backup-Reserve|Bedarf 12 h, manuell",
        "f_o1": "Ladefenster 7|0x3604 · 0x3647 · 0x365F", "f_o2": "Ladeleistungsgrenze|0x364D (%)",
        "f_o3": "Entladegrenze netzparallel|0x3644 (%)", "f_o4": "Sensoren · Karten|Aktivitätsprotokoll",
        "t_blocks": "Blockschaltbild: Was mit wem spricht",
        "t_flow": "Architektur: Eingangsgrößen → Verarbeitung → Ausgangsgrößen",
        "inv": "Wechselrichter + Batterie|SAJ H2 + B2", "modbus": "Modbus TCP|Port 502, Unit 2",
        "hub": "Hub|Lesen · Schreiben · Schutzregeln", "tibber": "Tibber|Strompreise", "rec": "Recorder|Langzeitstatistik",
        "cal": "Kalender|Abwesenheit, Mehrbedarfe", "wx": "Open-Meteo · Forecast.Solar|Solcast · Satellit", "ext": "Externes Modell|set_forecast",
        "gc": "Netzladen", "sh": "Solarverschiebung", "bal": "Tagesbilanz", "res": "Backup-Reserve", "sol": "Solarprognose",
        "act": "Aktivitätsprotokoll", "ui": "Karten · Sensoren|Dashboard",
        "i1": "Preise je Intervall (ct/kWh)", "i2": "PV, Haus, Batterie, Netz (kWh/h)", "i3": "Termine (Abwesenheit)",
        "i4": "Einstrahlung, Leistung (W/m², kW)", "i5": "pv_kw, Dunkelflaute (0…1)", "i6": "Ladezustand, Grenzen, Leistungen",
        "p1": "Solarprognose|P10 · P25 · P50 · P90", "p2": "Tagesbilanz|Profil je Stunde, Tagestyp", "p3": "Netzladen|Plan, Schwellen",
        "p4": "Solarverschiebung|Bremse, Freigabe", "p5": "Backup-Reserve|Vorschau, manuell",
        "o1": "Ladefenster 7|0x3604 · 0x3647 · 0x365F", "o2": "Ladeleistungsgrenze|0x364D", "o3": "Entladegrenze netzparallel|0x3644",
        "o4": "Sensoren, Karten,|Aktivitätsprotokoll",
        "s_title": "Solarprognose: Signalfluss", "s_om": "Open-Meteo ICON|Einstrahlung, 48 h", "s_fs": "Forecast.Solar|PV-Leistung",
        "s_sc": "Solcast (optional)|PV-Leistung", "s_meas": "PV-Messung (WR)|Energie je 15 min", "s_sat": "Satellit|gemessene Einstrahlung",
        "s_plant": "Anlagenmodell|Einstrahlung → kW", "s_weight": "Gewichtung|× Faktor a, Gewicht 1/σ²", "s_stat": "Fehlerstatistik|je Quelle und Vorlauf",
        "s_kal": "Kalman-Filter|kWp, Drift, Verschattung", "s_meta": "Metaprognose|P10 … P90, 15 min", "s_out": "Steuerung|Netzladen, Reserve, Verschiebung",
        "s_legend": "blau = Quellen · orange = Prognoseweg · grün = Lernweg (stellt Gewichte und Anlagenmodell nach) · grau = Verbraucher",
        "legend": "blau = Eingänge · orange = eigene Logik · grün = Wechselrichter · grau = Ausgänge",
    },
    "en": {
        "c_in": "Inputs", "c_learn": "Learning and forecast", "c_dec": "Decisions", "c_out": "Outputs",
        "f_wx": "Weather services|irradiance W/m², PV kW", "f_ext": "External model|pv_kw kW, dark doldrums 0…1",
        "f_rec": "Long-term statistics|PV, house, battery, grid kWh/h", "f_cal": "Calendars|absence, higher demand",
        "f_tib": "Tibber|price per interval ct/kWh", "f_live": "Inverter live|SOC %, power kW, limits %",
        "f_sol": "Solar forecast|P10 … P90 per 15 min (kW)", "f_fi": "Forecast interface|pv_kw, dark doldrums",
        "f_bal": "Daily balance|profile, day type, night need",
        "f_gc": "Grid charging|price, fill reserve, hold", "f_sh": "Solar shift|brake, release time",
        "f_res": "Backup reserve|need 12 h, manual",
        "f_o1": "Charge window 7|0x3604 · 0x3647 · 0x365F", "f_o2": "Charge power limit|0x364D (%)",
        "f_o3": "On-grid discharge limit|0x3644 (%)", "f_o4": "Sensors · cards|activity log",
        "t_blocks": "Block diagram: who talks to whom",
        "t_flow": "Architecture: inputs → processing → outputs",
        "inv": "Inverter + battery|SAJ H2 + B2", "modbus": "Modbus TCP|port 502, unit 2",
        "hub": "Hub|read · write · protective rules", "tibber": "Tibber|electricity prices", "rec": "Recorder|long-term statistics",
        "cal": "Calendars|absence, higher demand", "wx": "Open-Meteo · Forecast.Solar|Solcast · satellite", "ext": "External model|set_forecast",
        "gc": "Grid charging", "sh": "Solar shift", "bal": "Daily balance", "res": "Backup reserve", "sol": "Solar forecast",
        "act": "Activity log", "ui": "Cards · sensors|dashboard",
        "i1": "price per interval (ct/kWh)", "i2": "PV, house, battery, grid (kWh/h)", "i3": "events (absence)",
        "i4": "irradiance, power (W/m², kW)", "i5": "pv_kw, dark doldrums (0…1)", "i6": "state of charge, limits, power",
        "p1": "Solar forecast|P10 · P25 · P50 · P90", "p2": "Daily balance|hourly profile, day type", "p3": "Grid charging|plan, thresholds",
        "p4": "Solar shift|brake, release", "p5": "Backup reserve|preview, manual",
        "o1": "Charge window 7|0x3604 · 0x3647 · 0x365F", "o2": "Charge power limit|0x364D", "o3": "On-grid discharge limit|0x3644",
        "o4": "Sensors, cards,|activity log",
        "s_title": "Solar forecast: signal flow", "s_om": "Open-Meteo ICON|irradiance, 48 h", "s_fs": "Forecast.Solar|PV power",
        "s_sc": "Solcast (optional)|PV power", "s_meas": "PV measurement (inverter)|energy per 15 min", "s_sat": "Satellite|measured irradiance",
        "s_plant": "Plant model|irradiance → kW", "s_weight": "Weighting|× factor a, weight 1/σ²", "s_stat": "Error statistics|per source and lead",
        "s_kal": "Kalman filter|kWp, drift, shading", "s_meta": "Meta forecast|P10 … P90, 15 min", "s_out": "Control|grid charging, reserve, shift",
        "s_legend": "blue = sources · orange = forecast path · green = learning path (adjusts weights and plant model) · grey = users",
        "legend": "blue = inputs · orange = own logic · green = inverter · grey = outputs",
    },
    "nl": {
        "c_in": "Invoer", "c_learn": "Leren en prognose", "c_dec": "Beslissingen", "c_out": "Uitvoer",
        "f_wx": "Weerdiensten|instraling W/m², PV kW", "f_ext": "Extern model|pv_kw kW, donkere windstilte 0…1",
        "f_rec": "Langetermijnstatistieken|PV, huis, batterij, net kWh/u", "f_cal": "Agenda's|afwezigheid, extra verbruik",
        "f_tib": "Tibber|prijs per interval ct/kWh", "f_live": "Omvormer live|SOC %, vermogen kW, grenzen %",
        "f_sol": "Zonneprognose|P10 … P90 per 15 min (kW)", "f_fi": "Prognose-interface|pv_kw, donkere windstilte",
        "f_bal": "Dagbalans|profiel, dagtype, nachtverbruik",
        "f_gc": "Laden uit het net|prijs, reserve vullen, vasthouden", "f_sh": "Zonneverschuiving|rem, vrijgavetijd",
        "f_res": "Back-upreserve|behoefte 12 u, handmatig",
        "f_o1": "Laadvenster 7|0x3604 · 0x3647 · 0x365F", "f_o2": "Grens laadvermogen|0x364D (%)",
        "f_o3": "Ontlaadgrens net|0x3644 (%)", "f_o4": "Sensoren · kaarten|activiteitenlogboek",
        "t_blocks": "Blokschema: wie praat met wie",
        "t_flow": "Architectuur: invoer → verwerking → uitvoer",
        "inv": "Omvormer + batterij|SAJ H2 + B2", "modbus": "Modbus TCP|poort 502, unit 2",
        "hub": "Hub|lezen · schrijven · beveiligingsregels", "tibber": "Tibber|stroomprijzen", "rec": "Recorder|langetermijnstatistieken",
        "cal": "Agenda's|afwezigheid, extra verbruik", "wx": "Open-Meteo · Forecast.Solar|Solcast · satelliet", "ext": "Extern model|set_forecast",
        "gc": "Laden uit het net", "sh": "Zonneverschuiving", "bal": "Dagbalans", "res": "Back-upreserve", "sol": "Zonneprognose",
        "act": "Activiteitenlogboek", "ui": "Kaarten · sensoren|dashboard",
        "i1": "prijs per interval (ct/kWh)", "i2": "PV, huis, batterij, net (kWh/u)", "i3": "afspraken (afwezigheid)",
        "i4": "instraling, vermogen (W/m², kW)", "i5": "pv_kw, donkere windstilte (0…1)", "i6": "laadniveau, grenzen, vermogen",
        "p1": "Zonneprognose|P10 · P25 · P50 · P90", "p2": "Dagbalans|uurprofiel, dagtype", "p3": "Laden uit het net|plan, drempels",
        "p4": "Zonneverschuiving|rem, vrijgave", "p5": "Back-upreserve|voorbeeld, handmatig",
        "o1": "Laadvenster 7|0x3604 · 0x3647 · 0x365F", "o2": "Grens laadvermogen|0x364D", "o3": "Ontlaadgrens net|0x3644",
        "o4": "Sensoren, kaarten,|activiteitenlogboek",
        "s_title": "Zonneprognose: signaalstroom", "s_om": "Open-Meteo ICON|instraling, 48 u", "s_fs": "Forecast.Solar|PV-vermogen",
        "s_sc": "Solcast (optioneel)|PV-vermogen", "s_meas": "PV-meting (omvormer)|energie per 15 min", "s_sat": "Satelliet|gemeten instraling",
        "s_plant": "Installatiemodel|instraling → kW", "s_weight": "Weging|× factor a, gewicht 1/σ²", "s_stat": "Foutstatistiek|per bron en vooruitblik",
        "s_kal": "Kalmanfilter|kWp, drift, schaduw", "s_meta": "Metaprognose|P10 … P90, 15 min", "s_out": "Sturing|laden uit het net, reserve, verschuiving",
        "s_legend": "blauw = bronnen · oranje = prognosepad · groen = leerpad (past gewichten en installatiemodel aan) · grijs = gebruikers",
        "legend": "blauw = invoer · oranje = eigen logica · groen = omvormer · grijs = uitvoer",
    },
    "zh-Hans": {
        "c_in": "输入量", "c_learn": "学习与预测", "c_dec": "决策", "c_out": "输出量",
        "f_wx": "气象服务|辐照度 W/m²，光伏 kW", "f_ext": "外部模型|pv_kw kW，无风无光 0…1",
        "f_rec": "长期统计|光伏、家庭、电池、电网 kWh/h", "f_cal": "日历|外出、高用电",
        "f_tib": "Tibber|各时段电价 ct/kWh", "f_live": "逆变器实时|SOC %，功率 kW，限值 %",
        "f_sol": "光伏预测|每 15 分钟 P10 … P90（kW）", "f_fi": "预测接口|pv_kw，无风无光",
        "f_bal": "每日平衡|每小时曲线、日类型、夜间需求",
        "f_gc": "电网充电|电价、补足备用电量、保持", "f_sh": "光伏充电延后|限制、放开时间",
        "f_res": "备用电量|12 小时需求、手动",
        "f_o1": "充电时段 7|0x3604 · 0x3647 · 0x365F", "f_o2": "充电功率上限|0x364D（%）",
        "f_o3": "并网放电下限|0x3644（%）", "f_o4": "传感器 · 卡片|活动日志",
        "t_blocks": "系统框图：谁与谁通信",
        "t_flow": "架构：输入量 → 处理 → 输出量",
        "inv": "逆变器 + 电池|SAJ H2 + B2", "modbus": "Modbus TCP|端口 502，从站 2",
        "hub": "Hub|读取 · 写入 · 保护规则", "tibber": "Tibber|电价", "rec": "Recorder|长期统计",
        "cal": "日历|外出、高用电", "wx": "Open-Meteo · Forecast.Solar|Solcast · 卫星", "ext": "外部模型|set_forecast",
        "gc": "电网充电", "sh": "光伏充电延后", "bal": "每日平衡", "res": "备用电量", "sol": "光伏预测",
        "act": "活动日志", "ui": "卡片 · 传感器|仪表板",
        "i1": "各时段电价（ct/kWh）", "i2": "光伏、家庭、电池、电网（kWh/h）", "i3": "日程（外出）",
        "i4": "辐照度、功率（W/m²，kW）", "i5": "pv_kw、无风无光（0…1）", "i6": "荷电状态、限值、功率",
        "p1": "光伏预测|P10 · P25 · P50 · P90", "p2": "每日平衡|每小时曲线、日类型", "p3": "电网充电|计划、阈值",
        "p4": "光伏充电延后|限制、放开", "p5": "备用电量|预览、手动",
        "o1": "充电时段 7|0x3604 · 0x3647 · 0x365F", "o2": "充电功率上限|0x364D", "o3": "并网放电下限|0x3644",
        "o4": "传感器、卡片、|活动日志",
        "s_title": "光伏预测：信号流", "s_om": "Open-Meteo ICON|辐照度，48 小时", "s_fs": "Forecast.Solar|光伏功率",
        "s_sc": "Solcast（可选）|光伏功率", "s_meas": "光伏实测（逆变器）|每 15 分钟电量", "s_sat": "卫星|实测辐照度",
        "s_plant": "电站模型|辐照度 → kW", "s_weight": "加权|× 系数 a，权重 1/σ²", "s_stat": "误差统计|按数据源和提前量",
        "s_kal": "卡尔曼滤波|kWp、漂移、遮挡", "s_meta": "综合预测|P10 … P90，15 分钟", "s_out": "控制|电网充电、备用、延后",
        "s_legend": "蓝 = 数据源 · 橙 = 预测路径 · 绿 = 学习路径（调整权重和电站模型） · 灰 = 使用方",
        "legend": "蓝 = 输入 · 橙 = 自有逻辑 · 绿 = 逆变器 · 灰 = 输出",
    },
}


HOP = 5          # radius of the small arc where an arrow line crosses another one
BOXES: list[tuple[float, float, float, float]] = []   # boxes of the diagram being drawn (x, y, w, h)


def _box(x, y, w, h, text, colour, fill="#ffffff"):
    """Rounded box with one or two text lines ('|' splits); remembered for the routing check."""
    BOXES.append((x, y, w, h))
    lines = text.split("|")
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{colour}" stroke-width="2"/>']
    cy = y + h / 2 - (len(lines) - 1) * 9
    for i, line in enumerate(lines):
        weight = "600" if i == 0 else "400"
        size = 15 if i == 0 else 12.5
        out.append(f'<text x="{x + w / 2}" y="{cy + i * 19 + 5}" text-anchor="middle" font-size="{size}" '
                   f'font-weight="{weight}" fill="#1d1f22">{html.escape(line)}</text>')
    return "".join(out)


def _segments(points):
    """Consecutive point pairs of a polyline."""
    return list(zip(points, points[1:]))


def _check_route(points):
    """Fail the build if a line runs through a box (only its first and last point may touch one)."""
    total = len(points) - 1
    for n, ((x1, y1), (x2, y2)) in enumerate(_segments(points)):
        steps = int(max(abs(x2 - x1), abs(y2 - y1)) // 2) or 1
        for k in range(steps + 1):
            # Skip the very ends of the whole line: they sit on the box border on purpose.
            if (n == 0 and k < 2) or (n == total - 1 and k > steps - 2):
                continue
            px, py = x1 + (x2 - x1) * k / steps, y1 + (y2 - y1) * k / steps
            for bx, by, bw, bh in BOXES:
                if bx + 1 < px < bx + bw - 1 and by + 1 < py < by + bh - 1:
                    raise SystemExit(f"diagram line {points} runs through box {(bx, by, bw, bh)}")


def _edges(edges):
    """Draw orthogonal arrow lines; where a horizontal part crosses a vertical part of another
    line, the horizontal one jumps over it with a small arc, so each line can be followed.

    Each edge: (points, both) – points of the polyline, ``both`` adds an arrow head at the start.
    """
    verticals = []   # (edge index, x, y_low, y_high)
    for i, (pts, _both) in enumerate(edges):
        _check_route(pts)
        for (x1, y1), (x2, y2) in _segments(pts):
            if x1 == x2 and y1 != y2:
                verticals.append((i, x1, min(y1, y2), max(y1, y2)))
    out = []
    for i, (pts, both) in enumerate(edges):
        d = f"M{pts[0][0]},{pts[0][1]}"
        for (x1, y1), (x2, y2) in _segments(pts):
            if y1 == y2 and x1 != x2:
                # Crossings strictly inside this horizontal part, in drawing direction.
                sign = 1 if x2 > x1 else -1
                hops = sorted((vx for j, vx, lo, hi in verticals
                               if j != i and lo < y1 < hi and min(x1, x2) + HOP < vx < max(x1, x2) - HOP),
                              key=lambda vx: sign * vx)
                for vx in hops:
                    sweep = 1 if sign > 0 else 0
                    d += f" L{vx - sign * HOP},{y1} A{HOP},{HOP} 0 0 {sweep} {vx + sign * HOP},{y1}"
            d += f" L{x2},{y2}"
        m = 'marker-end="url(#a)"' + (' marker-start="url(#a)"' if both else "")
        out.append(f'<path d="{d}" fill="none" stroke="{C_LINE}" stroke-width="1.6" stroke-linejoin="round" {m}/>')
    return "".join(out)


def _dot(x, y):
    """Junction point of lines that join a common bus."""
    return f'<circle cx="{x}" cy="{y}" r="3.2" fill="{C_LINE}"/>'


def _svg(w, h, title, body, legend):
    """Complete SVG with white background, arrow marker, title and legend."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{html.escape(title)}" font-family="Roboto, Arial, Noto Sans SC, sans-serif">'
            f'<title>{html.escape(title)}</title>'
            '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" fill="{C_LINE}"/></marker></defs>'
            f'<rect width="{w}" height="{h}" fill="#ffffff"/>'
            f'<text x="24" y="34" font-size="19" font-weight="700" fill="#1d1f22">{html.escape(title)}</text>'
            f'{body}<text x="24" y="{h - 16}" font-size="12" fill="#3b4047">{html.escape(legend)}</text></svg>')


def diagram_blocks(t: dict) -> str:
    """Block diagram: external systems, functions on a common bus to the hub, inverter, user interface."""
    BOXES.clear()
    b = []
    # Left column: inputs.
    for k, y in (("tibber", 70), ("rec", 160), ("cal", 250), ("wx", 340), ("ext", 430)):
        b.append(_box(24, y, 200, 62, t[k], C_IN, "#eef4fd"))
    # Middle: functions.
    fn = [("gc", 70), ("sh", 140), ("bal", 210), ("res", 280), ("sol", 350), ("act", 420)]
    for k, y in fn:
        b.append(_box(330, y, 190, 48, t[k], C_LOGIC, "#fdf1e6"))
    # Right: user interface, hub, Modbus, inverter.
    b.append(_box(620, 70, 200, 62, t["ui"], C_OUT, "#f1f2f4"))
    b.append(_box(620, 180, 200, 70, t["hub"], C_LOGIC, "#fdf1e6"))
    b.append(_box(620, 300, 200, 62, t["modbus"], C_INV, "#eaf6ee"))
    b.append(_box(620, 410, 200, 70, t["inv"], C_INV, "#eaf6ee"))
    bus = 570
    edges = [
        # Inputs → functions (straight where the boxes overlap, else through a lane).
        ([(224, 94), (330, 94)], False),                          # Tibber → grid charging
        ([(224, 216), (330, 216)], False),                        # recorder → daily balance
        ([(224, 280), (280, 280), (280, 246), (330, 246)], False),  # calendars → daily balance
        ([(224, 366), (330, 366)], False),                        # weather → solar forecast
        ([(224, 461), (280, 461), (280, 386), (330, 386)], False),  # external model → solar forecast
        # Hub ↔ bus, hub → interface, hub ↔ Modbus ↔ inverter.
        ([(bus, 215), (620, 215)], False),
        ([(720, 180), (720, 132)], False),
        ([(720, 250), (720, 300)], True),
        ([(720, 362), (720, 410)], True),
    ]
    # Every function talks to the hub over one common bus.
    for _k, y in fn:
        edges.append(([(bus, y + 24), (520, y + 24)], False))
    b.append(f'<line x1="{bus}" y1="{fn[0][1] + 24}" x2="{bus}" y2="{fn[-1][1] + 24}" stroke="{C_LINE}" stroke-width="1.6"/>')
    b.append(_edges(edges))
    b.extend(_dot(bus, y + 24) for _k, y in fn[1:-1])
    b.append(_dot(bus, 215))
    return _svg(850, 540, t["t_blocks"], "".join(b), t["legend"])


def diagram_flow(t: dict) -> str:
    """Architecture: input quantities → learning and forecast → decisions → output quantities.

    Lines run in lanes between the columns and through the free bands between the boxes;
    crossings get a small arc.
    """
    BOXES.clear()
    b = []
    col = {"in": 24, "learn": 360, "dec": 680, "out": 1010}
    W = {"in": 230, "learn": 220, "dec": 220, "out": 250}
    for k, txt in (("in", t["c_in"]), ("learn", t["c_learn"]), ("dec", t["c_dec"]), ("out", t["c_out"])):
        b.append(f'<text x="{col[k] + W[k] / 2}" y="70" text-anchor="middle" font-size="13" font-weight="600" fill="#3b4047">{html.escape(txt)}</text>')
    for k, y in {"wx": 90, "ext": 170, "rec": 250, "cal": 330, "tib": 410, "live": 490}.items():
        b.append(_box(col["in"], y, W["in"], 62, t["f_" + k], C_IN, "#eef4fd"))
    for k, y in {"sol": 100, "fi": 210, "bal": 300}.items():
        b.append(_box(col["learn"], y, W["learn"], 70, t["f_" + k], C_LOGIC, "#fdf1e6"))
    for k, y in {"gc": 150, "sh": 300, "res": 450}.items():
        b.append(_box(col["dec"], y, W["dec"], 70, t["f_" + k], C_LOGIC, "#fdf1e6"))
    for k, y in {"o1": 150, "o2": 300, "o3": 450, "o4": 560}.items():
        b.append(_box(col["out"], y, W["out"], 62, t["f_" + k], C_OUT, "#f1f2f4"))
    xi, xl, xl2 = 254, 360, 580        # right edge of the inputs, left and right edge of the learning column
    xd, xd2, xo = 680, 900, 1010       # left and right edge of the decisions, left edge of the outputs
    edges = [
        # Inputs → learning.
        ([(xi, 125), (xl, 125)], False),                                    # weather → solar forecast
        ([(xi, 512), (274, 512), (274, 155), (xl, 155)], False),            # live PV → solar forecast
        ([(xi, 222), (xl, 222)], False),                                    # external model → forecast interface
        ([(470, 170), (470, 210)], False),                                  # solar forecast → forecast interface
        ([(xi, 306), (xl, 306)], False),                                    # statistics → daily balance
        ([(xi, 350), (xl, 350)], False),                                    # calendars → daily balance
        # Inputs → decisions, through the free bands of the learning column.
        ([(xi, 441), (294, 441), (294, 190), (xd, 190)], False),            # prices → grid charging
        ([(xi, 530), (314, 530), (314, 290), (645, 290), (645, 318), (xd, 318)], False),  # live → solar shift
        ([(xi, 500), (xd, 500)], False),                                    # live → reserve
        # Learning → decisions.
        ([(xl2, 230), (600, 230), (600, 168), (xd, 168)], False),           # pv_kw → grid charging
        ([(xl2, 315), (615, 315), (615, 212), (xd, 212)], False),           # profile → grid charging
        ([(xl2, 350), (xd, 350)], False),                                   # day type → solar shift
        ([(xl2, 255), (630, 255), (630, 470), (xd, 470)], False),           # dark doldrums → reserve
        ([(xl2, 362), (660, 362), (660, 485), (xd, 485)], False),           # night need → reserve
        # Decisions → outputs.
        ([(xd2, 181), (xo, 181)], False),
        ([(xd2, 331), (xo, 331)], False),
        ([(xd2, 481), (xo, 481)], False),
        ([(xd2, 205), (930, 205), (930, 575), (xo, 575)], False),           # all three → sensors and cards
        ([(xd2, 355), (950, 355), (950, 590), (xo, 590)], False),
        ([(xd2, 505), (970, 505), (970, 605), (xo, 605)], False),
    ]
    b.append(_edges(edges))
    return _svg(1290, 670, t["t_flow"], "".join(b), t["legend"])


# ------------------------------------------------------------------ markdown
def diagram_solar(t: dict) -> str:
    """Signal flow of the own solar forecast: forecast path (sources → weighting → meta forecast) and learning path."""
    BOXES.clear()
    b = []
    for k, y in (("s_om", 100), ("s_fs", 200), ("s_sc", 300)):
        b.append(_box(24, y, 210, 62, t[k], C_IN, "#eef4fd"))
    for k, y in (("s_meas", 430), ("s_sat", 530)):
        b.append(_box(24, y, 210, 62, t[k], C_IN, "#eef4fd"))
    b.append(_box(320, 100, 230, 62, t["s_plant"], C_LOGIC, "#fdf1e6"))
    b.append(_box(320, 200, 230, 162, t["s_weight"], C_LOGIC, "#fdf1e6"))
    b.append(_box(320, 430, 230, 62, t["s_stat"], C_INV, "#eaf6ee"))
    b.append(_box(320, 530, 230, 62, t["s_kal"], C_INV, "#eaf6ee"))
    b.append(_box(640, 250, 230, 62, t["s_meta"], C_LOGIC, "#fdf1e6"))
    b.append(_box(640, 100, 230, 62, t["s_out"], C_OUT, "#f1f2f4"))
    edges = [
        ([(234, 131), (320, 131)], False),                        # Open-Meteo → plant model
        ([(435, 162), (435, 200)], False),                        # plant model → weighting
        ([(234, 231), (320, 231)], False),                        # Forecast.Solar → weighting
        ([(234, 331), (320, 331)], False),                        # Solcast → weighting
        ([(550, 281), (640, 281)], False),                        # weighting → meta forecast
        ([(755, 250), (755, 162)], False),                        # meta forecast → control
        ([(234, 461), (320, 461)], False),                        # measurement → error statistics
        ([(234, 480), (277, 480), (277, 550), (320, 550)], False),  # measurement → Kalman filter
        ([(234, 570), (320, 570)], False),                        # satellite → Kalman filter
        ([(435, 430), (435, 362)], False),                        # error statistics → weighting
        ([(550, 561), (900, 561), (900, 72), (480, 72), (480, 100)], False),  # Kalman filter → plant model
    ]
    b.append(_edges(edges))
    return _svg(930, 640, t["s_title"], "".join(b), t["s_legend"])


def _inline(s: str) -> str:
    """Inline Markdown: code, images, links, bold, italic (escaped first)."""
    codes: list[str] = []

    def keep(m):
        codes.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    s = re.sub(r"`([^`]+)`", keep, s)
    s = html.escape(s, quote=False)
    # Attribute values are escaped again (quotes) and only safe targets are allowed.
    s = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)",
               lambda m: f'<img src="{_attr(_img(m.group(2)))}" alt="{_attr(m.group(1))}">', s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{_attr(_href(m.group(2)))}">{m.group(1)}</a>', s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*([^*\s][^*]*?)\*(?![\w*])", r"<i>\1</i>", s)
    return re.sub("\x00(\\d+)\x00", lambda m: codes[int(m.group(1))], s)


def _attr(value: str) -> str:
    """HTML attribute value: unescape the text escaping, then escape with quotes."""
    return html.escape(html.unescape(value), quote=True)


def _safe(target: str) -> str:
    """Only https links, in-page anchors and relative files of the guide; anything else becomes '#'."""
    t = html.unescape(target).strip()
    if t.startswith(("https://", "#")):
        return t
    if re.match(r"^[\w./-]+(\.html|\.svg|\.png|\.md)(#[\w-]*)?$", t) and ":" not in t:
        return t
    return "#"


def _img(src: str) -> str:
    """Images of the guide live next to the help page."""
    local = src.startswith(("../images/diagram-", "../images/system-house"))
    return _safe(src.rsplit("/", 1)[-1] if local else src)


def _href(href: str) -> str:
    """Guide links to other languages point to the help pages; repository links go to GitHub."""
    m = re.match(r"user-guide\.([\w-]+)\.md(#.*)?$", href)
    if m:
        return f"{m.group(1)}.html{m.group(2) or ''}"
    if href.startswith("../../"):
        return "https://github.com/copperowl-at-dusk/SAJH2StorageHEMS/blob/main/" + href[6:]
    return _safe(href)


def _list_html(items: list[list]) -> str:
    """Nested <ul>/<ol> from (indent, ordered, text) items in document order."""
    html: list[str] = []
    stack: list[tuple[int, str]] = []        # (indent, tag) of the open lists
    for indent, ordered, text in items:
        tag = "ol" if ordered else "ul"
        while stack and indent < stack[-1][0]:
            html.append(f"</li></{stack.pop()[1]}>")
        if not stack or indent > stack[-1][0]:
            html.append(f"<{tag}>")
            stack.append((indent, tag))
        else:
            html.append("</li>")
        html.append(f"<li>{_inline(text)}")
    while stack:
        html.append(f"</li></{stack.pop()[1]}>")
    return "".join(html)


def slug(text: str) -> str:
    """GitHub-style anchor of a heading."""
    s = re.sub(r"<[^>]+>", "", text).strip().lower()
    s = re.sub(r"[^\w\- ]", "", s, flags=re.UNICODE)
    return s.replace(" ", "-")


def markdown(md: str) -> str:
    """Convert the guide's Markdown subset to HTML."""
    out: list[str] = []
    lines = md.split("\n")
    i = 0
    inventory = False          # inside the generated list of log variables: rows get an id (#v-name)
    while i < len(lines):
        line = lines[i]
        if line.startswith("<!--"):
            # Comments mark generated parts; the inventory rows become link targets.
            if "log-variables:begin" in line:
                inventory = True
            elif "log-variables:end" in line:
                inventory = False
            i += 1
            continue
        if line.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append("<pre><code>" + html.escape("\n".join(lines[i + 1:j])) + "</code></pre>")
            i = j + 1
            continue
        m = re.match(r"^(#{1,4}) (.*)$", line)
        if m:
            n, text = len(m.group(1)), m.group(2)
            # Numbered headings also get a language-independent id ("4.1 …" → "s4-1") for the card buttons.
            num = re.match(r"^(\d+(?:\.\d+)*)\.? ", text)
            extra = f'<a id="s{num.group(1).replace(".", "-")}"></a>' if num else ""
            out.append(f'{extra}<h{n} id="{slug(text)}">{_inline(text)}</h{n}>')
            i += 1
            continue
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            head, body = rows[0], [r for r in rows[2:]]
            t = "<div class=tw><table><thead><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in head) + "</tr></thead><tbody>"
            def row_id(r):
                m = re.fullmatch(r"`([a-z_]+)`", r[0]) if inventory else None
                return f' id="v-{m.group(1)}"' if m else ""
            t += "".join(f"<tr{row_id(r)}>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>" for r in body)
            out.append(t + "</tbody></table></div>")
            continue
        if re.match(r"^\s*([-*]|\d+\.) ", line):
            # Items with their indent; deeper indents become nested lists.
            items: list[list] = []
            while i < len(lines) and (re.match(r"^\s*([-*]|\d+\.) ", lines[i]) or (lines[i].startswith("  ") and items)):
                m = re.match(r"^(\s*)([-*]|\d+\.) ", lines[i])
                if m:
                    items.append([len(m.group(1)), m.group(2)[0].isdigit(), lines[i][m.end():]])
                else:
                    items[-1][2] += " " + lines[i].strip()
                i += 1
            out.append(_list_html(items))
            continue
        if line.startswith("> "):
            quote = []
            while i < len(lines) and lines[i].startswith("> "):
                quote.append(lines[i][2:])
                i += 1
            out.append(f"<blockquote>{_inline(' '.join(quote))}</blockquote>")
            continue
        if line.strip() == "---":
            out.append("<hr>")
            i += 1
            continue
        if not line.strip():
            i += 1
            continue
        para = []
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#|\||```|\s*([-*]|\d+\.) |> |---)", lines[i]):
            para.append(lines[i])
            i += 1
        out.append("<p>" + _inline(" ".join(para)) + "</p>")
    return "\n".join(out)


PAGE = """<!doctype html><html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root {{ color-scheme: light dark; --fg:#1d1f22; --bg:#ffffff; --muted:#555b63; --line:#d9dce1; --accent:#0b6bcb; --code:#f2f4f7; }}
@media (prefers-color-scheme: dark) {{ :root {{ --fg:#e6e8eb; --bg:#16181b; --muted:#a6acb4; --line:#33373d; --accent:#6cb2ff; --code:#23262b; }} }}
body {{ margin:0; background:var(--bg); color:var(--fg); font:16px/1.55 Roboto, -apple-system, "Segoe UI", "Noto Sans SC", Arial, sans-serif; }}
main {{ max-width: 980px; margin: 0 auto; padding: 16px 20px 60px; }}
nav.lang {{ font-size:.92em; margin-bottom: 8px; }} nav.lang a {{ margin-right: 12px; }}
a {{ color: var(--accent); }} h1 {{ font-size:1.8em; margin:.4em 0 .3em; }} h2 {{ margin-top:1.8em; border-bottom:1px solid var(--line); padding-bottom:.2em; }}
h3 {{ margin-top:1.4em; }} code {{ background:var(--code); padding:1px 5px; border-radius:4px; font-size:.92em; }}
pre {{ background:var(--code); padding:12px; border-radius:8px; overflow:auto; }} pre code {{ background:none; padding:0; }}
.tw {{ overflow-x:auto; }} table {{ border-collapse:collapse; margin: 10px 0; min-width: 60%; }}
th, td {{ border:1px solid var(--line); padding:6px 9px; text-align:left; vertical-align:top; }} th {{ background:var(--code); }}
img {{ max-width:100%; height:auto; border-radius:8px; border:1px solid var(--line); }}
tr:target td {{ background: color-mix(in srgb, var(--accent) 16%, transparent); }}
blockquote {{ margin: 10px 0; padding: 8px 14px; border-left: 4px solid var(--accent); background: var(--code); border-radius: 0 8px 8px 0; }}
:focus-visible {{ outline: 3px solid var(--accent); outline-offset: 2px; }}
</style></head><body><main>
<nav class="lang" aria-label="Language">{nav}</nav>
{body}
</main></body></html>
"""
NAMES = {"de": "Deutsch", "en": "English", "zh-Hans": "简体中文", "nl": "Nederlands"}
INDEX = """<!doctype html><html><head><meta charset="utf-8"><title>Help</title>
<script>
// Language of the Home Assistant profile (stored by the frontend), else of the browser.
let l = "";
try { l = JSON.parse(localStorage.getItem("selectedLanguage") || '""') || ""; } catch (e) {}
l = (l || navigator.language || "en").toLowerCase();
const page = l.startsWith("de") ? "de" : l.startsWith("zh") ? "zh-Hans" : l.startsWith("nl") ? "nl" : "en";
location.replace(page + ".html" + location.hash);
</script></head><body><a href="en.html">Help</a></body></html>
"""


def write_inventory() -> None:
    """Write the table of log variables (tools/log_variables.py) into every guide between its markers."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import log_variables  # noqa: E402 - tool next to this one
    for lang in log_variables.LANGS:
        path = GUIDE / f"user-guide.{lang}.md"
        md = path.read_text(encoding="utf-8")
        new = re.sub(r"(<!-- log-variables:begin[^\n]*-->\n).*?(\n<!-- log-variables:end -->)",
                      lambda m: m.group(1) + log_variables.table(lang) + m.group(2), md, flags=re.S)
        if new != md:
            path.write_text(new, encoding="utf-8")


def main() -> None:
    """Write the diagrams and the help pages."""
    write_inventory()
    IMAGES.mkdir(parents=True, exist_ok=True)
    HELP.mkdir(parents=True, exist_ok=True)
    for lang in LANGS:
        for name, fn in (("blocks", diagram_blocks), ("flow", diagram_flow), ("solar", diagram_solar)):
            svg = fn(L[lang])
            (IMAGES / f"diagram-{name}.{lang}.svg").write_text(svg, encoding="utf-8")
            shutil.copyfile(IMAGES / f"diagram-{name}.{lang}.svg", HELP / f"diagram-{name}.{lang}.svg")
        # System picture of the house (also a possible background for a picture-elements card).
        (IMAGES / f"system-house.{lang}.svg").write_text(house_svg(lang), encoding="utf-8")
        shutil.copyfile(IMAGES / f"system-house.{lang}.svg", HELP / f"system-house.{lang}.svg")
        src = GUIDE / f"user-guide.{lang}.md"
        if not src.exists():
            continue
        md = src.read_text(encoding="utf-8")
        title = re.search(r"^# (.*)$", md, re.M).group(1)
        nav = " ".join(f'<a href="{x}.html" lang="{x}"{" aria-current=page" if x == lang else ""}>{NAMES[x]}</a>' for x in LANGS)
        # The language line at the top of the Markdown is replaced by the page navigation.
        md = re.sub(r"^\[.*?\]\(user-guide\..*\n", "", md, count=1)
        (HELP / f"{lang}.html").write_text(PAGE.format(lang=lang, title=html.escape(title), nav=nav, body=markdown(md)),
                                          encoding="utf-8")
    (HELP / "index.html").write_text(INDEX, encoding="utf-8")
    # Safety check: no event handlers or javascript: URLs, scripts only in index.html.
    for page in HELP.glob("*.html"):
        text = page.read_text(encoding="utf-8")
        bad = re.search(r"\son\w+\s*=|javascript:", text, re.I)
        if bad or (page.name != "index.html" and "<script" in text.lower()):
            raise SystemExit(f"unsafe content in {page.name}: {bad.group(0) if bad else '<script>'}")
    print("written: diagrams and help pages for", ", ".join(LANGS))


if __name__ == "__main__":
    main()
