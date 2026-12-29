/*
 * Ampere House Card – the whole system at a glance: house with PV on the roof,
 * inverter, battery, meter and Home Assistant in the basement, live values and
 * moving energy lines in the direction of the flow.
 * Part of MAG-Ampere-Storage-Pro-Connect. No third-party libraries.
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

const HC_VERSION = "1.0.0";
const HC_ACCENT = "var(--primary-color, #03a9f4)";
const HC_TEXT = {
  de: {
    pick_desc: "Haus mit PV, Speicher und Home Assistant – Live-Werte und Energiefluss",
    title: "Gesamtsystem", charge: "lädt", discharge: "entlädt", idle: "Ruhe", import: "Bezug", export: "Einspeisung",
    offline: "keine Verbindung", online: "verbunden", ac: "AC",
    notFound: "Kein Aktivitätsprotokoll-Sensor gefunden. Bitte Integration ab Version 2.4.0b2 verwenden.",
    noPicture: "Schaubild nicht geladen – Integration ab Version 2.4.0b2 nötig.",
    summary: "PV {pv}, Speicher {soc} ({bat}), Netz {grid}, Haus {house}",
  },
  en: {
    pick_desc: "House with PV, battery and Home Assistant – live values and energy flow",
    title: "Whole system", charge: "charging", discharge: "discharging", idle: "idle", import: "import", export: "export",
    offline: "no connection", online: "connected", ac: "AC",
    notFound: "No activity log sensor found. Use integration 2.4.0b2 or newer.",
    noPicture: "System picture not loaded – integration 2.4.0b2 or newer needed.",
    summary: "PV {pv}, battery {soc} ({bat}), grid {grid}, house {house}",
  },
  zh: {
    pick_desc: "带光伏、储能和 Home Assistant 的房屋——实时数值与能量流",
    title: "整体系统", charge: "充电", discharge: "放电", idle: "静置", import: "购电", export: "馈网",
    offline: "无连接", online: "已连接", ac: "交流",
    notFound: "未找到活动日志传感器。请使用集成 2.4.0b2 或更新版本。",
    noPicture: "示意图未加载——需要集成 2.4.0b2 或更新版本。",
    summary: "光伏 {pv}，电池 {soc}（{bat}），电网 {grid}，家庭 {house}",
  },
  ja: {
    pick_desc: "太陽光・蓄電池・Home Assistant のある家 – ライブ値とエネルギーの流れ",
    title: "システム全体", charge: "充電中", discharge: "放電中", idle: "待機", import: "買電", export: "売電",
    offline: "接続なし", online: "接続中", ac: "AC",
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
};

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
    for (const name of ["pv", "inv", "bat", "meter", "load", "grid"]) {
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

  /** Update values, line movement, connection state and plan text. */
  _update() {
    if (!this.shadowRoot || !this._built) return;
    const ids = this._ids();
    const conn = this.shadowRoot.getElementById("conn");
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
    this._pill("inv", [`${this._t("ac")} ${ac !== null && ac <= -HC_IDLE_W ? "↑" : ac !== null && ac >= HC_IDLE_W ? "↓" : ""} ${this._kw(ac)}`.replace(/\s+/g, " ")]);
    const batState = bat === null ? "" : bat >= HC_IDLE_W ? this._t("charge") : bat <= -HC_IDLE_W ? this._t("discharge") : this._t("idle");
    this._pill("bat", [`${soc === null ? "–" : Math.round(soc)} %`, `${batState} ${bat !== null && Math.abs(bat) >= HC_IDLE_W ? this._kw(bat) : ""}`.trim()], "ok");
    const gridWord = grid === null ? "" : grid >= HC_IDLE_W ? this._t("import") : grid <= -HC_IDLE_W ? this._t("export") : "";
    this._pill("meter", [this._kw(grid), gridWord].filter(Boolean));
    this._pill("load", [this._kw(house)]);
    this._pill("grid", [gridWord ? `${gridWord} ${this._kw(grid)}` : this._kw(grid)]);
    // Energy lines in the drawing direction = positive flow.
    this._line("ln-pv", pv, online);
    this._line("ln-bat", bat, online);
    this._line("ln-ac", ac, online);
    this._line("ln-load", house, online);
    this._line("ln-grid", grid === null ? null : -grid, online);   // drawn meter → grid: export is positive
    // Data lines move slowly while the inverter answers.
    for (const id of ["ln-modbus", "ln-pi", "ln-net"]) {
      const el = this.shadowRoot.getElementById(id);
      if (el) { el.classList.add("data"); el.classList.toggle("live", online); el.classList.toggle("down", !online); }
    }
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

  /** CSS of the card (theme variables, accessibility layer, flow animation). */
  _style() {
    return `<style>
      :host { display: block; }
      ha-card { overflow: hidden; }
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
      @media (prefers-reduced-motion: reduce) {
        .ln.flow, .data.live { animation: none; }
      }
    </style>`;
  }
}

if (!customElements.get("ampere-house-card")) customElements.define("ampere-house-card", AmpereHouseCard);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "ampere-house-card")) {
  window.customCards.push({ type: "ampere-house-card", name: `Ampere ${HC_TEXT[hcLang({ locale: { language: navigator.language } })].title}`,
    description: HC_TEXT[hcLang({ locale: { language: navigator.language } })].pick_desc, preview: false });
}
console.info(`%c AMPERE-HOUSE-CARD %c ${HC_VERSION} `, "color:#fff;background:#03a9f4", "");
