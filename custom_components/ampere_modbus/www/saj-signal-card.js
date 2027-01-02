/*
 * SAJ H2 Signal Card – signal analysis: forecast against actual, per system, over time
 * Part of SAJ H2 Storage HEMS. No third-party libraries.
 *
 * Shows the signal archive of the integration (one value per quarter hour, 180 days):
 * actual values, the forecasts made 24 h, 6 h and 1 h ahead, the current forecast up to the
 * horizon and the states of the controllers as status bars. "Now" is always a vertical line.
 *
 * Configuration (all optional):
 *   type: custom:saj-signal-card
 *   entity: sensor.<name>_signal_archive   # otherwise found automatically
 *   days: 3                                # period shown at the start (1, 3, 7 or 30)
 */

const SG_VERSION = "1.0.0";
const SG_ACCENT = "var(--primary-color, #03a9f4)";
const SG_RANGES = [1, 3, 7, 30];               // days per page
const SG_KEEP_DAYS = 180;
const SG_LEADS = ["24h", "6h", "1h"];
const SG_LEAD_DASH = { "24h": "7 4", "6h": "3 3", "1h": "1 3" };
const SG_GROUPS = [
  { id: "solar", charts: [{ unit: "kW", lines: ["pv"], band: "pv" }], states: [["st_nn", "bool"]] },
  { id: "house", charts: [{ unit: "kW", lines: ["house"] }], states: [["st_absent", "bool"], ["day_type", "day"]] },
  { id: "price", charts: [{ unit: "ct/kWh", lines: ["price"], band: "price" }, { unit: "ct", lines: ["level_ct"], small: true, noFc: true }],
    states: [["st_price_ok", "bool"], ["st_price_plan", "bool"]] },
  { id: "storage", charts: [{ unit: "%", lines: ["soc"], max: 100 }, { unit: "kW", lines: ["charge", "battery", "grid"], fcOnly: ["charge"] },
    { unit: "%", lines: ["auto_target", "reserve"], small: true, noFc: true }],
    states: [["plan_state", "plan"]] },
  { id: "shift", charts: [{ unit: "%", lines: ["grid_share"], max: 100, noFc: true }], states: [["st_shift", "bool"], ["day_type", "day"]] },
];
const SG_LINE_COLOR = { pv: "#f5a623", house: "#8e6bd6", price: "#6e7a8a", soc: "#34a853", battery: "#34a853", grid: "#6e7a8a",
  charge: SG_ACCENT, level_ct: "#6e7a8a", auto_target: "#34a853", reserve: "#ff9500", grid_share: "#6e7a8a" };
const SG_PLAN = ["off", "no_prices", "no_data", "full", "enough", "waiting", "planned", "charging", "holding"];
const SG_PLAN_COLOR = { charging: SG_ACCENT, planned: "color-mix(in srgb, var(--primary-color, #03a9f4) 45%, transparent)",
  holding: "#ff9500", waiting: "rgba(127,127,127,.35)", full: "#34a853", enough: "color-mix(in srgb, #34a853 55%, transparent)" };
const SG_DAY = ["learning", "surplus", "tight", "deficit", "dark"];
const SG_DAY_COLOR = { surplus: "#f5a623", tight: "#ffcc00", deficit: "#8e8e93", dark: "#3a3a3c", learning: "rgba(127,127,127,.3)" };

const SG_TEXT = {
  de: {
    pick_desc: "Prognose gegen Ist je System über 180 Tage: Lernverhalten und Signalwirkung",
    title: "Signalanalyse", notFound: "Kein Signalarchiv gefunden. Bitte Integration ab Version 3.16.0 verwenden.",
    days: "{n} Tag", days_n: "{n} Tage", range: "Zeitraum", back: "Früher", fwd: "Später", date: "Tag wählen", now_btn: "Jetzt",
    leads: "Prognose-Vorlauf", lead: "{l} vorher", archive: "Archiv: {n} Tage", loading: "Wird geladen …", load_err: "Archiv konnte nicht geladen werden.",
    g_solar: "Solar", g_house: "Hausverbrauch", g_price: "Strompreis", g_storage: "Speicher und Netz", g_shift: "Solarverschiebung und Bilanz",
    s_pv: "PV-Leistung", s_house: "Hausverbrauch", s_price: "Tarifpreis", s_level_ct: "Niveaukorrektur", s_soc: "Ladezustand",
    s_battery: "Batterie (+ Laden)", s_grid: "Netz (+ Bezug)", s_charge: "Netzladen geplant", s_auto_target: "Ziel automatisch",
    s_reserve: "Reserve", s_grid_share: "Netzanteil im Speicher",
    st_nn: "Gelernte Korrektur aktiv", st_absent: "Abwesend", day_type: "Tagestyp", st_price_ok: "Güte belegt",
    st_price_plan: "Schätzung zählt im Plan", plan_state: "Netzladen", st_shift: "Solarverschiebung aktiv",
    actual: "Ist", fc_now: "Prognose jetzt", band: "Spanne 10–90 % (24 h vorher)", now: "jetzt", on: "an", off: "aus",
    mae: "Fehler {l}: {v} {u} im Mittel · Verzerrung {b} {u} · {n} Werte", no_fc: "Prognosen werden seit dem Update aufgezeichnet – der Vergleich füllt sich Tag für Tag.",
    p_off: "aus", p_no_prices: "keine Preise", p_no_data: "keine Daten", p_full: "voll", p_enough: "genug", p_waiting: "wartet",
    p_planned: "geplant", p_charging: "lädt", p_holding: "hält",
    d_learning: "lernt", d_surplus: "Überschuss", d_tight: "knapp", d_deficit: "Defizit", d_dark: "Dunkelflaute",
    none: "keine Daten in diesem Zeitraum", at: "{t}",
  },
  en: {
    pick_desc: "Forecast against actual per system over 180 days: learning and signal effects",
    title: "Signal analysis", notFound: "No signal archive found. Use integration 3.16.0 or newer.",
    days: "{n} day", days_n: "{n} days", range: "Period", back: "Earlier", fwd: "Later", date: "Pick a day", now_btn: "Now",
    leads: "Forecast lead", lead: "{l} ahead", archive: "Archive: {n} days", loading: "Loading …", load_err: "The archive could not be loaded.",
    g_solar: "Solar", g_house: "House consumption", g_price: "Electricity price", g_storage: "Battery and grid", g_shift: "Solar shift and balance",
    s_pv: "PV power", s_house: "House consumption", s_price: "Tariff price", s_level_ct: "Level correction", s_soc: "State of charge",
    s_battery: "Battery (+ charge)", s_grid: "Grid (+ import)", s_charge: "Grid charging planned", s_auto_target: "Automatic target",
    s_reserve: "Reserve", s_grid_share: "Grid share in the battery",
    st_nn: "Learned correction active", st_absent: "Away", day_type: "Day type", st_price_ok: "Quality proven",
    st_price_plan: "Estimate counts in the plan", plan_state: "Grid charging", st_shift: "Solar shift active",
    actual: "Actual", fc_now: "Forecast now", band: "Range 10–90 % (24 h ahead)", now: "now", on: "on", off: "off",
    mae: "Error {l}: {v} {u} on average · bias {b} {u} · {n} values", no_fc: "Forecasts are recorded since the update – the comparison fills day by day.",
    p_off: "off", p_no_prices: "no prices", p_no_data: "no data", p_full: "full", p_enough: "enough", p_waiting: "waiting",
    p_planned: "planned", p_charging: "charging", p_holding: "holding",
    d_learning: "learning", d_surplus: "surplus", d_tight: "tight", d_deficit: "deficit", d_dark: "dark doldrums",
    none: "no data in this period", at: "{t}",
  },
  zh: {
    pick_desc: "按系统对比 180 天内的预测与实际：学习过程和信号作用",
    title: "信号分析", notFound: "未找到信号存档。请使用集成 3.16.0 或更新版本。",
    days: "{n} 天", days_n: "{n} 天", range: "时段", back: "更早", fwd: "更晚", date: "选择日期", now_btn: "现在",
    leads: "预测提前量", lead: "提前 {l}", archive: "存档：{n} 天", loading: "加载中…", load_err: "无法加载存档。",
    g_solar: "光伏", g_house: "家庭用电", g_price: "电价", g_storage: "储能与电网", g_shift: "光伏延后与平衡",
    s_pv: "光伏功率", s_house: "家庭用电", s_price: "电价", s_level_ct: "水平修正", s_soc: "荷电状态",
    s_battery: "电池（+ 充电）", s_grid: "电网（+ 取电）", s_charge: "计划电网充电", s_auto_target: "自动目标",
    s_reserve: "备用", s_grid_share: "储能中的电网份额",
    st_nn: "学习修正已启用", st_absent: "不在家", day_type: "日类型", st_price_ok: "质量已证明",
    st_price_plan: "估计计入计划", plan_state: "电网充电", st_shift: "光伏延后已启用",
    actual: "实际", fc_now: "当前预测", band: "范围 10–90 %（提前 24 小时）", now: "现在", on: "开", off: "关",
    mae: "误差 {l}：平均 {v} {u} · 偏差 {b} {u} · {n} 个值", no_fc: "自更新起开始记录预测——对比数据逐日增加。",
    p_off: "关", p_no_prices: "无电价", p_no_data: "无数据", p_full: "已满", p_enough: "足够", p_waiting: "等待",
    p_planned: "已计划", p_charging: "充电中", p_holding: "保持",
    d_learning: "学习中", d_surplus: "富余", d_tight: "紧张", d_deficit: "不足", d_dark: "无风无光",
    none: "此时段无数据", at: "{t}",
  },
  ja: {
    pick_desc: "システムごとに 180 日間の予測と実績を比較：学習とシグナルの効果",
    title: "シグナル分析", notFound: "シグナルアーカイブが見つかりません。統合 3.16.0 以降を使用してください。",
    days: "{n} 日", days_n: "{n} 日", range: "期間", back: "前へ", fwd: "次へ", date: "日を選択", now_btn: "現在",
    leads: "予測の先行時間", lead: "{l} 前", archive: "アーカイブ：{n} 日", loading: "読み込み中…", load_err: "アーカイブを読み込めませんでした。",
    g_solar: "太陽光", g_house: "家庭の消費", g_price: "電気料金", g_storage: "蓄電池と系統", g_shift: "太陽光シフトと収支",
    s_pv: "太陽光発電電力", s_house: "家庭の消費", s_price: "料金", s_level_ct: "水準補正", s_soc: "充電状態",
    s_battery: "蓄電池（+ 充電）", s_grid: "系統（+ 買電）", s_charge: "系統充電の計画", s_auto_target: "自動目標",
    s_reserve: "予備", s_grid_share: "蓄電池内の系統分",
    st_nn: "学習補正が有効", st_absent: "不在", day_type: "日タイプ", st_price_ok: "品質確認済み",
    st_price_plan: "推定を計画に反映", plan_state: "系統充電", st_shift: "太陽光シフトが有効",
    actual: "実績", fc_now: "現在の予測", band: "幅 10–90 %（24 時間前）", now: "現在", on: "オン", off: "オフ",
    mae: "誤差 {l}：平均 {v} {u} · 偏り {b} {u} · {n} 件", no_fc: "予測は更新後から記録されます。比較は日ごとに増えます。",
    p_off: "オフ", p_no_prices: "料金なし", p_no_data: "データなし", p_full: "満充電", p_enough: "十分", p_waiting: "待機",
    p_planned: "計画済み", p_charging: "充電中", p_holding: "保持",
    d_learning: "学習中", d_surplus: "余剰", d_tight: "ぎりぎり", d_deficit: "不足", d_dark: "暗い凪",
    none: "この期間のデータはありません", at: "{t}",
  },
  // nl:begin SG_TEXT (generated by tools/build_translations.py)
  "nl": {
    "pick_desc": "Prognose tegenover werkelijk per systeem over 180 dagen: leergedrag en signaalwerking",
    "title": "Signaalanalyse",
    "notFound": "Geen signaalarchief gevonden. Gebruik integratie 3.16.0 of nieuwer.",
    "days": "{n} dag",
    "days_n": "{n} dagen",
    "range": "Periode",
    "back": "Eerder",
    "fwd": "Later",
    "date": "Dag kiezen",
    "now_btn": "Nu",
    "leads": "Prognosevoorsprong",
    "lead": "{l} vooraf",
    "archive": "Archief: {n} dagen",
    "loading": "Wordt geladen …",
    "load_err": "Het archief kon niet worden geladen.",
    "g_solar": "Zon",
    "g_house": "Huisverbruik",
    "g_price": "Stroomprijs",
    "g_storage": "Batterij en net",
    "g_shift": "Zonneverschuiving en balans",
    "s_pv": "PV-vermogen",
    "s_house": "Huisverbruik",
    "s_price": "Tariefprijs",
    "s_level_ct": "Niveaucorrectie",
    "s_soc": "Laadniveau",
    "s_battery": "Batterij (+ laden)",
    "s_grid": "Net (+ afname)",
    "s_charge": "Laden uit het net gepland",
    "s_auto_target": "Automatisch doel",
    "s_reserve": "Reserve",
    "s_grid_share": "Netaandeel in de batterij",
    "st_nn": "Geleerde correctie actief",
    "st_absent": "Afwezig",
    "day_type": "Dagtype",
    "st_price_ok": "Kwaliteit bewezen",
    "st_price_plan": "Schatting telt in het plan",
    "plan_state": "Laden uit het net",
    "st_shift": "Zonneverschuiving actief",
    "actual": "Werkelijk",
    "fc_now": "Prognose nu",
    "band": "Bereik 10–90 % (24 u vooraf)",
    "now": "nu",
    "on": "aan",
    "off": "uit",
    "mae": "Fout {l}: gemiddeld {v} {u} · afwijking {b} {u} · {n} waarden",
    "no_fc": "Prognoses worden sinds de update vastgelegd – de vergelijking vult zich dag na dag.",
    "p_off": "uit",
    "p_no_prices": "geen prijzen",
    "p_no_data": "geen gegevens",
    "p_full": "vol",
    "p_enough": "genoeg",
    "p_waiting": "wacht",
    "p_planned": "gepland",
    "p_charging": "laden",
    "p_holding": "vasthouden",
    "d_learning": "leert",
    "d_surplus": "overschot",
    "d_tight": "krap",
    "d_deficit": "tekort",
    "d_dark": "donkere windstilte",
    "none": "geen gegevens in deze periode",
    "at": "{t}",
  },
  // nl:end SG_TEXT
};
const SG_LOCALES = { de: "de-DE", en: "en-GB", zh: "zh-CN", ja: "ja-JP", nl: "nl-NL" };

function sgLang(hass) {
  const code = String(hass?.locale?.language || hass?.language || "en").toLowerCase();
  if (code.startsWith("de")) return "de";
  if (code.startsWith("zh")) return "zh";
  if (code.startsWith("ja")) return "ja";
  if (code.startsWith("nl") && SG_TEXT.nl) return "nl";
  return "en";
}
function sgHelp(lang, section) {
  const page = lang === "de" ? "de" : lang === "zh" ? "zh-Hans" : lang === "nl" ? "nl" : "en";
  const label = ({ de: "Hilfe", en: "Help", zh: "帮助", ja: "ヘルプ", nl: "Help" })[lang] || "Help";
  return `<a class="help" href="/ampere_modbus/help/${page}.html#${section}" target="_blank" rel="noopener" aria-label="${label}" title="${label}"><span aria-hidden="true">?</span></a>`;
}
const sgEsc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const SG_Q = 9e5;   // one quarter hour in ms

class SajSignalCard extends HTMLElement {
  static getStubConfig() { return {}; }
  setConfig(config) {
    this._config = { ...(config || {}) };
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._days = SG_RANGES.includes(Number(this._config.days)) ? Number(this._config.days) : 3;
    this._end = null;          // null = live (window ends at now + horizon)
    this._leads = new Set(SG_LEADS);
    try { const s = JSON.parse(window.localStorage.getItem("saj-signal-leads") || "null"); if (Array.isArray(s)) this._leads = new Set(s.filter((l) => SG_LEADS.includes(l))); } catch (e) { /* storage blocked */ }
    this._cache = new Map();
    this._sel = null;
  }
  getCardSize() { return 20; }
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

  connectedCallback() {
    this._ro = new ResizeObserver(() => { const w = Math.round(this.getBoundingClientRect().width); if (w && w !== this._w) { this._w = w; this._render(); } });
    this._ro.observe(this);
    this._timer = setInterval(() => { if (this._end == null) { this._cache.clear(); this._render(); } }, 300e3);
  }
  disconnectedCallback() { this._ro?.disconnect(); clearInterval(this._timer); }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    const st = this._entityId() ? hass.states[this._entityId()] : undefined;
    const key = st ? `${st.state}|${st.attributes?.signals}` : "";
    if (first || key !== this._key) { this._key = key; this._render(); }
  }

  _lang() { return sgLang(this._hass); }
  _t(k, p) {
    const s = SG_TEXT[this._lang()]?.[k] ?? SG_TEXT.en[k] ?? k;
    return p ? s.replace(/\{(\w+)\}/g, (_, n) => (p[n] ?? "")) : s;
  }
  _loc() { return SG_LOCALES[this._lang()]; }
  _num(v, d = 1) { return v == null || !Number.isFinite(Number(v)) ? "–" : Number(v).toLocaleString(this._loc(), { minimumFractionDigits: d, maximumFractionDigits: d }); }
  _entityId() {
    if (this._config?.entity) return this._config.entity;
    if (this._id && this._hass?.states[this._id]) return this._id;
    const hit = Object.entries(this._hass?.states || {}).find(([, s]) => s.attributes?.ampere_signals === true);
    this._id = hit ? hit[0] : null;
    return this._id;
  }

  /** Time window [t0, t1] in ms: live ends at now + horizon; never before now − 180 days. */
  _window(horizonH) {
    const now = Date.now();
    const maxEnd = now + (horizonH ?? 24) * 3600e3;
    const span = this._days * 864e5;
    let t1 = this._end == null ? Math.min(maxEnd, now + span / 3) : Math.min(this._end, maxEnd);
    let t0 = t1 - span;
    const minT0 = now - SG_KEEP_DAYS * 864e5;
    if (t0 < minT0) { t0 = minT0; t1 = t0 + span; }
    return [Math.floor(t0 / SG_Q) * SG_Q, Math.ceil(t1 / SG_Q) * SG_Q];
  }

  _fetch(t0, t1) {
    const key = `${t0}|${t1}`;
    const got = this._cache.get(key);
    if (got) return got;
    const id = this._entityId();
    const item = { busy: true };
    this._cache.set(key, item);
    if (this._cache.size > 8) this._cache.delete(this._cache.keys().next().value);
    const now = Date.now();
    this._hass.callWS({ type: "ampere_modbus/signal_series", entity_id: id, start: new Date(t0).toISOString(),
      end: new Date(Math.min(t1, now + 60e3)).toISOString(), future: t1 > now })
      .then((r) => { Object.assign(item, { busy: false, data: r }); this._horizon = r.horizon_h; this._render(); })
      .catch(() => { Object.assign(item, { busy: false, error: true }); this._render(); });
    return item;
  }

  // ------------------------------------------------------------------ render
  _render() {
    if (!this._hass || !this._config || !this.shadowRoot) return;
    const id = this._entityId();
    const st = id ? this._hass.states[id] : undefined;
    if (!st) {
      this.shadowRoot.innerHTML = `<ha-card><div class="msg">${sgEsc(this._t("notFound"))}</div></ha-card>${this._style()}`;
      return;
    }
    const [t0, t1] = this._window(this._horizon);
    const got = this._fetch(t0, t1);
    const d = got.data;
    const W = Math.max(280, (this._w || 390) - 36);
    const day = (t) => { const x = new Date(t); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`; };
    const fmt = (t) => new Date(t).toLocaleString(this._loc(), { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
    const live = this._end == null;
    const minT0 = Date.now() - SG_KEEP_DAYS * 864e5;
    const ranges = SG_RANGES.map((n) => `<button class="seg rng${n === this._days ? " on" : ""}" type="button" data-d="${n}" aria-pressed="${n === this._days}">${sgEsc(this._t(n === 1 ? "days" : "days_n", { n }))}</button>`).join("");
    const leads = SG_LEADS.map((l) => `<button class="seg ld${this._leads.has(l) ? " on" : ""}" type="button" data-l="${l}" aria-pressed="${this._leads.has(l)}" aria-label="${sgEsc(this._t("lead", { l: l.replace("h", " h") }))}"><svg width="22" height="6" aria-hidden="true"><line x1="0" y1="3" x2="22" y2="3" stroke="currentColor" stroke-width="2" stroke-dasharray="${SG_LEAD_DASH[l]}"/></svg>${sgEsc(l.replace("h", " h"))}</button>`).join("");
    const body = got.busy ? `<div class="period" aria-live="polite">${sgEsc(this._t("loading"))}</div>`
      : got.error || !d ? `<div class="period warn">${sgEsc(this._t("load_err"))}</div>`
      : SG_GROUPS.map((g) => this._group(g, d, t0, t1, W)).join("");
    this.shadowRoot.innerHTML = `
      <ha-card>
        <div class="head"><span class="tgrp"><span class="title">${sgEsc(this._config.title || this._t("title"))}</span>${sgHelp(this._lang(), "s4-10")}</span>
          <span class="pill">${sgEsc(this._t("archive", { n: st.state }))}</span></div>
        <div class="grp ctl">
          <div class="segs" role="group" aria-label="${sgEsc(this._t("range"))}">${ranges}</div>
          <div class="nav">
            <button class="b nb back" type="button" aria-label="${sgEsc(this._t("back"))}" title="${sgEsc(this._t("back"))}"${t0 <= minT0 + 60e3 ? " disabled" : ""}>◀</button>
            <input class="date" type="date" aria-label="${sgEsc(this._t("date"))}" min="${day(minT0)}" max="${day(Date.now() + 2 * 864e5)}" value="${day(Math.min(t1 - 1, Date.now()))}">
            <button class="b nb fwd" type="button" aria-label="${sgEsc(this._t("fwd"))}" title="${sgEsc(this._t("fwd"))}"${live ? " disabled" : ""}>▶</button>
            ${live ? "" : `<button class="b nb nowb" type="button">${sgEsc(this._t("now_btn"))}</button>`}
          </div>
          <div class="period">${sgEsc(fmt(t0))} – ${sgEsc(fmt(t1))}</div>
          <div class="slabel">${sgEsc(this._t("leads"))}</div>
          <div class="segs" role="group" aria-label="${sgEsc(this._t("leads"))}">${leads}</div>
        </div>
        ${body}
      </ha-card>${this._style()}`;
    this._bind(t0, t1, W);
  }

  /** Values of one signal in the window (archive, plus the current forecast after now). */
  _pts(d, name, t0, t1) {
    return (d.series?.[name] || []).filter(([t]) => t >= t0 && t < t1);
  }

  _group(g, d, t0, t1, W) {
    const charts = g.charts.map((c) => this._chart(g, c, d, t0, t1, W)).join("");
    const states = g.states.map(([n, kind]) => this._bar(n, kind, d, t0, t1, W)).join("");
    return `<section class="grp sec" aria-label="${sgEsc(this._t("g_" + g.id))}"><h3>${sgEsc(this._t("g_" + g.id))}</h3>${charts}${states ? `<div class="bars">${states}</div>` : ""}</section>`;
  }

  _chart(g, c, d, t0, t1, W) {
    const H = c.small ? 70 : 150, L = 36, R = 6, T = 8, B = 20;
    const now = Date.now();
    const x = (t) => L + (W - L - R) * (t - t0) / (t1 - t0);
    const series = [];
    let any = false, anyFc = false;
    for (const n of c.lines) {
      const fcOnly = (c.fcOnly || []).includes(n);
      if (!fcOnly) {
        const p = this._pts(d, n, t0, t1);
        if (p.length) any = true;
        series.push({ n, kind: "actual", pts: p });
      }
      if (!c.noFc) {
        for (const l of SG_LEADS) {
          if (!this._leads.has(l)) continue;
          const p = this._pts(d, `${n}@${l}`, t0, t1);
          if (p.length) { any = true; anyFc = true; }
          series.push({ n, kind: l, pts: p });
        }
        const f = (d.future?.[n] || []).filter(([t]) => t >= Math.max(t0, now - SG_Q) && t < t1);
        if (f.length) any = true;
        series.push({ n, kind: "now", pts: f });
      }
    }
    const band = c.band && this._leads.has("24h")
      ? { lo: this._pts(d, `${c.band}_p10@24h`, t0, t1), hi: this._pts(d, `${c.band}_p90@24h`, t0, t1),
          flo: (d.future?.[`${c.band}_p10`] || []).filter(([t]) => t >= now && t < t1), fhi: (d.future?.[`${c.band}_p90`] || []).filter(([t]) => t >= now && t < t1) }
      : null;
    const vals = series.flatMap((s) => s.pts.map((p) => p[1]));
    if (band) vals.push(...band.lo.map((p) => p[1]), ...band.hi.map((p) => p[1]));
    let lo = Math.min(0, ...vals), hi = c.max ?? Math.max(1, ...vals);
    if (c.max == null) hi = hi + (hi - lo) * 0.08;
    const y = (v) => T + (H - T - B) * (1 - (v - lo) / (hi - lo || 1));
    // Steps per quarter hour; a gap longer than one quarter breaks the line.
    const path = (pts) => {
      let s = "", prev = null;
      for (const [t, v] of pts) {
        const xa = x(t).toFixed(1), xb = x(t + SG_Q).toFixed(1), yy = y(v).toFixed(1);
        s += `${prev == null || t - prev > SG_Q + 1 ? "M" : "L"}${xa},${yy}L${xb},${yy}`;
        prev = t;
      }
      return s;
    };
    const area = (loP, hiP) => {
      const hiM = new Map(hiP.map(([t, v]) => [t, v]));
      return loP.filter(([t]) => hiM.has(t)).map(([t, v]) => `<rect x="${x(t).toFixed(1)}" y="${y(hiM.get(t)).toFixed(1)}" width="${Math.max(0.6, x(t + SG_Q) - x(t)).toFixed(1)}" height="${Math.max(0.6, y(v) - y(hiM.get(t))).toFixed(1)}"/>`).join("");
    };
    const lines = series.map((s) => {
      if (!s.pts.length) return "";
      const col = SG_LINE_COLOR[s.n] || "var(--primary-text-color)";
      if (s.kind === "actual") return `<path class="ln act" style="stroke:${col}" d="${path(s.pts)}"/>`;
      if (s.kind === "now") return `<path class="ln fcn" style="stroke:${col}" d="${path(s.pts)}"/>`;
      return `<path class="ln fc" style="stroke:${col}" stroke-dasharray="${SG_LEAD_DASH[s.kind]}" d="${path(s.pts)}"/>`;
    }).join("");
    const bandSvg = band ? `<g class="band">${area(band.lo, band.hi)}${area(band.flo, band.fhi)}</g>` : "";
    const ticks = this._ticks(t0, t1).map(([t, lbl]) => `<line class="grid" x1="${x(t).toFixed(1)}" x2="${x(t).toFixed(1)}" y1="${T}" y2="${H - B}"/><text class="tick" x="${x(t).toFixed(1)}" y="${H - 5}" text-anchor="middle">${sgEsc(lbl)}</text>`).join("");
    const yt = (c.small ? [lo, hi] : [lo, (lo + hi) / 2, hi]).map((v) => `<text class="tick" x="${L - 5}" y="${(y(v) + 4).toFixed(1)}" text-anchor="end">${sgEsc(this._num(v, Math.abs(hi - lo) < 10 ? 1 : 0))}</text>`).join("");
    const nowX = now >= t0 && now <= t1 ? `<line class="nowl" x1="${x(now).toFixed(1)}" x2="${x(now).toFixed(1)}" y1="${T - 4}" y2="${H - B}"/><text class="tick nowt" x="${x(now).toFixed(1)}" y="${T + 2}" text-anchor="middle">${sgEsc(this._t("now"))}</text>` : "";
    const sel = this._sel != null && this._sel >= t0 && this._sel < t1 ? `<line class="sel" x1="${x(this._sel + SG_Q / 2).toFixed(1)}" x2="${x(this._sel + SG_Q / 2).toFixed(1)}" y1="${T}" y2="${H - B}"/>` : "";
    const zero = lo < 0 ? `<line class="zero" x1="${L}" x2="${W - R}" y1="${y(0).toFixed(1)}" y2="${y(0).toFixed(1)}"/>` : "";
    const title = c.lines.map((n) => this._t("s_" + n)).join(" · ");
    const svg = `<svg class="ch" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${sgEsc(title)}" data-t0="${t0}" data-t1="${t1}" data-l="${L}" data-r="${R}">
      <rect class="bg" x="${L}" y="${T}" width="${W - L - R}" height="${H - T - B}"/>${ticks}${yt}${zero}${bandSvg}${lines}${nowX}${sel}</svg>`;
    // Legend: only what is drawn.
    const leg = [];
    for (const n of c.lines) {
      const col = SG_LINE_COLOR[n] || "var(--primary-text-color)";
      const fcOnly = (c.fcOnly || []).includes(n);
      const label = this._t("s_" + n);
      if (!fcOnly && series.some((s) => s.n === n && s.kind === "actual" && s.pts.length))
        leg.push(`<span><i class="sw ln" style="border-top:2px solid ${col}"></i>${sgEsc(label)} · ${sgEsc(this._t("actual"))}</span>`);
      for (const l of SG_LEADS) if (series.some((s) => s.n === n && s.kind === l && s.pts.length))
        leg.push(`<span><svg class="swl" width="18" height="6" aria-hidden="true"><line x1="0" y1="3" x2="18" y2="3" stroke="${col}" stroke-width="2" stroke-dasharray="${SG_LEAD_DASH[l]}"/></svg>${sgEsc(label)} · ${sgEsc(this._t("lead", { l: l.replace("h", " h") }))}</span>`);
      if (series.some((s) => s.n === n && s.kind === "now" && s.pts.length))
        leg.push(`<span><i class="sw ln" style="border-top:3px solid ${col};opacity:.55"></i>${sgEsc(label)} · ${sgEsc(this._t("fc_now"))}</span>`);
    }
    if (band && (band.lo.length || band.flo.length)) leg.push(`<span><i class="sw bandsw"></i>${sgEsc(this._t("band"))}</span>`);
    if (nowX) leg.push(`<span><i class="sw vln"></i>${sgEsc(this._t("now"))}</span>`);
    const err = c.noFc ? "" : this._errors(c, d, t0, Math.min(t1, now));
    const readout = this._readout(c, series);
    return `<div class="chart"><div class="ctitle">${sgEsc(title)} (${sgEsc(c.unit)})</div>${readout}
      ${any ? svg : `<div class="nodata">${sgEsc(this._t("none"))}</div>`}
      ${any ? `<div class="legend">${leg.join("")}</div>` : ""}${err}
      ${!c.noFc && any && !anyFc ? `<div class="hint">${sgEsc(this._t("no_fc"))}</div>` : ""}</div>`;
  }

  /** Mean absolute error and bias per lead in the visible past: shows learning over the weeks. */
  _errors(c, d, t0, t1) {
    const rows = [];
    for (const n of c.lines) {
      if ((c.fcOnly || []).includes(n)) continue;
      const act = new Map(this._pts(d, n, t0, t1));
      for (const l of SG_LEADS) {
        if (!this._leads.has(l)) continue;
        let sa = 0, sb = 0, k = 0;
        for (const [t, v] of this._pts(d, `${n}@${l}`, t0, t1)) {
          const a = act.get(t);
          if (a == null) continue;
          sa += Math.abs(v - a); sb += v - a; k += 1;
        }
        if (k >= 4) rows.push(this._t("mae", { l: l.replace("h", " h"), v: this._num(sa / k, 2), b: (sb >= 0 ? "+" : "") + this._num(sb / k, 2), u: c.unit, n: k }));
      }
    }
    return rows.length ? `<div class="err">${rows.map((r) => `<div>${sgEsc(r)}</div>`).join("")}</div>` : "";
  }

  /** Values at the tapped quarter hour. */
  _readout(c, series) {
    if (this._sel == null) return "";
    const bits = [];
    for (const s of series) {
      const hit = s.pts.find(([t]) => t === this._sel);
      if (!hit) continue;
      const kind = s.kind === "actual" ? this._t("actual") : s.kind === "now" ? this._t("fc_now") : this._t("lead", { l: s.kind.replace("h", " h") });
      bits.push(`${this._t("s_" + s.n)} ${kind}: ${this._num(hit[1], c.unit === "%" ? 0 : 2)}`);
    }
    const when = new Date(this._sel).toLocaleString(this._loc(), { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
    return bits.length ? `<div class="readout" aria-live="polite">${sgEsc(when)} · ${sgEsc(bits.join(" · "))}</div>` : "";
  }

  /** One status bar: on/off or a categorical state per quarter hour. */
  _bar(name, kind, d, t0, t1, W) {
    const L = 36, R = 6, H = 16;
    const x = (t) => L + (W - L - R) * (t - t0) / (t1 - t0);
    const pts = this._pts(d, name, t0, t1);
    if (!pts.length) return "";
    const color = (v) => kind === "bool" ? (v >= 0.5 ? SG_ACCENT : "rgba(127,127,127,.18)")
      : kind === "plan" ? (SG_PLAN_COLOR[SG_PLAN[v - 1]] || "rgba(127,127,127,.18)") : (SG_DAY_COLOR[SG_DAY[v - 1]] || "rgba(127,127,127,.18)");
    const rects = [];
    let start = null, val = null, last = null;
    const flush = () => { if (start != null) rects.push(`<rect x="${x(start).toFixed(1)}" y="2" width="${Math.max(0.8, x(last + SG_Q) - x(start)).toFixed(1)}" height="${H - 4}" rx="2" style="fill:${color(val)}"><title>${sgEsc(this._label(kind, val))}</title></rect>`); };
    for (const [t, v] of pts) {
      if (start == null || v !== val || t - last > SG_Q + 1) { flush(); start = t; val = v; }
      last = t;
    }
    flush();
    const now = Date.now();
    const nowX = now >= t0 && now <= t1 ? `<line class="nowl" x1="${x(now).toFixed(1)}" x2="${x(now).toFixed(1)}" y1="0" y2="${H}"/>` : "";
    const used = [...new Set(pts.map((p) => p[1]))].sort((a, b) => a - b);
    const key = used.map((v) => `<span><i class="sw" style="background:${color(v)};opacity:1"></i>${sgEsc(this._label(kind, v))}</span>`).join("");
    return `<div class="bar"><div class="blabel">${sgEsc(this._t(name))}</div>
      <svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${sgEsc(this._t(name))}"><rect class="bg" x="${L}" y="2" width="${W - L - R}" height="${H - 4}" rx="2"/>${rects.join("")}${nowX}</svg>
      <div class="legend small">${key}</div></div>`;
  }

  _label(kind, v) {
    if (kind === "bool") return this._t(v >= 0.5 ? "on" : "off");
    if (kind === "plan") return this._t("p_" + (SG_PLAN[v - 1] || "off"));
    return this._t("d_" + (SG_DAY[v - 1] || "learning"));
  }

  /** Time axis labels: hours for short periods, days for longer ones. */
  _ticks(t0, t1) {
    const span = t1 - t0, out = [];
    const d = new Date(t0); d.setMinutes(0, 0, 0);
    const stepH = span <= 1.5 * 864e5 ? 6 : span <= 4 * 864e5 ? 12 : 24;
    if (stepH >= 24) { d.setHours(0); if (d.getTime() < t0) d.setDate(d.getDate() + 1); }
    else { d.setHours(Math.ceil(d.getHours() / stepH) * stepH); }
    const every = span > 14 * 864e5 ? 7 : 1;
    let i = 0;
    for (; d.getTime() < t1; stepH >= 24 ? d.setDate(d.getDate() + 1) : d.setHours(d.getHours() + stepH)) {
      if (stepH >= 24 && i++ % every) continue;
      const lbl = d.getHours() === 0 ? d.toLocaleDateString(this._loc(), stepH >= 24 ? { day: "numeric", month: "numeric" } : { weekday: "short" })
        : String(d.getHours()).padStart(2, "0");
      out.push([d.getTime(), lbl]);
    }
    return out;
  }

  _bind(t0, t1, W) {
    const root = this.shadowRoot;
    const span = t1 - t0;
    const go = (end) => { this._end = end == null || end >= Date.now() + (this._horizon ?? 24) * 3600e3 - SG_Q ? null : end; this._render(); };
    root.querySelectorAll(".seg[data-d]").forEach((b) => b.addEventListener("click", () => { this._days = Number(b.dataset.d); this._render(); }));
    root.querySelectorAll(".seg[data-l]").forEach((b) => b.addEventListener("click", () => {
      const l = b.dataset.l;
      if (this._leads.has(l)) this._leads.delete(l); else this._leads.add(l);
      try { window.localStorage.setItem("saj-signal-leads", JSON.stringify([...this._leads])); } catch (e) { /* storage blocked */ }
      this._render();
    }));
    root.querySelector(".back")?.addEventListener("click", () => go(t1 - span));
    root.querySelector(".fwd")?.addEventListener("click", () => go(t1 + span));
    root.querySelector(".nowb")?.addEventListener("click", () => go(null));
    root.querySelector(".date")?.addEventListener("change", (e) => {
      const v = e.target.value; if (!v) return;
      const [yy, mm, dd] = v.split("-").map(Number);
      go(new Date(yy, mm - 1, dd + 1).getTime());
    });
    // Tap: values at that quarter hour; swipe: move the window.
    root.querySelectorAll("svg.ch").forEach((svg) => {
      let down = null;
      svg.addEventListener("pointerdown", (e) => { down = { x: e.clientX, t: Date.now() }; svg.setPointerCapture?.(e.pointerId); });
      svg.addEventListener("pointerup", (e) => {
        if (!down) return;
        const r = svg.getBoundingClientRect();
        const scale = r.width / W, L = Number(svg.dataset.l), R = Number(svg.dataset.r);
        const dx = e.clientX - down.x;
        down = null;
        if (Math.abs(dx) > 12) { go(t1 - dx / ((W - L - R) * scale) * span); return; }
        const px = (e.clientX - r.left) / scale;
        if (px < L || px > W - R) { this._sel = null; this._render(); return; }
        const t = t0 + (px - L) / (W - L - R) * span;
        const q = Math.floor(t / SG_Q) * SG_Q;
        this._sel = this._sel === q ? null : q;
        this._render();
      });
    });
  }

  _style() {
    return `<style>
      :host { display: block; }
      ha-card { overflow: hidden; padding-bottom: 12px; }
      .head { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 14px 18px 4px; }
      .tgrp { display: inline-flex; align-items: center; min-width: 0; }
      .title { font-size: 20px; font-weight: 600; letter-spacing: -.01em; }
      .pill { font-size: 13px; padding: 3px 10px; border-radius: 999px; background: var(--secondary-background-color, rgba(127,127,127,.12)); color: var(--secondary-text-color); white-space: nowrap; }
      a.help { display: inline-flex; align-items: center; justify-content: center; width: 44px; height: 44px; margin: -10px -8px -10px 2px; text-decoration: none; color: inherit; border-radius: 50%; }
      a.help span { display: inline-flex; align-items: center; justify-content: center; width: 24px; height: 24px; border-radius: 50%; border: 1.5px solid currentColor; font-weight: 700; font-size: 14px; }
      a.help:focus-visible { outline: 3px solid currentColor; outline-offset: -4px; }
      /* HIG: related content forms a group; groups are divided by a hairline and spacing. */
      .grp { border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); margin-top: 14px; padding: 14px 18px 0; }
      .segs { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 8px; }
      .seg { flex: 1 0 auto; min-height: 44px; min-width: 64px; padding: 4px 10px; border-radius: 10px; font: inherit; font-size: 15px; cursor: pointer;
             display: inline-flex; align-items: center; justify-content: center; gap: 6px;
             border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: var(--card-background-color, transparent); color: var(--primary-text-color); }
      .seg.on { background: ${SG_ACCENT}; border-color: ${SG_ACCENT}; color: var(--text-primary-color, #fff); font-weight: 600; }
      .seg:focus-visible, .b:focus-visible, .date:focus-visible { outline: 2px solid ${SG_ACCENT}; outline-offset: 2px; }
      .nav { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-bottom: 6px; }
      .b { min-height: 44px; min-width: 44px; border-radius: 10px; font: inherit; font-size: 15px; cursor: pointer; padding: 0 12px;
           border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: var(--card-background-color, transparent); color: var(--primary-text-color); }
      .b:disabled { opacity: .35; cursor: default; }
      .date { min-height: 44px; border-radius: 10px; padding: 0 10px; font: inherit; color: var(--primary-text-color);
              border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: var(--card-background-color, transparent); }
      .period { font-size: 13px; color: var(--secondary-text-color); margin: 2px 0 8px; padding: 0 18px; }
      .ctl .period { padding: 0; }
      .period.warn { color: var(--error-color, #db4437); }
      .slabel { font-size: 13px; color: var(--secondary-text-color); margin: 4px 0 4px; }
      h3 { margin: 0 0 6px; font-size: 17px; font-weight: 600; }
      .chart { margin-bottom: 10px; }
      .ctitle { font-size: 13px; font-weight: 600; color: var(--secondary-text-color); margin: 6px 0 2px; }
      svg { display: block; touch-action: pan-y; }
      svg.ch { cursor: crosshair; }
      .bg { fill: var(--secondary-background-color, rgba(127,127,127,.06)); }
      .grid { stroke: var(--divider-color, rgba(127,127,127,.2)); stroke-width: 1; }
      .zero { stroke: var(--secondary-text-color); stroke-width: .8; opacity: .5; }
      .tick { font-size: 10px; fill: var(--secondary-text-color); }
      .ln { fill: none; stroke-width: 1.6; stroke-linejoin: round; }
      .ln.act { stroke-width: 1.8; }
      .ln.fc { stroke-width: 1.4; opacity: .9; }
      .ln.fcn { stroke-width: 3; opacity: .45; }
      .band rect { fill: ${SG_ACCENT}; opacity: .12; }
      .nowl { stroke: var(--error-color, #db4437); stroke-width: 1.5; }
      .nowt { fill: var(--error-color, #db4437); font-weight: 600; }
      .sel { stroke: var(--primary-text-color); stroke-width: 1; stroke-dasharray: 2 2; }
      .legend { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 13px; color: var(--secondary-text-color); margin-top: 4px; }
      .legend.small { font-size: 12px; margin-top: 2px; }
      .legend span { display: inline-flex; align-items: center; }
      .sw { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; }
      .sw.ln { width: 16px; height: 0; border-radius: 0; }
      .sw.bandsw { background: ${SG_ACCENT}; opacity: .25; width: 14px; }
      .sw.vln { width: 0; height: 12px; border-radius: 0; border-left: 1.5px solid var(--error-color, #db4437); }
      .swl { margin-right: 5px; }
      .readout { font-size: 13px; margin: 2px 0 4px; }
      .err { font-size: 13px; color: var(--secondary-text-color); margin-top: 4px; }
      .hint, .nodata { font-size: 13px; color: var(--secondary-text-color); margin: 4px 0; }
      .bars { margin-top: 4px; }
      .bar { margin: 6px 0; }
      .blabel { font-size: 13px; color: var(--secondary-text-color); margin-bottom: 2px; }
      .msg { padding: 16px 18px; }
    </style>`;
  }
}

if (!customElements.get("saj-signal-card")) customElements.define("saj-signal-card", SajSignalCard);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "saj-signal-card")) {
  window.customCards.push({ type: "saj-signal-card", name: `SAJ H2 ${SG_TEXT[sgLang({ locale: { language: navigator.language } })].title}`,
    description: SG_TEXT[sgLang({ locale: { language: navigator.language } })].pick_desc, preview: false });
}
console.info(`%c SAJ-SIGNAL-CARD %c ${SG_VERSION} `, "color:#fff;background:#03a9f4;font-weight:700", "color:#03a9f4");
