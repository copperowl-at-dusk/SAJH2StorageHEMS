/*
 * Ampere Clock Card – inverter clock compared with real time
 * Part of SAJ H2 Storage HEMS. No third-party libraries.
 *
 * Configuration (all optional):
 *   type: custom:ampere-clock-card
 *   entity: sensor.<name>_inverter_clock_offset   # otherwise found automatically
 *   title: Inverter clock
 */

const CK_VERSION = "1.1.0";
// Accent colour follows the theme.
const CK_ACCENT = "var(--primary-color, #03a9f4)";
// UI texts per card language.
const CK_TEXT = {
  de: {
    pick_desc: "Vergleicht die Wechselrichter-Uhr mit der Realzeit und synchronisiert sie",
    title: "Uhrzeit Wechselrichter", real: "Realzeit", inverter: "Wechselrichter (hochgerechnet)",
    offset: "Abweichung", read: "Zuletzt gelesen", sync: "Uhrzeit synchronisieren", fetch: "Uhrzeit abrufen",
    ok: "Uhr stimmt", warn: "Leichte Abweichung", bad: "Abweichung zu groß – Netzladen setzt kein Fenster",
    unknown: "Noch nicht gelesen", locked: "Synchronisieren braucht „Schreiben erlauben“ in den Optionen",
    busy: "Bitte warten …", done: "Uhrzeit gelesen", synced: "Synchronisiert und neu gelesen",
    notFound: "Kein Sensor „Inverter Clock Offset“ gefunden. Bitte Integration ab Version 1.8.0b3 verwenden.",
    sec: "s", ago: "vor {t}", min: "min",
  },
  en: {
    pick_desc: "Compare the inverter clock with real time and sync it",
    title: "Inverter clock", real: "Real time", inverter: "Inverter (extrapolated)",
    offset: "Offset", read: "Last read", sync: "Sync time", fetch: "Read time",
    ok: "Clock is correct", warn: "Slight offset", bad: "Offset too large – grid charging sets no window",
    unknown: "Not read yet", locked: "Sync needs “Allow writing” in the options",
    busy: "Please wait …", done: "Time read", synced: "Synced and read back",
    notFound: "No “Inverter Clock Offset” sensor found. Use integration 1.8.0b3 or newer.",
    sec: "s", ago: "{t} ago", min: "min",
  },
  zh: {
    pick_desc: "对比逆变器时钟与实际时间并进行同步",
    title: "逆变器时钟", real: "实际时间", inverter: "逆变器（推算）",
    offset: "偏差", read: "最后读取", sync: "同步时间", fetch: "读取时间",
    ok: "时钟准确", warn: "略有偏差", bad: "偏差过大——电网充电不会设置时段",
    unknown: "尚未读取", locked: "同步需要在选项中“允许写入”",
    busy: "请稍候…", done: "已读取时间", synced: "已同步并回读",
    notFound: "未找到“逆变器时钟偏差”传感器。请使用集成 1.8.0b3 或更新版本。",
    sec: "秒", ago: "{t}前", min: "分钟",
  },
  ja: {
    pick_desc: "インバーターの時計を実時刻と比べて同期します",
    title: "インバーターの時計", real: "実時刻", inverter: "インバーター（推定）",
    offset: "ずれ", read: "最終読み取り", sync: "時刻を同期", fetch: "時刻を読み取る",
    ok: "時計は正確です", warn: "わずかなずれ", bad: "ずれが大きすぎます。系統充電は時間帯を設定しません",
    unknown: "まだ読み取っていません", locked: "同期にはオプションの「書き込みを許可」が必要です",
    busy: "お待ちください…", done: "時刻を読み取りました", synced: "同期して読み戻しました",
    notFound: "「インバーターの時計のずれ」センサーが見つかりません。統合 1.8.0b3 以降を使用してください。",
    sec: "秒", ago: "{t}前", min: "分",
  },
};

// Card language: German, Chinese, Japanese or English (every other language → English).
const CK_LOCALES = { de: "de-DE", en: "en-US", zh: "zh-CN", ja: "ja-JP" };
// Help button: opens the user guide (served by the integration) at the section of this card.
function ckHelp(lang, section) {
  const page = lang === "de" ? "de" : lang === "zh" ? "zh-Hans" : "en";
  const label = ({ de: "Hilfe", en: "Help", zh: "帮助", ja: "ヘルプ" })[lang] || "Help";
  return `<a class="help" href="/ampere_modbus/help/${page}.html#${section}" target="_blank" rel="noopener" aria-label="${label}" title="${label}"><span aria-hidden="true">?</span></a>`;
}

function ckLang(hass) {
  const code = String(hass?.locale?.language || hass?.language || "en").toLowerCase();
  if (code.startsWith("de")) return "de";
  if (code.startsWith("zh")) return "zh";
  if (code.startsWith("ja")) return "ja";
  return "en";
}
const ckEsc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

class AmpereClockCard extends HTMLElement {
  /** Default configuration for the card picker (everything is found automatically). */
  static getStubConfig() { return {}; }
  /** Store the YAML configuration of the card. */
  setConfig(config) {
    this._config = { ...(config || {}) };
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }
  /** Approximate height in rows for the masonry dashboard. */
  getCardSize() { return 4; }
  /** Size hints for the sections dashboard. */
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

  /** Card added to the page: create the shadow DOM and watch the width. */
  connectedCallback() {
    this._timer = setInterval(() => this._tick(), 1000);
  }
  /** Card removed: stop observers and timers. */
  disconnectedCallback() { clearInterval(this._timer); }

  /** Home Assistant pushes a new state object; re-render only if our data changed. */
  set hass(hass) {
    this._hass = hass;
    const st = this._state();
    if (st !== this._last || !this._built) { this._last = st; this._render(); }
  }

  /** Card language (de/en/zh/ja) from the viewer's profile. */
  _lang() { return ckLang(this._hass); }
  /** Translated UI text for key, with {placeholders} filled in. */
  _t(k) { return CK_TEXT[this._lang()][k] ?? CK_TEXT.en[k] ?? k; }
  /** Locale for number, date and time formatting. */
  _loc() { return CK_LOCALES[this._lang()]; }

  /** The sensor state this card shows (configured entity or found by its marker attribute). */
  _state() {
    const states = this._hass?.states || {};
    if (this._config?.entity) return states[this._config.entity];
    if (this._id && states[this._id]) return states[this._id];
    const hit = Object.values(states).find((s) => s.attributes?.ampere_clock === true);
    this._id = hit?.entity_id;
    return hit;
  }

  /** Clock time with seconds in the card locale. */
  _fmtTime(d) {
    return d.toLocaleTimeString(this._loc(), { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  }

  /** Press a button entity (sync or read time) and show the result. */
  _press(key, msgKey) {
    const id = this._last?.attributes?.entities?.[key];
    if (!id || this._busy) return;
    this._busy = true; this._msg = this._t("busy"); this._err = null; this._render();
    this._hass.callService("button", "press", { entity_id: id })
      .then(() => { this._msg = this._t(msgKey); })
      .catch((e) => { this._err = e?.message || String(e); this._msg = null; })
      .finally(() => { this._busy = false; this._render(); });
  }

  /** Update the extrapolated inverter time every second without re-rendering. */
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
      const span = s < 120 ? `${s} ${this._t("sec")}` : `${Math.round(s / 60)} ${this._t("min")}`;
      ago.textContent = this._t("ago").replace("{t}", span);
    }
  }

  /** Build the whole card from the current state. */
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
        <div class="head"><span class="tgrp"><span class="title">${ckEsc(this._config.title || this._t("title"))}</span>${ckHelp(this._lang(), "s4-7")}</span>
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
      .msg { padding: 16px; color: var(--secondary-text-color); }
      .head { background: ${CK_ACCENT}; color: var(--text-primary-color, #fff); padding: 14px 18px; display: flex;
              justify-content: space-between; align-items: center; gap: 12px; }
      .title { font-size: 20px; font-weight: 600; }
      .pill { background: rgba(255,255,255,.92); color: var(--pc); font-weight: 700; padding: 3px 10px; border-radius: 999px; }
      .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; padding: 14px 18px 6px; }
      .tile { background: var(--secondary-background-color, rgba(127,127,127,.08)); border-radius: 10px; padding: 10px 12px; }
      .tile span { display: block; color: var(--secondary-text-color); font-size: 13px; }
      .tile b { font-size: 28px; font-variant-numeric: tabular-nums; }
      .state { padding: 6px 18px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
      .state small { color: var(--secondary-text-color); }
      .dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
      .btns { display: flex; gap: 8px; padding: 8px 18px 14px; flex-wrap: wrap; }
      .b { flex: 1; min-width: 140px; padding: 10px; border-radius: 10px; font: inherit; cursor: pointer;
           border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: transparent; color: var(--primary-text-color); }
      .b.primary { background: ${CK_ACCENT}; border-color: ${CK_ACCENT}; color: var(--text-primary-color, #fff); font-weight: 600; }
      .b:disabled { opacity: .5; cursor: not-allowed; }
      .hint { padding: 0 18px 12px; color: var(--secondary-text-color); font-size: 15px; }
      .err { padding: 0 18px 12px; color: var(--error-color, #db4437); font-size: 15px; }
      @container (max-width: 380px) {
        .grid { grid-template-columns: 1fr; padding-left: 14px; padding-right: 14px; }
        .head, .state, .btns, .hint, .err { padding-left: 14px; padding-right: 14px; }
      }
      /* Accessibility layer (Apple HIG / WCAG AA): text on filled accent surfaces
         ≥ 4.5:1, labels ≥ 4.5:1 in light and dark themes, text ≥ 11 px, touch
         targets ≥ 44 px, visible keyboard focus, no motion when reduced motion is set. */
      /* Older browsers without color-mix() keep the original colours. */
      @supports (color: color-mix(in srgb, red, blue)) {
        :host {
          --amp-fill: color-mix(in srgb, ${CK_ACCENT} 72%, #000);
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
window.__ampereKeepView(AmpereClockCard.prototype, "_render");

if (!customElements.get("ampere-clock-card")) customElements.define("ampere-clock-card", AmpereClockCard);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "ampere-clock-card")) {
  window.customCards.push({ type: "ampere-clock-card", name: `Ampere ${CK_TEXT[ckLang({ locale: { language: navigator.language } })].title}`,
    description: CK_TEXT[ckLang({ locale: { language: navigator.language } })].pick_desc, preview: false });
}
console.info(`%c AMPERE-CLOCK-CARD %c ${CK_VERSION} `, "color:#fff;background:#03a9f4", "");
