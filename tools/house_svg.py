"""System picture: front view of a house with PV on the roof, battery, inverter and
Home Assistant on a Raspberry Pi in the basement, joined by energy and data lines.

Used in the user guide and served with the help pages (/ampere_modbus/help/system-house.<lang>.svg),
so it can later be the background of a Home Assistant picture-elements card.
"""
import math

TEXTS = {
 "de": dict(title="Gesamtsystem – PV, Speicher und Home Assistant", dg="Dachgeschoss", eg="Erdgeschoss", kg="Keller",
            pv="PV-Anlage", inv="Wechselrichter|SAJ H2", bat="Batteriespeicher", meter="Zähler|Hausanschluss",
            ha="Home Assistant|Raspberry Pi", router="Router|LAN / WLAN", load="Hausverbrauch", grid="Stromnetz",
            net="Internet|Tibber · Wetterdienste", dc="DC", ac="AC", modbus="Modbus TCP", lan="LAN",
            l_el="elektrische Leitung (Energie)", l_info="Datenleitung (Information)"),
 "en": dict(title="Whole system – PV, battery and Home Assistant", dg="Attic floor", eg="Ground floor", kg="Basement",
            pv="PV array", inv="Inverter|SAJ H2", bat="Battery storage", meter="Meter|grid connection",
            ha="Home Assistant|Raspberry Pi", router="Router|LAN / Wi-Fi", load="House load", grid="Grid",
            net="Internet|Tibber · weather services", dc="DC", ac="AC", modbus="Modbus TCP", lan="LAN",
            l_el="electrical line (energy)", l_info="data line (information)"),
 "nl": dict(title="Het hele systeem – PV, batterij en Home Assistant", dg="Zolder", eg="Begane grond", kg="Kelder",
            pv="Zonnepanelen", inv="Omvormer|SAJ H2", bat="Thuisbatterij", meter="Meter|netaansluiting",
            ha="Home Assistant|Raspberry Pi", router="Router|LAN / wifi", load="Huisverbruik", grid="Elektriciteitsnet",
            net="Internet|Tibber · weerdiensten", dc="DC", ac="AC", modbus="Modbus TCP", lan="LAN",
            l_el="elektrische leiding (energie)", l_info="datalijn (informatie)"),
 "zh-Hans": dict(title="整体系统——光伏、储能与 Home Assistant", dg="阁楼层", eg="一层", kg="地下室",
            pv="光伏阵列", inv="逆变器|SAJ H2", bat="电池储能", meter="电表|入户接口",
            ha="Home Assistant|树莓派", router="路由器|LAN / WLAN", load="家庭用电", grid="电网",
            net="互联网|Tibber · 气象服务", dc="直流", ac="交流", modbus="Modbus TCP", lan="LAN",
            l_el="电力线路（能量）", l_info="数据线路（信息）"),
}

W, H = 1200, 900
GROUND = 640
EL, INFO = "#e07a1f", "#1e6fd9"


def house_svg(lang: str) -> str:
    """The system picture as SVG text in one language."""
    T = TEXTS[lang]
    o = []
    add = o.append

    def esc(s): return s.replace("&", "&amp;").replace("<", "&lt;")

    def label(x, y, text, size=20, weight=600, fill="#1d1f22", anchor="middle"):
        lines = text.split("|")
        for i, line in enumerate(lines):
            add(f'<text x="{x}" y="{y + i * (size + 3)}" font-size="{size if i == 0 else size - 3}" font-weight="{weight if i == 0 else 400}" '
                f'fill="{fill}" text-anchor="{anchor}">{esc(line)}</text>')

    def tag(x, y, text, colour):
        """Small line label on a white pill."""
        w = 14 + 9.6 * len(text)
        add(f'<rect x="{x - w / 2}" y="{y - 13}" width="{w}" height="26" rx="13" fill="#ffffff" stroke="{colour}" stroke-width="1.5"/>')
        add(f'<text x="{x}" y="{y + 6}" font-size="16" font-weight="600" fill="{colour}" text-anchor="middle">{esc(text)}</text>')

    def path(points, colour, width, dash=None, hops=(), pid=None):
        """Orthogonal line; hops = x positions where a horizontal part jumps over a vertical line.

        ``pid`` names the line for the house card, which animates it in the direction of the flow
        (the drawing direction is the positive direction).
        """
        d = f"M{points[0][0]},{points[0][1]}"
        r = 6
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            if y1 == y2:
                s = 1 if x2 > x1 else -1
                for hx in sorted((h for h in hops if min(x1, x2) < h < max(x1, x2)), key=lambda h: s * h):
                    d += f" L{hx - s * r},{y1} A{r},{r} 0 0 {1 if s > 0 else 0} {hx + s * r},{y1}"
            d += f" L{x2},{y2}"
        da = f' stroke-dasharray="{dash}"' if dash else ""
        ident = f' id="{pid}"' if pid else ""
        add(f'<path{ident} d="{d}" fill="none" stroke="{colour}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"{da}/>')

    # ---------------------------------------------------------------- scene
    add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="Roboto, Arial, Noto Sans SC, sans-serif" role="img" aria-label="{esc(T["title"])}">')
    add(f'<title>{esc(T["title"])}</title>')
    add('<defs>'
        '<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cfe6fb"/><stop offset="1" stop-color="#eef6fd"/></linearGradient>'
        '<linearGradient id="earth" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#b9a07e"/><stop offset="1" stop-color="#8f7556"/></linearGradient>'
        '<linearGradient id="pvg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2f4f86"/><stop offset="1" stop-color="#1b3263"/></linearGradient>'
        # Lit module (reflecting the sun) and the night sky, used by the house card.
        '<linearGradient id="pvlit" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8fb6f0"/><stop offset=".55" stop-color="#4a78c4"/><stop offset="1" stop-color="#2d5299"/></linearGradient>'
        '<linearGradient id="skynight" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#16213e"/><stop offset="1" stop-color="#3a4a72"/></linearGradient>'
        '<linearGradient id="skydusk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3b4f86"/><stop offset=".65" stop-color="#e59a6a"/><stop offset="1" stop-color="#f7c98f"/></linearGradient>'
        '<radialGradient id="sun"><stop offset="0" stop-color="#fff3b0"/><stop offset="1" stop-color="#ffc21a"/></radialGradient>'
        '<pattern id="hatch" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="10" stroke="#7b6347" stroke-width="2" opacity=".35"/></pattern>'
        '</defs>')
    add(f'<rect id="sky-bg" width="{W}" height="{GROUND}" fill="url(#sky)"/>')
    # Stars (night only, the house card shows them).
    add('<g id="stars" opacity="0">' + "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#ffffff"/>' for x, y, r in (
        (260, 70, 1.8), (320, 120, 1.2), (90, 230, 1.5), (470, 60, 1.8), (700, 90, 1.3), (880, 60, 1.6), (980, 260, 1.2),
        (1150, 90, 1.7), (60, 80, 1.3), (560, 40, 1.1), (1110, 330, 1.4), (200, 330, 1.1))) + '</g>')
    # Sun with rays, drawn around (0, 0) and moved to its place: here top left, in the house card along its real path.
    # Sun and moon come before the ground, so they set behind the horizon.
    sx, sy = 90, 100
    add(f'<g id="sun-g" transform="translate({sx},{sy})">')
    for k in range(12):
        a = k * math.pi / 6
        add(f'<line x1="{52 * math.cos(a):.1f}" y1="{52 * math.sin(a):.1f}" x2="{74 * math.cos(a):.1f}" y2="{74 * math.sin(a):.1f}" stroke="#ffb300" stroke-width="5" stroke-linecap="round"/>')
    add('<circle cx="0" cy="0" r="42" fill="url(#sun)" stroke="#f5a400" stroke-width="2"/>')
    add('</g>')
    # Moon: dark disc plus the lit part (the house card draws the phase); hidden in the static picture.
    add('<g id="moon-g" opacity="0" transform="translate(1000,120)">'
        '<circle id="moon-disc" cx="0" cy="0" r="26" fill="#3a4152" opacity=".55"/>'
        '<path id="moon-lit" d="M0,-26 A26,26 0 1 1 0,26 A26,26 0 1 1 0,-26 Z" fill="#f4f1d0"/></g>')
    add(f'<rect y="{GROUND}" width="{W}" height="{H - GROUND}" fill="url(#earth)"/><rect y="{GROUND}" width="{W}" height="{H - GROUND}" fill="url(#hatch)"/>')
    add(f'<rect y="{GROUND - 8}" width="{W}" height="10" fill="#7cb342"/>')
    add(f'<text class="ttl" x="24" y="40" font-size="22" font-weight="700" fill="#1d1f22">{esc(T["title"])}</text>')
    # Light beams from the sun onto the roof (the house card moves their start with the sun).
    for k, (ex, ey) in enumerate(((300, 215), (380, 255), (450, 195))):
        add(f'<line class="beam" id="beam-{k}" x1="{sx + 60}" y1="{sy + 30}" x2="{ex}" y2="{ey}" stroke="#ffb300" stroke-width="2.5" stroke-dasharray="3 8" stroke-linecap="round" opacity=".85"/>')

    # Internet cloud (top right)
    cx, cy = 1070, 140
    add(f'<g fill="#ffffff" stroke="{INFO}" stroke-width="2.5" transform="translate({cx},{cy}) scale(1.4) translate({-cx},{-cy})">'
        f'<path d="M{cx - 95},{cy + 30} a34,34 0 0 1 22,-60 a46,46 0 0 1 84,-14 a36,36 0 0 1 62,22 a30,30 0 0 1 -6,52 z"/></g>')
    label(cx - 10, cy + 4, T["net"], 19)

    # House body: basement, ground floor, attic floor
    X0, X1 = 150, 960
    KG_T, KG_B = GROUND, 870
    EG_T = 465
    DG_T = 300
    add(f'<rect x="{X0}" y="{KG_T}" width="{X1 - X0}" height="{KG_B - KG_T}" fill="#e9e4dc" stroke="#6d6458" stroke-width="3"/>')
    add(f'<rect x="{X0}" y="{DG_T}" width="{X1 - X0}" height="{GROUND - DG_T}" fill="#fbf7ef" stroke="#6d6458" stroke-width="3"/>')
    add(f'<line x1="{X0}" y1="{EG_T}" x2="{X1}" y2="{EG_T}" stroke="#b7ab99" stroke-width="3"/>')
    # Roof (front face of the roof plane) with PV modules
    RB_L, RB_R, RT_L, RT_R, R_T = 112, 998, 232, 878, 140
    add(f'<polygon points="{RB_L},{DG_T} {RT_L},{R_T} {RT_R},{R_T} {RB_R},{DG_T}" fill="#b44a3a" stroke="#7a2e23" stroke-width="3" stroke-linejoin="round"/>')
    add(f'<line x1="{RT_L - 6}" y1="{R_T}" x2="{RT_R + 6}" y2="{R_T}" stroke="#7a2e23" stroke-width="6" stroke-linecap="round"/>')
    def roof_pt(u, v):
        """Point on the roof plane: u 0…1 left→right, v 0…1 bottom→top."""
        xl = RB_L + (RT_L - RB_L) * v; xr = RB_R + (RT_R - RB_R) * v
        return xl + (xr - xl) * u, DG_T + (R_T - DG_T) * v
    cols, rows = 7, 2
    u0, u1, v0, v1 = .12, .88, .16, .86
    for r in range(rows):
        for c in range(cols):
            ua, ub = u0 + (u1 - u0) * c / cols + .006, u0 + (u1 - u0) * (c + 1) / cols - .006
            va, vb = v0 + (v1 - v0) * r / rows + .02, v0 + (v1 - v0) * (r + 1) / rows - .02
            pts = [roof_pt(ua, va), roof_pt(ub, va), roof_pt(ub, vb), roof_pt(ua, vb)]
            n = c * rows + r          # numbered column by column, left to right (the card lights them in this order)
            add(f'<polygon id="pv-{n}" points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + '" fill="url(#pvg)" stroke="#c9d6ea" stroke-width="1.6"/>')
            # Glint of the sun on the glass (shown by the house card in proportion to the PV power).
            du = ub - ua
            glint = [roof_pt(ua + du * .22, vb), roof_pt(ua + du * .48, vb), roof_pt(ua + du * .30, va), roof_pt(ua + du * .04, va)]
            add(f'<polygon id="pvs-{n}" class="glint" points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in glint) + '" fill="#ffffff" opacity=".18"/>')
            # cell grid
            for k in (1, 2):
                p1, p2 = roof_pt(ua + (ub - ua) * k / 3, va), roof_pt(ua + (ub - ua) * k / 3, vb)
                add(f'<line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" stroke="#5b79ad" stroke-width=".8"/>')
            pm1, pm2 = roof_pt(ua, (va + vb) / 2), roof_pt(ub, (va + vb) / 2)
            add(f'<line x1="{pm1[0]:.1f}" y1="{pm1[1]:.1f}" x2="{pm2[0]:.1f}" y2="{pm2[1]:.1f}" stroke="#5b79ad" stroke-width=".8"/>')
    add(f'<rect x="460" y="92" width="210" height="36" rx="18" fill="#ffffff" stroke="{EL}" stroke-width="2"/>')
    label(565, 117, T["pv"], 20)

    # Windows and door
    def window(x, y, w=70, h=60):
        add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="#cfe3f5" stroke="#6d6458" stroke-width="2.5"/>'
            f'<line x1="{x + w / 2}" y1="{y}" x2="{x + w / 2}" y2="{y + h}" stroke="#6d6458" stroke-width="2"/>'
            f'<line x1="{x}" y1="{y + h / 2}" x2="{x + w}" y2="{y + h / 2}" stroke="#6d6458" stroke-width="2"/>')
    # Attic floor: three windows evenly between the PV line (x 290) and the router (x 760).
    for wx in (340, 475, 610):
        window(wx, 350, 80, 66)
    # Ground floor: window, door, window (left of the house load).
    window(325, 505, 80, 66)
    add(f'<rect x="455" y="515" width="62" height="117" rx="4" fill="#9a6b43" stroke="#6d6458" stroke-width="2.5"/><circle cx="505" cy="578" r="3.5" fill="#f0d9a0"/>')
    window(570, 505, 80, 66)
    for t_, y in ((T["dg"], DG_T + 26), (T["eg"], EG_T + 26), (T["kg"], KG_T + 20)):
        add(f'<text x="{X0 + 14}" y="{y + 2}" font-size="18" font-weight="600" fill="#6d6458">{esc(t_)}</text>')
    for x in (X0 + 40, X1 - 160):   # basement light shafts
        add(f'<rect x="{x}" y="{KG_T + 6}" width="120" height="0" />')

    # ---------------------------------------------------------------- components
    def device(x, y, w, h, text, fill, stroke, icon=None):
        add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="2.5"/>')
        if icon:
            icon(x, y, w, h)
        label(x + w / 2, y + h - (40 if "|" in text else 20), text, 19)

    def inv_icon(x, y, w, h):
        # Status ring like the LED ring on the inverter front; the house card colours it.
        cx_, cy_ = x + w / 2, y + 36
        add(f'<circle cx="{cx_}" cy="{cy_}" r="26" fill="#ffffff" stroke="#d7dbe0" stroke-width="2"/>'
            f'<circle id="inv-ring" cx="{cx_}" cy="{cy_}" r="26" fill="none" stroke="#43a047" stroke-width="5"/>'
            f'<path d="M{cx_ - 14},{cy_} q7,-12 14,0 t14,0" fill="none" stroke="#1b7f3a" stroke-width="2.4" stroke-linecap="round"/>')
    def bat_icon(x, y, w, h):
        # Status ring as on the inverter, with a battery inside whose fill shows the state of charge.
        cx_, cy_ = x + w / 2, y + 36
        add(f'<circle cx="{cx_}" cy="{cy_}" r="26" fill="#ffffff" stroke="#d7dbe0" stroke-width="2"/>'
            f'<circle id="bat-ring" cx="{cx_}" cy="{cy_}" r="26" fill="none" stroke="#43a047" stroke-width="5"/>'
            f'<rect x="{cx_ - 10}" y="{cy_ - 15}" width="20" height="32" rx="3" fill="#ffffff" stroke="#1b7f3a" stroke-width="1.8"/>'
            f'<rect x="{cx_ - 4}" y="{cy_ - 19}" width="8" height="4" rx="1" fill="#1b7f3a"/>'
            f'<rect id="bat-fill" x="{cx_ - 7}" y="{cy_ - 12 + 26 * .3:.1f}" width="14" height="{26 * .7:.1f}" rx="2" fill="#43a047" '
            f'data-top="{cy_ - 12}" data-h="26"/>')
    def meter_icon(x, y, w, h):
        add(f'<circle cx="{x + w / 2}" cy="{y + 32}" r="18" fill="#ffffff" stroke="#5a5f66" stroke-width="1.6"/>'
            f'<rect x="{x + w / 2 - 12}" y="{y + 26}" width="24" height="9" fill="#e9ecef" stroke="#5a5f66" stroke-width="1"/>')
    def pi_icon(x, y, w, h):
        add(f'<rect x="{x + w / 2 - 26}" y="{y + 12}" width="52" height="34" rx="4" fill="#2e8b57" stroke="#1d5e3a" stroke-width="1.4"/>'
            f'<rect x="{x + w / 2 - 8}" y="{y + 21}" width="16" height="16" fill="#1d1f22"/>'
            f'<circle cx="{x + w / 2 + 18}" cy="{y + 18}" r="2" fill="#f4c542"/><circle cx="{x + w / 2 - 18}" cy="{y + 40}" r="2" fill="#f4c542"/>')
    def router_icon(x, y, w, h):
        add(f'<rect x="{x + w / 2 - 24}" y="{y + 22}" width="48" height="14" rx="4" fill="#ffffff" stroke="{INFO}" stroke-width="1.6"/>'
            f'<line x1="{x + w / 2 - 14}" y1="{y + 22}" x2="{x + w / 2 - 20}" y2="{y + 8}" stroke="{INFO}" stroke-width="2"/>'
            f'<line x1="{x + w / 2 + 14}" y1="{y + 22}" x2="{x + w / 2 + 20}" y2="{y + 8}" stroke="{INFO}" stroke-width="2"/>')
    def load_icon(x, y, w, h):
        add(f'<circle cx="{x + w / 2}" cy="{y + 24}" r="12" fill="#fff3b0" stroke="#d08b00" stroke-width="1.6"/>'
            f'<rect x="{x + w / 2 - 6}" y="{y + 36}" width="12" height="8" fill="#9aa0a6"/>')

    INV = (185, 676, 190, 176); BAT = (405, 676, 170, 176); MTR = (600, 676, 160, 176); PI = (785, 676, 160, 136)
    RTR = (760, 325, 160, 100); LOAD = (690, 478, 180, 150)
    device(*INV, T["inv"], "#eaf6ee", "#1b7f3a", inv_icon)
    device(*BAT, T["bat"], "#eaf6ee", "#1b7f3a", bat_icon)
    device(*MTR, T["meter"], "#f1f2f4", "#5a5f66", meter_icon)
    device(*PI, T["ha"], "#eef4fd", INFO, pi_icon)
    device(*RTR, T["router"], "#eef4fd", INFO, router_icon)
    device(*LOAD, T["load"], "#fff8e1", "#d08b00", load_icon)

    # Grid: pylon outside on the right
    px = 1100
    add(f'<g stroke="#5a5f66" stroke-width="3" fill="none"><path d="M{px - 30},{GROUND} L{px},{GROUND - 210} L{px + 30},{GROUND}"/>'
        f'<line x1="{px - 40}" y1="{GROUND - 170}" x2="{px + 40}" y2="{GROUND - 170}"/><line x1="{px - 30}" y1="{GROUND - 130}" x2="{px + 30}" y2="{GROUND - 130}"/>'
        f'<path d="M{px - 22},{GROUND - 60} L{px + 18},{GROUND - 120} M{px + 22},{GROUND - 60} L{px - 18},{GROUND - 120}"/></g>')
    label(px, GROUND - 222, T["grid"], 20)

    # ---------------------------------------------------------------- lines
    # Electrical (energy): PV → inverter (DC), battery ↔ inverter (DC), inverter → meter (AC), meter → house load, meter → grid
    inv_x, inv_y, inv_w, inv_h = INV
    path([(290, 288), (290, inv_y)], EL, 5, pid="ln-pv")                                   # PV string down to the inverter
    path([(inv_x + inv_w, 740), (BAT[0], 740)], EL, 5, pid="ln-bat")                         # battery DC
    path([(280, inv_y + inv_h), (280, 860), (680, 860), (680, MTR[1] + MTR[3])], EL, 5, pid="ln-ac")  # inverter AC → meter (below the battery)
    path([(735, MTR[1]), (735, LOAD[1] + LOAD[3])], EL, 5, pid="ln-load")                    # meter → house load
    path([(MTR[0] + MTR[2], 830), (px, 830), (px, GROUND)], EL, 5, pid="ln-grid")          # meter → grid (below the Raspberry Pi)
    # Data (information): inverter ↔ router (Modbus TCP), Raspberry Pi ↔ router (LAN), router ↔ Internet
    path([(345, inv_y), (345, 656), (880, 656), (880, RTR[1] + RTR[3])], INFO, 3, "9 6", hops=(735,), pid="ln-modbus")
    path([(908, PI[1]), (908, RTR[1] + RTR[3])], INFO, 3, "9 6", pid="ln-pi")
    path([(RTR[0] + RTR[2], 375), (965, 375), (965, cy + 62)], INFO, 3, "9 6", pid="ln-net")
    # Line labels
    tag(290, 445, T["dc"], EL); tag(390, 712, T["dc"], EL); tag(470, 860, T["ac"], EL); tag(735, 648, T["ac"], EL); tag(1030, 830, T["ac"], EL)
    tag(560, 656, T["modbus"], INFO); tag(908, 560, T["lan"], INFO); tag(965, 300, T["lan"], INFO)

    # Legend
    ly = H - 8
    add(f'<line x1="24" y1="{ly - 4}" x2="70" y2="{ly - 4}" stroke="{EL}" stroke-width="5" stroke-linecap="round"/>')
    add(f'<text x="80" y="{ly}" font-size="16" fill="#1d1f22">{esc(T["l_el"])}</text>')
    add(f'<line x1="400" y1="{ly - 4}" x2="446" y2="{ly - 4}" stroke="{INFO}" stroke-width="3" stroke-dasharray="9 6" stroke-linecap="round"/>')
    add(f'<text x="456" y="{ly}" font-size="16" fill="#1d1f22">{esc(T["l_info"])}</text>')
    add('</svg>')
    return "".join(o)
