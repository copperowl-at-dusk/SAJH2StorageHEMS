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
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs" / "guide"
IMAGES = ROOT / "docs" / "images"
HELP = ROOT / "custom_components" / "ampere_modbus" / "www" / "help"
LANGS = ("de", "en", "zh-Hans")

# ------------------------------------------------------------------ diagrams
# Colours: inputs blue, own logic orange, inverter green, outputs grey (readable on white and dark).
C_IN, C_LOGIC, C_INV, C_OUT, C_LINE = "#1e6fd9", "#c25e00", "#1b7f3a", "#5a5f66", "#444a52"

L = {  # labels per language
    "de": {
        "c_in": "Eingangsgrößen", "c_learn": "Lernen und Prognose", "c_dec": "Entscheiden", "c_out": "Ausgangsgrößen",
        "f_wx": "Wetterdienste|Einstrahlung W/m², PV kW", "f_ext": "Externes Modell|pv_kw kW, Dunkelflaute 0…1",
        "f_rec": "Langzeitstatistik|PV, Haus, Batterie, Netz kWh/h", "f_cal": "Kalender|Abwesenheit (Termine)",
        "f_tib": "Tibber|Preis je Intervall ct/kWh", "f_live": "Wechselrichter live|SOC %, Leistungen kW, Grenzen %",
        "f_sol": "Solarprognose|P10 … P90 je 15 min (kW)", "f_fi": "Prognose-Schnittstelle|pv_kw, Dunkelflaute",
        "f_bal": "Tagesbilanz|Profil, Tagestyp, Nachtbedarf",
        "f_gc": "Netzladen|Plan, Schwelle je Intervall", "f_sh": "Solarverschiebung|Bremse, Freigabezeit",
        "f_res": "Backup-Reserve|Bedarf 12 h, manuell",
        "f_o1": "Ladefenster 7|0x3604 · 0x3647 · 0x365F", "f_o2": "Ladeleistungsgrenze|0x364D (%)",
        "f_o3": "Entladegrenze netzparallel|0x3644 (%)", "f_o4": "Sensoren · Karten|Aktivitätsprotokoll",
        "t_blocks": "Blockschaltbild: Was mit wem spricht",
        "t_flow": "Architektur: Eingangsgrößen → Verarbeitung → Ausgangsgrößen",
        "inv": "Wechselrichter + Batterie|SAJ H2 / Ampere Storage Pro", "modbus": "Modbus TCP|Port 502, Unit 2",
        "hub": "Hub|Lesen · Schreiben · Schutzregeln", "tibber": "Tibber|Strompreise", "rec": "Recorder|Langzeitstatistik",
        "cal": "Kalender|Abwesenheit", "wx": "Open-Meteo · Forecast.Solar|Solcast · Satellit", "ext": "Externes Modell|set_forecast",
        "gc": "Netzladen", "sh": "Solarverschiebung", "bal": "Tagesbilanz", "res": "Backup-Reserve", "sol": "Solarprognose",
        "act": "Aktivitätsprotokoll", "ui": "Karten · Sensoren|Dashboard",
        "i1": "Preise je Intervall (ct/kWh)", "i2": "PV, Haus, Batterie, Netz (kWh/h)", "i3": "Termine (Abwesenheit)",
        "i4": "Einstrahlung, Leistung (W/m², kW)", "i5": "pv_kw, Dunkelflaute (0…1)", "i6": "Ladezustand, Grenzen, Leistungen",
        "p1": "Solarprognose|P10 · P25 · P50 · P90", "p2": "Tagesbilanz|Profil je Stunde, Tagestyp", "p3": "Netzladen|Plan, Schwellen",
        "p4": "Solarverschiebung|Bremse, Freigabe", "p5": "Backup-Reserve|Vorschau, manuell",
        "o1": "Ladefenster 7|0x3604 · 0x3647 · 0x365F", "o2": "Ladeleistungsgrenze|0x364D", "o3": "Entladegrenze netzparallel|0x3644",
        "o4": "Sensoren, Karten,|Aktivitätsprotokoll",
        "legend": "blau = Eingänge · orange = eigene Logik · grün = Wechselrichter · grau = Ausgänge",
    },
    "en": {
        "c_in": "Inputs", "c_learn": "Learning and forecast", "c_dec": "Decisions", "c_out": "Outputs",
        "f_wx": "Weather services|irradiance W/m², PV kW", "f_ext": "External model|pv_kw kW, dark doldrums 0…1",
        "f_rec": "Long-term statistics|PV, house, battery, grid kWh/h", "f_cal": "Calendar|absence (events)",
        "f_tib": "Tibber|price per interval ct/kWh", "f_live": "Inverter live|SOC %, power kW, limits %",
        "f_sol": "Solar forecast|P10 … P90 per 15 min (kW)", "f_fi": "Forecast interface|pv_kw, dark doldrums",
        "f_bal": "Daily balance|profile, day type, night need",
        "f_gc": "Grid charging|plan, threshold per interval", "f_sh": "Solar shift|brake, release time",
        "f_res": "Backup reserve|need 12 h, manual",
        "f_o1": "Charge window 7|0x3604 · 0x3647 · 0x365F", "f_o2": "Charge power limit|0x364D (%)",
        "f_o3": "On-grid discharge limit|0x3644 (%)", "f_o4": "Sensors · cards|activity log",
        "t_blocks": "Block diagram: who talks to whom",
        "t_flow": "Architecture: inputs → processing → outputs",
        "inv": "Inverter + battery|SAJ H2 / Ampere Storage Pro", "modbus": "Modbus TCP|port 502, unit 2",
        "hub": "Hub|read · write · protective rules", "tibber": "Tibber|electricity prices", "rec": "Recorder|long-term statistics",
        "cal": "Calendar|absence", "wx": "Open-Meteo · Forecast.Solar|Solcast · satellite", "ext": "External model|set_forecast",
        "gc": "Grid charging", "sh": "Solar shift", "bal": "Daily balance", "res": "Backup reserve", "sol": "Solar forecast",
        "act": "Activity log", "ui": "Cards · sensors|dashboard",
        "i1": "price per interval (ct/kWh)", "i2": "PV, house, battery, grid (kWh/h)", "i3": "events (absence)",
        "i4": "irradiance, power (W/m², kW)", "i5": "pv_kw, dark doldrums (0…1)", "i6": "state of charge, limits, power",
        "p1": "Solar forecast|P10 · P25 · P50 · P90", "p2": "Daily balance|hourly profile, day type", "p3": "Grid charging|plan, thresholds",
        "p4": "Solar shift|brake, release", "p5": "Backup reserve|preview, manual",
        "o1": "Charge window 7|0x3604 · 0x3647 · 0x365F", "o2": "Charge power limit|0x364D", "o3": "On-grid discharge limit|0x3644",
        "o4": "Sensors, cards,|activity log",
        "legend": "blue = inputs · orange = own logic · green = inverter · grey = outputs",
    },
    "zh-Hans": {
        "c_in": "输入量", "c_learn": "学习与预测", "c_dec": "决策", "c_out": "输出量",
        "f_wx": "气象服务|辐照度 W/m²，光伏 kW", "f_ext": "外部模型|pv_kw kW，无风无光 0…1",
        "f_rec": "长期统计|光伏、家庭、电池、电网 kWh/h", "f_cal": "日历|外出（日程）",
        "f_tib": "Tibber|各时段电价 ct/kWh", "f_live": "逆变器实时|SOC %，功率 kW，限值 %",
        "f_sol": "光伏预测|每 15 分钟 P10 … P90（kW）", "f_fi": "预测接口|pv_kw，无风无光",
        "f_bal": "每日平衡|每小时曲线、日类型、夜间需求",
        "f_gc": "电网充电|计划、各时段阈值", "f_sh": "光伏充电延后|限制、放开时间",
        "f_res": "备用电量|12 小时需求、手动",
        "f_o1": "充电时段 7|0x3604 · 0x3647 · 0x365F", "f_o2": "充电功率上限|0x364D（%）",
        "f_o3": "并网放电下限|0x3644（%）", "f_o4": "传感器 · 卡片|活动日志",
        "t_blocks": "系统框图：谁与谁通信",
        "t_flow": "架构：输入量 → 处理 → 输出量",
        "inv": "逆变器 + 电池|SAJ H2 / Ampere Storage Pro", "modbus": "Modbus TCP|端口 502，从站 2",
        "hub": "Hub|读取 · 写入 · 保护规则", "tibber": "Tibber|电价", "rec": "Recorder|长期统计",
        "cal": "日历|外出", "wx": "Open-Meteo · Forecast.Solar|Solcast · 卫星", "ext": "外部模型|set_forecast",
        "gc": "电网充电", "sh": "光伏充电延后", "bal": "每日平衡", "res": "备用电量", "sol": "光伏预测",
        "act": "活动日志", "ui": "卡片 · 传感器|仪表板",
        "i1": "各时段电价（ct/kWh）", "i2": "光伏、家庭、电池、电网（kWh/h）", "i3": "日程（外出）",
        "i4": "辐照度、功率（W/m²，kW）", "i5": "pv_kw、无风无光（0…1）", "i6": "荷电状态、限值、功率",
        "p1": "光伏预测|P10 · P25 · P50 · P90", "p2": "每日平衡|每小时曲线、日类型", "p3": "电网充电|计划、阈值",
        "p4": "光伏充电延后|限制、放开", "p5": "备用电量|预览、手动",
        "o1": "充电时段 7|0x3604 · 0x3647 · 0x365F", "o2": "充电功率上限|0x364D", "o3": "并网放电下限|0x3644",
        "o4": "传感器、卡片、|活动日志",
        "legend": "蓝 = 输入 · 橙 = 自有逻辑 · 绿 = 逆变器 · 灰 = 输出",
    },
}


def _box(x, y, w, h, text, colour, fill="#ffffff"):
    """Rounded box with one or two text lines ('|' splits)."""
    lines = text.split("|")
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{colour}" stroke-width="2"/>']
    cy = y + h / 2 - (len(lines) - 1) * 9
    for i, line in enumerate(lines):
        weight = "600" if i == 0 else "400"
        size = 15 if i == 0 else 12.5
        out.append(f'<text x="{x + w / 2}" y="{cy + i * 19 + 5}" text-anchor="middle" font-size="{size}" '
                   f'font-weight="{weight}" fill="#1d1f22">{html.escape(line)}</text>')
    return "".join(out)


def _arrow(x1, y1, x2, y2, label="", both=False, dy=-6):
    """Straight arrow with optional label above its middle."""
    m = 'marker-end="url(#a)"' + (' marker-start="url(#a)"' if both else "")
    out = f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{C_LINE}" stroke-width="1.6" {m}/>'
    if label:
        out += (f'<text x="{(x1 + x2) / 2}" y="{(y1 + y2) / 2 + dy}" text-anchor="middle" font-size="11.5" '
                f'fill="#3b4047">{html.escape(label)}</text>')
    return out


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
    """Block diagram: external systems, hub, functions, inverter, user interface."""
    b = []
    # Left column: inputs.
    ins = [("tibber", 70), ("rec", 160), ("cal", 250), ("wx", 340), ("ext", 430)]
    for k, y in ins:
        b.append(_box(24, y, 200, 62, t[k], C_IN, "#eef4fd"))
    # Middle: functions.
    fn = [("gc", 70), ("sh", 140), ("bal", 210), ("res", 280), ("sol", 350), ("act", 420)]
    for k, y in fn:
        b.append(_box(330, y, 190, 48, t[k], C_LOGIC, "#fdf1e6"))
    # Arrows inputs → functions.
    b.append(_arrow(224, 101, 330, 94))
    b.append(_arrow(224, 191, 330, 234))
    b.append(_arrow(224, 281, 330, 234))
    b.append(_arrow(224, 371, 330, 374))
    b.append(_arrow(224, 461, 330, 374))
    # Hub and inverter on the right.
    b.append(_box(620, 180, 200, 70, t["hub"], C_LOGIC, "#fdf1e6"))
    b.append(_box(620, 300, 200, 62, t["modbus"], C_INV, "#eaf6ee"))
    b.append(_box(620, 410, 200, 70, t["inv"], C_INV, "#eaf6ee"))
    for _, y in fn:
        b.append(_arrow(520, y + 24, 620, 215, both=True))
    b.append(_arrow(720, 250, 720, 300, both=True))
    b.append(_arrow(720, 362, 720, 410, both=True))
    # User interface on top right.
    b.append(_box(620, 70, 200, 62, t["ui"], C_OUT, "#f1f2f4"))
    b.append(_arrow(720, 180, 720, 132))
    return _svg(850, 540, t["t_blocks"], "".join(b), t["legend"])


def diagram_flow(t: dict) -> str:
    """Architecture: input quantities → learning and forecast → decisions → output quantities."""
    b = []
    col = {"in": 24, "learn": 300, "dec": 580, "out": 860}
    W = {"in": 230, "learn": 220, "dec": 220, "out": 250}
    head = [("in", t["c_in"]), ("learn", t["c_learn"]), ("dec", t["c_dec"]), ("out", t["c_out"])]
    for k, txt in head:
        b.append(f'<text x="{col[k] + W[k] / 2}" y="70" text-anchor="middle" font-size="13" font-weight="600" fill="#3b4047">{html.escape(txt)}</text>')
    ins = {"wx": 90, "ext": 170, "rec": 250, "cal": 330, "tib": 410, "live": 490}
    for k, y in ins.items():
        b.append(_box(col["in"], y, W["in"], 62, t["f_" + k], C_IN, "#eef4fd"))
    learn = {"sol": 100, "fi": 210, "bal": 300}
    for k, y in learn.items():
        b.append(_box(col["learn"], y, W["learn"], 70, t["f_" + k], C_LOGIC, "#fdf1e6"))
    dec = {"gc": 150, "sh": 300, "res": 450}
    for k, y in dec.items():
        b.append(_box(col["dec"], y, W["dec"], 70, t["f_" + k], C_LOGIC, "#fdf1e6"))
    out = {"o1": 150, "o2": 300, "o3": 450, "o4": 560}
    for k, y in out.items():
        b.append(_box(col["out"], y, W["out"], 62, t["f_" + k], C_OUT, "#f1f2f4"))
    xi, xl, xl2, xd, xd2, xo = col["in"] + W["in"], col["learn"], col["learn"] + W["learn"], col["dec"], col["dec"] + W["dec"], col["out"]
    # inputs → learning
    b.append(_arrow(xi, 121, xl, 128))            # weather → solar forecast
    b.append(_arrow(xi, 521, xl, 150))            # live PV → solar forecast
    b.append(_arrow(xi, 201, xl, 240))            # external model → forecast interface
    b.append(_arrow(xl + 110, 170, xl + 110, 210))  # solar forecast → forecast interface
    b.append(_arrow(xi, 281, xl, 330))            # statistics → balance
    b.append(_arrow(xi, 361, xl, 350))            # calendar → balance
    # learning → decisions
    b.append(_arrow(xl2, 240, xd, 175))           # pv_kw → grid charging
    b.append(_arrow(xl2, 330, xd, 195))           # profile → grid charging
    b.append(_arrow(xl2, 340, xd, 330))           # day type → shift
    b.append(_arrow(xl2, 255, xd, 470))           # dark doldrums → reserve
    b.append(_arrow(xl2, 355, xd, 485))           # night need → reserve
    # inputs → decisions
    b.append(_arrow(xi, 441, xd, 205))            # prices → grid charging
    b.append(_arrow(xi, 531, xd, 500))            # live → reserve
    b.append(_arrow(xi, 526, xd, 345))            # live → shift
    # decisions → outputs
    b.append(_arrow(xd2, 185, xo, 181))
    b.append(_arrow(xd2, 335, xo, 331))
    b.append(_arrow(xd2, 485, xo, 481))
    for y in (205, 355, 505):
        b.append(_arrow(xd2, y, xo, 585))
    return _svg(1140, 670, t["t_flow"], "".join(b), t["legend"])


# ------------------------------------------------------------------ markdown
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
    return _safe(src.rsplit("/", 1)[-1] if src.startswith("../images/diagram-") else src)


def _href(href: str) -> str:
    """Guide links to other languages point to the help pages; repository links go to GitHub."""
    m = re.match(r"user-guide\.([\w-]+)\.md(#.*)?$", href)
    if m:
        return f"{m.group(1)}.html{m.group(2) or ''}"
    if href.startswith("../../"):
        return "https://github.com/copperowl-at-dusk/MAG-Ampere-Storage-Pro-Connect/blob/main/" + href[6:]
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
    while i < len(lines):
        line = lines[i]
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
            t += "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>" for r in body)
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
blockquote {{ margin: 10px 0; padding: 8px 14px; border-left: 4px solid var(--accent); background: var(--code); border-radius: 0 8px 8px 0; }}
:focus-visible {{ outline: 3px solid var(--accent); outline-offset: 2px; }}
</style></head><body><main>
<nav class="lang" aria-label="Language">{nav}</nav>
{body}
</main></body></html>
"""
NAMES = {"de": "Deutsch", "en": "English", "zh-Hans": "简体中文"}
INDEX = """<!doctype html><html><head><meta charset="utf-8"><title>Help</title>
<script>
// Language of the Home Assistant profile (stored by the frontend), else of the browser.
let l = "";
try { l = JSON.parse(localStorage.getItem("selectedLanguage") || '""') || ""; } catch (e) {}
l = (l || navigator.language || "en").toLowerCase();
const page = l.startsWith("de") ? "de" : l.startsWith("zh") ? "zh-Hans" : "en";
location.replace(page + ".html" + location.hash);
</script></head><body><a href="en.html">Help</a></body></html>
"""


def main() -> None:
    """Write the diagrams and the help pages."""
    IMAGES.mkdir(parents=True, exist_ok=True)
    HELP.mkdir(parents=True, exist_ok=True)
    for lang in LANGS:
        for name, fn in (("blocks", diagram_blocks), ("flow", diagram_flow)):
            svg = fn(L[lang])
            (IMAGES / f"diagram-{name}.{lang}.svg").write_text(svg, encoding="utf-8")
            shutil.copyfile(IMAGES / f"diagram-{name}.{lang}.svg", HELP / f"diagram-{name}.{lang}.svg")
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
