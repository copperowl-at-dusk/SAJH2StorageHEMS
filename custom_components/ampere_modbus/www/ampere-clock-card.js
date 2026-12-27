/*
 * Ampere Clock Card – Uhrzeit des Wechselrichters im Vergleich zur Realzeit
 * Teil von MAG-Ampere-Storage-Pro-Connect. Keine Fremdbibliotheken.
 *
 * Konfiguration (alles optional):
 *   type: custom:ampere-clock-card
 *   entity: sensor.<name>_inverter_clock_offset   # sonst automatisch gefunden
 *   title: Uhrzeit Wechselrichter
 */

const CK_VERSION = "1.0.0";
const CK_ACCENT = "var(--primary-color, #03a9f4)";
const CK_TEXT = {
  de: {
    title: "Uhrzeit Wechselrichter", real: "Realzeit", inverter: "Wechselrichter (hochgerechnet)",
    offset: "Abweichung", read: "Zuletzt gelesen", sync: "Uhrzeit synchronisieren", fetch: "Uhrzeit abrufen",
    ok: "Uhr stimmt", warn: "Leichte Abweichung", bad: "Abweichung zu groß – Netzladen setzt kein Fenster",
    unknown: "Noch nicht gelesen", locked: "Synchronisieren braucht „Schreiben erlauben“ in den Optionen",
    busy: "Bitte warten …", done: "Uhrzeit gelesen", synced: "Synchronisiert und neu gelesen",
    notFound: "Kein Sensor „Inverter Clock Offset“ gefunden. Bitte Integration ab Version 1.8.0b3 verwenden.",
    sec: "s", ago: "vor",
  },
  en: {
    title: "Inverter clock", real: "Real time", inverter: "Inverter (extrapolated)",
    offset: "Offset", read: "Last read", sync: "Sync time", fetch: "Read time",
    ok: "Clock is correct", warn: "Slight offset", bad: "Offset too large – grid charging sets no window",
    unknown: "Not read yet", locked: "Sync needs “Allow writing” in the options",
    busy: "Please wait …", done: "Time read", synced: "Synced and read back",
    notFound: "No “Inverter Clock Offset” sensor found. Use integration 1.8.0b3 or newer.",
    sec: "s", ago: "ago",
  },
};
const ckEsc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

class AmpereClockCard extends HTMLElement {
  static getStubConfig() { return {}; }
  setConfig(config) {
    this._config = { ...(config || {}) };
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }
  getCardSize() { return 4; }
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

  connectedCallback() {
    this._timer = setInterval(() => this._tick(), 1000);
  }
  disconnectedCallback() { clearInterval(this._timer); }

  set hass(hass) {
    this._hass = hass;
    const st = this._state();
    if (st !== this._last || !this._built) { this._last = st; this._render(); }
  }

  _lang() { return (this._hass?.locale?.language || "de").startsWith("de") ? "de" : "en"; }
  _t(k) { return CK_TEXT[this._lang()][k] ?? CK_TEXT.de[k] ?? k; }
  _loc() { return this._lang() === "de" ? "de-DE" : "en-US"; }

  _state() {
    const states = this._hass?.states || {};
    if (this._config?.entity) return states[this._config.entity];
    if (this._id && states[this._id]) return states[this._id];
    const hit = Object.values(states).find((s) => s.attributes?.ampere_clock === true);
    this._id = hit?.entity_id;
    return hit;
  }

  _fmtTime(d) {
    return d.toLocaleTimeString(this._loc(), { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  }

  _press(key, msgKey) {
    const id = this._last?.attributes?.entities?.[key];
    if (!id || this._busy) return;
    this._busy = true; this._msg = this._t("busy"); this._err = null; this._render();
    this._hass.callService("button", "press", { entity_id: id })
      .then(() => { this._msg = this._t(msgKey); })
      .catch((e) => { this._err = e?.message || String(e); this._msg = null; })
      .finally(() => { this._busy = false; this._render(); });
  }

  _tick() {
    if (!this.shadowRoot || !this._built) return;
    const now = new Date();
    const real = this.shadowRoot.getElementById("real");
    if (real) real.textContent = this._fmtTime(now);
    const a = this._last?.attributes || {};
    const inv = this.shadowRoot.getElementById("inv");
    if (inv && a.inverter_time && a.read_at) {
      const elapsed = now - new Date(a.read_at);
      inv.textContent = this._fmtTime(new Date(new Date(a.inverter_time).getTime() + elapsed));
    }
    const ago = this.shadowRoot.getElementById("ago");
    if (ago && a.read_at) {
      const s = Math.max(0, Math.round((now - new Date(a.read_at)) / 1000));
      ago.textContent = `${this._t("ago")} ${s < 120 ? s + " s" : Math.round(s / 60) + " min"}`;
    }
  }

  _render() {
    if (!this.shadowRoot || !this._hass) return;
    const st = this._last;
    if (!st) {
      this.shadowRoot.innerHTML = `<ha-card><div class="msg">${ckEsc(this._t("notFound"))}</div></ha-card>${this._style()}`;
      this._built = true;
      return;
    }
    const a = st.attributes || {};
    const off = Number(st.state);
    const known = Number.isFinite(off);
    const abs = Math.abs(off);
    const level = !known ? "unknown" : abs <= 30 ? "ok" : abs <= 180 ? "warn" : "bad";
    const color = { ok: "var(--success-color, #43a047)", warn: "var(--warning-color, #ffa600)",
      bad: "var(--error-color, #db4437)", unknown: "var(--disabled-text-color, #9e9e9e)" }[level];
    const sign = known && off > 0 ? "+" : "";
    const readAt = a.read_at ? new Date(a.read_at) : null;
    const locked = !a.write_allowed;
    this.shadowRoot.innerHTML = `
      <ha-card>
        <div class="head"><span class="title">${ckEsc(this._config.title || this._t("title"))}</span>
          <span class="pill" style="--pc:${color}">${ckEsc(known ? `${sign}${off} ${this._t("sec")}` : "–")}</span></div>
        <div class="grid">
          <div class="tile"><span>${ckEsc(this._t("real"))}</span><b id="real">${ckEsc(this._fmtTime(new Date()))}</b></div>
          <div class="tile"><span>${ckEsc(this._t("inverter"))}</span><b id="inv">–</b></div>
        </div>
        <div class="state"><i class="dot" style="background:${color}"></i>${ckEsc(this._t(level))}
          ${readAt ? `<small>· ${ckEsc(this._t("read"))} ${ckEsc(this._fmtTime(readAt))} <span id="ago"></span></small>` : ""}</div>
        <div class="btns">
          <button class="b primary" data-k="sync" ${locked || this._busy ? "disabled" : ""}>${ckEsc(this._t("sync"))}</button>
          <button class="b" data-k="read" ${this._busy ? "disabled" : ""}>${ckEsc(this._t("fetch"))}</button>
        </div>
        ${locked ? `<div class="hint">${ckEsc(this._t("locked"))}</div>` : ""}
        ${this._msg ? `<div class="hint">${ckEsc(this._msg)}</div>` : ""}
        ${this._err ? `<div class="err">${ckEsc(this._err)}</div>` : ""}
      </ha-card>${this._style()}`;
    this.shadowRoot.querySelector('[data-k="sync"]').addEventListener("click", () => this._press("sync", "synced"));
    this.shadowRoot.querySelector('[data-k="read"]').addEventListener("click", () => this._press("read", "done"));
    this._built = true;
    this._tick();
  }

  _style() {
    return `<style>
      :host { display: block; container-type: inline-size; }
      ha-card { overflow: hidden; display: block; }
      .msg { padding: 16px; color: var(--secondary-text-color); }
      .head { background: ${CK_ACCENT}; color: var(--text-primary-color, #fff); padding: 14px 18px; display: flex;
              justify-content: space-between; align-items: center; gap: 12px; }
      .title { font-size: 1.2em; font-weight: 600; }
      .pill { background: rgba(255,255,255,.92); color: var(--pc); font-weight: 700; padding: 3px 10px; border-radius: 999px; }
      .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; padding: 14px 18px 6px; }
      .tile { background: var(--secondary-background-color, rgba(127,127,127,.08)); border-radius: 10px; padding: 10px 12px; }
      .tile span { display: block; color: var(--secondary-text-color); font-size: .85em; }
      .tile b { font-size: 1.6em; font-variant-numeric: tabular-nums; }
      .state { padding: 6px 18px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
      .state small { color: var(--secondary-text-color); }
      .dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
      .btns { display: flex; gap: 8px; padding: 8px 18px 14px; flex-wrap: wrap; }
      .b { flex: 1; min-width: 140px; padding: 10px; border-radius: 10px; font: inherit; cursor: pointer;
           border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: transparent; color: var(--primary-text-color); }
      .b.primary { background: ${CK_ACCENT}; border-color: ${CK_ACCENT}; color: var(--text-primary-color, #fff); font-weight: 600; }
      .b:disabled { opacity: .5; cursor: not-allowed; }
      .hint { padding: 0 18px 12px; color: var(--secondary-text-color); font-size: .9em; }
      .err { padding: 0 18px 12px; color: var(--error-color, #db4437); font-size: .9em; }
      @container (max-width: 380px) {
        .grid { grid-template-columns: 1fr; padding-left: 14px; padding-right: 14px; }
        .head, .state, .btns, .hint, .err { padding-left: 14px; padding-right: 14px; }
      }
    </style>`;
  }
}

if (!customElements.get("ampere-clock-card")) customElements.define("ampere-clock-card", AmpereClockCard);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "ampere-clock-card")) {
  window.customCards.push({ type: "ampere-clock-card", name: "Ampere Uhrzeit",
    description: "Uhrzeit des Wechselrichters im Vergleich zur Realzeit, mit Synchronisieren", preview: false });
}
console.info(`%c AMPERE-CLOCK-CARD %c ${CK_VERSION} `, "color:#fff;background:#03a9f4", "");
