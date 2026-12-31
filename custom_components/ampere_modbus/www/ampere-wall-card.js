/*
 * Ampere Wall Card – one full screen per page for small wall displays (for example the
 * Shelly Wall Display): large figures, large buttons, no scrolling. A bar at the bottom
 * switches between the pages of the wall dashboard.
 * Part of SAJ H2 Storage HEMS. No third-party libraries.
 *
 * Configuration:
 *   type: custom:ampere-wall-card
 *   page: jetzt | speicher | netzladen | prognose | steuern   # default: jetzt
 *
 * The card fills the height of the view below the header (use it alone in a "panel" view).
 * Sizes follow the smaller side of the card, so text stays readable on any display.
 * All entities are found automatically through the marker attributes of the integration.
 */

const WC_VERSION = "1.0.0";
const WC_PAGES = [
  { path: "jetzt", icon: "mdi:home-lightning-bolt-outline" },
  { path: "speicher", icon: "mdi:home-battery-outline" },
  { path: "netzladen", icon: "mdi:transmission-tower-import" },
  { path: "prognose", icon: "mdi:solar-power-variant-outline" },
  { path: "steuern", icon: "mdi:toggle-switch-outline" },
];
const WC_IDLE_W = 50;
const WC_TEXT = {
  de: {
    jetzt: "Jetzt", speicher: "Speicher", netzladen: "Netzladen", prognose: "Prognose", steuern: "Steuern",
    pv: "PV", house: "Haus", battery: "Speicher", grid: "Netz",
    charge: "lädt", discharge: "entlädt", idle: "Ruhe", import: "Bezug", export: "Einspeisung",
    reserve: "Reserve", power: "Leistung", backup: "Backup-Modus", on: "an", off: "aus",
    price: "Preis jetzt", target: "Ziel", next: "Nächstes Laden", none: "keins geplant", active: "Netzladen",
    today: "Heute", tomorrow: "Morgen", next36: "Nächste 36 Stunden (kW)",
    gc: "Netzladen", shift: "Solarverschiebung", backup_mode: "Backup-Modus", reserve_auto: "Reserve automatisch",
    missing: "Nicht gefunden – Integration ab 3.3.0 nötig.", offline: "keine Verbindung",
  },
  en: {
    jetzt: "Now", speicher: "Battery", netzladen: "Grid charge", prognose: "Forecast", steuern: "Control",
    pv: "PV", house: "House", battery: "Battery", grid: "Grid",
    charge: "charging", discharge: "discharging", idle: "idle", import: "import", export: "export",
    reserve: "Reserve", power: "Power", backup: "Backup mode", on: "on", off: "off",
    price: "Price now", target: "Target", next: "Next charging", none: "none planned", active: "Grid charging",
    today: "Today", tomorrow: "Tomorrow", next36: "Next 36 hours (kW)",
    gc: "Grid charging", shift: "Solar shift", backup_mode: "Backup mode", reserve_auto: "Automatic reserve",
    missing: "Not found – integration 3.3.0 or newer needed.", offline: "no connection",
  },
  zh: {
    jetzt: "现在", speicher: "电池", netzladen: "电网充电", prognose: "预测", steuern: "控制",
    pv: "光伏", house: "家庭", battery: "电池", grid: "电网",
    charge: "充电", discharge: "放电", idle: "静置", import: "购电", export: "馈网",
    reserve: "备用", power: "功率", backup: "备用模式", on: "开", off: "关",
    price: "当前电价", target: "目标", next: "下次充电", none: "无计划", active: "电网充电",
    today: "今天", tomorrow: "明天", next36: "未来 36 小时（kW）",
    gc: "电网充电", shift: "光伏充电延后", backup_mode: "备用模式", reserve_auto: "自动备用",
    missing: "未找到——需要集成 3.3.0 或更新版本。", offline: "无连接",
  },
  ja: {
    jetzt: "現在", speicher: "蓄電池", netzladen: "系統充電", prognose: "予測", steuern: "操作",
    pv: "太陽光", house: "家", battery: "蓄電池", grid: "系統",
    charge: "充電中", discharge: "放電中", idle: "待機", import: "買電", export: "売電",
    reserve: "予備", power: "電力", backup: "バックアップ", on: "オン", off: "オフ",
    price: "現在の価格", target: "目標", next: "次の充電", none: "予定なし", active: "系統充電",
    today: "今日", tomorrow: "明日", next36: "今後 36 時間（kW）",
    gc: "系統充電", shift: "太陽光シフト", backup_mode: "バックアップ", reserve_auto: "予備を自動",
    missing: "見つかりません – 統合 3.3.0 以降が必要です。", offline: "接続なし",
  },
};
const WC_LOCALES = { de: "de-DE", en: "en-US", zh: "zh-CN", ja: "ja-JP" };

function wcLang(hass) {
  const code = String(hass?.locale?.language || hass?.language || "en").toLowerCase();
  for (const c of ["de", "zh", "ja"]) if (code.startsWith(c)) return c;
  return "en";
}
const wcEsc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

class AmpereWallCard extends HTMLElement {
  setConfig(config) {
    const page = String(config?.page || "jetzt");
    if (!WC_PAGES.some((p) => p.path === page)) throw new Error(`page must be one of ${WC_PAGES.map((p) => p.path).join(", ")}`);
    this._config = { ...config, page };
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._sig = null;
  }

  getCardSize() { return 12; }
  getGridOptions() { return { columns: "full", rows: "auto" }; }
  static getStubConfig() { return { page: "jetzt" }; }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  _lang() { return wcLang(this._hass); }
  _t(k) { return WC_TEXT[this._lang()][k] ?? WC_TEXT.en[k] ?? k; }

  /** First state that carries a marker attribute of the integration. */
  _marked(attr) {
    this._cache = this._cache || {};
    const hit = this._cache[attr];
    if (hit && this._hass.states[hit]?.attributes?.[attr]) return this._hass.states[hit];
    const s = Object.values(this._hass.states).find((x) => x.attributes?.[attr] === true);
    this._cache[attr] = s?.entity_id;
    return s;
  }

  _val(id) {
    const v = parseFloat(this._hass.states[id]?.state);
    return Number.isFinite(v) ? v : null;
  }

  _num(v, digits) {
    if (v === null || v === undefined || !Number.isFinite(Number(v))) return "–";
    return Number(v).toLocaleString(WC_LOCALES[this._lang()], { minimumFractionDigits: digits, maximumFractionDigits: digits });
  }

  _kw(w) {
    if (w === null) return "–";
    const kw = Math.abs(w) / 1000;
    return this._num(kw, kw < 10 ? 1 : 0);
  }

  _time(iso) {
    if (!iso) return "";
    return new Date(iso).toLocaleTimeString(WC_LOCALES[this._lang()], { hour: "2-digit", minute: "2-digit" });
  }

  /** Text of the integration in the viewer's language. */
  _msg(attrs, many, one) {
    const all = attrs?.[many];
    return (all && (all[this._lang()] || all.en)) || attrs?.[one] || "";
  }

  // ------------------------------------------------------------------ pages
  _pageJetzt() {
    const act = this._marked("ampere_activity");
    if (!act) return this._missing();
    const ids = act.attributes.entities || {};
    const pv = this._val(ids.pv), bat = this._val(ids.battery), grid = this._val(ids.grid), house = this._val(ids.house);
    const soc = this._val(ids.soc ?? ids.soc_alt);
    const batWord = bat === null ? "" : bat >= WC_IDLE_W ? this._t("charge") : bat <= -WC_IDLE_W ? this._t("discharge") : this._t("idle");
    const gridWord = grid === null ? "" : grid >= WC_IDLE_W ? this._t("import") : grid <= -WC_IDLE_W ? this._t("export") : "";
    const tile = (key, icon, value, unit, sub, tone, id) => `
      <button class="tile ${tone}" data-more="${wcEsc(id || "")}">
        <span class="lbl"><ha-icon icon="${icon}"></ha-icon>${wcEsc(this._t(key))}</span>
        <span class="big">${wcEsc(value)}<small>${wcEsc(unit)}</small></span>
        <span class="sub">${wcEsc(sub)}</span>
      </button>`;
    return `<div class="grid4">
      ${tile("pv", "mdi:solar-power-variant", this._kw(pv), "kW", "", pv !== null && pv >= WC_IDLE_W ? "sun" : "", ids.pv)}
      ${tile("house", "mdi:home-lightning-bolt-outline", this._kw(house), "kW", "", "", ids.house)}
      ${tile("battery", "mdi:home-battery-outline", soc === null ? "–" : String(Math.round(soc)), "%",
        `${batWord} ${bat !== null && Math.abs(bat) >= WC_IDLE_W ? this._kw(bat) + " kW" : ""}`.trim(), "ok", ids.soc ?? ids.soc_alt)}
      ${tile("grid", "mdi:transmission-tower", this._kw(grid), "kW", gridWord,
        grid !== null && grid >= WC_IDLE_W ? "imp" : grid !== null && grid <= -WC_IDLE_W ? "ok" : "", ids.grid)}
    </div>`;
  }

  _pageSpeicher() {
    const act = this._marked("ampere_activity");
    if (!act) return this._missing();
    const ids = act.attributes.entities || {};
    const gc = this._marked("ampere_grid_charge");
    const gids = gc?.attributes?.entities || {};
    const soc = this._val(ids.soc ?? ids.soc_alt), bat = this._val(ids.battery);
    const share = soc === null ? 0 : Math.max(0, Math.min(100, soc)) / 100;
    const colour = soc === null ? "var(--disabled-text-color, #9e9e9e)" : soc < 15 ? "#e53935" : soc < 30 ? "#f9a825" : "#43a047";
    const r = 42, c = 2 * Math.PI * r;
    const word = bat === null ? "" : bat >= WC_IDLE_W ? this._t("charge") : bat <= -WC_IDLE_W ? this._t("discharge") : this._t("idle");
    const reserve = this._val(gids.backup);
    const backup = this._hass.states[gids.backup_mode]?.state;
    return `<div class="split">
      <button class="ring" data-more="${wcEsc(ids.soc ?? ids.soc_alt ?? "")}">
        <svg viewBox="0 0 100 100" aria-hidden="true">
          <circle cx="50" cy="50" r="${r}" class="track"/>
          <circle cx="50" cy="50" r="${r}" class="fill" stroke="${colour}"
            stroke-dasharray="${(c * share).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 50 50)"/>
        </svg>
        <span class="ringtext"><b>${soc === null ? "–" : Math.round(soc)}</b><small>%</small></span>
      </button>
      <div class="facts">
        ${this._fact(this._t("power"), bat === null ? "–" : `${this._kw(bat)} kW`, word, ids.battery)}
        ${this._fact(this._t("reserve"), reserve === null ? "–" : `${Math.round(reserve)} %`, "", gids.backup)}
        ${this._fact(this._t("backup"), backup === "on" ? this._t("on") : backup === "off" ? this._t("off") : "–", "", gids.backup_mode)}
      </div>
    </div>`;
  }

  _pageNetzladen() {
    const gc = this._marked("ampere_grid_charge");
    if (!gc) return this._missing();
    const a = gc.attributes;
    const ids = a.entities || {};
    const next = a.current_block || a.next_block;
    const target = a.target_eff ?? a.target_soc;
    return `<div class="stack">
      <div class="msg">${wcEsc(this._msg(a, "messages", "message"))}</div>
      <div class="row3">
        ${this._fact(this._t("price"), `${this._num(a.current_price, 1)}`, "ct/kWh")}
        ${this._fact(this._t("target"), target == null ? "–" : `${Math.round(target)} %`, "")}
        ${this._fact(this._t("next"), next ? `${this._time(next[0])}–${this._time(next[1])}` : this._t("none"), "")}
      </div>
      ${this._toggle("active", ids.active)}
    </div>`;
  }

  _pagePrognose() {
    const so = this._marked("ampere_solar");
    if (!so) return this._missing();
    const a = so.attributes;
    // Quarter values (kW) → hourly means for the next 36 hours.
    const now = Date.now();
    const hours = new Map();
    for (const row of a.series || []) {
      const t = Date.parse(row[0]);
      if (!(t >= now - 3600e3 && t < now + 36 * 3600e3)) continue;
      const h = Math.floor(t / 3600e3);
      const cur = hours.get(h) || [0, 0];
      hours.set(h, [cur[0] + Number(row[2] || 0), cur[1] + 1]);
    }
    const bars = [...hours.entries()].sort((x, y) => x[0] - y[0]).slice(0, 36).map(([h, [s, n]]) => [h, s / n]);
    const max = Math.max(0.5, ...bars.map((b) => b[1]));
    const W = 1000, H = 330, bw = W / Math.max(36, bars.length);
    const svgBars = bars.map(([h, v], i) => {
      const bh = (v / max) * (H - 60);
      const label = new Date(h * 3600e3).getHours();
      const tick = label % 6 === 0 ? `<text x="${(i + 0.5) * bw}" y="${H - 8}" text-anchor="middle">${label}</text>` : "";
      return `<rect x="${i * bw + 2}" y="${H - 44 - bh}" width="${bw - 4}" height="${bh}" rx="3"/>${tick}`;
    }).join("");
    return `<div class="stack">
      <div class="row2">
        ${this._fact(this._t("today"), `${this._num(a.today_kwh, 1)}`, "kWh")}
        ${this._fact(this._t("tomorrow"), `${this._num(a.tomorrow_kwh, 1)}`, "kWh")}
      </div>
      <div class="chart">
        <div class="clbl">${wcEsc(this._t("next36"))} · max ${wcEsc(this._num(max, 1))}</div>
        <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">${svgBars}</svg>
      </div>
    </div>`;
  }

  _pageSteuern() {
    const gc = this._marked("ampere_grid_charge");
    const sh = this._marked("ampere_shift");
    if (!gc && !sh) return this._missing();
    const g = gc?.attributes?.entities || {}, s = sh?.attributes?.entities || {};
    return `<div class="toggles">
      ${this._toggle("gc", g.active)}
      ${this._toggle("shift", s.active)}
      ${this._toggle("backup_mode", g.backup_mode)}
      ${this._toggle("reserve_auto", g.reserve_auto)}
    </div>`;
  }

  // ------------------------------------------------------------------ parts
  _fact(label, value, sub, id) {
    return `<button class="fact" data-more="${wcEsc(id || "")}"><span class="lbl">${wcEsc(label)}</span>
      <span class="mid">${wcEsc(value)}</span><span class="sub">${wcEsc(sub)}</span></button>`;
  }

  _toggle(key, id) {
    const st = id ? this._hass.states[id] : null;
    if (!st) return "";
    const on = st.state === "on";
    const dead = st.state === "unavailable" || st.state === "unknown";
    return `<button class="tog ${on ? "on" : ""}" data-toggle="${wcEsc(id)}" ${dead ? "disabled" : ""}
        role="switch" aria-checked="${on}">
      <span class="lbl">${wcEsc(this._t(key))}</span><span class="knob"><i></i></span>
      <span class="sub">${wcEsc(dead ? this._t("offline") : on ? this._t("on") : this._t("off"))}</span></button>`;
  }

  _missing() { return `<div class="msg">${wcEsc(this._t("missing"))}</div>`; }

  _nav() {
    return `<nav>${WC_PAGES.map((p) => `<button class="nav ${p.path === this._config.page ? "cur" : ""}" data-go="${p.path}"
      aria-current="${p.path === this._config.page ? "page" : "false"}"><ha-icon icon="${p.icon}"></ha-icon>
      <span>${wcEsc(this._t(p.path))}</span></button>`).join("")}</nav>`;
  }

  /** Go to another page of the same dashboard (no reload). */
  _go(path) {
    const parts = window.location.pathname.split("/").filter(Boolean);
    const base = parts.length ? `/${parts[0]}` : "";
    window.history.pushState(null, "", `${base}/${path}`);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  _render() {
    if (!this._hass || !this.shadowRoot) return;
    const page = this._config.page;
    const fn = { jetzt: "_pageJetzt", speicher: "_pageSpeicher", netzladen: "_pageNetzladen", prognose: "_pagePrognose", steuern: "_pageSteuern" }[page];
    const body = this[fn]();
    // Redraw only when something visible changed (the wall display has little computing power).
    const sig = this._lang() + body;
    if (sig === this._sig) return;
    this._sig = sig;
    this.shadowRoot.innerHTML = `<ha-card><main>${body}</main>${this._nav()}</ha-card>${this._style()}`;
    this.shadowRoot.querySelectorAll("[data-go]").forEach((b) => b.addEventListener("click", () => this._go(b.dataset.go)));
    this.shadowRoot.querySelectorAll("[data-more]").forEach((b) => {
      if (!b.dataset.more) return;
      b.addEventListener("click", () => this.dispatchEvent(new CustomEvent("hass-more-info",
        { detail: { entityId: b.dataset.more }, bubbles: true, composed: true })));
    });
    this.shadowRoot.querySelectorAll("[data-toggle]").forEach((b) => b.addEventListener("click", () => {
      b.classList.toggle("on");
      this._hass.callService("homeassistant", "toggle", { entity_id: b.dataset.toggle });
    }));
  }

  _style() {
    return `<style>
      :host { display: block; height: calc(100dvh - var(--header-height, 56px) - env(safe-area-inset-top, 0px)); }
      ha-card { height: 100%; box-sizing: border-box; display: flex; flex-direction: column; overflow: hidden;
        container-type: size; padding: 2cqmin; gap: 2cqmin; border-radius: 0; }
      main { flex: 1; min-height: 0; display: flex; }
      main > * { flex: 1; min-height: 0; }
      button { font: inherit; color: inherit; background: var(--secondary-background-color, #f3f3f3); border: 0;
        border-radius: 3cqmin; cursor: pointer; padding: 2cqmin; display: flex; flex-direction: column;
        align-items: center; justify-content: center; gap: 1cqmin; min-width: 0; -webkit-tap-highlight-color: transparent; }
      button:active { filter: brightness(0.92); }
      .lbl { font-size: 5.2cqmin; font-weight: 600; display: flex; align-items: center; gap: 1.5cqmin; color: var(--secondary-text-color); }
      .lbl ha-icon { --mdc-icon-size: 6cqmin; }
      .big { font-size: 15cqmin; font-weight: 700; line-height: 1; }
      .big small, .ringtext small { font-size: 6cqmin; font-weight: 600; margin-left: 1cqmin; }
      .mid { font-size: 9cqmin; font-weight: 700; line-height: 1.05; text-align: center; }
      .sub { font-size: 4.6cqmin; min-height: 5cqmin; color: var(--secondary-text-color); text-align: center; }
      .grid4 { display: grid; grid-template-columns: 1fr 1fr; grid-template-rows: 1fr 1fr; gap: 2cqmin; }
      .tile.sun .big { color: #f59f00; } .tile.ok .big { color: #2e9d48; } .tile.imp .big { color: #d9480f; }
      .split { display: grid; grid-template-columns: 1fr 1fr; gap: 2cqmin; }
      .ring { position: relative; padding: 3cqmin; }
      .ring svg { width: 100%; height: 100%; max-height: 100%; }
      .ring .track { fill: none; stroke: var(--divider-color, #ddd); stroke-width: 9; }
      .ring .fill { fill: none; stroke-width: 9; stroke-linecap: round; }
      .ringtext { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; }
      .ringtext b { font-size: 17cqmin; }
      .facts { display: grid; grid-template-rows: repeat(3, 1fr); gap: 2cqmin; }
      .stack { display: flex; flex-direction: column; gap: 2cqmin; }
      .msg { flex: 0 0 auto; font-size: 5.4cqmin; line-height: 1.25; padding: 2cqmin 3cqmin; border-radius: 3cqmin;
        background: var(--secondary-background-color, #f3f3f3); overflow: hidden; display: -webkit-box;
        -webkit-line-clamp: 3; -webkit-box-orient: vertical; }
      .row3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 2cqmin; flex: 1; }
      .row3 .mid { font-size: 7.5cqmin; }
      .row2 { display: grid; grid-template-columns: 1fr 1fr; gap: 2cqmin; flex: 0 0 34%; }
      .chart { flex: 1; min-height: 0; display: flex; flex-direction: column; border-radius: 3cqmin; padding: 2cqmin;
        background: var(--secondary-background-color, #f3f3f3); }
      .clbl { font-size: 4.6cqmin; color: var(--secondary-text-color); }
      .chart svg { flex: 1; width: 100%; min-height: 0; }
      .chart rect { fill: #f59f00; } .chart text { font-size: 30px; fill: var(--secondary-text-color); }
      .toggles { display: grid; grid-template-columns: 1fr 1fr; grid-template-rows: 1fr 1fr; gap: 2cqmin; }
      .tog { flex: 1; }
      .knob { width: 20cqmin; height: 10cqmin; border-radius: 5cqmin; background: var(--disabled-text-color, #9e9e9e);
        position: relative; transition: background .2s; }
      .knob i { position: absolute; top: 1cqmin; left: 1cqmin; width: 8cqmin; height: 8cqmin; border-radius: 50%;
        background: #fff; transition: left .2s; }
      .tog.on .knob { background: var(--primary-color, #03a9f4); } .tog.on .knob i { left: 11cqmin; }
      .tog[disabled] { opacity: .5; }
      nav { display: grid; grid-template-columns: repeat(${WC_PAGES.length}, 1fr); gap: 1.5cqmin; flex: 0 0 auto; }
      .nav { padding: 1.5cqmin 0.5cqmin; border-radius: 2.5cqmin; gap: 0.5cqmin; }
      .nav ha-icon { --mdc-icon-size: 7cqmin; }
      .nav span { font-size: 3.6cqmin; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
      .nav.cur { background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
    </style>`;
  }
}

if (!customElements.get("ampere-wall-card")) {
  customElements.define("ampere-wall-card", AmpereWallCard);
  window.customCards = window.customCards || [];
  window.customCards.push({ type: "ampere-wall-card", name: "Ampere Wall Display",
    description: "Full-screen pages for small wall displays: large figures, large buttons, no scrolling." });
  console.info(`%c AMPERE-WALL-CARD %c ${WC_VERSION} `, "color:#000;background:#ffa600", "");
}
