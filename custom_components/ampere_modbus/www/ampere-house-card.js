/*
 * Ampere House Card – the whole system at a glance: house with PV on the roof,
 * inverter, battery, meter and Home Assistant in the basement, live values and
 * moving energy lines in the direction of the flow.
 * Part of SAJ H2 Storage HEMS. No third-party libraries.
 *
 * Configuration (all optional):
 *   type: custom:ampere-house-card
 *   entity: sensor.<name>_activity   # activity sensor; otherwise found automatically
 *   title: Whole system
 *
 * The picture is the system picture of the user guide, served by the integration at
 * /ampere_modbus/help/system-house.<lang>.svg. Its energy lines carry ids (ln-pv, ln-bat,
 * ln-ac, ln-load, ln-grid) and its data lines (ln-modbus, ln-pi, ln-net); the drawing
 * direction of a line is its positive flow direction.
 */

const HC_VERSION = "1.1.0";
const HC_ACCENT = "var(--primary-color, #03a9f4)";
const HC_TEXT = {
  de: {
    v_pv: "PV", v_bat: "Speicher", v_house: "Haus", v_grid: "Netz", v_inv: "Wechselrichter",
    pick_desc: "Haus mit PV, Speicher und Home Assistant – Live-Werte und Energiefluss",
    title: "Gesamtsystem", charge: "lädt", discharge: "entlädt", idle: "Ruhe", import: "Bezug", export: "Einspeisung",
    offline: "keine Verbindung", online: "verbunden", ac: "AC",
    st_grid: "Netzbetrieb", st_island: "Inselbetrieb", st_fault: "Störung", st_wait: "Standby", st_unknown: "unbekannt",
    conn_grid: "netzgekoppelt", conn_island: "Inselbetrieb", grid_cut: "Netz getrennt",
    tib_ok: "Tibber: Preise aktuell", tib_bad: "Tibber: keine Preise",
    notFound: "Kein Aktivitätsprotokoll-Sensor gefunden. Bitte Integration ab Version 2.4.0b2 verwenden.",
    noPicture: "Schaubild nicht geladen – Integration ab Version 2.4.0b2 nötig.",
    summary: "PV {pv}, Speicher {soc} ({bat}), Netz {grid}, Haus {house}",
  },
  en: {
    v_pv: "PV", v_bat: "Battery", v_house: "House", v_grid: "Grid", v_inv: "Inverter",
    pick_desc: "House with PV, battery and Home Assistant – live values and energy flow",
    title: "Whole system", charge: "charging", discharge: "discharging", idle: "idle", import: "import", export: "export",
    offline: "no connection", online: "connected", ac: "AC",
    st_grid: "on grid", st_island: "island mode", st_fault: "fault", st_wait: "standby", st_unknown: "unknown",
    conn_grid: "grid-connected", conn_island: "island mode", grid_cut: "grid disconnected",
    tib_ok: "Tibber: prices current", tib_bad: "Tibber: no prices",
    notFound: "No activity log sensor found. Use integration 2.4.0b2 or newer.",
    noPicture: "System picture not loaded – integration 2.4.0b2 or newer needed.",
    summary: "PV {pv}, battery {soc} ({bat}), grid {grid}, house {house}",
  },
  zh: {
    v_pv: "光伏", v_bat: "电池", v_house: "家庭", v_grid: "电网", v_inv: "逆变器",
    pick_desc: "带光伏、储能和 Home Assistant 的房屋——实时数值与能量流",
    title: "整体系统", charge: "充电", discharge: "放电", idle: "静置", import: "购电", export: "馈网",
    offline: "无连接", online: "已连接", ac: "交流",
    st_grid: "并网运行", st_island: "离网运行", st_fault: "故障", st_wait: "待机", st_unknown: "未知",
    conn_grid: "并网", conn_island: "离网运行", grid_cut: "电网已断开",
    tib_ok: "Tibber：电价最新", tib_bad: "Tibber：无电价",
    notFound: "未找到活动日志传感器。请使用集成 2.4.0b2 或更新版本。",
    noPicture: "示意图未加载——需要集成 2.4.0b2 或更新版本。",
    summary: "光伏 {pv}，电池 {soc}（{bat}），电网 {grid}，家庭 {house}",
  },
  ja: {
    v_pv: "太陽光", v_bat: "蓄電池", v_house: "家", v_grid: "系統", v_inv: "インバーター",
    pick_desc: "太陽光・蓄電池・Home Assistant のある家 – ライブ値とエネルギーの流れ",
    title: "システム全体", charge: "充電中", discharge: "放電中", idle: "待機", import: "買電", export: "売電",
    offline: "接続なし", online: "接続中", ac: "AC",
    st_grid: "系統連系", st_island: "自立運転", st_fault: "故障", st_wait: "待機", st_unknown: "不明",
    conn_grid: "系統連系", conn_island: "自立運転", grid_cut: "系統切り離し",
    tib_ok: "Tibber：価格は最新", tib_bad: "Tibber：価格なし",
    notFound: "アクティビティログのセンサーが見つかりません。統合 2.4.0b2 以降を使用してください。",
    noPicture: "システム図を読み込めません – 統合 2.4.0b2 以降が必要です。",
    summary: "太陽光 {pv}、蓄電池 {soc}（{bat}）、系統 {grid}、家 {house}",
  },
};
const HC_LOCALES = { de: "de-DE", en: "en-US", zh: "zh-CN", ja: "ja-JP" };
// Below this power (W) a line counts as idle and does not move.
const HC_IDLE_W = 30;

// Help button: opens the user guide (served by the integration) at the section of this card.
function hcHelp(lang, section) {
  const page = lang === "de" ? "de" : lang === "zh" ? "zh-Hans" : "en";
  const label = ({ de: "Hilfe", en: "Help", zh: "帮助", ja: "ヘルプ" })[lang] || "Help";
  return `<a class="help" href="/ampere_modbus/help/${page}.html#${section}" target="_blank" rel="noopener" aria-label="${label}" title="${label}"><span aria-hidden="true">?</span></a>`;
}
// Card language: German, Chinese, Japanese or English (every other language → English).
function hcLang(hass) {
  const code = String(hass?.locale?.language || hass?.language || "en").toLowerCase();
  if (code.startsWith("de")) return "de";
  if (code.startsWith("zh")) return "zh";
  if (code.startsWith("ja")) return "ja";
  return "en";
}
const hcEsc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// Places of the live values and of the tap areas in picture coordinates (viewBox 1200 × 900).
const HC_SPOTS = {
  pv: { x: 760, y: 112, box: [375, 140, 450, 160], key: "pv" },
  inv: { x: 425, y: 752, box: [360, 670, 130, 150], key: "plan" },
  bat: { x: 575, y: 750, box: [520, 670, 110, 150], key: "soc" },
  meter: { x: 710, y: 750, box: [660, 670, 100, 150], key: "grid" },
  load: { x: 730, y: 571, box: [680, 480, 100, 100], key: "house" },
  grid: { x: 1080, y: 392, box: [1030, 400, 100, 240], key: "grid" },
  ha: { box: [778, 680, 92, 100], key: "activity" },          // tap only: opens the activity log
  net: { x: 1040, y: 214, box: [940, 90, 200, 110], key: "plan" },
};

/* ---- Sky: position of sun and moon and the moon phase (low precision, good to about a degree).
   Adapted from SunCalc, Copyright (c) 2026, Volodymyr Agafonkin, BSD-2-Clause;
   full notice in THIRD_PARTY_NOTICES.md. ---- */
const HC_RAD = Math.PI / 180, HC_E = HC_RAD * 23.4397;
const hcDays = (date) => date.valueOf() / 86400000 - 0.5 + 2440588 - 2451545;
const hcRa = (l, b) => Math.atan2(Math.sin(l) * Math.cos(HC_E) - Math.tan(b) * Math.sin(HC_E), Math.cos(l));
const hcDec = (l, b) => Math.asin(Math.sin(b) * Math.cos(HC_E) + Math.cos(b) * Math.sin(HC_E) * Math.sin(l));
function hcSunCoords(d) {
  const m = HC_RAD * (357.5291 + 0.98560028 * d);
  const c = HC_RAD * (1.9148 * Math.sin(m) + 0.02 * Math.sin(2 * m) + 0.0003 * Math.sin(3 * m));
  const l = m + c + HC_RAD * 102.9372 + Math.PI;
  return { ra: hcRa(l, 0), dec: hcDec(l, 0) };
}
function hcMoonCoords(d) {
  const l0 = HC_RAD * (218.316 + 13.176396 * d), m = HC_RAD * (134.963 + 13.064993 * d), f = HC_RAD * (93.272 + 13.22935 * d);
  const l = l0 + HC_RAD * 6.289 * Math.sin(m), b = HC_RAD * 5.128 * Math.sin(f);
  return { ra: hcRa(l, b), dec: hcDec(l, b), dist: 385001 - 20905 * Math.cos(m) };
}
/** Where a body stands on the picture's sky: share of its way from rising (0) to setting (1) and its height
 *  relative to today's highest point (1 = culmination, below 0 = under the horizon). */
function hcSkyPlace(c, d, lat, lon, h0) {
  const phi = HC_RAD * lat;
  let ha = HC_RAD * (280.16 + 360.9856235 * d) + HC_RAD * lon - c.ra;          // hour angle
  ha = Math.atan2(Math.sin(ha), Math.cos(ha));                                 // -π … π, 0 = due south
  const alt = Math.asin(Math.sin(phi) * Math.sin(c.dec) + Math.cos(phi) * Math.cos(c.dec) * Math.cos(ha));
  const top = Math.asin(Math.min(1, Math.cos(phi - c.dec)));                    // height at culmination
  const cosH0 = (Math.sin(h0) - Math.sin(phi) * Math.sin(c.dec)) / (Math.cos(phi) * Math.cos(c.dec));
  const half = cosH0 <= -1 ? Math.PI : cosH0 >= 1 ? 0.0001 : Math.acos(cosH0); // half the time above the horizon
  return { alt, share: (ha + half) / (2 * half), height: (Math.sin(alt) - Math.sin(h0)) / Math.max(0.05, Math.sin(top) - Math.sin(h0)) };
}
/** Sun and moon for a moment and a place: places on the sky, sun height in degrees, moon phase (0 new, 0.5 full). */
function hcSky(date, lat, lon) {
  const d = hcDays(date), s = hcSunCoords(d), m = hcMoonCoords(d);
  const sun = hcSkyPlace(s, d, lat, lon, -0.833 * HC_RAD), moon = hcSkyPlace(m, d, lat, lon, 0.133 * HC_RAD);
  const phi = Math.acos(Math.sin(s.dec) * Math.sin(m.dec) + Math.cos(s.dec) * Math.cos(m.dec) * Math.cos(s.ra - m.ra));
  const inc = Math.atan2(149598000 * Math.sin(phi), m.dist - 149598000 * Math.cos(phi));
  const angle = Math.atan2(Math.cos(s.dec) * Math.sin(s.ra - m.ra),
    Math.sin(s.dec) * Math.cos(m.dec) - Math.cos(s.dec) * Math.sin(m.dec) * Math.cos(s.ra - m.ra));
  return { sun, moon, sunAlt: sun.alt / HC_RAD, phase: 0.5 + 0.5 * inc * (angle < 0 ? -1 : 1) / Math.PI };
}
/** Path of the lit part of the moon, radius r, phase p (0 new, 0.25 first quarter, 0.5 full, 0.75 last quarter).
 *  Seen from the northern half of the earth the waxing moon is lit on the right; ``south`` mirrors it. */
function hcMoonPath(r, p, south) {
  const k = Math.cos(2 * Math.PI * p), rx = Math.abs(k) * r, waxing = (p % 1) < 0.5;
  let right = waxing !== !!south;                                               // lit limb on the right?
  // Outer half circle on the lit side, back along the terminator (an ellipse with half width |k|·r).
  const outer = right ? 1 : 0;
  const term = right ? (k > 0 ? 0 : 1) : (k > 0 ? 1 : 0);
  return `M0,${-r} A${r},${r} 0 0 ${outer} 0,${r} A${rx.toFixed(2)},${r} 0 0 ${term} 0,${-r} Z`;
}

class AmpereHouseCard extends HTMLElement {
  /** Default configuration for the card picker (everything is found automatically). */
  static getStubConfig() { return {}; }
  /** Store the YAML configuration of the card. */
  setConfig(config) {
    this._config = { ...(config || {}) };
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }
  /** Approximate height in rows for the masonry dashboard. */
  getCardSize() { return 8; }
  /** Size hints for the sections dashboard. */
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

  /** Home Assistant pushes a new state object: build once, then update only values and lines. */
  /** Move sun and moon once a minute, also when no state changes. */
  connectedCallback() {
    if (!this._tick) this._tick = setInterval(() => { if (this._hass && this._built) this._sky(); }, 60000);
  }

  disconnectedCallback() {
    clearInterval(this._tick);
    this._tick = null;
  }

  set hass(hass) {
    this._hass = hass;
    const lang = this._lang();
    if (!this._built || this._builtLang !== lang) this._build(lang);
    this._update();
  }

  /** Card language (de/en/zh/ja) from the viewer's profile. */
  _lang() { return hcLang(this._hass); }
  /** Translated UI text for key, with {placeholders} filled in. */
  _t(k, vars) {
    let s = HC_TEXT[this._lang()][k] ?? HC_TEXT.en[k] ?? k;
    if (vars) for (const [a, b] of Object.entries(vars)) s = s.split(`{${a}}`).join(b);
    return s;
  }

  /** Entity id of the activity sensor (configured or found by its marker attribute). */
  _activityId() {
    if (this._config?.entity) return this._config.entity;
    if (this._autoId && this._hass?.states[this._autoId]) return this._autoId;
    const hit = Object.values(this._hass?.states || {}).find((s) => s.attributes?.ampere_activity === true);
    this._autoId = hit?.entity_id;
    return this._autoId;
  }

  /** Entity ids of flows, state of charge and plan (from the activity sensor). */
  _ids() {
    const id = this._activityId();
    const ids = { ...(this._hass?.states[id]?.attributes?.entities || {}) };
    ids.activity = id;
    if (!ids.soc && ids.soc_alt) ids.soc = ids.soc_alt;
    return ids;
  }

  /** Current numeric state of an entity, or null (also while unavailable). */
  _val(id) {
    const v = parseFloat(this._hass?.states[id]?.state);
    return Number.isFinite(v) ? v : null;
  }

  /** Power in kW for the card language ('–' when missing). */
  _kw(w) {
    if (w === null || w === undefined) return "–";
    const kw = Math.abs(w) / 1000;
    return `${kw.toLocaleString(HC_LOCALES[this._lang()], { minimumFractionDigits: kw < 1 ? 2 : 1, maximumFractionDigits: kw < 1 ? 2 : 1 })} kW`;
  }

  /** Build the card: frame, picture (fetched once per language) and the overlay for values and taps. */
  _build(lang) {
    this._built = true;
    this._builtLang = lang;
    const title = this._config.title || this._t("title");
    this.shadowRoot.innerHTML = `
      <ha-card>
        <div class="head"><span class="tgrp"><span class="title">${hcEsc(title)}</span>${hcHelp(lang, "s2")}</span>
          <span class="pill" id="conn"></span></div>
        <div class="stage" role="img" id="stage">
          <div class="pic" id="pic"></div>
          <svg class="over" viewBox="0 0 1200 900" id="over" aria-hidden="false"></svg>
        </div>
        <div class="vals" id="vals"></div>
        <div class="plan" id="plan"></div>
      </ha-card>${this._style()}`;
    // Tap areas: open the details of the matching entity.
    const over = this.shadowRoot.getElementById("over");
    const ns = "http://www.w3.org/2000/svg";
    for (const [name, s] of Object.entries(HC_SPOTS)) {
      const r = document.createElementNS(ns, "rect");
      const [x, y, w, h] = s.box;
      Object.entries({ x, y, width: w, height: h, rx: 10, class: "hit", tabindex: 0, role: "button", "data-k": s.key, id: `hit-${name}` })
        .forEach(([k, v]) => r.setAttribute(k, v));
      const open = () => this._more(s.key);
      r.addEventListener("click", open);
      r.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
      over.appendChild(r);
    }
    for (const name of ["pv", "inv", "bat", "meter", "load", "grid", "net"]) {
      const g = document.createElementNS(ns, "g");
      g.setAttribute("id", `val-${name}`);
      g.setAttribute("class", "val");
      over.appendChild(g);
    }
    this._loadPicture(lang);
  }

  /** Fetch the system picture of the viewer's language and put it inline (so its lines can move). */
  async _loadPicture(lang) {
    const file = lang === "de" ? "de" : lang === "zh" ? "zh-Hans" : "en";
    const pic = this.shadowRoot.getElementById("pic");
    try {
      const resp = await fetch(`/ampere_modbus/help/system-house.${file}.svg`, { cache: "force-cache" });
      if (!resp.ok) throw new Error(String(resp.status));
      const text = await resp.text();
      // Our own static file; scripts and event attributes are removed anyway.
      const doc = new DOMParser().parseFromString(text, "image/svg+xml");
      const svg = doc.documentElement;
      if (svg.nodeName.toLowerCase() !== "svg") throw new Error("not an SVG");
      svg.querySelectorAll("script, foreignObject").forEach((n) => n.remove());
      svg.querySelectorAll("*").forEach((n) => [...n.attributes].forEach((a) => {
        if (/^on/i.test(a.name) || (/href$/i.test(a.name) && /^\s*javascript:/i.test(a.value))) n.removeAttribute(a.name);
      }));
      svg.removeAttribute("width");
      svg.removeAttribute("height");
      svg.setAttribute("aria-hidden", "true");
      pic.replaceChildren(document.importNode(svg, true));
      this._update();
    } catch (err) {
      pic.innerHTML = `<div class="err">${hcEsc(this._t("noPicture"))}</div>`;
    }
  }

  /** Open the details dialog of an entity. */
  _more(key) {
    const id = this._ids()[key];
    if (!id) return;
    this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: id }, bubbles: true, composed: true }));
  }

  /** One value pill (two short lines at most) at a place of the picture. */
  _pill(name, lines, tone) {
    const g = this.shadowRoot.getElementById(`val-${name}`);
    if (!g) return;
    const s = HC_SPOTS[name];
    const w = Math.max(...lines.map((l) => l.length)) * 8.6 + 22;
    const h = 22 + (lines.length - 1) * 17;
    g.setAttribute("class", `val ${tone || ""}`);
    g.innerHTML = `<rect x="${s.x - w / 2}" y="${s.y - 15}" width="${w}" height="${h}" rx="11"/>` +
      lines.map((l, i) => `<text x="${s.x}" y="${s.y + 1 + i * 17}" text-anchor="middle">${hcEsc(l)}</text>`).join("");
  }

  /** Make a line move with the flow: forward, backward or idle; faster at higher power. */
  _line(id, w, active) {
    const el = this.shadowRoot.getElementById(id);
    if (!el) return;
    el.classList.add("ln");
    const on = active && w !== null && Math.abs(w) >= HC_IDLE_W;
    el.classList.toggle("flow", on);
    el.classList.toggle("rev", on && w < 0);
    el.classList.toggle("idle", !on);
    if (on) el.style.animationDuration = `${Math.max(0.5, 2.6 - Math.log10(Math.abs(w)) * 0.55).toFixed(2)}s`;
  }

  /** Colour of a status ring (inverter or battery); ``blink`` lets it pulse. */
  _ring(id, colour, blink) {
    const el = this.shadowRoot.getElementById(id);
    if (!el) return;
    el.setAttribute("stroke", colour);
    el.classList.toggle("pulse", !!blink);
  }

  /** Fill level of the battery symbol from the state of charge (green, amber below 30 %, red below 15 %). */
  _fill(soc) {
    const el = this.shadowRoot.getElementById("bat-fill");
    if (!el) return;
    const top = Number(el.dataset.top), full = Number(el.dataset.h);
    const share = soc === null ? 0 : Math.max(0, Math.min(100, soc)) / 100;
    el.setAttribute("y", (top + full * (1 - share)).toFixed(1));
    el.setAttribute("height", (full * share).toFixed(1));
    el.setAttribute("fill", soc === null ? "#bdbdbd" : soc < 15 ? "#e53935" : soc < 30 ? "#f9a825" : "#43a047");
  }

  /** PV modules lit in proportion to PV power / installed power: bright glass with a glint, the rest dark. */
  _modules(pv) {
    const kwp = Number(this._hass.states[this._activityId()]?.attributes?.pv_kwp) || 0;
    const mods = [...this.shadowRoot.querySelectorAll('[id^="pv-"]')];
    if (!mods.length) return;
    const lit = kwp > 0 && pv !== null ? Math.max(0, Math.min(1, pv / (kwp * 1000))) * mods.length : 0;
    mods.forEach((el, i) => {
      const n = Number(el.id.slice(3));
      const part = Math.max(0, Math.min(1, lit - n));            // 1 = fully lit, between 0 and 1 for the last one
      el.setAttribute("fill", part >= 0.5 ? "url(#pvlit)" : "url(#pvg)");
      const g = this.shadowRoot.getElementById(`pvs-${n}`);
      if (g) g.setAttribute("opacity", (0.6 * part).toFixed(2));
    });
  }

  /** Sky after the clock and the place set in Home Assistant: the sun walks from sunrise (left horizon) over its
   *  highest point to sunset (right horizon), the moon likewise with its current phase; day, dusk and night sky. */
  _sky() {
    const root = this.shadowRoot;
    const num = (v, d) => (v !== null && v !== undefined && v !== "" && Number.isFinite(Number(v)) ? Number(v) : d);
    const lat = num(this._hass.config?.latitude, 51), lon = num(this._hass.config?.longitude, 10);
    const now = this._now ? this._now() : new Date();
    const sky = hcSky(now, lat, lon);
    // Picture: horizon at y 640, highest point at y 66 (above the PV labels), from x 70 (rising) to x 1130 (setting).
    const place = (p) => [70 + Math.max(-0.05, Math.min(1.05, p.share)) * 1060, 640 + 10 - Math.max(-0.25, Math.min(1, p.height)) * (640 + 10 - 66)];
    const sunG = root.getElementById("sun-g"), moonG = root.getElementById("moon-g");
    const [sx, sy] = place(sky.sun);
    const sunUp = sky.sun.height > -0.1 && sky.sun.share > -0.05 && sky.sun.share < 1.05;
    if (sunG) { sunG.setAttribute("transform", `translate(${sx.toFixed(1)},${sy.toFixed(1)}) scale(.8)`); sunG.setAttribute("opacity", sunUp ? "1" : "0"); }
    // Light beams from the sun onto the roof while the sun stands clearly above the horizon.
    root.querySelectorAll(".beam").forEach((el) => {
      el.setAttribute("x1", (sx + 40).toFixed(1)); el.setAttribute("y1", (sy + 24).toFixed(1));
      el.setAttribute("opacity", sky.sunAlt > 3 ? ".85" : "0");
    });
    const night = sky.sunAlt < -6, dusk = !night && sky.sunAlt < 4;
    const bg = root.getElementById("sky-bg");
    if (bg) bg.setAttribute("fill", night ? "url(#skynight)" : dusk ? "url(#skydusk)" : "url(#sky)");
    const stars = root.getElementById("stars");
    if (stars) stars.setAttribute("opacity", night ? "1" : dusk ? ".35" : "0");
    if (moonG) {
      const [mx, my] = place(sky.moon);
      const moonUp = sky.moon.height > -0.1 && sky.moon.share > -0.05 && sky.moon.share < 1.05;
      moonG.setAttribute("transform", `translate(${mx.toFixed(1)},${my.toFixed(1)})`);
      moonG.setAttribute("opacity", moonUp ? (night ? "1" : ".75") : "0");
      const lit = root.getElementById("moon-lit"), disc = root.getElementById("moon-disc");
      if (lit) lit.setAttribute("d", hcMoonPath(26, sky.phase, lat < 0));
      if (disc) disc.setAttribute("opacity", night ? ".55" : ".12");
      moonG.dataset.phase = sky.phase.toFixed(3);
    }
  }

  /** Update values, line movement, connection state and plan text. */
  _update() {
    if (!this.shadowRoot || !this._built) return;
    const ids = this._ids();
    const conn = this.shadowRoot.getElementById("conn");
    const root0 = this.shadowRoot.getElementById("stage") || this.shadowRoot.host;
    if (!ids.activity) {
      this.shadowRoot.getElementById("plan").innerHTML = `<div class="err">${hcEsc(this._t("notFound"))}</div>`;
      return;
    }
    const pv = this._val(ids.pv), bat = this._val(ids.battery), grid = this._val(ids.grid), house = this._val(ids.house);
    const soc = this._val(ids.soc);
    const online = pv !== null || bat !== null || grid !== null;
    const ac = pv !== null && bat !== null ? pv - bat : null;   // inverter AC side: + towards the meter
    // Values.
    this._pill("pv", [this._kw(pv)], pv && pv >= HC_IDLE_W ? "sun" : "");
    // Arrow: ↓ towards the meter (inverter delivers), ↑ from the meter (grid charging).
    const raw = this._val(ids.status);
    const invState = !online ? "off" : raw === null ? "unknown" : raw === 4 || raw === 2 ? "grid" : raw === 3 ? "island" : raw === 5 ? "fault" : "wait";
    const invWord = { grid: this._t("st_grid"), island: this._t("st_island"), fault: this._t("st_fault"), wait: this._t("st_wait"), unknown: this._t("st_unknown"), off: this._t("offline") }[invState];
    this._pill("inv", [`${this._t("ac")} ${ac !== null && ac <= -HC_IDLE_W ? "↑" : ac !== null && ac >= HC_IDLE_W ? "↓" : ""} ${this._kw(ac)}`.replace(/\s+/g, " "), invWord]);
    this._ring("inv-ring", { grid: "#43a047", island: "#1e6fd9", fault: "#e53935", wait: "#f9a825", unknown: "#9e9e9e", off: "#9e9e9e" }[invState], invState === "island" || invState === "fault");
    const batState = bat === null ? "" : bat >= HC_IDLE_W ? this._t("charge") : bat <= -HC_IDLE_W ? this._t("discharge") : this._t("idle");
    this._pill("bat", [`${soc === null ? "–" : Math.round(soc)} %`, `${batState} ${bat !== null && Math.abs(bat) >= HC_IDLE_W ? this._kw(bat) : ""}`.trim()], "ok");
    const health = this._hass.states[ids.battery_health]?.state;
    const batColour = !online ? "#9e9e9e" : health === "fault" ? "#e53935" : health === "warning" ? "#f9a825" : health === "ok" ? "#43a047" : "#9e9e9e";
    this._ring("bat-ring", batColour, online && bat !== null && Math.abs(bat) >= HC_IDLE_W);
    this._fill(soc);
    const gridWord = grid === null ? "" : grid >= HC_IDLE_W ? this._t("import") : grid <= -HC_IDLE_W ? this._t("export") : "";
    // House connection: coupled to the grid, or island mode (inverter feeds the house alone, grid separated).
    const island = online && raw === 3;
    this._pill("meter", [this._kw(grid), island ? this._t("conn_island") : online ? this._t("conn_grid") : ""].filter(Boolean),
      island ? "info" : online ? "ok" : "");
    root0.classList.toggle("island", island);
    this._pill("load", [this._kw(house)]);
    // The pylon is right of the house: export flows right (→), import flows left (←).
    const gridText = grid !== null && grid <= -HC_IDLE_W ? `${gridWord} ${this._kw(grid)} →`
      : grid !== null && grid >= HC_IDLE_W ? `← ${gridWord} ${this._kw(grid)}` : this._kw(grid);
    this._pill("grid", [island ? this._t("grid_cut") : gridText], island ? "" : grid !== null && grid <= -HC_IDLE_W ? "ok" : grid !== null && grid >= HC_IDLE_W ? "imp" : "");
    this._modules(pv);
    this._sky();
    // Energy lines in the drawing direction = positive flow.
    this._line("ln-pv", pv, online);
    this._line("ln-bat", bat, online);
    this._line("ln-ac", ac, online);
    this._line("ln-load", house, online);
    this._line("ln-grid", grid === null || island ? null : -grid, online && !island);   // drawn meter → grid: export is positive
    const gl = this.shadowRoot.getElementById("ln-grid");
    if (gl) gl.classList.toggle("cut", island);
    // Data lines move slowly while the inverter answers.
    // Data lines: Modbus while the inverter answers, LAN of the Pi always (the card runs), internet while prices come in.
    const plan0 = this._hass.states[ids.plan];
    const priceOk = plan0 ? plan0.attributes?.price_ok !== false && plan0.state !== "no_prices" : false;
    for (const [id, ok] of [["ln-modbus", online], ["ln-pi", true], ["ln-net", priceOk]]) {
      const el = this.shadowRoot.getElementById(id);
      if (el) { el.classList.add("data"); el.classList.toggle("live", ok); el.classList.toggle("down", !ok); }
    }
    this._pill("net", [priceOk ? this._t("tib_ok") : this._t("tib_bad")], priceOk ? "info" : "imp");
    this._list([
      ["pv", "mdi:solar-power-variant", this._t("v_pv"), this._kw(pv), "", pv !== null && pv >= HC_IDLE_W ? "sun" : ""],
      ["soc", "mdi:home-battery-outline", this._t("v_bat"), soc === null ? "–" : `${Math.round(soc)} %`,
        `${batState} ${bat !== null && Math.abs(bat) >= HC_IDLE_W ? this._kw(bat) : ""}`.trim(), "ok"],
      ["house", "mdi:home-lightning-bolt-outline", this._t("v_house"), this._kw(house), "", ""],
      ["grid", "mdi:transmission-tower", this._t("v_grid"), island ? "–" : this._kw(grid), island ? this._t("grid_cut") : gridWord,
        island ? "" : grid !== null && grid <= -HC_IDLE_W ? "ok" : grid !== null && grid >= HC_IDLE_W ? "imp" : ""],
      ["plan", "mdi:sine-wave", this._t("v_inv"), invWord, "", ""],
    ]);
    conn.textContent = online ? this._t("online") : this._t("offline");
    conn.className = `pill ${online ? "on" : "off"}`;
    // Plan text of grid charging in the viewer's language.
    const plan = this._hass.states[ids.plan];
    const all = plan?.attributes?.messages;
    const text = (all && all[{ zh: "zh-Hans" }[this._lang()] || this._lang()]) || plan?.attributes?.message || "";
    this.shadowRoot.getElementById("plan").textContent = text;
    this.shadowRoot.getElementById("stage").setAttribute("aria-label", this._t("summary", {
      pv: this._kw(pv), soc: soc === null ? "–" : `${Math.round(soc)} %`, bat: batState || "–",
      grid: `${gridWord} ${this._kw(grid)}`.trim(), house: this._kw(house) }));
  }

  /** Values as a list in large print (shown instead of the small pills on narrow screens). */
  _list(rows) {
    const box = this.shadowRoot.getElementById("vals");
    if (!box) return;
    const html = rows.map(([key, icon, label, value, sub, tone]) => `
      <button class="v ${tone}" data-k="${hcEsc(key)}"><ha-icon icon="${icon}"></ha-icon>
        <span class="vl">${hcEsc(label)}</span><b>${hcEsc(value)}</b>${sub ? `<small>${hcEsc(sub)}</small>` : ""}</button>`).join("");
    if (box.dataset.html === html) return;
    box.dataset.html = html;
    box.innerHTML = html;
    box.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => this._more(b.dataset.k)));
  }

  /** CSS of the card (theme variables, accessibility layer, flow animation). */
  _style() {
    return `<style>
      :host { display: block; }
      ha-card { display: block; overflow: hidden; container-type: inline-size; }
      .head { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 12px 16px;
        background: ${HC_ACCENT}; color: #fff; }
      .tgrp { display: flex; align-items: center; gap: 8px; min-width: 0; }
      .title { font-size: 1.1em; font-weight: 600; }
      .help { display: inline-flex; align-items: center; justify-content: center; width: 28px; height: 28px; border-radius: 50%;
        border: 1.5px solid currentColor; color: inherit; text-decoration: none; font-weight: 700; min-width: 28px; }
      .help:focus-visible { outline: 2px solid #fff; outline-offset: 2px; }
      .pill { font-size: .85em; font-weight: 600; padding: 3px 10px; border-radius: 12px; background: rgba(255,255,255,.92); }
      .pill.on { color: #1b7f3a; } .pill.off { color: #b3261e; }
      .stage { position: relative; width: 100%; aspect-ratio: 4 / 3; }
      .pic, .over { position: absolute; inset: 0; width: 100%; height: 100%; }
      .pic svg { width: 100%; height: 100%; display: block; }
      .pic .ttl { display: none; }   /* the card header already shows the title */
      .plan { padding: 10px 16px 14px; color: var(--primary-text-color); line-height: 1.4; font-size: .95em; }
      .err { padding: 12px 16px; color: var(--error-color, #db4437); }
      .hit { fill: transparent; cursor: pointer; }
      .hit:focus-visible { outline: none; stroke: ${HC_ACCENT}; stroke-width: 4; }
      .val rect { fill: #ffffff; stroke: #1d1f22; stroke-opacity: .25; stroke-width: 1.2; }
      .val text { font: 600 14.5px Roboto, Arial, "Noto Sans SC", sans-serif; fill: #1d1f22; }
      .val.sun rect { stroke: #e07a1f; stroke-opacity: 1; }
      .val.ok rect { stroke: #1b7f3a; stroke-opacity: 1; }
      .ln.cut { stroke: #9e9e9e !important; stroke-dasharray: 2 10; opacity: .6; }
      .val.imp rect { stroke: #e53935; stroke-opacity: 1; }
      .val.info rect { stroke: #1e6fd9; stroke-opacity: 1; }
      .pulse { animation: hc-pulse 2s ease-in-out infinite; }
      @keyframes hc-pulse { 50% { stroke-opacity: .35; } }
      [id^="pvs-"], [id^="pv-"], #sky-bg, #stars, #moon-g, #bat-fill { transition: opacity .8s, fill .8s, y .8s, height .8s; }
      .val { pointer-events: none; }
      /* Energy lines: moving dashes in the flow direction; idle lines fade. */
      .ln { transition: opacity .4s; }
      .ln.flow { stroke-dasharray: 16 11; animation: hc-flow 1.6s linear infinite; }
      .ln.rev { animation-direction: reverse; }
      .ln.idle { opacity: .35; }
      .data.live { animation: hc-data 3s linear infinite; }
      .data.down { stroke: #b3261e; opacity: .7; }
      @keyframes hc-flow { to { stroke-dashoffset: -27; } }   /* one period of the 16 11 dashes */
      @keyframes hc-data { to { stroke-dashoffset: -30; } }   /* two periods of the 9 6 dashes */
      /* Narrow screens (phones): the pills would be too small to read, so the values come as a list. */
      .vals { display: none; }
      @container (max-width: 600px) {
        .val { display: none; }
        .vals { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; padding: 12px 12px 0; }
        .v { font: inherit; color: var(--primary-text-color); background: var(--secondary-background-color, #f3f3f3);
          border: 0; border-radius: 12px; padding: 10px 12px; text-align: left; cursor: pointer;
          display: grid; grid-template-columns: auto 1fr; grid-template-areas: "i l" "i b" "i s"; column-gap: 10px; align-items: center; }
        .v ha-icon { grid-area: i; --mdc-icon-size: 28px; color: var(--secondary-text-color); }
        .v .vl { grid-area: l; font-size: 1em; color: var(--secondary-text-color); }
        .v b { grid-area: b; font-size: 1.55em; line-height: 1.15; }
        .v small { grid-area: s; font-size: .95em; color: var(--secondary-text-color); }
        .v:last-child { grid-column: 1 / -1; }
        .v.sun b { color: #e07a1f; } .v.ok b { color: #1b7f3a; } .v.imp b { color: #d9480f; }
        .plan { font-size: 1.05em; }
      }
      @media (prefers-reduced-motion: reduce) {
        .ln.flow, .data.live, .pulse { animation: none; }
      }
    </style>`;
  }
}


// Keep the view steady while the card rebuilds its content: same scroll position, same height until the new
// content has settled, focus back on the control that had it. Shared by all cards of the integration.
window.__ampereKeepView ||= (proto, name) => {
  const orig = proto[name];
  if (typeof orig !== "function" || orig.__ampKept) return;
  const wrapped = function (...args) {
    const root = this.shadowRoot;
    // Scroll positions of the page and of every scrolling container above the card (also across shadow roots).
    const boxes = [];
    for (let n = this; n; n = n.parentNode || n.host) if (n.nodeType === 1 && n.scrollTop) boxes.push([n, n.scrollTop]);
    const sx = window.scrollX, sy = window.scrollY;
    // The control with the focus, found again by tag, classes, data and position.
    let focus = null;
    const act = root?.activeElement;
    if (act) {
      const sel = act.tagName.toLowerCase() + [...act.classList].map((c) => "." + CSS.escape(c)).join("")
        + [...act.attributes].filter((a) => a.name.startsWith("data-")).map((a) => `[${a.name}="${CSS.escape(a.value)}"]`).join("");
      focus = [sel, [...root.querySelectorAll(sel)].indexOf(act)];
    }
    const h = this.offsetHeight;
    if (h) this.style.minHeight = `${h}px`;
    const out = orig.apply(this, args);
    const restore = () => {
      for (const [n, t] of boxes) if (n.scrollTop !== t) n.scrollTop = t;
      if (window.scrollX !== sx || window.scrollY !== sy) window.scrollTo(sx, sy);
    };
    restore();
    if (focus && root && !root.activeElement) root.querySelectorAll(focus[0])[focus[1]]?.focus({ preventScroll: true });
    requestAnimationFrame(restore);
    // Release the height once new data had time to arrive; a real change in size then follows smoothly.
    clearTimeout(this.__ampHold);
    this.__ampHold = setTimeout(() => { this.style.minHeight = ""; }, 1500);
    return out;
  };
  wrapped.__ampKept = true;
  proto[name] = wrapped;
};
window.__ampereKeepView(AmpereHouseCard.prototype, "_build");

if (!customElements.get("ampere-house-card")) customElements.define("ampere-house-card", AmpereHouseCard);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "ampere-house-card")) {
  window.customCards.push({ type: "ampere-house-card", name: `Ampere ${HC_TEXT[hcLang({ locale: { language: navigator.language } })].title}`,
    description: HC_TEXT[hcLang({ locale: { language: navigator.language } })].pick_desc, preview: false });
}
console.info(`%c AMPERE-HOUSE-CARD %c ${HC_VERSION} `, "color:#fff;background:#03a9f4", "");
