/*
 * SAJ H2 Shift Card – solar charge shifting (midday peak instead of morning)
 * Part of SAJ H2 Storage HEMS. No third-party libraries.
 *
 * Configuration (all optional):
 *   type: custom:saj-shift-card
 *   entity: sensor.<name>_solar_charge_shifting   # otherwise found automatically
 *   title: Solar charge shifting
 */

const SH_VERSION = "1.1.0";
// Theme colours: accent for the brake phase, amber for the PV window.
const SH_ACCENT = "var(--primary-color, #03a9f4)";
const SH_SUN = "var(--warning-color, #ffa600)";
// UI texts per card language; backend texts arrive already translated.
const SH_TEXT = {
  de: {
    confirm: "Ja, zurücksetzen", cancel: "Abbrechen", lastReset: "Zuletzt neu angelernt: {t} ({how})", how_manual: "von Hand", how_auto: "automatisch", relearn: "Lernstand zurücksetzen", confirmQ: "Gelernten Versatz und Verlauf löschen und heute neu entscheiden? Die Einstellungen bleiben.",
    pick_desc: "Verschiebt die Speicherladung an Überschusstagen in die Mittagsspitze",
    title: "Solarverschiebung",
    s_off: "Aus", s_no_data: "Keine Daten", s_waiting_pv: "Wartet auf PV", s_not_today: "Heute nicht",
    s_braking: "Bremst", s_released: "Freigegeben", s_done: "Für heute fertig",
    off: "Aus", auto: "Automatisch",
    dayType: "Tagestyp", release: "Volle Ladung ab", offset: "Lernversatz", brake: "Bremsleistung",
    t_surplus: "Überschuss", t_tight: "Knapp", t_deficit: "Defizit", t_dark: "Dunkelflaute", t_learning: "Lernt",
    s_brake: "Bremsleistung am Morgen", s_latest: "Späteste Freigabe", s_export: "Einspeisegrenze (% PV-Leistung)",
    control: "Am Wechselrichter umsetzen", controlOn: "Ein – Ladeleistungsgrenze wird gesetzt",
    controlOff: "Aus – nur Planung, kein Eingriff", controlLocked: "Schreiben ist in den Optionen gesperrt",
    pv: "PV-Fenster (gelernt)", braked: "gebremst", planned: "geplante Freigabe", actual: "Freigabe", latest: "späteste",
    history: "Letzte Tage", h_day: "Tag", h_shift: "Verschoben", h_rel: "Freigabe", h_full: "Voll um", h_why: "Grund",
    yes: "ja", no: "nein", none: "–",
    hint_off: "Der Speicher lädt wie gewohnt sofort mit Solarstrom.",
    hint_auto: "An Überschusstagen lädt der Speicher morgens gebremst und nimmt die Mittagsspitze auf. Bei knapper Sonne oder Dunkelflaute bleibt alles wie gewohnt.",
    notFound: "Kein Sensor „Solarverschiebung“ gefunden. Bitte Integration ab Version 1.9.0b3 verwenden.",
  },
  en: {
    confirm: "Yes, reset", cancel: "Cancel", lastReset: "Last re-learned: {t} ({how})", how_manual: "manually", how_auto: "automatically", relearn: "Reset learning", confirmQ: "Clear the learned offset and history and decide again today? Settings are kept.",
    pick_desc: "Shift battery charging into the midday peak on surplus days",
    title: "Solar charge shifting",
    s_off: "Off", s_no_data: "No data", s_waiting_pv: "Waiting for PV", s_not_today: "Not today",
    s_braking: "Braking", s_released: "Released", s_done: "Done for today",
    off: "Off", auto: "Automatic",
    dayType: "Day type", release: "Full charge from", offset: "Learned offset", brake: "Brake power",
    t_surplus: "Surplus", t_tight: "Tight", t_deficit: "Deficit", t_dark: "Dark doldrums", t_learning: "Learning",
    s_brake: "Brake power in the morning", s_latest: "Latest release", s_export: "Feed-in limit (% of PV power)",
    control: "Apply on inverter", controlOn: "On – charge power limit is set",
    controlOff: "Off – planning only, no control", controlLocked: "Writing is disabled in the options",
    pv: "PV window (learned)", braked: "braked", planned: "planned release", actual: "release", latest: "latest",
    history: "Recent days", h_day: "Day", h_shift: "Shifted", h_rel: "Release", h_full: "Full at", h_why: "Reason",
    yes: "yes", no: "no", none: "–",
    hint_off: "The battery charges from solar right away as usual.",
    hint_auto: "On surplus days the battery charges slowly in the morning and takes the midday peak. With little sun or dark doldrums nothing changes.",
    notFound: "No “solar charge shifting” sensor found. Use integration 1.9.0b3 or newer.",
  },
  zh: {
    confirm: "确定重置", cancel: "取消", lastReset: "上次重新学习：{t}（{how}）", how_manual: "手动", how_auto: "自动", relearn: "重置学习", confirmQ: "清除学习到的偏移和历史并重新做出今天的决定？设置保持不变。",
    pick_desc: "在盈余日将电池充电延后到中午高峰",
    title: "光伏充电延后",
    s_off: "关闭", s_no_data: "无数据", s_waiting_pv: "等待光伏", s_not_today: "今天不延后",
    s_braking: "限功率中", s_released: "已放开", s_done: "今日已结束",
    off: "关闭", auto: "自动",
    dayType: "日类型", release: "全功率充电起始", offset: "学习偏移", brake: "限制功率",
    t_surplus: "盈余", t_tight: "紧张", t_deficit: "不足", t_dark: "无风无光", t_learning: "学习中",
    s_brake: "上午限制功率", s_latest: "最晚放开", s_export: "馈网上限（光伏功率的 %）",
    control: "在逆变器上执行", controlOn: "开——已设置充电功率上限",
    controlOff: "关——仅计划，不控制", controlLocked: "选项中已禁用写入",
    pv: "光伏时段（学习值）", braked: "限功率", planned: "计划放开", actual: "放开", latest: "最晚",
    history: "最近几天", h_day: "日期", h_shift: "延后", h_rel: "放开", h_full: "充满时间", h_why: "原因",
    yes: "是", no: "否", none: "–",
    hint_off: "电池照常立即用光伏充电。",
    hint_auto: "在盈余日，电池上午慢充，吸收中午高峰。阳光少或无风无光时不做改变。",
    notFound: "未找到“光伏充电延后”传感器。请使用集成 1.9.0b3 或更新版本。",
  },
  ja: {
    confirm: "リセットする", cancel: "キャンセル", lastReset: "最終再学習：{t}（{how}）", how_manual: "手動", how_auto: "自動", relearn: "学習をリセット", confirmQ: "学習したオフセットと履歴を消去し、本日を改めて判断しますか？設定はそのままです。",
    pick_desc: "余剰の日に蓄電池の充電を昼のピークへずらします",
    title: "太陽光充電シフト",
    s_off: "オフ", s_no_data: "データなし", s_waiting_pv: "太陽光を待機中", s_not_today: "本日はなし",
    s_braking: "抑制中", s_released: "解除済み", s_done: "本日は終了",
    off: "オフ", auto: "自動",
    dayType: "日タイプ", release: "最大電力での充電開始", offset: "学習したオフセット", brake: "抑制電力",
    t_surplus: "余剰", t_tight: "ぎりぎり", t_deficit: "不足", t_dark: "暗い凪", t_learning: "学習中",
    s_brake: "午前の抑制電力", s_latest: "最終解除時刻", s_export: "売電上限（太陽光出力の %）",
    control: "インバーターに反映", controlOn: "オン：充電電力上限を設定します",
    controlOff: "オフ：計画のみ、制御しません", controlLocked: "オプションで書き込みが無効です",
    pv: "太陽光の時間帯（学習値）", braked: "抑制", planned: "解除予定", actual: "解除", latest: "最終",
    history: "最近の日", h_day: "日付", h_shift: "シフト", h_rel: "解除", h_full: "満充電時刻", h_why: "理由",
    yes: "はい", no: "いいえ", none: "–",
    hint_off: "蓄電池はいつもどおりすぐに太陽光で充電します。",
    hint_auto: "余剰の日は午前にゆっくり充電し、昼のピークを取り込みます。日照が少ない日や暗い凪は何も変えません。",
    notFound: "「太陽光充電シフト」センサーが見つかりません。統合 1.9.0b3 以降を使用してください。",
  },
  // nl:begin SH_TEXT (generated by tools/build_translations.py)
  "nl": {
    "confirm": "Ja, resetten",
    "cancel": "Annuleren",
    "lastReset": "Laatst opnieuw geleerd: {t} ({how})",
    "how_manual": "handmatig",
    "how_auto": "automatisch",
    "relearn": "Leren resetten",
    "confirmQ": "De geleerde afwijking en geschiedenis wissen en vandaag opnieuw beslissen? Instellingen blijven behouden.",
    "pick_desc": "Het laden van de batterij op dagen met overschot naar de middagpiek verschuiven",
    "title": "Zonne-laadverschuiving",
    "s_off": "Uit",
    "s_no_data": "Geen gegevens",
    "s_waiting_pv": "Wacht op zonnestroom",
    "s_not_today": "Vandaag niet",
    "s_braking": "Afremmen",
    "s_released": "Vrijgegeven",
    "s_done": "Klaar voor vandaag",
    "off": "Uit",
    "auto": "Automatisch",
    "dayType": "Dagtype",
    "release": "Vol laden vanaf",
    "offset": "Geleerde afwijking",
    "brake": "Remvermogen",
    "t_surplus": "Overschot",
    "t_tight": "Krap",
    "t_deficit": "Tekort",
    "t_dark": "Donkere windstilte",
    "t_learning": "Leert",
    "s_brake": "Remvermogen in de ochtend",
    "s_latest": "Laatste vrijgave",
    "s_export": "Terugleveringsgrens (% van het PV-vermogen)",
    "control": "Op omvormer toepassen",
    "controlOn": "Aan – grens laadvermogen is ingesteld",
    "controlOff": "Uit – alleen plannen, geen sturing",
    "controlLocked": "Schrijven is uitgeschakeld in de opties",
    "pv": "PV-venster (geleerd)",
    "braked": "afgeremd",
    "planned": "geplande vrijgave",
    "actual": "vrijgave",
    "latest": "laatste",
    "history": "Afgelopen dagen",
    "h_day": "Dag",
    "h_shift": "Verschoven",
    "h_rel": "Vrijgave",
    "h_full": "Vol om",
    "h_why": "Reden",
    "yes": "ja",
    "no": "nee",
    "none": "–",
    "hint_off": "De batterij laadt zoals gewoonlijk meteen met zonnestroom.",
    "hint_auto": "Op dagen met overschot laadt de batterij 's ochtends langzaam en vangt ze de middagpiek op. Bij weinig zon of donkere windstilte verandert er niets.",
    "notFound": "Geen sensor “Zonne-laadverschuiving” gevonden. Gebruik integratie 1.9.0b3 of nieuwer.",
  },
  // nl:end SH_TEXT
};

// Card language: German, Chinese, Japanese or English (every other language → English).
const SH_LOCALES = { de: "de-DE", en: "en-US", zh: "zh-CN", ja: "ja-JP", nl: "nl-NL" };
// Help button: opens the user guide (served by the integration) at the section of this card.
function shHelp(lang, section) {
  const page = lang === "de" ? "de" : lang === "zh" ? "zh-Hans" : lang === "nl" ? "nl" : "en";
  const label = ({ de: "Hilfe", en: "Help", zh: "帮助", ja: "ヘルプ", nl: "Help" })[lang] || "Help";
  return `<a class="help" href="/ampere_modbus/help/${page}.html#${section}" target="_blank" rel="noopener" aria-label="${label}" title="${label}"><span aria-hidden="true">?</span></a>`;
}

function shLang(hass) {
  const code = String(hass?.locale?.language || hass?.language || "en").toLowerCase();
  if (code.startsWith("de")) return "de";
  if (code.startsWith("zh")) return "zh";
  if (code.startsWith("ja")) return "ja";
  if (code.startsWith("nl")) return "nl";
  return "en";
}
// Colour of the status pill per state (always shown with its text).
const SH_STATUS_COLOR = {
  braking: SH_ACCENT, released: "var(--success-color, #43a047)", not_today: "var(--disabled-text-color, #9e9e9e)",
  waiting_pv: SH_SUN, done: "var(--disabled-text-color, #9e9e9e)", off: "var(--disabled-text-color, #9e9e9e)",
  no_data: "var(--error-color, #db4437)",
};
const shEsc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// Learning progress: one bar per learner (format from learning.py: id, pct, have, need, unit).
const SH_LEARN_TEXT = {
  de: { title: "Lernstand", days: "{h} von {n} Tagen", values: "{h} von {n} Werten", cells: "{h} von {n} Sonnenpositionen", done: "fertig gelernt – lernt laufend weiter",
        day_type: "Tagestyp (Bilanz)", load_profile: "Verbrauchsprofil je Stunde", pv_profile: "PV-Profil je Stunde", daily_load: "Tagesverbrauch (Reserve)",
        shift_offset: "Freigabezeit (Solarverschiebung)", src_open_meteo: "Fehler und Faktor Open-Meteo", src_forecast_solar: "Fehler und Faktor Forecast.Solar",
        src_solcast: "Fehler und Faktor Solcast", plant_kwp: "Wirksame Spitzenleistung", shading: "Verschattungskarte", drift: "Alterung (Drift)", extra_demand: "Mehrbedarf (Kalender)", h: "{h} von {n} Stunden" },
  en: { title: "Learning progress", days: "{h} of {n} days", values: "{h} of {n} values", cells: "{h} of {n} sun positions", done: "fully learned – keeps learning",
        day_type: "Day type (balance)", load_profile: "Hourly consumption profile", pv_profile: "Hourly PV profile", daily_load: "Daily load (reserve)",
        shift_offset: "Release time (solar shift)", src_open_meteo: "Error and factor Open-Meteo", src_forecast_solar: "Error and factor Forecast.Solar",
        src_solcast: "Error and factor Solcast", plant_kwp: "Effective peak power", shading: "Shading map", drift: "Ageing (drift)", extra_demand: "Higher demand (calendar)", h: "{h} of {n} hours" },
  zh: { title: "学习进度", days: "{h} / {n} 天", values: "{h} / {n} 个数值", cells: "{h} / {n} 个太阳位置", done: "已学完——继续学习",
        day_type: "日类型（平衡）", load_profile: "每小时用电曲线", pv_profile: "每小时光伏曲线", daily_load: "日用电量（备用）",
        shift_offset: "放开时间（光伏延后）", src_open_meteo: "Open-Meteo 误差与系数", src_forecast_solar: "Forecast.Solar 误差与系数",
        src_solcast: "Solcast 误差与系数", plant_kwp: "有效峰值功率", shading: "遮挡图", drift: "老化（漂移）", extra_demand: "高用电（日历）", h: "{h} / {n} 小时" },
  ja: { title: "学習の進み具合", days: "{n} 日中 {h} 日", values: "{n} 件中 {h} 件", cells: "{n} 太陽位置中 {h}", done: "学習完了 – 学習は継続",
        day_type: "日タイプ（収支）", load_profile: "時間別の消費プロファイル", pv_profile: "時間別の PV プロファイル", daily_load: "1 日の消費（残量）",
        shift_offset: "解除時刻（太陽光シフト）", src_open_meteo: "Open-Meteo の誤差と係数", src_forecast_solar: "Forecast.Solar の誤差と係数",
        src_solcast: "Solcast の誤差と係数", plant_kwp: "実効ピーク出力", shading: "影マップ", drift: "劣化（ドリフト）", extra_demand: "電力増加（カレンダー）", h: "{n} 時間中 {h} 時間" },
  // nl:begin SH_LEARN_TEXT (generated by tools/build_translations.py)
  "nl": {
    "title": "Leervoortgang",
    "days": "{h} van {n} dagen",
    "values": "{h} van {n} waarden",
    "cells": "{h} van {n} zonnestanden",
    "done": "volledig geleerd – leert verder",
    "day_type": "Dagtype (balans)",
    "load_profile": "Verbruiksprofiel per uur",
    "pv_profile": "PV-profiel per uur",
    "daily_load": "Dagverbruik (reserve)",
    "shift_offset": "Vrijgavetijd (zonneverschuiving)",
    "src_open_meteo": "Fout en factor Open-Meteo",
    "src_forecast_solar": "Fout en factor Forecast.Solar",
    "src_solcast": "Fout en factor Solcast",
    "plant_kwp": "Effectief piekvermogen",
    "shading": "Schaduwkaart",
    "drift": "Veroudering (drift)",
    "extra_demand": "Extra verbruik (agenda)",
    "h": "{h} van {n} uur",
  },
  // nl:end SH_LEARN_TEXT
};
function shLearn(items, lang, esc, num) {
  if (!Array.isArray(items) || !items.length) return "";
  const T = SH_LEARN_TEXT[lang] || SH_LEARN_TEXT.en;
  const fill = (s, v) => Object.entries(v).reduce((a, [k, x]) => a.split(`{${k}}`).join(x), s);
  const rows = items.map((it) => {
    const pct = Math.max(0, Math.min(100, Number(it.pct) || 0));
    const amount = fill(T[it.unit] || T.values, { h: num(it.have, 0), n: num(it.need, 0) });
    return `<li class="lrow"><div class="lhead"><span>${esc(T[it.id] || it.id)}</span><b>${pct} %</b></div>
      <div class="lbar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}" aria-label="${esc(T[it.id] || it.id)}"><i style="width:${pct}%"></i></div>
      <small>${esc(pct >= 100 ? T.done : amount)}</small></li>`;
  }).join("");
  return `<div class="learn"><div class="ltitle">${esc(T.title)}</div><ul class="lrows">${rows}</ul></div>`;
}

class SajShiftCard extends HTMLElement {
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

  /** Card added to the page: create the shadow DOM and watch the width. */
  connectedCallback() {
    if (!this._ro && window.ResizeObserver) {
      this._ro = new ResizeObserver(() => {
        const w = this.clientWidth;
        if (w && Math.abs(w - (this._w || 0)) > 8 && !this._dragging) { this._w = w; this._render(); }
      });
    }
    this._ro?.observe(this);
  }
  /** Card removed: stop observers and timers. */
  disconnectedCallback() { this._ro?.disconnect(); }

  /** Home Assistant pushes a new state object; re-render only if our data changed. */
  set hass(hass) {
    this._hass = hass;
    const st = this._state();
    if (st !== this._last && !this._dragging) { this._last = st; this._render(); }
  }

  /** Card language (de/en/zh/ja) from the viewer's profile. */
  _lang() { return shLang(this._hass); }
  /** Translated UI text for key, with {placeholders} filled in. */
  _t(k, vars) {
    let s = SH_TEXT[this._lang()][k] ?? SH_TEXT.en[k] ?? k;
    if (vars) for (const [a, b] of Object.entries(vars)) s = s.split(`{${a}}`).join(b);
    return s;
  }
  /** Locale for number, date and time formatting. */
  _loc() { return SH_LOCALES[this._lang()]; }
  // Backend texts come in every language; show the viewer's, else the system language.
  _msg(all, fallback) { return (all && all[{ zh: "zh-Hans" }[this._lang()] || this._lang()]) || fallback || ""; }
  /** Clock time (hh:mm) of an ISO timestamp in the card locale. */
  _hm(iso) { return iso ? new Date(iso).toLocaleTimeString(this._loc(), { hour: "2-digit", minute: "2-digit" }) : "–"; }
  /** Number formatted for the card language, optionally with unit; '–' for missing values. */
  _num(v, d = 1, u = "") {
    if (v == null || Number.isNaN(Number(v))) return "–";
    if (u === "h") { const m = Math.round(Number(v) * 60); return new Date(2000, 0, 1, Math.floor(m / 60), m % 60).toLocaleTimeString(this._loc(), { hour: "2-digit", minute: "2-digit" }); }
    const s = Number(v).toLocaleString(this._loc(), { minimumFractionDigits: d, maximumFractionDigits: d });
    return u ? `${s} ${u}` : s;
  }
  /** The sensor state this card shows (configured entity or found by its marker attribute). */
  _state() {
    const states = this._hass?.states || {};
    if (this._config?.entity) return states[this._config.entity];
    if (this._id && states[this._id]) return states[this._id];
    const hit = Object.values(states).find((s) => s.attributes?.ampere_shift === true);
    this._id = hit?.entity_id;
    return hit;
  }
  /** Call a Home Assistant action and show errors in the card. */
  _call(domain, service, data) {
    return this._hass.callService(domain, service, data)
      .then(() => { if (this._err) { this._err = null; this._render(); } })
      .catch((e) => { this._err = e?.message || String(e); this._sent = {}; this._render(); });
  }

  /** Day timeline: learned PV window, brake phase, planned/actual/latest release. */
  _timeline(a) {
    const host = this.clientWidth || 600;
    const W = Math.max(260, Math.round((host >= 700 ? host * 0.6 : host) - 36)), H = 64, L = 8, R = 8, Y = 22, BH = 16;
    const day = new Date(); day.setHours(0, 0, 0, 0);
    const t0 = day.getTime() + 4 * 3600e3, t1 = day.getTime() + 22 * 3600e3;
    const x = (iso) => { const t = typeof iso === "number" ? iso : new Date(iso).getTime(); return L + (W - L - R) * ((Math.min(Math.max(t, t0), t1) - t0) / (t1 - t0)); };
    let svg = `<rect class="track" x="${L}" y="${Y}" width="${W - L - R}" height="${BH}" rx="4"/>`;
    if (a.pv_start && a.pv_end) svg += `<rect class="pvw" x="${x(a.pv_start)}" y="${Y}" width="${x(a.pv_end) - x(a.pv_start)}" height="${BH}" rx="4"/>`;
    if (a.shift_today && a.pv_start) {
      const endB = a.released_at || a.release_at;
      if (endB) svg += `<rect class="brk" x="${x(a.pv_start)}" y="${Y + 3}" width="${Math.max(0, x(endB) - x(a.pv_start))}" height="${BH - 6}" rx="3"/>`;
    }
    const lat = day.getTime() + Number(a.latest_release || 14) * 3600e3;
    svg += `<line class="lat" x1="${x(lat)}" x2="${x(lat)}" y1="${Y - 4}" y2="${Y + BH + 4}"/>`;
    if (a.release_at) svg += `<line class="plan" x1="${x(a.release_at)}" x2="${x(a.release_at)}" y1="${Y - 6}" y2="${Y + BH + 6}"/>`;
    if (a.released_at) svg += `<line class="act" x1="${x(a.released_at)}" x2="${x(a.released_at)}" y1="${Y - 6}" y2="${Y + BH + 6}"/>`;
    svg += `<line class="now" x1="${x(Date.now())}" x2="${x(Date.now())}" y1="${Y - 8}" y2="${Y + BH + 8}"/>`;
    for (let h = 4; h <= 22; h += (W < 500 ? 4 : 2)) {
      svg += `<text class="tick" x="${x(day.getTime() + h * 3600e3)}" y="${H - 4}" text-anchor="middle">${h}</text>`;
    }
    return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">${svg}</svg>
      <div class="legend"><span><i class="sw" style="background:${SH_SUN};opacity:.35"></i>${shEsc(this._t("pv"))}</span>
      <span><i class="sw" style="background:${SH_ACCENT}"></i>${shEsc(this._t("braked"))}</span>
      <span><i class="ln dash"></i>${shEsc(this._t("planned"))}</span><span><i class="ln act"></i>${shEsc(this._t("actual"))}</span>
      <span><i class="ln lat"></i>${shEsc(this._t("latest"))}</span></div>`;
  }

  /** One labelled range slider for a number entity. */
  _slider(key, label, value, min, max, step, unit, d) {
    return `<div class="srow"><div class="slabel"><span>${shEsc(label)}</span><b id="v-${key}">${shEsc(this._num(value, d, unit))}</b></div>
      <input type="range" aria-label="${shEsc(label)}" data-key="${key}" data-unit="${shEsc(unit)}" data-d="${d}" min="${Number(min)}" max="${Number(max)}" step="${Number(step)}" value="${Number(value)}"></div>`;
  }

  /** Build the whole card from the current state. */
  _render() {
    if (!this.shadowRoot || !this._hass) return;
    // Without the status sensor only a hint is shown.
    const st = this._last;
    if (!st) {
      this.shadowRoot.innerHTML = `<ha-card><div class="msg">${shEsc(this._t("notFound"))}</div></ha-card>${this._style()}`;
      return;
    }
    const a = this._a = st.attributes || {};
    const status = st.state;
    const mode = a.mode || "off";
    const locked = !a.write_allowed;
    // Mode buttons (option keys, labels translated).
    const segs = ["off", "auto"].map((m) => `<button class="seg${m === mode ? " on" : ""}" aria-pressed="${m === mode}" data-mode="${m}">${shEsc(this._t(m))}</button>`).join("");
    // Recent days, newest first; the reason column is hidden on narrow cards.
    const hist = (a.history || []).slice().reverse().map((h) => `<tr><td>${shEsc(new Date(h.day + "T12:00").toLocaleDateString(this._loc(), { day: "2-digit", month: "2-digit" }))}</td>
      <td>${shEsc(h.shift ? this._t("yes") : this._t("no"))}</td><td>${shEsc(h.released_at ? this._hm(h.released_at) : this._t("none"))}</td>
      <td>${shEsc(h.full_time || this._t("none"))}</td><td class="why">${shEsc(this._msg(h.release_reason_texts, h.release_reason) || this._msg(h.learning_texts, h.learning))}</td></tr>`).join("");
    // Actual release time if released, else the planned one.
    const relLabel = a.released_at ? this._hm(a.released_at) : a.release_at ? this._hm(a.release_at) : "–";
    // Header, modes, key figures + timeline, settings (auto mode only), history, reset row.
    this.shadowRoot.innerHTML = `
      <ha-card>
        <div class="head"><div class="htop"><span class="tgrp"><span class="title">${shEsc(this._config.title || this._t("title"))}</span>${shHelp(this._lang(), "s4-2")}</span>
          <span class="pill" style="--pc:${SH_STATUS_COLOR[status] || SH_ACCENT}">${shEsc(this._t("s_" + status))}</span></div>
          <div class="hmsg">${shEsc(this._msg(a.messages, a.message))}</div></div>
        <div class="segs" role="group" aria-label="${shEsc(this._t("title"))}">${segs}</div>
        <div class="layout">
          <div class="col">
            <div class="kpis">
              <div class="kpi"><span>${shEsc(this._t("dayType"))}</span><b>${shEsc(this._t("t_" + (a.day_type || "learning")))}</b></div>
              <div class="kpi"><span>${shEsc(this._t("release"))}</span><b>${shEsc(a.shift_today ? relLabel : "–")}</b></div>
              <div class="kpi"><span>${shEsc(this._t("offset"))}</span><b>${shEsc((a.offset_min > 0 ? "+" : "") + (a.offset_min ?? 0))}</b><small>min</small></div>
              <div class="kpi"><span>${shEsc(this._t("brake"))}</span><b>${shEsc(this._num(a.brake_kw, 1))}</b><small>kW</small></div>
            </div>
            <div class="tl grp">${this._timeline(a)}</div>
          </div>
          <div class="col side">
            <div class="hint grp">${shEsc(this._t("hint_" + mode))}</div>
            ${mode === "auto" ? `<div class="grp">` + this._slider("brake_kw", this._t("s_brake"), a.brake_kw, 0.2, 6, 0.1, "kW", 1)
              + this._slider("latest_release", this._t("s_latest"), a.latest_release, 11, 16, 0.5, "h", 1)
              + this._slider("export_limit_pct", this._t("s_export"), a.export_limit_pct, 30, 100, 5, "%", 0) + `</div>` : ""}
            ${mode === "auto" ? `<div class="grp"><label class="ctrl${locked ? " locked" : ""}"><span class="ctext"><b>${shEsc(this._t("control"))}</b>
              <small>${shEsc(locked ? this._t("controlLocked") : a.active ? this._t("controlOn") : this._t("controlOff"))}</small></span>
              <input type="checkbox" class="toggle" ${a.active ? "checked" : ""} ${locked ? "disabled" : ""}></label></div>` : ""}
            ${this._err || a.error ? `<div class="err">${shEsc(this._err || this._msg(a.errors, a.error))}</div>` : ""}
          </div>
        </div>
        ${hist ? `<div class="hist"><div class="htitle">${shEsc(this._t("history"))}</div><table>
          <tr><th>${shEsc(this._t("h_day"))}</th><th>${shEsc(this._t("h_shift"))}</th><th>${shEsc(this._t("h_rel"))}</th><th>${shEsc(this._t("h_full"))}</th><th class="why">${shEsc(this._t("h_why"))}</th></tr>${hist}</table></div>` : ""}
        ${shLearn(a.learning, this._lang(), shEsc, (v, d) => this._num(v, d))}
        ${this._resetRow(a.entities?.reset, a.reset_info)}
      </ha-card>${this._style()}`;
    this._bind();
    this._bindReset(a.entities?.reset);
  }

  /** Reset row: last re-learn info and a button; destructive, so it asks with confirm/cancel. */
  _resetRow(entityId, info) {
    if (!entityId) return "";
    const when = info?.at ? new Date(info.at).toLocaleString(this._loc(), { dateStyle: "short", timeStyle: "short" }) : "";
    const last = when ? this._t("lastReset", { t: when, how: this._t(info.how === "auto" ? "how_auto" : "how_manual") }) : "";
    const body = this._confirm
      ? `<span class="rq">${shEsc(this._t("confirmQ"))}</span>
         <span class="rbtns"><button class="rb" data-r="cancel">${shEsc(this._t("cancel"))}</button>
         <button class="rb warn" data-r="go">${shEsc(this._t("confirm"))}</button></span>`
      : `<span class="rinfo">${shEsc(last)}</span><button class="rb" data-r="ask">${shEsc(this._t("relearn"))}</button>`;
    return `<div class="reset">${body}</div>`;
  }

  /** Handle the reset row: ask → confirm (press the button entity) or cancel. */
  _bindReset(entityId) {
    this.shadowRoot.querySelectorAll(".rb").forEach((b) => b.addEventListener("click", () => {
      const step = b.dataset.r;
      this._confirm = step === "ask";
      if (step === "go" && entityId) {
        this._hass.callService("button", "press", { entity_id: entityId }).catch((e) => { this._err = e?.message || String(e); this._render(); });
      }
      this._render();
    }));
  }


  /** Attach event handlers after rendering. */
  _bind() {
    const r = this.shadowRoot, ids = this._a?.entities || {};
    r.querySelectorAll(".seg").forEach((b) => b.addEventListener("click", () => {
      if (ids.mode) { this._err = null; this._call("select", "select_option", { entity_id: ids.mode, option: b.dataset.mode }); }
    }));
    r.querySelectorAll('input[type="range"]').forEach((el) => {
      const key = el.dataset.key;
      const send = () => {
        this._dragging = false;
        if (!ids[key]) return;
        // Send each value once (change, pointer up and blur can all end the same drag).
        const v = Number(el.value), now = Date.now(), last = (this._sent ||= {})[key];
        if (last && last.v === v && now - last.t < 3000) return;
        this._sent[key] = { v, t: now };
        this._call("number", "set_value", { entity_id: ids[key], value: v });
      };
      el.addEventListener("input", () => { this._dragging = true; const v = r.getElementById(`v-${key}`); if (v) v.textContent = this._num(el.value, Number(el.dataset.d), el.dataset.unit); });
      el.addEventListener("change", send);
      el.addEventListener("blur", () => { if (this._dragging) send(); });
      // Dragged back to the start value: no change event – end the drag anyway so updates show again.
      el.addEventListener("pointerup", () => setTimeout(() => { if (this._dragging) { this._dragging = false; this._render(); } }, 300));
    });
    const tg = r.querySelector(".toggle");
    if (tg) tg.addEventListener("change", () => { if (ids.active) this._call("switch", tg.checked ? "turn_on" : "turn_off", { entity_id: ids.active }); });
  }

  /** CSS of the card (theme variables, container queries, accessibility layer). */
  _style() {
    return `<style>
      /* HIG: related content forms a group; groups are divided by a hairline and spacing. */
      .grp { border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); margin-top: 14px; padding-top: 14px; }
      .grp > :first-child { margin-top: 0; }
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
      .learn { padding: 14px 18px 12px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
      .ltitle { font-weight: 600; margin-bottom: 6px; }
      ul.lrows { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); }
      .lhead { display: flex; justify-content: space-between; gap: 8px; font-size: 15px; }
      .lbar { height: 6px; border-radius: 3px; background: var(--divider-color, rgba(127,127,127,.25)); overflow: hidden; margin: 3px 0 2px; }
      .lbar i { display: block; height: 100%; background: ${SH_ACCENT}; border-radius: 3px; }
      .lrow small { color: var(--secondary-text-color); font-size: 13px; }
      ha-card { overflow: hidden; display: block; }
      .msg { padding: 16px; color: var(--secondary-text-color); }
      .head { background: ${SH_ACCENT}; color: var(--text-primary-color, #fff); padding: 14px 18px 12px; }
      .htop { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
      .title { font-size: 20px; font-weight: 600; }
      .pill { background: rgba(255,255,255,.92); color: var(--pc); font-weight: 700; padding: 3px 10px; border-radius: 999px; white-space: nowrap; }
      .hmsg { margin-top: 6px; line-height: 1.35; opacity: .95; }
      .segs { display: flex; gap: 6px; padding: 12px 18px 4px; max-width: 360px; }
      .seg { flex: 1; border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: transparent; color: var(--primary-text-color);
             padding: 8px 6px; border-radius: 10px; font: inherit; cursor: pointer; }
      .seg.on { background: ${SH_ACCENT}; border-color: ${SH_ACCENT}; color: var(--text-primary-color, #fff); font-weight: 600; }
      .layout { display: block; } .col { min-width: 0; padding: 8px 18px; }
      .kpis { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
      .kpi { background: var(--secondary-background-color, rgba(127,127,127,.08)); border-radius: 10px; padding: 8px 10px; }
      .kpi span { display: block; color: var(--secondary-text-color); font-size: 13px; }
      .kpi b { font-size: 22px; } .kpi small { color: var(--secondary-text-color); margin-left: 3px; }
      .tl { margin-top: 10px; } .tl svg { width: 100%; height: auto; display: block; }
      .track { fill: var(--secondary-background-color, rgba(127,127,127,.12)); }
      .pvw { fill: ${SH_SUN}; opacity: .35; } .brk { fill: ${SH_ACCENT}; }
      .plan { stroke: var(--primary-text-color); stroke-width: 1.5; stroke-dasharray: 3 3; }
      .act { stroke: var(--success-color, #43a047); stroke-width: 2.5; }
      .lat { stroke: var(--error-color, #db4437); stroke-width: 1.2; opacity: .8; }
      .now { stroke: var(--primary-text-color); stroke-width: 1; opacity: .6; }
      .tick { fill: var(--secondary-text-color); font-size: 13px; }
      .legend { display: flex; gap: 12px; flex-wrap: wrap; font-size: 13px; color: var(--secondary-text-color); margin-top: 2px; }
      .sw { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }
      .ln { display: inline-block; width: 12px; height: 0; border-top: 2px solid var(--primary-text-color); margin-right: 5px; vertical-align: 3px; }
      .ln.dash { border-top-style: dashed; } .ln.act { border-color: var(--success-color, #43a047); } .ln.lat { border-color: var(--error-color, #db4437); }
      .hint { color: var(--secondary-text-color); font-size: 15px; line-height: 1.35; margin-bottom: 6px; }
      .srow { padding: 6px 0; } .slabel { display: flex; justify-content: space-between; gap: 10px; font-size: 16px; }
      input[type="range"] { width: 100%; accent-color: ${SH_ACCENT}; margin: 6px 0 0; }
      .ctrl { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 10px; padding: 10px 12px;
              border-radius: 10px; border: 1px solid var(--divider-color, rgba(127,127,127,.3)); cursor: pointer; }
      .ctrl.locked { opacity: .6; cursor: not-allowed; } .ctext small { display: block; color: var(--secondary-text-color); margin-top: 2px; }
      .toggle { appearance: none; width: 40px; height: 22px; border-radius: 11px; background: var(--disabled-text-color, #bbb); position: relative; flex: 0 0 auto; }
      .toggle::after { content: ""; position: absolute; top: 3px; left: 3px; width: 16px; height: 16px; border-radius: 50%; background: #fff; transition: left .2s; }
      .toggle:checked { background: ${SH_ACCENT}; } .toggle:checked::after { left: 21px; }
      .err { margin-top: 10px; color: var(--error-color, #db4437); font-size: 15px; }
      .hist { padding: 6px 18px 14px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
      .htitle { font-weight: 600; margin: 6px 0; }
      table { width: 100%; border-collapse: collapse; font-size: 15px; }
      th { text-align: left; color: var(--secondary-text-color); font-weight: 500; padding: 4px 6px 4px 0; }
      td { padding: 4px 6px 4px 0; border-top: 1px solid var(--divider-color, rgba(127,127,127,.15)); }
      @container (min-width: 700px) {
        .layout { display: grid; grid-template-columns: 3fr 2fr; }
        .col.side { border-left: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
        .kpis { grid-template-columns: repeat(4, 1fr); }
      }
      @container (max-width: 420px) { .why { display: none; } .head, .segs, .col, .hist { padding-left: 14px; padding-right: 14px; } }
      .reset { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
               padding: 10px 18px 14px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
      .rinfo, .rq { color: var(--secondary-text-color); font-size: 15px; flex: 1 1 200px; }
      .rbtns { display: flex; gap: 8px; }
      .rb { min-height: 44px; padding: 8px 14px; border-radius: 10px; font: inherit; cursor: pointer; background: transparent;
            color: var(--primary-text-color); border: 1px solid var(--divider-color, rgba(127,127,127,.3)); }
      .rb.warn { border-color: var(--error-color, #db4437); color: var(--error-color, #db4437); font-weight: 600; }
      .rb.warn { color: color-mix(in srgb, var(--error-color, #db4437) 70%, var(--primary-text-color, #212121)); }
      .rb:focus-visible { outline: 2px solid var(--primary-color, #03a9f4); outline-offset: 2px; }
      /* Accessibility layer (Apple HIG / WCAG AA): text on filled accent surfaces
         ≥ 4.5:1, labels ≥ 4.5:1 in light and dark themes, text ≥ 11 px, touch
         targets ≥ 44 px, visible keyboard focus, no motion when reduced motion is set. */
      /* Older browsers without color-mix() keep the original colours. */
      @supports (color: color-mix(in srgb, red, blue)) {
        :host {
          --amp-fill: color-mix(in srgb, ${SH_ACCENT} 72%, #000);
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
window.__sajKeepView(SajShiftCard.prototype, "_render");

if (!customElements.get("saj-shift-card")) customElements.define("saj-shift-card", SajShiftCard);
// Old name up to 3.8.0: dashboards that still use custom:ampere-shift-card keep working.
if (!customElements.get("ampere-shift-card")) customElements.define("ampere-shift-card", class extends SajShiftCard {});

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "saj-shift-card")) {
  window.customCards.push({ type: "saj-shift-card", name: `SAJ H2 ${SH_TEXT[shLang({ locale: { language: navigator.language } })].title}`,
    description: SH_TEXT[shLang({ locale: { language: navigator.language } })].pick_desc, preview: false });
}
console.info(`%c SAJ-SHIFT-CARD %c ${SH_VERSION} `, "color:#fff;background:#03a9f4", "");
