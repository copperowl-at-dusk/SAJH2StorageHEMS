/*
 * SAJ H2 Balance Card – daily balance learning model (night need and solar surplus)
 * Part of SAJ H2 Storage HEMS. No third-party libraries.
 *
 * Configuration (all optional):
 *   type: custom:saj-balance-card
 *   entity: sensor.<name>_daily_balance   # otherwise found automatically
 *   title: Daily balance
 *   days: 21                              # days shown (max. 28)
 */

const BL_VERSION = "1.4.0";
// Theme colours (Home Assistant default: light blue primary, amber warning).
const BL_ACCENT = "var(--primary-color, #03a9f4)";
const BL_SUN = "var(--warning-color, #ffa600)";
// UI texts per card language; backend texts arrive already translated.
const BL_TEXT = {
  de: {
    sh_title: "Schattenbilanz Speicher (nur zur Information)", sh_share: "Netzanteil im Speicher", sh_content: "Inhalt: {g} kWh aus dem Netz · {p} kWh aus PV", sh_today: "Heute", sh_month: "Monat", sh_year: "Jahr", sh_g2b: "aus dem Netz geladen", sh_p2b: "aus PV geladen", sh_hg: "Haus aus Netzanteil", sh_hp: "Haus aus PV-Anteil", sh_p2g: "PV ins Netz eingespeist", sh_b2g: "Speicher ins Netz", sh_tol: "davon in der Toleranz", sh_tolok: "Speicher ins Netz innerhalb der Toleranz ✓ (je Abfrage bis {w} W, je Tag bis {k} kWh oder {p} % der Entladung)", sh_tolwarn: "Achtung: an {n} Tag(en) mehr als {k} kWh und {p} % der Entladung aus dem Speicher ins Netz – zuletzt {d}. Bitte prüfen.", sh_events: "Heute {n}× kurz aus dem Speicher ins Netz, längste Dauer {s} s", sh_ok: "Speicher hat nicht ins Netz eingespeist ✓", sh_warn: "Achtung: {v} kWh aus dem Speicher ins Netz – bitte prüfen", sh_flat: "Einspeisung dieses Jahr {e} kWh = {p} % von {l} kWh (Pauschalgrenze 500 kWh/kWp – gilt nur in der Direktvermarktung)", sh_note: "Gerechnet aus den Messwerten des Wechselrichters bei jeder Abfrage (nur gleichzeitige Flüsse; Netzbezug zuerst der Speicherladung zugeordnet), nicht für die Abrechnung.",
    confirm: "Ja, zurücksetzen", cancel: "Abbrechen", lastReset: "Zuletzt neu angelernt: {t} ({how})", how_manual: "von Hand", how_auto: "automatisch", relearn: "Neu anlernen", confirmQ: "Alle gelernten Tage verwerfen und die Statistik neu auswerten?",
    pick_desc: "Lernt Nachtbedarf und Solarüberschuss der letzten Tage",
    title: "Tagesbilanz",
    t_surplus: "Überschuss", t_tight: "Knapp", t_deficit: "Defizit", t_dark: "Dunkelflaute", t_learning: "Lernt",
    m_surplus: "Der Solarüberschuss reicht {r}× für Abend und Nacht – der Speicher könnte später am Tag laden.",
    m_tight: "Der Solarüberschuss deckt Abend und Nacht gerade so ({r}×) – Laden nicht verschieben.",
    m_deficit: "Der Solarüberschuss deckt nur {p} % von Abend und Nacht – hier hilft die Netzladung.",
    m_dark: "Kaum Solarüberschuss – Dunkelflaute. Netzladung und Reserve sind gefragt.",
    m_learning: "Das Lernmodell sammelt noch Tage (mindestens 3).",
    night: "Nachtbedarf Ø", surplus: "Solarüberschuss Ø", ratio: "Verhältnis", full: "Speicher voll Ø",
    perDay: "je Tag", never: "nie", chartN: "Nachtbedarf", chartS: "Solarüberschuss",
    fullRow: "Speicher voll um", learned: "{n} Tage gelernt", source: "Langzeitstatistik (stündlich)", updated: "Stand",
    away: "abwesend", awayKpi: "Abwesend Ø", awayDays: "{n} Tage", awayNow: "Jetzt abwesend",
    notFound: "Kein Sensor „Tagesbilanz“ gefunden. Bitte Integration ab Version 1.9.0b1 verwenden.",
    night_info: "{h} h Nacht, {kw} kW im Mittel",
  },
  en: {
    sh_title: "Battery shadow balance (information only)", sh_share: "Grid share in the battery", sh_content: "Content: {g} kWh from the grid · {p} kWh from PV", sh_today: "Today", sh_month: "Month", sh_year: "Year", sh_g2b: "charged from the grid", sh_p2b: "charged from PV", sh_hg: "house from grid share", sh_hp: "house from PV share", sh_p2g: "PV fed into the grid", sh_b2g: "battery into the grid", sh_tol: "of which within tolerance", sh_tolok: "Battery to grid within tolerance ✓ (per poll up to {w} W, per day up to {k} kWh or {p} % of the discharge)", sh_tolwarn: "Attention: on {n} day(s) more than {k} kWh and {p} % of the discharge went from the battery into the grid – last {d}. Please check.", sh_events: "Today {n}× briefly from the battery into the grid, longest {s} s", sh_ok: "The battery did not feed the grid ✓", sh_warn: "Attention: {v} kWh from the battery into the grid – please check", sh_flat: "Feed-in this year {e} kWh = {p} % of {l} kWh (flat-rate limit 500 kWh/kWp – applies only in direct marketing)", sh_note: "Calculated from the inverter's measurements at every poll (only simultaneous flows; grid import assigned to battery charging first), not for billing.",
    confirm: "Yes, reset", cancel: "Cancel", lastReset: "Last re-learned: {t} ({how})", how_manual: "manually", how_auto: "automatically", relearn: "Re-learn", confirmQ: "Discard all learned days and evaluate the statistics again?",
    pick_desc: "Learn the night need and solar surplus of recent days",
    title: "Daily balance",
    t_surplus: "Surplus", t_tight: "Tight", t_deficit: "Deficit", t_dark: "Dark doldrums", t_learning: "Learning",
    m_surplus: "Solar surplus covers evening and night {r}× – the battery could charge later in the day.",
    m_tight: "Solar surplus just covers evening and night ({r}×) – do not delay charging.",
    m_deficit: "Solar surplus covers only {p} % of evening and night – grid charging helps here.",
    m_dark: "Hardly any solar surplus – dark doldrums. Grid charging and reserve matter.",
    m_learning: "The model is still collecting days (at least 3).",
    night: "Night need avg.", surplus: "Solar surplus avg.", ratio: "Ratio", full: "Battery full avg.",
    perDay: "per day", never: "never", chartN: "Night need", chartS: "Solar surplus",
    fullRow: "Battery full at", learned: "{n} days learned", source: "Long-term statistics (hourly)", updated: "Updated",
    away: "away", awayKpi: "Away avg.", awayDays: "{n} days", awayNow: "Away now",
    notFound: "No “daily balance” sensor found. Use integration 1.9.0b1 or newer.",
    night_info: "{h} h night, {kw} kW on average",
  },
  zh: {
    sh_title: "电池影子平衡（仅供参考）", sh_share: "电池中电网电量占比", sh_content: "储存：电网 {g} kWh · 光伏 {p} kWh", sh_today: "今天", sh_month: "本月", sh_year: "今年", sh_g2b: "电网充电", sh_p2b: "光伏充电", sh_hg: "以电网部分供给家庭", sh_hp: "以光伏部分供给家庭", sh_p2g: "光伏馈网", sh_b2g: "电池馈网", sh_tol: "其中在容差内", sh_tolok: "电池馈网在容差范围内 ✓（每次读取不超过 {w} W，每天不超过 {k} kWh 或放电量的 {p} %）", sh_tolwarn: "注意：有 {n} 天电池馈网超过 {k} kWh 且超过放电量的 {p} %——最近一次 {d}。请检查。", sh_events: "今天电池短暂馈网 {n} 次，最长 {s} 秒", sh_ok: "电池未向电网馈电 ✓", sh_warn: "注意：电池向电网馈电 {v} kWh——请检查", sh_flat: "今年馈网 {e} kWh = {l} kWh 的 {p} %（统一上限 500 kWh/kWp——仅适用于直接销售）", sh_note: "依据逆变器每次读取的测量值计算（只对应同时发生的电量流；电网取电优先计入电池充电），不用于结算。",
    confirm: "确定重置", cancel: "取消", lastReset: "上次重新学习：{t}（{how}）", how_manual: "手动", how_auto: "自动", relearn: "重新学习", confirmQ: "放弃所有已学习的天数并重新分析统计数据？",
    pick_desc: "学习最近几天的夜间需求和光伏余电",
    title: "日能量平衡",
    t_surplus: "盈余", t_tight: "紧张", t_deficit: "不足", t_dark: "无风无光", t_learning: "学习中",
    m_surplus: "光伏余电足以覆盖傍晚和夜间用电的 {r} 倍——电池可以晚些再充。",
    m_tight: "光伏余电刚好覆盖傍晚和夜间（{r} 倍）——不要推迟充电。",
    m_deficit: "光伏余电只覆盖傍晚和夜间的 {p}%——电网充电在此有帮助。",
    m_dark: "几乎没有光伏余电——无风无光。电网充电和储备很重要。",
    m_learning: "模型仍在收集数据（至少 3 天）。",
    night: "平均夜间需求", surplus: "平均光伏余电", ratio: "比率", full: "平均充满时间",
    perDay: "每天", never: "从未", chartN: "夜间需求", chartS: "光伏余电",
    fullRow: "充满时间", learned: "已学习 {n} 天", source: "长期统计（每小时）", updated: "更新于",
    away: "外出", awayKpi: "平均外出", awayDays: "{n} 天", awayNow: "当前外出",
    notFound: "未找到“日能量平衡”传感器。请使用集成 1.9.0b1 或更新版本。",
    night_info: "夜间 {h} 小时，平均 {kw} kW",
  },
  ja: {
    sh_title: "蓄電池のシャドー収支（参考情報）", sh_share: "蓄電池の系統電力比率", sh_content: "内訳：系統 {g} kWh · 太陽光 {p} kWh", sh_today: "今日", sh_month: "今月", sh_year: "今年", sh_g2b: "系統から充電", sh_p2b: "太陽光から充電", sh_hg: "系統分で家庭へ供給", sh_hp: "太陽光分で家庭へ供給", sh_p2g: "太陽光から系統へ", sh_b2g: "蓄電池から系統へ", sh_tol: "うち許容範囲内", sh_tolok: "蓄電池から系統へは許容範囲内 ✓（読み取りごと {w} W まで、1 日 {k} kWh または放電量の {p} % まで）", sh_tolwarn: "注意：{n} 日で蓄電池から系統へ {k} kWh と放電量の {p} % を超えました――最後は {d}。確認してください。", sh_events: "今日は蓄電池から系統へ短時間 {n} 回、最長 {s} 秒", sh_ok: "蓄電池は系統へ放電していません ✓", sh_warn: "注意：蓄電池から系統へ {v} kWh――確認してください", sh_flat: "今年の売電 {e} kWh ＝ {l} kWh の {p} %（定額上限 500 kWh/kWp――直接販売のみ適用）", sh_note: "インバーターの読み取りごとの計測値から計算（同時の電力の流れのみ、系統購入を優先して充電に割当て）。精算には使用しません。",
    confirm: "リセットする", cancel: "キャンセル", lastReset: "最終再学習：{t}（{how}）", how_manual: "手動", how_auto: "自動", relearn: "再学習", confirmQ: "学習済みの日をすべて破棄し、統計を再評価しますか？",
    pick_desc: "最近の夜間の必要量と太陽光の余剰を学習します",
    title: "1 日の電力収支",
    t_surplus: "余剰", t_tight: "ぎりぎり", t_deficit: "不足", t_dark: "暗い凪", t_learning: "学習中",
    m_surplus: "太陽光の余剰で夕方と夜を {r} 倍まかなえます。蓄電池の充電は後回しにできます。",
    m_tight: "太陽光の余剰で夕方と夜をちょうどまかなえます（{r} 倍）。充電を遅らせないでください。",
    m_deficit: "太陽光の余剰では夕方と夜の {p}% しかまかなえません。系統充電が役立ちます。",
    m_dark: "太陽光の余剰がほとんどありません（暗い凪）。系統充電と予備が重要です。",
    m_learning: "モデルはまだデータを集めています（最低 3 日）。",
    night: "夜間の必要量（平均）", surplus: "太陽光の余剰（平均）", ratio: "比率", full: "満充電時刻（平均）",
    perDay: "1 日あたり", never: "なし", chartN: "夜間の必要量", chartS: "太陽光の余剰",
    fullRow: "満充電の時刻", learned: "{n} 日分を学習", source: "長期統計（1 時間ごと）", updated: "更新",
    away: "不在", awayKpi: "不在時（平均）", awayDays: "{n} 日", awayNow: "現在不在",
    notFound: "「1 日の電力収支」センサーが見つかりません。統合 1.9.0b1 以降を使用してください。",
    night_info: "夜間 {h} 時間、平均 {kw} kW",
  },
  // nl:begin BL_TEXT (generated by tools/build_translations.py)
  "nl": {
    "sh_title": "Schaduwbalans batterij (alleen ter informatie)",
    "sh_share": "Netaandeel in de batterij",
    "sh_content": "Inhoud: {g} kWh uit het net · {p} kWh uit zonnestroom",
    "sh_today": "Vandaag",
    "sh_month": "Maand",
    "sh_year": "Jaar",
    "sh_g2b": "geladen uit het net",
    "sh_p2b": "geladen met zonnestroom",
    "sh_hg": "huis uit netaandeel",
    "sh_hp": "huis uit zonne-aandeel",
    "sh_p2g": "zonnestroom teruggeleverd aan het net",
    "sh_b2g": "batterij naar het net",
    "sh_tol": "waarvan binnen de tolerantie",
    "sh_tolok": "Batterij naar het net binnen de tolerantie ✓ (per uitlezing tot {w} W, per dag tot {k} kWh of {p} % van de ontlading)",
    "sh_tolwarn": "Let op: op {n} dag(en) ging meer dan {k} kWh en {p} % van de ontlading van de batterij naar het net – laatst {d}. Controleer dit.",
    "sh_events": "Vandaag {n}× kort van de batterij naar het net, langste {s} s",
    "sh_ok": "De batterij heeft niet aan het net teruggeleverd ✓",
    "sh_warn": "Let op: {v} kWh van de batterij naar het net – controleer dit",
    "sh_flat": "Teruglevering dit jaar {e} kWh = {p} % van {l} kWh (forfaitaire grens 500 kWh/kWp – geldt alleen bij directe verkoop)",
    "sh_note": "Berekend uit de meetwaarden van de omvormer bij elke uitlezing (alleen gelijktijdige stromen; afname uit het net eerst toegerekend aan het laden van de batterij), niet voor de afrekening.",
    "confirm": "Ja, resetten",
    "cancel": "Annuleren",
    "lastReset": "Laatst opnieuw geleerd: {t} ({how})",
    "how_manual": "handmatig",
    "how_auto": "automatisch",
    "relearn": "Opnieuw leren",
    "confirmQ": "Alle geleerde dagen verwerpen en de statistieken opnieuw evalueren?",
    "pick_desc": "Nachtverbruik en zonne-overschot van de afgelopen dagen leren",
    "title": "Dagbalans",
    "t_surplus": "Overschot",
    "t_tight": "Krap",
    "t_deficit": "Tekort",
    "t_dark": "Donkere windstilte",
    "t_learning": "Leert",
    "m_surplus": "Het zonne-overschot dekt avond en nacht {r}× – de batterij kan later op de dag laden.",
    "m_tight": "Het zonne-overschot dekt avond en nacht net ({r}×) – het laden niet uitstellen.",
    "m_deficit": "Het zonne-overschot dekt maar {p} % van avond en nacht – laden uit het net helpt hier.",
    "m_dark": "Nauwelijks zonne-overschot – donkere windstilte. Laden uit het net en reserve zijn belangrijk.",
    "m_learning": "Het model verzamelt nog dagen (minstens 3).",
    "night": "Gem. nachtverbruik",
    "surplus": "Gem. zonne-overschot",
    "ratio": "Verhouding",
    "full": "Batterij vol (gem.)",
    "perDay": "per dag",
    "never": "nooit",
    "chartN": "Nachtverbruik",
    "chartS": "Zonne-overschot",
    "fullRow": "Batterij vol om",
    "learned": "{n} dagen geleerd",
    "source": "Langetermijnstatistieken (per uur)",
    "updated": "Bijgewerkt",
    "away": "afwezig",
    "awayKpi": "Gem. bij afwezigheid",
    "awayDays": "{n} dagen",
    "awayNow": "Nu afwezig",
    "notFound": "Geen sensor “Dagbalans” gevonden. Gebruik integratie 1.9.0b1 of nieuwer.",
    "night_info": "{h} u nacht, gemiddeld {kw} kW",
  },
  // nl:end BL_TEXT
};

// Card language: German, Chinese, Japanese or English (every other language → English).
const BL_LOCALES = { de: "de-DE", en: "en-US", zh: "zh-CN", ja: "ja-JP", nl: "nl-NL" };
// Help button: opens the user guide (served by the integration) at the section of this card.
function blHelp(lang, section) {
  const page = lang === "de" ? "de" : lang === "zh" ? "zh-Hans" : lang === "nl" ? "nl" : "en";
  const label = ({ de: "Hilfe", en: "Help", zh: "帮助", ja: "ヘルプ", nl: "Help" })[lang] || "Help";
  return `<a class="help" href="/ampere_modbus/help/${page}.html#${section}" target="_blank" rel="noopener" aria-label="${label}" title="${label}"><span aria-hidden="true">?</span></a>`;
}

function blLang(hass) {
  const code = String(hass?.locale?.language || hass?.language || "en").toLowerCase();
  if (code.startsWith("de")) return "de";
  if (code.startsWith("zh")) return "zh";
  if (code.startsWith("ja")) return "ja";
  if (code.startsWith("nl")) return "nl";
  return "en";
}
// Colour per day type (always shown together with its text).
const BL_TYPE_COLOR = {
  surplus: "var(--success-color, #43a047)", tight: "var(--warning-color, #ffa600)",
  deficit: "var(--error-color, #db4437)", dark: "var(--purple-color, #926bc7)", learning: "var(--disabled-text-color, #9e9e9e)",
};
const blEsc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// Learning progress: one bar per learner (format from learning.py: id, pct, have, need, unit).
const BL_LEARN_TEXT = {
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
  // nl:begin BL_LEARN_TEXT (generated by tools/build_translations.py)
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
  // nl:end BL_LEARN_TEXT
};
function blLearn(items, lang, esc, num) {
  if (!Array.isArray(items) || !items.length) return "";
  const T = BL_LEARN_TEXT[lang] || BL_LEARN_TEXT.en;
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

class SajBalanceCard extends HTMLElement {
  /** Default configuration for the card picker (everything is found automatically). */
  static getStubConfig() { return {}; }
  /** Store the YAML configuration of the card. */
  setConfig(config) {
    this._config = { days: 21, ...(config || {}) };
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }
  /** Approximate height in rows for the masonry dashboard. */
  getCardSize() { return 7; }
  /** Size hints for the sections dashboard. */
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

  /** Card added to the page: create the shadow DOM and watch the width. */
  connectedCallback() {
    if (!this._ro && window.ResizeObserver) {
      this._ro = new ResizeObserver(() => {
        const w = this.clientWidth;
        if (w && Math.abs(w - (this._w || 0)) > 8) { this._w = w; this._render(); }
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
    const sh = this._shadow();
    if (st !== this._last || sh !== this._lastShadow) { this._last = st; this._lastShadow = sh; this._render(); }
  }

  /** Card language (de/en/zh/ja) from the viewer's profile. */
  _lang() { return blLang(this._hass); }
  /** Locale for number, date and time formatting. */
  _loc() { return BL_LOCALES[this._lang()]; }
  // Backend texts come in every language; show the viewer's, else the system language.
  _msg(all, fallback) { return (all && all[{ zh: "zh-Hans" }[this._lang()] || this._lang()]) || fallback || ""; }
  /** Translated UI text for key, with {placeholders} filled in. */
  _t(k, vars) {
    let s = BL_TEXT[this._lang()][k] ?? BL_TEXT.en[k] ?? k;
    if (vars) for (const [a, b] of Object.entries(vars)) s = s.split(`{${a}}`).join(b);
    return s;
  }
  /** Number formatted for the card language, optionally with unit; '–' for missing values. */
  _num(v, d = 1, unit = "") {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "–";
    const s = Number(v).toLocaleString(this._loc(), { minimumFractionDigits: d, maximumFractionDigits: d });
    return unit ? `${s} ${unit}` : s;
  }
  /** The sensor state this card shows (configured entity or found by its marker attribute). */
  _state() {
    const states = this._hass?.states || {};
    if (this._config?.entity) return states[this._config.entity];
    if (this._id && states[this._id]) return states[this._id];
    const hit = Object.values(states).find((s) => s.attributes?.ampere_balance === true);
    this._id = hit?.entity_id;
    return hit;
  }

  /** Shadow-balance sensor (found by its marker attribute), if the integration provides it. */
  _shadow() {
    const states = this._hass?.states || {};
    if (this._shId && states[this._shId]) return states[this._shId];
    const hit = Object.values(states).find((s) => s.attributes?.ampere_shadow === true);
    this._shId = hit?.entity_id;
    return hit;
  }

  /** Shadow balance: grid and PV energy in the battery (information only). */
  _shadowHtml() {
    const st = this._lastShadow;
    if (!st || this._config.show_shadow === false) return "";
    const a = st.attributes || {};
    const n = (v) => this._num(v, 1);
    const per = ["today", "month", "year"];
    const rows = [["sh_g2b", "grid_to_bat"], ["sh_p2b", "pv_to_bat"], ["sh_hg", "bat_to_house_grid"], ["sh_hp", "bat_to_house_pv"], ["sh_p2g", "pv_to_grid"], ["sh_b2g", "bat_to_grid"], ["sh_tol", "bat_to_grid_tol"]]
      .map(([t, k]) => `<tr><th scope="row">${blEsc(this._t(t))}</th>${per.map((p) => `<td>${blEsc(n((a[p] || {})[k]))}</td>`).join("")}</tr>`).join("");
    const over = Number(a.over_tolerance_count || 0);
    const tol = { w: this._num(a.deadband_w, 0), k: this._num(a.tolerance_kwh, 1), p: this._num(a.tolerance_pct, 0) };
    const last = (a.over_tolerance_days || []).slice(-1)[0] || "";
    const check = over > 0
      ? `<div class="err">${blEsc(this._t("sh_tolwarn", { n: over, k: tol.k, p: tol.p, d: last }))}</div>`
      : `<div class="okline">${blEsc(this._t("sh_tolok", tol))}</div>`;
    const ev = Number(a.b2g_events_today || 0);
    const events = ev > 0 ? `<div class="hint">${blEsc(this._t("sh_events", { n: ev, s: this._num(a.b2g_longest_s_today, 0) }))}</div>` : "";
    const flat = a.flat_limit_kwh ? `<div class="hint">${blEsc(this._t("sh_flat", { e: this._num((a.year || {}).export, 0), p: this._num(a.flat_used_pct, 0), l: this._num(a.flat_limit_kwh, 0) }))}</div>` : "";
    return `<div class="shadow"><div class="rtitle">${blEsc(this._t("sh_title"))}</div>
      <div class="kpi"><span>${blEsc(this._t("sh_share"))}</span><b>${blEsc(this._num(st.state, 0))}</b><small>%</small>
        <em>${blEsc(this._t("sh_content", { g: n(a.pool_grid_kwh), p: n(a.pool_pv_kwh) }))}</em></div>
      <table class="shtab"><thead><tr><th></th>${per.map((p) => `<th scope="col">${blEsc(this._t(`sh_${p}`))}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table>
      <div class="hint">kWh</div>${check}${events}${flat}<div class="hint">${blEsc(this._t("sh_note"))}</div></div>`;
  }

  /** SVG bar chart: night need vs. solar surplus per day, plus the 'battery full' row. */
  _chart(days) {
    const host = this.clientWidth || 600;
    const W = Math.max(260, Math.round(host - 36)), H = host >= 700 ? 196 : 166, L = 30, R = 6, T = 16, B = 22;
    const n = days.length;
    if (!n) return "";
    const vals = days.flatMap((d) => [d.night_kwh || 0, d.surplus_kwh || 0]);
    const max = Math.max(1, ...vals) * 1.1;
    const y = (v) => T + (H - T - B) * (1 - v / max);
    const slot = (W - L - R) / n, bw = Math.max(2, slot * 0.36);
    const loc = this._loc();
    let bars = "", ticks = "";
    days.forEach((d, i) => {
      const x0 = L + i * slot + slot * 0.12;
      const label = new Date(`${d.day}T12:00:00`).toLocaleDateString(loc, { day: "2-digit", month: "2-digit" });
      const cls = d.absent ? " away" : "";
      if (d.night_kwh != null) bars += `<rect class="bn${cls}" x="${x0.toFixed(1)}" y="${y(d.night_kwh).toFixed(1)}" width="${bw.toFixed(1)}" height="${(y(0) - y(d.night_kwh)).toFixed(1)}"><title>${blEsc(label)} · ${blEsc(this._t("chartN"))} ${blEsc(this._num(d.night_kwh, 1, "kWh"))}${d.absent ? " · " + blEsc(this._t("away")) : ""}</title></rect>`;
      bars += `<rect class="bs${cls}" x="${(x0 + bw).toFixed(1)}" y="${y(d.surplus_kwh || 0).toFixed(1)}" width="${bw.toFixed(1)}" height="${(y(0) - y(d.surplus_kwh || 0)).toFixed(1)}"><title>${blEsc(label)} · ${blEsc(this._t("chartS"))} ${blEsc(this._num(d.surplus_kwh, 1, "kWh"))}</title></rect>`;
      const every = W < 500 ? 7 : 3;
      if (i % every === 0 || i === n - 1) ticks += `<text class="tick" x="${(x0 + bw).toFixed(1)}" y="${H - 7}" text-anchor="middle">${blEsc(label)}</text>`;
    });
    const yl = [0, max / 2, max].map((v) => `<text class="tick" x="${L - 5}" y="${y(v) + 4}" text-anchor="end">${Math.round(v)}</text>`).join("");
    // Row "battery full at" (06:00–18:00)
    const HH = 54, yt = (m) => 8 + (HH - 18) * (1 - (m - 360) / 720);
    let dots = "";
    days.forEach((d, i) => {
      const cx = L + i * slot + slot * 0.12 + bw;
      if (d.full_time) {
        const m = Math.min(1080, Math.max(360, Number(d.full_time.slice(0, 2)) * 60 + Number(d.full_time.slice(3))));
        dots += `<circle class="dot" cx="${cx.toFixed(1)}" cy="${yt(m).toFixed(1)}" r="3.5"><title>${blEsc(d.day)} · ${blEsc(d.full_time)}</title></circle>`;
      } else {
        dots += `<text class="never" x="${cx.toFixed(1)}" y="${HH - 6}" text-anchor="middle">·</text>`;
      }
    });
    const fl = [[360, "6"], [720, "12"], [1080, "18"]].map(([m, l]) => `<text class="tick" x="${L - 5}" y="${yt(m) + 4}" text-anchor="end">${l}</text><line class="grid" x1="${L}" x2="${W - R}" y1="${yt(m)}" y2="${yt(m)}"/>`).join("");
    return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">
        ${yl}<line class="axis" x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}"/>${bars}${ticks}
        <text class="tick" x="${L - 5}" y="9" text-anchor="end">kWh</text></svg>
      <div class="legend"><span><i class="sw" style="background:${BL_ACCENT}"></i>${blEsc(this._t("chartN"))}</span>
        <span><i class="sw" style="background:${BL_SUN}"></i>${blEsc(this._t("chartS"))}</span>
        ${days.some((d) => d.absent) ? `<span><i class="sw away"></i>${blEsc(this._t("away"))}</span>` : ""}</div>
      <div class="sub">${blEsc(this._t("fullRow"))}</div>
      <svg viewBox="0 0 ${W} ${HH}" width="${W}" height="${HH}">${fl}${dots}</svg>`;
  }

  /** Build the whole card from the current state. */
  _render() {
    if (!this.shadowRoot || !this._hass) return;
    const st = this._last;
    if (!st) {
      this.shadowRoot.innerHTML = `<ha-card><div class="msg">${blEsc(this._t("notFound"))}</div></ha-card>${this._style()}`;
      return;
    }
    const a = st.attributes || {};
    const type = st.state in BL_TYPE_COLOR ? st.state : "learning";
    const r = a.ratio == null ? NaN : Number(a.ratio);
    const msg = this._t(`m_${type}`, { r: this._num(r, 1), p: Number.isFinite(r) ? Math.round(r * 100) : "–" });
    const days = (a.days || []).slice(-Math.min(28, Number(this._config.days) || 21));
    const updated = a.updated ? new Date(a.updated).toLocaleString(this._loc(), { dateStyle: "short", timeStyle: "short" }) : "–";
    this.shadowRoot.innerHTML = `
      <ha-card>
        <div class="head"><div class="htop"><span class="tgrp"><span class="title">${blEsc(this._config.title || this._t("title"))}</span>${blHelp(this._lang(), "s4-3")}</span>
          <span class="pills">${a.absent_now ? `<span class="pill" style="--pc:var(--purple-color, #926bc7)">${blEsc(this._t("awayNow"))}</span>` : ""}
          <span class="pill" style="--pc:${BL_TYPE_COLOR[type]}">${blEsc(this._t(`t_${type}`))}</span></span></div>
          <div class="hmsg">${blEsc(msg)}</div></div>
        <div class="kpis">
          <div class="kpi"><span>${blEsc(this._t("night"))}</span><b>${blEsc(this._num(a.night_kwh, 1))}</b><small>kWh</small>
            <em>${a.night_hours ? blEsc(this._t("night_info", { h: this._num(a.night_hours, 0), kw: this._num(a.night_kw, 2) })) : ""}</em></div>
          <div class="kpi"><span>${blEsc(this._t("surplus"))}</span><b>${blEsc(this._num(a.surplus_kwh, 1))}</b><small>kWh</small><em>${blEsc(this._t("perDay"))}</em></div>
          <div class="kpi"><span>${blEsc(this._t("ratio"))}</span><b>${blEsc(this._num(a.ratio, 1))}</b><small>×</small>
            ${a.absent_days ? `<em>${blEsc(this._t("awayKpi"))} ${blEsc(this._num(a.absent_night_kwh, 1, "kWh"))} · ${blEsc(this._t("awayDays", { n: a.absent_days }))}</em>` : ""}</div>
          <div class="kpi"><span>${blEsc(this._t("full"))}</span><b>${blEsc(a.full_time_mean || this._t("never"))}</b>
            <em>${a.window_days ? `${blEsc(a.full_days ?? 0)}/${blEsc(a.window_days)}` : ""}</em></div>
        </div>
        <div class="chart grp">${this._chart(days)}</div>
        ${a.error ? `<div class="err">${blEsc(this._msg(a.errors, a.error))}</div>` : ""}
        ${a.calendar_error ? `<div class="err">${blEsc(this._msg(a.calendar_errors, a.calendar_error))}</div>` : ""}
        ${this._err ? `<div class="err">${blEsc(this._err)}</div>` : ""}
        <div class="foot"><span>${blEsc(this._t("learned", { n: a.learned_days ?? 0 }))} · ${blEsc(a.source ? this._t("source") : "")}</span>
          <span>${blEsc(this._t("updated"))}: ${blEsc(updated)}</span></div>
        ${this._shadowHtml()}
        ${blLearn(a.learning, this._lang(), blEsc, (v, d) => this._num(v, d))}
        ${this._resetRow(a.entities?.relearn, a.relearned)}
      </ha-card>${this._style()}`;
    this._bindReset(a.entities?.relearn);
  }

  /** Reset row: last re-learn info and a button; destructive, so it asks with confirm/cancel. */
  _resetRow(entityId, info) {
    if (!entityId) return "";
    const when = info?.at ? new Date(info.at).toLocaleString(this._loc(), { dateStyle: "short", timeStyle: "short" }) : "";
    const last = when ? this._t("lastReset", { t: when, how: this._t(info.how === "auto" ? "how_auto" : "how_manual") }) : "";
    const body = this._confirm
      ? `<span class="rq">${blEsc(this._t("confirmQ"))}</span>
         <span class="rbtns"><button class="rb" data-r="cancel">${blEsc(this._t("cancel"))}</button>
         <button class="rb warn" data-r="go">${blEsc(this._t("confirm"))}</button></span>`
      : `<span class="rinfo">${blEsc(last)}</span><button class="rb" data-r="ask">${blEsc(this._t("relearn"))}</button>`;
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
      .lbar i { display: block; height: 100%; background: ${BL_ACCENT}; border-radius: 3px; }
      .lrow small { color: var(--secondary-text-color); font-size: 13px; }
      ha-card { overflow: hidden; display: block; }
      .msg { padding: 16px; color: var(--secondary-text-color); }
      .head { background: ${BL_ACCENT}; color: var(--text-primary-color, #fff); padding: 14px 18px 12px; }
      .htop { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
      .title { font-size: 20px; font-weight: 600; }
      .pill { background: rgba(255,255,255,.92); color: var(--pc); font-weight: 700; padding: 3px 10px; border-radius: 999px; white-space: nowrap; }
      .hmsg { margin-top: 6px; line-height: 1.35; opacity: .95; }
      .kpis { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; padding: 12px 18px 4px; }
      .kpi { background: var(--secondary-background-color, rgba(127,127,127,.08)); border-radius: 10px; padding: 8px 10px; }
      .kpi span { display: block; color: var(--secondary-text-color); font-size: 13px; }
      .kpi b { font-size: 22px; } .kpi small { color: var(--secondary-text-color); margin-left: 3px; }
      .kpi em { display: block; font-style: normal; color: var(--secondary-text-color); font-size: 13px; }
      .chart { padding: 8px 18px 4px; }
      .chart svg { width: 100%; height: auto; display: block; }
      .bn { fill: ${BL_ACCENT}; } .bs { fill: ${BL_SUN}; opacity: .9; }
      .bn.away, .bs.away { opacity: .35; }
      .sw.away { background: var(--secondary-text-color); opacity: .35; }
      .pills { display: inline-flex; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }
      .axis { stroke: var(--secondary-text-color); stroke-width: .6; opacity: .6; }
      .grid { stroke: var(--divider-color, rgba(127,127,127,.2)); stroke-width: .5; }
      .tick { fill: var(--secondary-text-color); font-size: 13px; }
      .dot { fill: var(--success-color, #43a047); } .never { fill: var(--disabled-text-color, #9e9e9e); font-size: 14px; }
      .legend { display: flex; gap: 14px; font-size: 13px; color: var(--secondary-text-color); margin: 2px 0 6px; flex-wrap: wrap; }
      .sw { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }
      .sub { font-size: 13px; color: var(--secondary-text-color); margin-top: 4px; }
      .err { padding: 0 18px 8px; color: var(--error-color, #db4437); font-size: 15px; }
      .foot { border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); margin-top: 10px; display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; color: var(--secondary-text-color);
              font-size: 13px; padding: 10px 18px 14px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
      .shadow { padding: 12px 18px 10px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
      .shadow .rtitle { font-weight: 600; margin-bottom: 8px; }
      .shadow .kpi { display: inline-block; min-width: 220px; margin-bottom: 8px; }
      .shadow .err { padding: 4px 0; }
      .shtab { width: 100%; border-collapse: collapse; font-size: 15px; font-variant-numeric: tabular-nums; }
      .shtab th, .shtab td { padding: 4px 6px; text-align: right; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.15)); }
      .shtab th[scope="row"] { text-align: left; font-weight: 400; color: var(--secondary-text-color); }
      .shtab thead th { font-size: 13px; color: var(--secondary-text-color); font-weight: 600; }
      .shadow .hint { font-size: 13px; color: var(--secondary-text-color); margin-top: 4px; }
      .okline { color: var(--success-color, #2e7d32); font-size: 15px; margin-top: 6px; }
      @container (min-width: 700px) { .kpis { grid-template-columns: repeat(4, 1fr); } }
      @container (max-width: 380px) { .head, .kpis, .chart, .foot, .err, .shadow { padding-left: 14px; padding-right: 14px; } }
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
          --amp-fill: color-mix(in srgb, ${BL_ACCENT} 72%, #000);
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
window.__sajKeepView(SajBalanceCard.prototype, "_render");

if (!customElements.get("saj-balance-card")) customElements.define("saj-balance-card", SajBalanceCard);
// Old name up to 3.8.0: dashboards that still use custom:ampere-balance-card keep working.
if (!customElements.get("ampere-balance-card")) customElements.define("ampere-balance-card", class extends SajBalanceCard {});

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "saj-balance-card")) {
  window.customCards.push({ type: "saj-balance-card", name: `SAJ H2 ${BL_TEXT[blLang({ locale: { language: navigator.language } })].title}`,
    description: BL_TEXT[blLang({ locale: { language: navigator.language } })].pick_desc, preview: false });
}
console.info(`%c SAJ-BALANCE-CARD %c ${BL_VERSION} `, "color:#fff;background:#03a9f4", "");
