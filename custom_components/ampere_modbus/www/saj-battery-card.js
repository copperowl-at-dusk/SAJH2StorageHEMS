/*
 * SAJ H2 Battery Card – health status of the battery storage
 * Part of SAJ H2 Storage HEMS. No third-party libraries.
 *
 * Configuration (all optional):
 *   type: custom:saj-battery-card
 *   entity: sensor.<name>_battery_health   # otherwise found automatically
 *   title: Battery cluster
 *   history_days: 30                       # SOH/temperature history
 */

const CARD_VERSION = "1.2.0";

// UI texts per card language.
const TEXT = {
  de: {
    pick_desc: "Zeigt Gesundheit und Werte des SAJ-H2-Batteriespeichers",
    title: "Batteriecluster",
    count: "Anzahl der Batterien",
    bmsType: "BMS-Typ",
    bmsSw: "BMS-Softwareversion",
    bmsHw: "BMS-Hardwareversion",
    realtime: "Echtzeitstatus",
    health: "Gesundheitszustand",
    charging: "Wird geladen",
    discharging: "Wird entladen",
    idle: "Bereitschaft",
    ok: "In Ordnung",
    warning: "Warnung",
    fault: "Fehler",
    unknown: "Unbekannt",
    soc: "Ladezustand",
    soh: "Gesundheit (SOH)",
    stack: "Batteriestapel",
    voltage: "Spannung",
    current: "Strom",
    power: "Leistung",
    temperature: "Temperatur",
    capacity: "Kapazität",
    cycles: "Vollzyklen (rechnerisch)",
    discharged: "Entladeenergie gesamt",
    today: "Heute geladen / entladen",
    limits: "Stromgrenzen Laden / Entladen",
    words: "Fehler- / Warnwort",
    bmsWord: "BMS-Fehlerwort",
    errors: "Fehlerzähler Wechselrichter",
    trend: "Verlauf",
    days: "Tage",
    updated: "Aktualisiert am",
    notFound: "Kein Sensor „Battery Health“ gefunden. Bitte Integration ab Version 1.7.0b4 verwenden oder entity angeben.",
    noData: "Noch keine Verlaufsdaten",
    nav_back: "Früher", nav_fwd: "Später", nav_live: "Jetzt", nav_date: "Datum", nav_hourly: "Stundenwerte aus der Langzeitstatistik (Detailwerte für diesen Zeitraum nicht mehr gespeichert)",
    min: "Min",
    max: "Max",
    now: "aktuell",
  },
  en: {
    pick_desc: "See the health and values of the SAJ H2 battery",
    title: "Battery cluster",
    count: "Number of batteries",
    bmsType: "BMS type",
    bmsSw: "BMS software version",
    bmsHw: "BMS hardware version",
    realtime: "Real-time status",
    health: "Health",
    charging: "Charging",
    discharging: "Discharging",
    idle: "Idle",
    ok: "OK",
    warning: "Warning",
    fault: "Fault",
    unknown: "Unknown",
    soc: "State of charge",
    soh: "State of health",
    stack: "Battery stack",
    voltage: "Voltage",
    current: "Current",
    power: "Power",
    temperature: "Temperature",
    capacity: "Capacity",
    cycles: "Full cycles (calculated)",
    discharged: "Total discharged energy",
    today: "Today charged / discharged",
    limits: "Current limits charge / discharge",
    words: "Fault / warning word",
    bmsWord: "BMS fault word",
    errors: "Inverter error count",
    trend: "Trend",
    days: "days",
    updated: "Updated",
    notFound: "No “Battery Health” sensor found. Use integration 1.7.0b4 or newer, or set entity.",
    noData: "No history yet",
    nav_back: "Earlier", nav_fwd: "Later", nav_live: "Now", nav_date: "Date", nav_hourly: "Hourly values from long-term statistics (detailed values for this period are no longer stored)",
    min: "Min",
    max: "Max",
    now: "now",
  },
  zh: {
    pick_desc: "查看 SAJ H2 电池的健康状态和数据",
    title: "电池簇",
    count: "电池数量",
    bmsType: "BMS 类型",
    bmsSw: "BMS 软件版本",
    bmsHw: "BMS 硬件版本",
    realtime: "实时状态",
    health: "健康状态",
    charging: "充电中",
    discharging: "放电中",
    idle: "空闲",
    ok: "正常",
    warning: "警告",
    fault: "故障",
    unknown: "未知",
    soc: "荷电状态",
    soh: "健康状态",
    stack: "电池堆",
    voltage: "电压",
    current: "电流",
    power: "功率",
    temperature: "温度",
    capacity: "容量",
    cycles: "完整循环（计算值）",
    discharged: "累计放电量",
    today: "今日充电 / 放电",
    limits: "充电 / 放电电流上限",
    words: "故障 / 警告字",
    bmsWord: "BMS 故障字",
    errors: "逆变器故障计数",
    trend: "趋势",
    days: "天",
    updated: "更新于",
    notFound: "未找到“电池健康”传感器。请使用集成 1.7.0b4 或更新版本，或设置 entity。",
    noData: "暂无历史数据",
    nav_back: "更早", nav_fwd: "更晚", nav_live: "现在", nav_date: "日期", nav_hourly: "来自长期统计的小时值（该时段的详细数据已不再保存）",
    min: "最小",
    max: "最大",
    now: "当前",
  },
  ja: {
    pick_desc: "SAJ H2 蓄電池の健全性と値を確認します",
    title: "蓄電池クラスター",
    count: "蓄電池の数",
    bmsType: "BMS の種類",
    bmsSw: "BMS ソフトウェアバージョン",
    bmsHw: "BMS ハードウェアバージョン",
    realtime: "リアルタイム状態",
    health: "健全性",
    charging: "充電中",
    discharging: "放電中",
    idle: "待機中",
    ok: "正常",
    warning: "警告",
    fault: "故障",
    unknown: "不明",
    soc: "充電率",
    soh: "健全度",
    stack: "蓄電池スタック",
    voltage: "電圧",
    current: "電流",
    power: "電力",
    temperature: "温度",
    capacity: "容量",
    cycles: "フルサイクル（計算値）",
    discharged: "累計放電量",
    today: "本日の充電 / 放電",
    limits: "充電 / 放電の電流上限",
    words: "エラー / 警告ワード",
    bmsWord: "BMS エラーワード",
    errors: "インバーターのエラー数",
    trend: "推移",
    days: "日",
    updated: "更新",
    notFound: "「蓄電池の健全性」センサーが見つかりません。統合 1.7.0b4 以降を使うか、entity を設定してください。",
    noData: "履歴はまだありません",
    nav_back: "前へ", nav_fwd: "次へ", nav_live: "現在", nav_date: "日付", nav_hourly: "長期統計の1時間値（この期間の詳細値はもう保存されていません）",
    min: "最小",
    max: "最大",
    now: "現在",
  },
  // nl:begin TEXT (generated by tools/build_translations.py)
  "nl": {
    "pick_desc": "Gezondheid en waarden van de SAJ H2-batterij bekijken",
    "title": "Batterijcluster",
    "count": "Aantal batterijen",
    "bmsType": "BMS-type",
    "bmsSw": "BMS-softwareversie",
    "bmsHw": "BMS-hardwareversie",
    "realtime": "Realtime status",
    "health": "Gezondheid",
    "charging": "Laden",
    "discharging": "Ontladen",
    "idle": "Stand-by",
    "ok": "OK",
    "warning": "Waarschuwing",
    "fault": "Storing",
    "unknown": "Onbekend",
    "soc": "Laadniveau",
    "soh": "Gezondheidstoestand",
    "stack": "Batterijstapel",
    "voltage": "Spanning",
    "current": "Stroom",
    "power": "Vermogen",
    "temperature": "Temperatuur",
    "capacity": "Capaciteit",
    "cycles": "Volledige cycli (berekend)",
    "discharged": "Totale ontladen energie",
    "today": "Vandaag geladen / ontladen",
    "limits": "Huidige grenzen laden / ontladen",
    "words": "Storings-/waarschuwingswoord",
    "bmsWord": "BMS-foutwoord",
    "errors": "Aantal fouten omvormer",
    "trend": "Trend",
    "days": "dagen",
    "updated": "Bijgewerkt",
    "notFound": "Geen sensor “Batterijgezondheid” gevonden. Gebruik integratie 1.7.0b4 of nieuwer, of stel entity in.",
    "noData": "Nog geen geschiedenis",
    "nav_back": "Eerder",
    "nav_fwd": "Later",
    "nav_live": "Nu",
    "nav_date": "Datum",
    "nav_hourly": "Uurwaarden uit de langetermijnstatistieken (gedetailleerde waarden voor deze periode zijn niet meer opgeslagen)",
    "min": "Min",
    "max": "Max",
    "now": "nu",
  },
  // nl:end TEXT
};

// Card language: German, Chinese, Japanese or English (every other language → English).
const BT_LOCALES = { de: "de-DE", en: "en-US", zh: "zh-CN", ja: "ja-JP", nl: "nl-NL" };
// Help button: opens the user guide (served by the integration) at the section of this card.
function btHelp(lang, section) {
  const page = lang === "de" ? "de" : lang === "zh" ? "zh-Hans" : lang === "nl" ? "nl" : "en";
  const label = ({ de: "Hilfe", en: "Help", zh: "帮助", ja: "ヘルプ", nl: "Help" })[lang] || "Help";
  return `<a class="help" href="/ampere_modbus/help/${page}.html#${section}" target="_blank" rel="noopener" aria-label="${label}" title="${label}"><span aria-hidden="true">?</span></a>`;
}

function btLang(hass) {
  const code = String(hass?.locale?.language || hass?.language || "en").toLowerCase();
  if (code.startsWith("de")) return "de";
  if (code.startsWith("zh")) return "zh";
  if (code.startsWith("ja")) return "ja";
  if (code.startsWith("nl")) return "nl";
  return "en";
}

// Accent colour follows the theme (HA default: light blue #03A9F4)
const ACCENT = "var(--primary-color, #03a9f4)";
// Status colours (always combined with a text or icon).
const COLORS = {
  green: "#43A047",
  amber: "#F0C43C",
  red: "#E5533D",
  grey: "#9AA4AD",
};

// Escape text for HTML.
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

class SajBatteryCard extends HTMLElement {
  /** Store the YAML configuration of the card. */
  setConfig(config) {
    this._config = { history_days: 30, ...(config || {}) };
    this._history = null;
    this._historyFetched = 0;
    this._end = null;   // end of the shown trend period in ms; null = live
    this._lastKey = "";
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }

  /** Default configuration for the card picker (everything is found automatically). */
  static getStubConfig() {
    return { history_days: 30 };
  }

  /** Approximate height in rows for the masonry dashboard. */
  getCardSize() {
    return 9;
  }

  /** Home Assistant pushes a new state object; re-render only if our data changed. */
  set hass(hass) {
    this._hass = hass;
    const entityId = this._findEntity();
    const state = entityId ? hass.states[entityId] : undefined;
    const key = state ? `${entityId}|${state.last_updated}|${this._historyFetched}` : "none";
    if (key !== this._lastKey) {
      this._lastKey = key;
      this._render(state);
    }
    if (state && this._end == null && Date.now() - this._historyFetched > 15 * 60 * 1000) {
      this._historyFetched = Date.now();
      this._loadHistory(state).catch(() => {});
    }
  }

  /** Translated UI text for key, with {placeholders} filled in. */
  _t(key) {
    return TEXT[btLang(this._hass)][key] ?? TEXT.en[key] ?? key;
  }

  /** Entity id of the battery health sensor (configured or found by marker). */
  _findEntity() {
    if (this._config.entity) return this._config.entity;
    const states = this._hass?.states || {};
    return Object.keys(states).find((id) => id.startsWith("sensor.") && states[id].attributes?.ampere_battery_health === true);
  }

  /** Number formatted for the card language, optionally with unit; '–' for missing values. */
  _fmt(value, digits = 1, unit = "") {
    if (value === null || value === undefined || value === "" || Number.isNaN(Number(value))) return "–";
    const lang = BT_LOCALES[btLang(this._hass)];
    const txt = Number(value).toLocaleString(lang, { minimumFractionDigits: digits, maximumFractionDigits: digits });
    return unit ? `${txt} ${unit}` : txt;
  }

  /** Firmware version as 'v1.20' from the raw register value. */
  _version(value) {
    if (value === null || value === undefined || value === "") return "–";
    return `v${Number(value).toFixed(2)}`;
  }

  /** Fault/warning word as hex text. */
  _hex(value) {
    if (value === null || value === undefined) return "–";
    const n = Number(value);
    return n === 0 ? "0" : `0x${n.toString(16).toUpperCase().padStart(4, "0")}`;
  }

  /** Fetch the SOH/temperature history once per hour from the recorder. */
  async _loadHistory(state) {
    const a = state.attributes;
    const ids = [a.entity_soh, a.entity_temperature].filter(Boolean);
    if (!ids.length || !this._hass?.callWS) return;
    const end = new Date(this._end ?? Date.now());
    const start = new Date(end.getTime() - Number(this._config.history_days || 30) * 86400000);
    const want = this._end;
    const result = await this._hass.callWS({
      type: "history/history_during_period",
      start_time: start.toISOString(),
      end_time: end.toISOString(),
      entity_ids: ids,
      minimal_response: true,
      no_attributes: true,
      significant_changes_only: false,
    });
    const series = {};
    for (const id of ids) {
      series[id] = (result?.[id] || [])
        .map((p) => ({ t: Number(p.lu ?? p.lc ?? 0) * 1000, v: parseFloat(p.s) }))
        .filter((p) => Number.isFinite(p.v) && p.t > 0);
    }
    // Detailed history purged: hourly means from the long-term statistics.
    let hourly = false;
    if (ids.every((id) => !series[id].length)) {
      Object.assign(series, await this._tstats(ids, start, end).catch(() => ({})));
      hourly = ids.some((id) => series[id]?.length);
    }
    if (want !== this._end) return;   // the period changed meanwhile
    this._history = series;
    this._hourly = hourly;
    this._lastKey = "";
    this._render(this._hass.states[this._findEntity()]);
  }

  /** Period navigation (earlier, date, later, now) with classes "<p>-back" etc.; shown period when not live. */
  _tnav(p, t0, t1, live, hourly) {
    const day = (t) => { const d = new Date(t); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
    const fmt = (t) => new Date(t).toLocaleString(BT_LOCALES[btLang(this._hass)], { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
    const btn = (c, k, sym, dis) => `<button class="tnb ${p}-${c}" type="button" aria-label="${esc(this._t(k))}" title="${esc(this._t(k))}"${dis ? " disabled" : ""}>${sym}</button>`;
    return `<div class="tnav">${btn("back", "nav_back", "◀", false)}
        <input class="tnd ${p}-date" type="date" aria-label="${esc(this._t("nav_date"))}" max="${day(Date.now())}" value="${day(t1 - 1)}">
        ${btn("fwd", "nav_fwd", "▶", live)}${live ? "" : `<button class="tnb ${p}-live" type="button">${esc(this._t("nav_live"))}</button>`}</div>
      ${live ? "" : `<div class="tper">${esc(fmt(t0))} – ${esc(fmt(t1))}</div>`}${hourly ? `<div class="tper">${esc(this._t("nav_hourly"))}</div>` : ""}`;
  }

  /** Wire the period navigation: go(end) gets the new end in ms or null for live; span in ms. */
  _tbind(root, p, end, span, go) {
    const now = () => Date.now();
    const to = (e) => go(e == null || e >= now() - 60e3 ? null : e);
    root.querySelector(`.${p}-back`)?.addEventListener("click", () => to((end ?? now()) - span));
    root.querySelector(`.${p}-fwd`)?.addEventListener("click", () => to((end ?? now()) + span));
    root.querySelector(`.${p}-live`)?.addEventListener("click", () => to(null));
    root.querySelector(`.${p}-date`)?.addEventListener("change", (ev) => {
      const [y, m, d] = String(ev.target.value || "").split("-").map(Number);
      if (y && m && d) to(new Date(y, m - 1, d + 1).getTime());
    });
  }

  /** Hourly means of the long-term statistics in the history shape (fallback for purged periods). */
  _tstats(ids, start, end) {
    return this._hass.callWS({ type: "recorder/statistics_during_period", start_time: start.toISOString(), end_time: end.toISOString(),
      statistic_ids: ids, period: "hour", types: ["mean"] }).then((res) => {
      const out = {};
      for (const id of ids) out[id] = (res?.[id] || []).map((q) => ({ t: (typeof q.start === "number" ? q.start : Date.parse(q.start)) + 1800e3, v: Number(q.mean) }))
        .filter((q) => Number.isFinite(q.t) && Number.isFinite(q.v)).sort((a, b) => a.t - b.t);
      return out;
    });
  }

  /** Circular gauge (SVG) for a percentage, with an accessible label. */
  _ring(value, label, color) {
    const r = 42;
    const c = 2 * Math.PI * r;
    const pct = Math.max(0, Math.min(100, Number(value) || 0));
    const dash = (pct / 100) * c;
    return `
      <div class="ring">
        <svg viewBox="0 0 100 100" aria-label="${esc(label)} ${esc(this._fmt(value, 1, "%"))}">
          <circle cx="50" cy="50" r="${r}" class="track"></circle>
          <circle cx="50" cy="50" r="${r}" class="bar" stroke="${color}"
            stroke-dasharray="${dash} ${c - dash}" transform="rotate(-90 50 50)"></circle>
          <text x="50" y="49" class="big">${esc(this._fmt(value, 1))}</text>
          <text x="50" y="66" class="small">%</text>
        </svg>
        <div class="ring-label">${esc(label)}</div>
      </div>`;
  }

  /** Small trend line (SVG) with min/max/now. */
  _spark(points, unit, color) {
    if (!points || points.length < 2) return `<div class="nodata">${esc(this._t("noData"))}</div>`;
    const w = 300, h = 60, pad = 4;
    const ts = points.map((p) => p.t), vs = points.map((p) => p.v);
    const t0 = Math.min(...ts), t1 = Math.max(...ts);
    let v0 = Math.min(...vs), v1 = Math.max(...vs);
    if (v1 - v0 < 1e-6) { v0 -= 1; v1 += 1; }
    const x = (t) => pad + ((t - t0) / (t1 - t0 || 1)) * (w - 2 * pad);
    const y = (v) => h - pad - ((v - v0) / (v1 - v0)) * (h - 2 * pad);
    const d = points.map((p, i) => `${i ? "L" : "M"}${x(p.t).toFixed(1)},${y(p.v).toFixed(1)}`).join(" ");
    return `
      <svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" class="spark">
        <path d="${d}" fill="none" stroke="${color}" stroke-width="2" vector-effect="non-scaling-stroke"></path>
      </svg>
      <div class="spark-scale">
        <span>${esc(this._t("min"))} ${esc(this._fmt(Math.min(...vs), 1, unit))} · ${esc(this._t("max"))} ${esc(this._fmt(Math.max(...vs), 1, unit))}</span>
        <span>${esc(this._t("now"))} ${esc(this._fmt(vs[vs.length - 1], 1, unit))}</span>
      </div>`;
  }

  /** One label/value row of the detail list. */
  _row(label, value, cls = "") {
    return `<div class="row"><span class="label">${esc(label)}</span><span class="value ${cls}">${value}</span></div>`;
  }

  /** Build the whole card from the battery health sensor. */
  _render(state) {
    if (!this.shadowRoot) return;
    if (!state) {
      this.shadowRoot.innerHTML = `<ha-card><div class="msg">${esc(this._t("notFound"))}</div></ha-card>${this._style()}`;
      return;
    }
    const a = state.attributes || {};
    const health = state.state;
    const healthColor = health === "ok" ? COLORS.green : health === "warning" ? COLORS.amber : health === "fault" ? COLORS.red : COLORS.grey;
    const healthText = ["ok", "warning", "fault"].includes(health) ? this._t(health) : this._t("unknown");
    const status = a.status || "idle";
    const statusColor = status === "discharging" ? COLORS.amber : status === "charging" ? COLORS.green : COLORS.grey;
    const soh = Number(a.soh);
    const sohColor = soh >= 90 ? COLORS.green : soh >= 80 ? COLORS.amber : COLORS.red;
    const temp = Number(a.temperature);
    const tempCls = Number.isFinite(temp) && (temp < 5 || temp > 40) ? "warn" : "";
    const lang = BT_LOCALES[btLang(this._hass)];
    const updated = new Date(state.last_updated).toLocaleString(lang);
    const days = Number(this._config.history_days || 30);
    const hist = this._history || {};

    const batteryIcon = `
      <svg viewBox="0 0 24 24" class="icon" aria-hidden="true">
        <rect x="6" y="4" width="12" height="18" rx="2.5" fill="${statusColor}"></rect>
        <rect x="9.5" y="2" width="5" height="3" rx="1" fill="${statusColor}"></rect>
        ${status === "charging"
          ? '<path d="M13 8l-4 6h3l-1 4 4-6h-3z" fill="#fff"></path>'
          : status === "discharging" ? '<rect x="9" y="12" width="6" height="2" rx="1" fill="#fff"></rect>' : ""}
      </svg>`;

    this.shadowRoot.innerHTML = `
      <ha-card>
        <div class="banner">
          <div class="banner-title">${esc(this._config.title || this._t("title"))}${btHelp(btLang(this._hass), "s4-7")}</div>
          <div class="brow"><span>${esc(this._t("count"))}</span><b>${esc(a.module_count ?? "–")}</b></div>
          <div class="brow"><span>${esc(this._t("bmsType"))}</span><b>${esc(a.bms_type ?? "–")}</b></div>
          <div class="brow"><span>${esc(this._t("bmsSw"))}</span><b>${esc(this._version(a.bms_software))}</b></div>
          <div class="brow"><span>${esc(this._t("bmsHw"))}</span><b>${esc(this._version(a.bms_hardware))}</b></div>
        </div>

        <div class="layout">
        <div class="col">
        <div class="section">
          <div class="row status">
            <span class="label">${esc(this._t("realtime"))}</span>
            <span class="value">${batteryIcon}<span class="st" style="--stc:${statusColor}">${esc(this._t(status))}</span></span>
          </div>
          <div class="row status">
            <span class="label">${esc(this._t("health"))}</span>
            <span class="value"><span class="dot" style="background:${healthColor}"></span>${esc(healthText)}</span>
          </div>
        </div>

        <div class="section rings">
          ${this._ring(a.soc, this._t("soc"), ACCENT)}
          ${this._ring(a.soh, this._t("soh"), sohColor)}
        </div>

        </div>
        <div class="col">
        <div class="section">
          <div class="section-title">${esc(this._t("stack"))}</div>
          ${this._row(this._t("voltage"), esc(this._fmt(a.voltage, 1, "V")))}
          ${this._row(this._t("current"), esc(this._fmt(a.current, 2, "A")))}
          ${this._row(this._t("power"), esc(this._fmt(a.power, 0, "W")))}
          ${this._row(this._t("temperature"), esc(this._fmt(a.temperature, 1, "°C")), tempCls)}
          ${this._row(this._t("capacity"), `${esc(this._fmt(a.capacity_ah, 0, "Ah"))} · ${esc(this._fmt(a.nominal_kwh, 1, "kWh"))}`)}
          ${this._row(this._t("cycles"), esc(this._fmt(a.equivalent_full_cycles, 0)))}
          ${this._row(this._t("discharged"), esc(this._fmt(a.discharge_total_kwh, 0, "kWh")))}
          ${this._row(this._t("today"), `${esc(this._fmt(a.today_charge_kwh, 2))} / ${esc(this._fmt(a.today_discharge_kwh, 2, "kWh"))}`)}
          ${this._row(this._t("limits"), `${esc(this._fmt(a.charge_current_limit, 1))} / ${esc(this._fmt(a.discharge_current_limit, 1, "A"))}`)}
          ${this._row(this._t("words"), `${esc(this._hex(a.fault_word))} / ${esc(this._hex(a.warning_word))}`, Number(a.fault_word) || Number(a.warning_word) ? "warn" : "")}
          ${this._row(this._t("bmsWord"), esc(this._hex(a.bms_fault_word)), Number(a.bms_fault_word) ? "warn" : "")}
          ${this._row(this._t("errors"), esc(a.error_count ?? "–"))}
        </div>

        </div>
        </div>
        <div class="section trend">
          <div class="section-title">${esc(this._t("trend"))} · ${esc(days)} ${esc(this._t("days"))}</div>
          ${this._tnav("bt", (this._end ?? Date.now()) - Number(days) * 864e5, this._end ?? Date.now(), this._end == null, this._hourly)}
          <div class="trend-item">
            <div class="trend-label">${esc(this._t("soh"))}</div>
            ${this._spark(hist[a.entity_soh], "%", sohColor)}
          </div>
          <div class="trend-item">
            <div class="trend-label">${esc(this._t("temperature"))}</div>
            ${this._spark(hist[a.entity_temperature], "°C", COLORS.amber)}
          </div>
        </div>

        <div class="footer">${esc(this._t("updated"))}: ${esc(updated)}</div>
      </ha-card>
      ${this._style()}`;
    this._tbind(this.shadowRoot, "bt", this._end, Number(days) * 864e5, (e) => {
      this._end = e; this._history = null; this._hourly = false; this._lastKey = "";
      this._historyFetched = Date.now();
      this._render(state);
      this._loadHistory(state).catch(() => {});
    });
  }

  /** CSS of the card (theme variables, container queries, accessibility layer). */
  _style() {
    return `<style>
      ha-card { font-size: 16px; line-height: 1.4; }
      /* chart-halo: labels inside a chart get a rim in the card colour, so lines never run through text */
      svg text { paint-order: stroke; stroke: var(--ha-card-background, var(--card-background-color, #fff));
        stroke-width: 4px; stroke-linejoin: round; }
      :host { display: block; container-type: inline-size; }
      a.help { display: inline-flex; align-items: center; justify-content: center; width: 44px; height: 44px; margin: -10px -8px -10px 2px;
               vertical-align: middle; text-decoration: none; color: inherit; border-radius: 50%; flex: none; }
      a.help span { display: inline-flex; align-items: center; justify-content: center; width: 24px; height: 24px; border-radius: 50%;
               border: 1.5px solid currentColor; font-weight: 700; font-size: 14px; line-height: 1; opacity: .9; }
      a.help:focus-visible { outline: 3px solid currentColor; outline-offset: -4px; }
      .tgrp { display: inline-flex; align-items: center; min-width: 0; }
      ha-card { overflow: hidden; display: block; }
      .msg { padding: 16px; }
      .banner { background: ${ACCENT}; color: var(--text-primary-color, #fff); padding: 14px 18px 10px; }
      .banner-title { font-size: 20px; font-weight: 600; margin-bottom: 6px; }
      .brow { display: flex; justify-content: space-between; padding: 4px 0; font-size: 16px; gap: 12px; }
      .brow span { opacity: .9; }
      .layout { display: block; }
      .col { min-width: 0; }
      .brow b { font-weight: 600; }
      .section { padding: 10px 18px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
      .section-title { font-weight: 600; margin: 2px 0 6px; }
      .tnav { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; margin: 6px 0 2px; grid-column: 1 / -1; }
      .tnb { min-height: 44px; min-width: 44px; padding: 0 10px; border-radius: 10px; font: inherit; cursor: pointer;
        border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: transparent; color: var(--primary-text-color); }
      .tnb:disabled { opacity: .35; cursor: default; }
      .tnd { min-height: 36px; padding: 0 8px; border-radius: 8px; font: inherit; color: var(--primary-text-color); color-scheme: light dark;
        background: transparent; border: 1px solid var(--divider-color, rgba(127,127,127,.3)); }
      .tnb:focus-visible, .tnd:focus-visible { outline: 2px solid var(--primary-color, #03a9f4); outline-offset: 2px; }
      .tper { font-size: 13px; color: var(--secondary-text-color); margin: 2px 0; grid-column: 1 / -1; }
      .row { display: flex; justify-content: space-between; align-items: center; padding: 6px 0; gap: 12px; }
      .label { color: var(--secondary-text-color); }
      .value { font-weight: 600; text-align: right; display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }
      .value.warn { color: ${COLORS.red}; }
      .icon { width: 22px; height: 22px; }
      .dot { width: 12px; height: 12px; border-radius: 50%; display: inline-block; }
      .rings { display: flex; justify-content: space-around; padding: 14px 8px; }
      .ring { width: 42%; max-width: 160px; text-align: center; }
      .ring svg { width: 100%; height: auto; }
      .track { fill: none; stroke: var(--divider-color, rgba(127,127,127,.25)); stroke-width: 9; }
      .bar { fill: none; stroke-width: 9; stroke-linecap: round; }
      .big { font-size: 20px; font-weight: 700; text-anchor: middle; fill: var(--primary-text-color); }
      .small { font-size: 13px; text-anchor: middle; fill: var(--secondary-text-color); }
      .ring-label { color: var(--secondary-text-color); margin-top: 4px; }
      .trend-label { color: var(--secondary-text-color); font-size: 15px; margin-top: 6px; }
      .spark { width: 100%; height: 60px; display: block; }
      .spark-scale { display: flex; justify-content: space-between; font-size: 13px; color: var(--secondary-text-color); }
      .nodata { font-size: 15px; color: var(--secondary-text-color); padding: 6px 0; }
      .footer { text-align: center; color: var(--secondary-text-color); padding: 12px; font-size: 16px; }
      /* Wide card (PC): header as tiles, two columns */
      @container (min-width: 640px) {
        .banner { display: grid; grid-template-columns: repeat(4, 1fr); column-gap: 24px; padding: 16px 22px 14px; }
        .banner-title { grid-column: 1 / -1; }
        .brow { flex-direction: column; justify-content: flex-start; gap: 2px; }
        .brow b { font-size: 17px; }
        .layout { display: grid; grid-template-columns: 1fr 1fr; }
        .layout .col:first-child { border-right: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
        .ring { max-width: 170px; }
        .trend { display: grid; grid-template-columns: 1fr 1fr; column-gap: 24px; }
        .trend .section-title { grid-column: 1 / -1; }
      }
      /* Narrow card (phone) */
      @container (max-width: 380px) {
        .section, .banner { padding-left: 14px; padding-right: 14px; }
        .row { font-size: 16px; }
        .big { font-size: 17px; }
      }
      /* Accessibility layer (Apple HIG / WCAG AA): text on filled accent surfaces
         ≥ 4.5:1, labels ≥ 4.5:1 in light and dark themes, text ≥ 11 px, touch
         targets ≥ 44 px, visible keyboard focus, no motion when reduced motion is set. */
      /* Older browsers without color-mix() keep the original colours. */
      @supports (color: color-mix(in srgb, red, blue)) {
        :host {
          --amp-fill: color-mix(in srgb, ${ACCENT} 72%, #000);
          --amp-label: color-mix(in srgb, var(--secondary-text-color, #727272) 78%, var(--primary-text-color, #212121));
          --amp-tile: color-mix(in srgb, var(--primary-text-color, #212121) 5%, transparent);
        }
        .head, .banner, .seg.on, .b.primary { background: var(--amp-fill); border-color: var(--amp-fill); }
        .toggle:checked { background: var(--amp-fill); }
        .pill { color: color-mix(in srgb, var(--pc, #03a9f4) 58%, #000); }
        .kpi, .tile { background: var(--amp-tile); }
        .kpi span, .kpi small, .kpi em, .tile span, .label, .ring-label, .trend-label, .hint, .legend, .sub,
        .foot, .footer, .rk, .ctext small, .spark-scale, .nodata, th, .state small { color: var(--amp-label); }
        .tick, .small { font-size: 13px; fill: var(--amp-label); }
        .limit-t, .thr-t { font-size: 13px; }
        .limit-t { fill: color-mix(in srgb, var(--warning-color, #ffa600) 50%, var(--primary-text-color, #212121)); }
        .thr-t { fill: color-mix(in srgb, var(--purple-color, #926bc7) 70%, var(--primary-text-color, #212121)); }
        .st { color: color-mix(in srgb, var(--stc) 45%, var(--primary-text-color, #212121)); }
        .never { fill: var(--amp-label); }
        .seg, .b { min-height: 44px; }
        .ctrl { min-height: 44px; box-sizing: border-box; }
        input[type="range"] { height: 44px; margin: 0; }
        .seg:focus-visible, .b:focus-visible, input:focus-visible, .ctrl:focus-within {
          outline: 2px solid var(--amp-fill); outline-offset: 2px; }
      }
      /* Sizes apply in every browser. */
      .tick, .small, .limit-t, .thr-t { font-size: 13px; }
      .seg, .b { min-height: 44px; }
      .ctrl { min-height: 44px; box-sizing: border-box; }
      input[type="range"] { height: 44px; margin: 0; }
      .seg:focus-visible, .b:focus-visible, input:focus-visible, .ctrl:focus-within {
        outline: 2px solid var(--amp-fill, var(--primary-color, #03a9f4)); outline-offset: 2px; }
      @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after { transition: none !important; animation: none !important; }
      }
    </style>`;
  }
}


// Keep the view steady while the card rebuilds its content: same scroll position, same height until the new
// content has settled, focus back on the control that had it. Shared by all cards of the integration.
window.__sajKeepView ||= (proto, name) => {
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
window.__sajKeepView(SajBatteryCard.prototype, "_render");

if (!customElements.get("saj-battery-card")) {
  customElements.define("saj-battery-card", SajBatteryCard);
}
// Old name up to 3.8.0: dashboards that still use custom:ampere-battery-card keep working.
if (!customElements.get("ampere-battery-card")) customElements.define("ampere-battery-card", class extends SajBatteryCard {});

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "saj-battery-card")) {
  window.customCards.push({
    type: "saj-battery-card",
    name: `SAJ H2 ${TEXT[btLang({ locale: { language: navigator.language } })].title}`,
    description: TEXT[btLang({ locale: { language: navigator.language } })].pick_desc,
    preview: true,
  });
}
console.info(`%c SAJ-BATTERY-CARD %c ${CARD_VERSION} `, "background:#7CBF3F;color:#fff", "");
