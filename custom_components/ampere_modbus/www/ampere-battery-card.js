/*
 * Ampere Battery Card – Gesundheitsstatus des Batteriespeichers
 * Teil von MAG-Ampere-Storage-Pro-Connect. Keine Fremdbibliotheken.
 *
 * Konfiguration (alles optional):
 *   type: custom:ampere-battery-card
 *   entity: sensor.<name>_battery_health   # sonst automatisch gefunden
 *   title: Batteriecluster
 *   history_days: 30                         # Verlauf SOH/Temperatur
 */

const CARD_VERSION = "1.1.0";

const TEXT = {
  de: {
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
    stack: "Batterie-Stack",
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
    min: "Min",
    max: "Max",
    now: "aktuell",
  },
  en: {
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
    min: "Min",
    max: "Max",
    now: "now",
  },
};

// Akzentfarbe folgt dem Theme (HA-Standard: Hellblau #03A9F4)
const ACCENT = "var(--primary-color, #03a9f4)";
const COLORS = {
  green: "#43A047",
  amber: "#F0C43C",
  red: "#E5533D",
  grey: "#9AA4AD",
};

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

class AmpereBatteryCard extends HTMLElement {
  setConfig(config) {
    this._config = { history_days: 30, ...(config || {}) };
    this._history = null;
    this._historyFetched = 0;
    this._lastKey = "";
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }

  static getStubConfig() {
    return { history_days: 30 };
  }

  getCardSize() {
    return 9;
  }

  set hass(hass) {
    this._hass = hass;
    const entityId = this._findEntity();
    const state = entityId ? hass.states[entityId] : undefined;
    const key = state ? `${entityId}|${state.last_updated}|${this._historyFetched}` : "none";
    if (key !== this._lastKey) {
      this._lastKey = key;
      this._render(state);
    }
    if (state && Date.now() - this._historyFetched > 15 * 60 * 1000) {
      this._historyFetched = Date.now();
      this._loadHistory(state).catch(() => {});
    }
  }

  _t(key) {
    const lang = (this._hass?.locale?.language || this._hass?.language || "de").slice(0, 2);
    return (TEXT[lang] || TEXT.en)[key] ?? TEXT.de[key] ?? key;
  }

  _findEntity() {
    if (this._config.entity) return this._config.entity;
    const states = this._hass?.states || {};
    return Object.keys(states).find((id) => id.startsWith("sensor.") && states[id].attributes?.ampere_battery_health === true);
  }

  _fmt(value, digits = 1, unit = "") {
    if (value === null || value === undefined || value === "" || Number.isNaN(Number(value))) return "–";
    const lang = this._hass?.locale?.language || "de";
    const txt = Number(value).toLocaleString(lang, { minimumFractionDigits: digits, maximumFractionDigits: digits });
    return unit ? `${txt} ${unit}` : txt;
  }

  _version(value) {
    if (value === null || value === undefined || value === "") return "–";
    return `v${Number(value).toFixed(2)}`;
  }

  _hex(value) {
    if (value === null || value === undefined) return "–";
    const n = Number(value);
    return n === 0 ? "0" : `0x${n.toString(16).toUpperCase().padStart(4, "0")}`;
  }

  async _loadHistory(state) {
    const a = state.attributes;
    const ids = [a.entity_soh, a.entity_temperature].filter(Boolean);
    if (!ids.length || !this._hass?.callWS) return;
    const end = new Date();
    const start = new Date(end.getTime() - Number(this._config.history_days || 30) * 86400000);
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
    this._history = series;
    this._lastKey = "";
    this._render(this._hass.states[this._findEntity()]);
  }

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

  _row(label, value, cls = "") {
    return `<div class="row"><span class="label">${esc(label)}</span><span class="value ${cls}">${value}</span></div>`;
  }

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
    const lang = this._hass?.locale?.language || "de";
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
          <div class="banner-title">${esc(this._config.title || this._t("title"))}</div>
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
            <span class="value">${batteryIcon}<span style="color:${statusColor}">${esc(this._t(status))}</span></span>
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
  }

  _style() {
    return `<style>
      :host { display: block; container-type: inline-size; }
      ha-card { overflow: hidden; display: block; }
      .msg { padding: 16px; }
      .banner { background: ${ACCENT}; color: var(--text-primary-color, #fff); padding: 14px 18px 10px; }
      .banner-title { font-size: 1.25em; font-weight: 600; margin-bottom: 6px; }
      .brow { display: flex; justify-content: space-between; padding: 4px 0; font-size: 1em; gap: 12px; }
      .brow span { opacity: .9; }
      .layout { display: block; }
      .col { min-width: 0; }
      .brow b { font-weight: 600; }
      .section { padding: 10px 18px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
      .section-title { font-weight: 600; margin: 2px 0 6px; }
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
      .small { font-size: 10px; text-anchor: middle; fill: var(--secondary-text-color); }
      .ring-label { color: var(--secondary-text-color); margin-top: 4px; }
      .trend-label { color: var(--secondary-text-color); font-size: .9em; margin-top: 6px; }
      .spark { width: 100%; height: 60px; display: block; }
      .spark-scale { display: flex; justify-content: space-between; font-size: .8em; color: var(--secondary-text-color); }
      .nodata { font-size: .9em; color: var(--secondary-text-color); padding: 6px 0; }
      .footer { text-align: center; color: var(--secondary-text-color); padding: 12px; font-size: .95em; }
      /* Breite Karte (PC): Kopfzeile als Kacheln, zwei Spalten */
      @container (min-width: 640px) {
        .banner { display: grid; grid-template-columns: repeat(4, 1fr); column-gap: 24px; padding: 16px 22px 14px; }
        .banner-title { grid-column: 1 / -1; }
        .brow { flex-direction: column; justify-content: flex-start; gap: 2px; }
        .brow b { font-size: 1.15em; }
        .layout { display: grid; grid-template-columns: 1fr 1fr; }
        .layout .col:first-child { border-right: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
        .ring { max-width: 170px; }
        .trend { display: grid; grid-template-columns: 1fr 1fr; column-gap: 24px; }
        .trend .section-title { grid-column: 1 / -1; }
      }
      /* Schmale Karte (Handy) */
      @container (max-width: 380px) {
        .section, .banner { padding-left: 14px; padding-right: 14px; }
        .row { font-size: .95em; }
        .big { font-size: 18px; }
      }
    </style>`;
  }
}

if (!customElements.get("ampere-battery-card")) {
  customElements.define("ampere-battery-card", AmpereBatteryCard);
}
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "ampere-battery-card")) {
  window.customCards.push({
    type: "ampere-battery-card",
    name: "Ampere Battery Card",
    description: "Gesundheitsstatus des SAJ/Ampere-Batteriespeichers",
    preview: true,
  });
}
console.info(`%c AMPERE-BATTERY-CARD %c ${CARD_VERSION} `, "background:#7CBF3F;color:#fff", "");
