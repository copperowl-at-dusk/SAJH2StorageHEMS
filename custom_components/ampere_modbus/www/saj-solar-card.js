/*
 * SAJ H2 Solar Card – own solar forecast: meta forecast with band, sources,
 * measurement, source quality and the learned peak power.
 * Part of SAJ H2 Storage HEMS. No third-party libraries.
 *
 * Configuration (all optional):
 *   type: custom:saj-solar-card
 *   entity: sensor.<name>_solar_forecast_24_h   # otherwise found automatically
 *   title: Solar forecast
 *   past_hours: 24                              # measured history shown
 */

const SO_VERSION = "1.1.0";

// UI texts per card language.
const SO_TEXT = {
  de: {
    res_title: "Systematische Abweichungen", res_none: "Keine systematische Abweichung erkannt.", res_wait: "Sammelt noch Daten ({d} von {n} Tagen).", res_under: "{bin}: unterschätzt um {v} %", res_over: "{bin}: überschätzt um {v} %", res_unit: "Anteil der Klarhimmel-Energie, letzte 60 Tage", g_hour: "{b}–{e} Uhr", g_elev: "Sonnenhöhe {b}°", g_month: "Monat {b}", g_sky_overcast: "bedeckter Himmel", g_sky_mixed: "wechselhafter Himmel", g_sky_clear: "klarer Himmel", g_temp: "Temperatur {b} °C", nn_title: "Gelernte Korrektur (neuronales Netz)", nn_active: "aktiv: Fehler {n} % statt {r} %", nn_wait: "lernt: {d} von {need} Tagen", nn_idle: "nicht genutzt: kein klarer Vorteil (Fehler {n} % mit, {r} % ohne)", nn_off: "ausgeschaltet (Optionen der Integration)", kwp_ratio: "{p} % der Nennleistung",
    credit: "Wetterdaten: {l} (DWD ICON, Satellit), verarbeitet · {c}",
    pick_desc: "Zeigt die eigene Solarprognose mit Bandbreite, Quellen, Genauigkeit und gelernter Spitzenleistung",
    title: "Solarprognose", today: "Heute", tomorrow: "Morgen", next24: "Nächste 24 h", now: "Jetzt",
    meta: "Metaprognose (P50)", fc_past: "Prognose dazu (vom Vortag)", cmp: "Letzte {h} h: Prognose {f} kWh · gemessen {m} kWh · Abweichung {d} %", band: "Bandbreite P10–P90", measured: "gemessen",
cmp_per: "Zeitraum: Prognose {f} kWh · gemessen {m} kWh · Abweichung {d} %", nav_back: "Früher", nav_fwd: "Später", nav_live: "Jetzt", nav_date: "Datum", nav_keep: "Gespeichert sind die letzten {n} Tage.", nav_none: "Für diesen Zeitraum sind keine Werte gespeichert (die Integration hebt {n} Tage auf).", nav_note: "Frühere Prognosen: Tageswerte vom Vortag; Einstrahlung mit dem heutigen Anlagenmodell umgerechnet.",
    open_meteo: "Open-Meteo DWD ICON", solcast: "Solcast", forecast_solar: "Forecast.Solar", satellite: "Satellit",
    quality: "Genauigkeit der Quellen", lead: "Vorlauf", error: "Fehler", factor: "Faktor", weight: "Gewicht", samples: "Werte",
    plant: "Anlage (gelernt)", kwp: "Wirksame Spitzenleistung", nominal: "Nennwert {v} kWp", drift: "Trend {v} %/Jahr",
    drift_wait: "Trend erst nach einem Jahr Daten", plant_n: "{n} Messwerte, {r} verworfen (Schnee, Ausfall)", learning: "lernt noch",
    st_green: "aktuell", st_yellow: "nicht aktuell – wird weiter genutzt", st_red: "nicht abrufbar – wird nicht genutzt", st_off: "aus", st_wait: "wartet auf Tageslicht",
    sources: "Quellen", updated: "Stand {t}", never: "noch kein Abruf", setup: "Weitere Quellen in den Optionen der Integration hinzufügen (Solarprognose).",
    err_title: "Quelle nicht erreichbar", notFound: "Kein Sensor „Solarprognose“ gefunden. Bitte in den Optionen der Integration die eigene Solarprognose einschalten (ab Version 2.2.0b1).",
    hint: "Fett: Gewicht in der Metaprognose. Darunter der Fehler in % der Klarhimmel-Energie und der gelernte Korrekturfaktor.", no_data: "Noch keine Prognosedaten – der erste Abruf läuft.",
  },
  en: {
    res_title: "Systematic deviations", res_none: "No systematic deviation found.", res_wait: "Still collecting data ({d} of {n} days).", res_under: "{bin}: under-estimated by {v} %", res_over: "{bin}: over-estimated by {v} %", res_unit: "share of clear-sky energy, last 60 days", g_hour: "{b}–{e} h", g_elev: "sun elevation {b}°", g_month: "month {b}", g_sky_overcast: "overcast sky", g_sky_mixed: "mixed sky", g_sky_clear: "clear sky", g_temp: "temperature {b} °C", nn_title: "Learned correction (neural network)", nn_active: "active: error {n} % instead of {r} %", nn_wait: "learning: {d} of {need} days", nn_idle: "not used: no clear gain (error {n} % with, {r} % without)", nn_off: "switched off (integration options)", kwp_ratio: "{p} % of the rated power",
    credit: "Weather data by {l} (DWD ICON, satellite), processed · {c}",
    pick_desc: "Show the own solar forecast with band, sources, accuracy and learned peak power",
    title: "Solar forecast", today: "Today", tomorrow: "Tomorrow", next24: "Next 24 h", now: "Now",
    meta: "Meta forecast (P50)", fc_past: "Forecast for it (day ahead)", cmp: "Last {h} h: forecast {f} kWh · measured {m} kWh · deviation {d} %", band: "Band P10–P90", measured: "measured",
cmp_per: "Period: forecast {f} kWh · measured {m} kWh · deviation {d} %", nav_back: "Earlier", nav_fwd: "Later", nav_live: "Now", nav_date: "Date", nav_keep: "The last {n} days are stored.", nav_none: "No values are stored for this period (the integration keeps {n} days).", nav_note: "Earlier forecasts: day-ahead values; irradiance converted with today's plant model.",
    open_meteo: "Open-Meteo DWD ICON", solcast: "Solcast", forecast_solar: "Forecast.Solar", satellite: "Satellite",
    quality: "Accuracy of the sources", lead: "Lead", error: "Error", factor: "Factor", weight: "Weight", samples: "Samples",
    plant: "Plant (learned)", kwp: "Effective peak power", nominal: "Nominal {v} kWp", drift: "Trend {v} %/year",
    drift_wait: "trend after one year of data", plant_n: "{n} samples, {r} rejected (snow, outage)", learning: "still learning",
    st_green: "up to date", st_yellow: "not up to date – still used", st_red: "not reachable – not used", st_off: "off", st_wait: "waiting for daylight",
    sources: "Sources", updated: "as of {t}", never: "no request yet", setup: "Add more sources in the integration options (solar forecast).",
    err_title: "Source not reachable", notFound: "No “Solar forecast” sensor found. Switch on the own solar forecast in the integration options (version 2.2.0b1 or newer).",
    hint: "Bold: weight in the meta forecast. Below: the error in % of the clear-sky energy and the learned correction factor.", no_data: "No forecast data yet – the first request is running.",
  },
  zh: {
    res_title: "系统性偏差", res_none: "未发现系统性偏差。", res_wait: "仍在收集数据（{d} / {n} 天）。", res_under: "{bin}：低估 {v} %", res_over: "{bin}：高估 {v} %", res_unit: "占晴空能量的比例，最近 60 天", g_hour: "{b}–{e} 时", g_elev: "太阳高度 {b}°", g_month: "{b} 月", g_sky_overcast: "阴天", g_sky_mixed: "多云", g_sky_clear: "晴天", g_temp: "气温 {b} °C", nn_title: "学习修正（神经网络）", nn_active: "已启用：误差 {n} %（未修正 {r} %）", nn_wait: "学习中：{d} / {need} 天", nn_idle: "未使用：没有明显改善（修正后 {n} %，未修正 {r} %）", nn_off: "已关闭（集成选项）", kwp_ratio: "额定功率的 {p} %",
    credit: "天气数据：{l}（DWD ICON、卫星），经处理 · {c}",
    pick_desc: "显示自有光伏预测，含区间、数据源、准确度和学习到的峰值功率",
    title: "光伏预测", today: "今天", tomorrow: "明天", next24: "未来 24 小时", now: "当前",
    meta: "综合预测（P50）", fc_past: "对应预测（前一天）", cmp: "过去 {h} 小时：预测 {f} kWh · 实测 {m} kWh · 偏差 {d} %", band: "区间 P10–P90", measured: "实测",
cmp_per: "该时段：预测 {f} kWh · 实测 {m} kWh · 偏差 {d} %", nav_back: "更早", nav_fwd: "更晚", nav_live: "现在", nav_date: "日期", nav_keep: "保存最近 {n} 天的数据。", nav_none: "该时段没有保存的数据（集成保留 {n} 天）。", nav_note: "较早的预测：前一天的预测值；辐照度按当前的电站模型换算。",
    open_meteo: "Open-Meteo DWD ICON", solcast: "Solcast", forecast_solar: "Forecast.Solar", satellite: "卫星",
    quality: "数据源准确度", lead: "提前量", error: "误差", factor: "系数", weight: "权重", samples: "样本",
    plant: "电站（学习值）", kwp: "有效峰值功率", nominal: "额定 {v} kWp", drift: "趋势 {v} %/年",
    drift_wait: "需一年数据后显示趋势", plant_n: "{n} 个样本，{r} 个被剔除（积雪、故障）", learning: "仍在学习",
    st_green: "最新", st_yellow: "不是最新——仍在使用", st_red: "无法获取——不使用", st_off: "关闭", st_wait: "等待白天",
    sources: "数据源", updated: "更新于 {t}", never: "尚未请求", setup: "可在集成选项（光伏预测）中添加更多数据源。",
    err_title: "数据源无法访问", notFound: "未找到“光伏预测”传感器。请在集成选项中开启自有光伏预测（2.2.0b1 或更新版本）。",
    hint: "粗体：在综合预测中的权重。下方：误差（占晴空电量的百分比）和学习到的校正系数。", no_data: "尚无预测数据——首次获取正在进行。",
  },
  ja: {
    res_title: "系統的なずれ", res_none: "系統的なずれは見つかりません。", res_wait: "データ収集中（{n} 日中 {d} 日）。", res_under: "{bin}：{v} % 過小評価", res_over: "{bin}：{v} % 過大評価", res_unit: "快晴時エネルギーに対する割合、直近 60 日", g_hour: "{b}–{e} 時", g_elev: "太陽高度 {b}°", g_month: "{b} 月", g_sky_overcast: "曇り", g_sky_mixed: "晴れ時々曇り", g_sky_clear: "快晴", g_temp: "気温 {b} °C", nn_title: "学習補正（ニューラルネット）", nn_active: "有効：誤差 {n} %（補正なし {r} %）", nn_wait: "学習中：{need} 日中 {d} 日", nn_idle: "未使用：明確な改善なし（補正あり {n} %、なし {r} %）", nn_off: "オフ（統合のオプション）", kwp_ratio: "定格出力の {p} %",
    credit: "気象データ：{l}（DWD ICON、衛星）、加工済み · {c}",
    pick_desc: "独自の太陽光予測を幅、ソース、精度、学習したピーク出力とともに表示",
    title: "太陽光予測", today: "今日", tomorrow: "明日", next24: "今後 24 時間", now: "現在",
    meta: "統合予測（P50）", fc_past: "対応する予測（前日）", cmp: "直近 {h} 時間：予測 {f} kWh · 実測 {m} kWh · 差 {d} %", band: "幅 P10–P90", measured: "実測",
cmp_per: "期間：予測 {f} kWh · 実測 {m} kWh · 差 {d} %", nav_back: "前へ", nav_fwd: "次へ", nav_live: "現在", nav_date: "日付", nav_keep: "直近 {n} 日分を保存しています。", nav_none: "この期間の値は保存されていません（保存期間は {n} 日）。", nav_note: "過去の予測：前日の予測値。日射量は現在の設備モデルで換算。",
    open_meteo: "Open-Meteo DWD ICON", solcast: "Solcast", forecast_solar: "Forecast.Solar", satellite: "衛星",
    quality: "ソースの精度", lead: "先行時間", error: "誤差", factor: "係数", weight: "重み", samples: "件数",
    plant: "設備（学習値）", kwp: "実効ピーク出力", nominal: "定格 {v} kWp", drift: "傾向 {v} %/年",
    drift_wait: "傾向は 1 年分のデータ後", plant_n: "{n} 件、{r} 件を除外（積雪・停止）", learning: "学習中",
    st_green: "最新", st_yellow: "最新ではない – 引き続き使用", st_red: "取得不可 – 使用しない", st_off: "オフ", st_wait: "日中を待機中",
    sources: "ソース", updated: "{t} 時点", never: "まだ取得していません", setup: "統合のオプション（太陽光予測）でソースを追加できます。",
    err_title: "ソースに接続できません", notFound: "「太陽光予測」センサーが見つかりません。統合のオプションで独自の太陽光予測をオンにしてください（2.2.0b1 以降）。",
    hint: "太字：統合予測での重み。下：晴天時エネルギーに対する誤差（%）と学習した補正係数。", no_data: "予測データはまだありません。最初の取得中です。",
  },
  // nl:begin SO_TEXT (generated by tools/build_translations.py)
  "nl": {
    "res_title": "Systematische afwijkingen",
    "res_none": "Geen systematische afwijking gevonden.",
    "res_wait": "Verzamelt nog gegevens ({d} van {n} dagen).",
    "res_under": "{bin}: {v} % onderschat",
    "res_over": "{bin}: {v} % overschat",
    "res_unit": "aandeel van de heldere-hemel-energie, laatste 60 dagen",
    "g_hour": "{b}–{e} uur",
    "g_elev": "zonnehoogte {b}°",
    "g_month": "maand {b}",
    "g_sky_overcast": "bewolkte hemel",
    "g_sky_mixed": "wisselende bewolking",
    "g_sky_clear": "heldere hemel",
    "g_temp": "temperatuur {b} °C",
    "nn_title": "Geleerde correctie (neuraal netwerk)",
    "nn_active": "actief: fout {n} % in plaats van {r} %",
    "nn_wait": "leert: {d} van {need} dagen",
    "nn_idle": "niet gebruikt: geen duidelijk voordeel (fout {n} % met, {r} % zonder)",
    "nn_off": "uitgeschakeld (opties van de integratie)",
    "kwp_ratio": "{p} % van het nominale vermogen",
    "credit": "Weergegevens van {l} (DWD ICON, satelliet), bewerkt · {c}",
    "pick_desc": "De eigen zonneprognose tonen met band, bronnen, nauwkeurigheid en geleerd piekvermogen",
    "title": "Zonneprognose",
    "today": "Vandaag",
    "tomorrow": "Morgen",
    "next24": "Komende 24 u",
    "now": "Nu",
    "meta": "Metaprognose (P50)",
    "fc_past": "Prognose van de dag ervoor",
    "cmp": "Laatste {h} uur: prognose {f} kWh · gemeten {m} kWh · afwijking {d} %",
    "band": "Band P10–P90",
    "measured": "gemeten",
    "cmp_per": "Periode: prognose {f} kWh · gemeten {m} kWh · afwijking {d} %",
    "nav_back": "Eerder",
    "nav_fwd": "Later",
    "nav_live": "Nu",
    "nav_date": "Datum",
    "nav_keep": "De laatste {n} dagen worden bewaard.",
    "nav_none": "Voor deze periode zijn geen waarden opgeslagen (de integratie bewaart {n} dagen).",
    "nav_note": "Eerdere prognoses: waarden van de dag ervoor; instraling omgerekend met het installatiemodel van vandaag.",
    "open_meteo": "Open-Meteo DWD ICON",
    "solcast": "Solcast",
    "forecast_solar": "Forecast.Solar",
    "satellite": "Satelliet",
    "quality": "Nauwkeurigheid van de bronnen",
    "lead": "Lood",
    "error": "Fout",
    "factor": "Factor",
    "weight": "Gewicht",
    "samples": "Metingen",
    "plant": "Installatie (geleerd)",
    "kwp": "Effectief piekvermogen",
    "nominal": "Nominaal {v} kWp",
    "drift": "Trend {v} %/jaar",
    "drift_wait": "trend na een jaar gegevens",
    "plant_n": "{n} metingen, {r} verworpen (sneeuw, storing)",
    "learning": "leert nog",
    "st_green": "actueel",
    "st_yellow": "niet actueel – wordt nog gebruikt",
    "st_red": "niet bereikbaar – niet gebruikt",
    "st_off": "uit",
    "st_wait": "wacht op daglicht",
    "sources": "Bronnen",
    "updated": "stand {t}",
    "never": "nog geen aanvraag",
    "setup": "Voeg meer bronnen toe in de opties van de integratie (zonneprognose).",
    "err_title": "Bron niet bereikbaar",
    "notFound": "Geen sensor “Zonneprognose” gevonden. Schakel de eigen zonneprognose in bij de opties van de integratie (versie 2.2.0b1 of nieuwer).",
    "hint": "Vet: gewicht in de metaprognose. Daaronder: de fout in % van de heldere-hemel-energie en de geleerde correctiefactor.",
    "no_data": "Nog geen prognosegegevens – de eerste aanvraag loopt.",
  },
  // nl:end SO_TEXT
};
const SO_LOCALES = { de: "de-DE", en: "en-US", zh: "zh-CN", ja: "ja-JP", nl: "nl-NL" };
// Help button: opens the user guide (served by the integration) at the section of this card.
function soHelp(lang, section) {
  const page = lang === "de" ? "de" : lang === "zh" ? "zh-Hans" : lang === "nl" ? "nl" : "en";
  const label = ({ de: "Hilfe", en: "Help", zh: "帮助", ja: "ヘルプ", nl: "Help" })[lang] || "Help";
  return `<a class="help" href="/ampere_modbus/help/${page}.html#${section}" target="_blank" rel="noopener" aria-label="${label}" title="${label}"><span aria-hidden="true">?</span></a>`;
}

function soLang(hass) {
  const code = String(hass?.locale?.language || hass?.language || "en").toLowerCase();
  if (code.startsWith("de")) return "de";
  if (code.startsWith("zh")) return "zh";
  if (code.startsWith("ja")) return "ja";
  if (code.startsWith("nl")) return "nl";
  return "en";
}
const SO_ACCENT = "var(--warning-color, #ffa600)";
const SO_SRC_COLOR = { open_meteo: "var(--primary-color, #03a9f4)", solcast: "var(--purple-color, #926bc7)", forecast_solar: "var(--success-color, #43a047)" };
const soEsc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// Learning progress: one bar per learner (format from learning.py: id, pct, have, need, unit).
const SO_LEARN_TEXT = {
  de: { residuals: "Restfehler-Analyse", nn_correction: "Gelernte Korrektur", title: "Lernstand", days: "{h} von {n} Tagen", values: "{h} von {n} Werten", cells: "{h} von {n} Sonnenpositionen", done: "fertig gelernt – lernt laufend weiter",
        day_type: "Tagestyp (Bilanz)", load_profile: "Verbrauchsprofil je Stunde", pv_profile: "PV-Profil je Stunde", daily_load: "Tagesverbrauch (Reserve)",
        shift_offset: "Freigabezeit (Solarverschiebung)", src_open_meteo: "Fehler und Faktor Open-Meteo", src_forecast_solar: "Fehler und Faktor Forecast.Solar",
        src_solcast: "Fehler und Faktor Solcast", plant_kwp: "Wirksame Spitzenleistung", shading: "Verschattungskarte", drift: "Alterung (Drift)", extra_demand: "Mehrbedarf (Kalender)", h: "{h} von {n} Stunden" },
  en: { residuals: "Residual analysis", nn_correction: "Learned correction", title: "Learning progress", days: "{h} of {n} days", values: "{h} of {n} values", cells: "{h} of {n} sun positions", done: "fully learned – keeps learning",
        day_type: "Day type (balance)", load_profile: "Hourly consumption profile", pv_profile: "Hourly PV profile", daily_load: "Daily load (reserve)",
        shift_offset: "Release time (solar shift)", src_open_meteo: "Error and factor Open-Meteo", src_forecast_solar: "Error and factor Forecast.Solar",
        src_solcast: "Error and factor Solcast", plant_kwp: "Effective peak power", shading: "Shading map", drift: "Ageing (drift)", extra_demand: "Higher demand (calendar)", h: "{h} of {n} hours" },
  zh: { residuals: "残差分析", nn_correction: "学习修正", title: "学习进度", days: "{h} / {n} 天", values: "{h} / {n} 个数值", cells: "{h} / {n} 个太阳位置", done: "已学完——继续学习",
        day_type: "日类型（平衡）", load_profile: "每小时用电曲线", pv_profile: "每小时光伏曲线", daily_load: "日用电量（备用）",
        shift_offset: "放开时间（光伏延后）", src_open_meteo: "Open-Meteo 误差与系数", src_forecast_solar: "Forecast.Solar 误差与系数",
        src_solcast: "Solcast 误差与系数", plant_kwp: "有效峰值功率", shading: "遮挡图", drift: "老化（漂移）", extra_demand: "高用电（日历）", h: "{h} / {n} 小时" },
  ja: { residuals: "残差分析", nn_correction: "学習補正", title: "学習の進み具合", days: "{n} 日中 {h} 日", values: "{n} 件中 {h} 件", cells: "{n} 太陽位置中 {h}", done: "学習完了 – 学習は継続",
        day_type: "日タイプ（収支）", load_profile: "時間別の消費プロファイル", pv_profile: "時間別の PV プロファイル", daily_load: "1 日の消費（残量）",
        shift_offset: "解除時刻（太陽光シフト）", src_open_meteo: "Open-Meteo の誤差と係数", src_forecast_solar: "Forecast.Solar の誤差と係数",
        src_solcast: "Solcast の誤差と係数", plant_kwp: "実効ピーク出力", shading: "影マップ", drift: "劣化（ドリフト）", extra_demand: "電力増加（カレンダー）", h: "{n} 時間中 {h} 時間" },
  // nl:begin SO_LEARN_TEXT (generated by tools/build_translations.py)
  "nl": {
    "residuals": "Restfoutanalyse",
    "nn_correction": "Geleerde correctie",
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
  // nl:end SO_LEARN_TEXT
};
function soLearn(items, lang, esc, num) {
  if (!Array.isArray(items) || !items.length) return "";
  const T = SO_LEARN_TEXT[lang] || SO_LEARN_TEXT.en;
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

class SajSolarCard extends HTMLElement {
  /** Default configuration for the card picker. */
  static getStubConfig() { return {}; }

  /** Store the YAML configuration of the card. */
  setConfig(config) {
    this._config = { past_hours: 24, ...(config || {}) };
    this._end = null;   // end of the shown earlier day in ms; null = live
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }

  /** Approximate height in rows for the masonry dashboard. */
  getCardSize() { return 8; }
  /** Size hints for the sections dashboard. */
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

  /** Re-render when the width changes. */
  connectedCallback() {
    if (!this._ro && window.ResizeObserver) {
      this._ro = new ResizeObserver(() => {
        const w = this.clientWidth;
        if (w && Math.abs(w - (this._lastW || 0)) > 8) { this._lastW = w; this._render(); }
      });
    }
    this._ro?.observe(this);
  }

  /** Stop the observer. */
  disconnectedCallback() { this._ro?.disconnect(); }

  /** New state object; re-render only when the solar sensor changed. */
  set hass(hass) {
    this._hass = hass;
    const st = this._hass.states[this._entityId()];
    if (st === this._last && this._rendered) return;
    this._last = st;
    this._render();
  }

  /** Card language. */
  _lang() { return soLang(this._hass); }
  /** Locale for numbers and times. */
  _loc() { return SO_LOCALES[this._lang()]; }
  /** Translated text with {placeholders}. */
  _t(k, vars) {
    let s = SO_TEXT[this._lang()][k] ?? SO_TEXT.en[k] ?? k;
    if (vars) for (const [a, b] of Object.entries(vars)) s = s.split(`{${a}}`).join(b);
    return s;
  }
  /** Number in the card locale ('–' when missing). */
  _num(v, d = 1, unit = "") {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "–";
    const s = Number(v).toLocaleString(this._loc(), { minimumFractionDigits: d, maximumFractionDigits: d });
    return unit ? `${s} ${unit}` : s;
  }
  /** Entity id: configured or found by the marker attribute. */
  _entityId() {
    if (this._config?.entity) return this._config.entity;
    if (this._auto && this._hass?.states[this._auto]) return this._auto;
    const hit = Object.values(this._hass?.states || {}).find((s) => s.attributes?.ampere_solar === true);
    this._auto = hit?.entity_id;
    return this._auto;
  }

  /** Chart: band and P50 (future), sources (thin), measured (past), now line. */
  _chart(a, win) {
    const live = !win;
    const now = live ? Date.now() : win.t1;
    const from = live ? now - this._config.past_hours * 3600e3 : win.t0;
    const series = (a.series || []).map(([t, p10, p50, p90]) => ({ t: new Date(t).getTime(), p10, p50, p90 }));
    const meas = (a.measured || []).map(([t, v]) => ({ t: new Date(t).getTime(), v }))
      .filter((p) => p.t >= from && p.t < now);
    // Past forecast against measurement: same quarters, so the deviation is fair.
    const past = (a.forecast_past || []).map(([t, v]) => ({ t: new Date(t).getTime(), v }))
      .filter((p) => p.t >= from && p.t < now);
    const mByT = new Map(meas.map((p) => [p.t, p.v]));
    let fSum = 0, mSum = 0;
    for (const p of past) if (mByT.has(p.t)) { fSum += p.v / 4; mSum += mByT.get(p.t) / 4; }
    const cmp = past.length && mSum > 0.05
      ? `<div class="cmp">${soEsc(this._t(live ? "cmp" : "cmp_per", { h: this._config.past_hours, f: this._num(fSum, 1), m: this._num(mSum, 1), d: (fSum >= mSum ? "+" : "") + this._num((fSum - mSum) / mSum * 100, 0) }))}</div>` : "";
    if (!series.length && !meas.length) return `<div class="nodata">${soEsc(this._t(live ? "no_data" : "nav_none", { n: win?.keep ?? 30 }))}</div>`;
    const t0 = live ? Math.min(from, ...meas.map((p) => p.t)) : from;
    const t1 = live ? Math.max(now + 3600e3, ...series.map((p) => p.t + 900e3)) : now;
    const host = this.clientWidth || 600;
    const W = Math.max(280, Math.round(host - 36)), H = host >= 700 ? 230 : 200, L = 34, R = 8, T = 10, B = 22;
    const usable = (n) => !a.status || ["green", "yellow"].includes(a.status[n]?.state);
    const srcs = Object.fromEntries(Object.entries(a.sources || {}).filter(([n]) => usable(n)));
    const vals = [1, ...series.map((p) => p.p90), ...meas.map((p) => p.v), ...past.map((p) => p.v)];
    for (const pts of Object.values(srcs)) for (const [, v] of pts) vals.push(v);
    const hi = Math.max(...vals) * 1.08;
    const x = (t) => L + (W - L - R) * ((t - t0) / (t1 - t0));
    const y = (v) => T + (H - T - B) * (1 - v / hi);
    const mid = (t) => x(t + 450e3);
    const line = (pts, f) => pts.map((p, i) => `${i ? "L" : "M"}${mid(p.t).toFixed(1)},${y(f(p)).toFixed(1)}`).join("");
    const bandPath = series.length
      ? `${line(series, (p) => p.p90)}L${series.slice().reverse().map((p) => `${mid(p.t).toFixed(1)},${y(p.p10).toFixed(1)}`).join("L")}Z` : "";
    const srcLines = Object.entries(srcs).map(([name, pts]) => {
      const pp = pts.map(([t, v]) => ({ t: new Date(t).getTime(), v })).filter((p) => (live ? p.t >= now - 900e3 : p.t >= t0 && p.t < t1));
      return pp.length ? `<path class="src" style="stroke:${SO_SRC_COLOR[name] || "gray"}" d="${line(pp, (p) => p.v)}"/>` : "";
    }).join("");
    // Ticks every 6 h, day names at midnight.
    const ticks = [];
    const first = new Date(t0); first.setMinutes(0, 0, 0);
    for (let t = first.getTime() + 3600e3; t < t1; t += 3600e3) {
      const d = new Date(t);
      if (d.getHours() % 6) continue;
      const lbl = d.getHours() === 0 ? d.toLocaleDateString(this._loc(), { weekday: "short" }) : String(d.getHours()).padStart(2, "0");
      ticks.push(`<line class="grid" x1="${x(t)}" x2="${x(t)}" y1="${T}" y2="${H - B}"/><text class="tick" x="${x(t)}" y="${H - 6}" text-anchor="middle">${soEsc(lbl)}</text>`);
    }
    const yt = [0, hi / 2].map((v) => `<text class="tick" x="${L - 5}" y="${y(v) + 4}" text-anchor="end">${soEsc(this._num(v, 1))}</text>`).join("");
    return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${soEsc(this._t("title"))}">
      ${ticks.join("")}${yt}<text class="tick" x="${L - 5}" y="${T + 8}" text-anchor="end">kW</text>
      <path class="band" d="${bandPath}"/>${srcLines}
      <path class="meas" d="${line(meas, (p) => p.v)}"/>
      ${past.length ? `<path class="pastfc" d="${line(past, (p) => p.v)}"/>` : ""}
      <path class="p50" d="${line(series, (p) => p.p50)}"/>
      ${live ? `<line class="now" x1="${x(now)}" x2="${x(now)}" y1="${T}" y2="${H - B}"/>` : ""}</svg>
      <div class="legend">${live ? `<span><i class="sw p50"></i>${soEsc(this._t("meta"))}</span><span><i class="sw band"></i>${soEsc(this._t("band"))}</span>` : ""}
        <span><i class="sw meas"></i>${soEsc(this._t("measured"))}</span>
        ${past.length ? `<span><i class="sw pastfc"></i>${soEsc(this._t("fc_past"))}</span>` : ""}
        ${Object.keys(srcs).map((n) => `<span><i class="sw" style="background:${SO_SRC_COLOR[n] || "gray"}"></i>${soEsc(this._t(n))}</span>`).join("")}</div>${cmp}`;
  }

  /** Accuracy table: one row per source, columns per lead class. */
  _quality(a) {
    const q = a.quality || {};
    const leads = Object.keys(q);
    if (!leads.length) return "";
    const names = [...new Set(leads.flatMap((l) => Object.keys(q[l] || {})))];
    const head = `<tr><th></th>${leads.map((l) => `<th>${soEsc(l)}</th>`).join("")}</tr>`;
    const rows = names.map((n) => `<tr><th><i class="sw" style="background:${SO_SRC_COLOR[n] || "gray"}"></i>${soEsc(this._t(n))}</th>${leads.map((l) => {
      const s = (q[l] || {})[n];
      if (!s) return "<td>–</td>";
      const few = s.samples < 20;
      return `<td><b>${soEsc(this._num(s.weight_pct, 0))} %</b><small>${soEsc(this._t("error"))} ${soEsc(this._num(s.error_pct, 0))} % · ×${soEsc(this._num(s.factor, 2))}${few ? ` · ${soEsc(this._t("learning"))}` : ""}</small></td>`;
    }).join("")}</tr>`).join("");
    return `<div class="sec"><div class="rtitle">${soEsc(this._t("quality"))}</div>
      <table><thead>${head}</thead><tbody>${rows}</tbody></table><div class="hint">${soEsc(this._t("hint"))}</div></div>`;
  }

  /** Credit required by CC BY 4.0 while Open-Meteo data is in use: link to the source and to the licence. */
  _credit(st) {
    const used = (n) => st[n] && st[n].state !== "off";
    const link = (url, text, title) => `<a href="${url}" target="_blank" rel="noopener"${title ? ` title="${title}"` : ""}>${text}</a>`;
    const lines = [];
    if (["open_meteo", "satellite"].some(used)) {
      lines.push(soEsc(this._t("credit"))
        .replace("{l}", link("https://open-meteo.com/", "Open-Meteo.com"))
        .replace("{c}", link("https://creativecommons.org/licenses/by/4.0/", "CC BY 4.0")));
    }
    // EUMETSAT asks for "contains modified EUMETSAT data"; Forecast.Solar and Solcast ask for a link (fixed wording).
    if (used("satellite")) lines.push("Contains modified EUMETSAT data");
    if (used("forecast_solar")) lines.push(link("https://forecast.solar/", "Forecast.Solar", "The restful API (Application Programming Interface) for solar production forecast data"));
    if (used("solcast")) lines.push(`${link("https://solcast.com/", "solar irradiance data")} by Solcast`);
    return lines.length ? `<div class="hint credit">${lines.join(" · ")}</div>` : "";
  }

  /** Traffic lights of the sources: green up to date, yellow not up to date (used), red not reachable (not used). */
  _status(a) {
    const st = a.status || {};
    const names = ["open_meteo", "forecast_solar", "solcast", "satellite"].filter((n) => st[n]);
    if (!names.length) return "";
    const rows = names.map((n) => {
      const s = st[n];
      const when = s.updated ? this._t("updated", { t: new Date(s.updated).toLocaleString(this._loc(), { weekday: "short", hour: "2-digit", minute: "2-digit" }) }) : this._t("never");
      const err = s.state !== "off" && s.error ? ` · ${s.error}` : "";
      return `<li class="srow"><i class="light ${soEsc(s.state)}" aria-hidden="true"></i>
        <span><b>${soEsc(this._t(n))}</b><small>${soEsc(this._t("st_" + s.state))}${s.state !== "off" && !(s.state === "wait" && !s.updated) ? " · " + soEsc(when) : ""}${soEsc(err)}</small></span></li>`;
    }).join("");
    const more = names.some((n) => st[n].state === "off") ? `<div class="hint">${soEsc(this._t("setup"))}</div>` : "";
    return `<div class="sec"><div class="rtitle">${soEsc(this._t("sources"))}</div><ul class="lights">${rows}</ul>${more}${this._credit(st)}</div>`;
  }

  /** Render the whole card. */
  // R06: systematic deviations of the forecast and the state of the learned correction.
  _residual(a) {
    const r = a.residual;
    if (!r) return "";
    const learnDays = (r.nn && r.nn.days) || 0;
    const binName = (h) => {
      if (h.group === "hour") { const b = Number(h.bin); return this._t("g_hour", { b, e: b + 1 }); }
      if (h.group === "sky") return this._t(`g_sky_${h.bin}`);
      return this._t(`g_${h.group}`, { b: h.bin });
    };
    const hints = (r.hints || []).map((h) => `<li>${soEsc(this._t(h.mean_pct > 0 ? "res_under" : "res_over",
      { bin: binName(h), v: this._num(Math.abs(h.mean_pct), 0) }))}</li>`).join("");
    const body = hints ? `<ul class="rlist">${hints}</ul><div class="hint">${soEsc(this._t("res_unit"))}</div>`
      : `<div class="hint">${soEsc(learnDays < 30 ? this._t("res_wait", { d: learnDays, n: 30 }) : this._t("res_none"))}</div>`;
    const nn = r.nn || {};
    const p = { n: this._num(nn.mae_nn_pct, 1), r: this._num(nn.mae_raw_pct, 1), d: nn.days || 0, need: nn.need_days || 60 };
    const state = !nn.enabled ? this._t("nn_off") : nn.active ? this._t("nn_active", p)
      : (nn.days || 0) < (nn.need_days || 60) ? this._t("nn_wait", p) : this._t("nn_idle", p);
    return `<div class="sec"><div class="rtitle">${soEsc(this._t("res_title"))}</div>${body}
      <div class="nnrow"><span>${soEsc(this._t("nn_title"))}</span><b class="${nn.active ? "on" : ""}">${soEsc(state)}</b></div></div>`;
  }

  _render() {
    if (!this._hass || !this._config || !this.shadowRoot) return;
    const st = this._hass.states[this._entityId()];
    if (!st) {
      this.shadowRoot.innerHTML = `<ha-card><div class="notfound">${soEsc(this._t("notFound"))}</div></ha-card>${this._style()}`;
      this._rendered = true;
      return;
    }
    const a = st.attributes || {};
    const nowPt = (a.series || []).find(([t]) => new Date(t).getTime() + 900e3 > Date.now());
    this.shadowRoot.innerHTML = `
      <ha-card>
        <div class="head"><span class="tgrp"><span class="htitle">${soEsc(this._config.title || this._t("title"))}</span>${soHelp(this._lang(), "s4-5")}</span>
          <span class="pill">${soEsc(this._t("now"))} ${soEsc(this._num(nowPt ? nowPt[2] : null, 1, "kW"))}</span></div>
        <div class="kpis">
          <div class="kpi"><span>${soEsc(this._t("today"))}</span><b>${soEsc(this._num(a.today_kwh, 1))}</b><small>kWh</small></div>
          <div class="kpi"><span>${soEsc(this._t("tomorrow"))}</span><b>${soEsc(this._num(a.tomorrow_kwh, 1))}</b><small>kWh</small></div>
          <div class="kpi"><span>${soEsc(this._t("next24"))}</span><b>${soEsc(this._num(st.state, 1))}</b><small>kWh</small></div>
        </div>
        <div class="grp">${this._nav()}
        <div class="chart">${this._end == null ? this._chart(a) : this._histChart(a)}</div></div>
        ${this._status(a)}
        ${this._quality(a)}
        <div class="sec plant"><div class="rtitle">${soEsc(this._t("plant"))}</div>
          <div class="kpi wide"><span>${soEsc(this._t("kwp"))}</span><b>${soEsc(this._num(a.kwp_effective, 2))}</b><small>± ${soEsc(this._num(a.kwp_sigma, 2))} kWp${a.kwp_nominal ? " · " + soEsc(this._t("kwp_ratio", { p: this._num(a.kwp_effective / a.kwp_nominal * 100, 0) })) : ""}</small></div>
          <div class="hint">${soEsc(this._t("nominal", { v: this._num(a.kwp_nominal, 1) }))} · ${soEsc((a.drift_pct_per_year == null ? this._t("drift_wait") : this._t("drift", { v: this._num(a.drift_pct_per_year, 1) })))} · ${soEsc(this._t("plant_n", { n: a.plant_samples ?? 0, r: a.plant_rejected ?? 0 }))}</div>
        </div>
        ${this._residual(a)}
        ${soLearn(a.learning, this._lang(), soEsc, (v, d) => this._num(v, d))}
      </ha-card>${this._style()}`;
    this._rendered = true;
    this._bindNav();
  }

  /** Earlier day: measured values and the forecasts of that time, fetched once from the integration. */
  _histChart(a) {
    const t1 = this._end, t0 = t1 - 864e5;
    const k = `${this._entityId()}|${t1}`;
    if (this._hKey !== k) {
      this._hKey = k; this._hData = null;
      this._hass.callWS({ type: "ampere_modbus/solar_history", entity_id: this._entityId(),
        start: new Date(t0).toISOString(), end: new Date(t1).toISOString() })
        .then((r) => { if (this._hKey === k) { this._hData = r || {}; this._render(); } })
        .catch(() => { if (this._hKey === k) { this._hData = { error: true }; this._render(); } });
    }
    const h = this._hData;
    if (!h) return `<div class="nodata">…</div>`;
    const win = { t0, t1, keep: h.keep_days ?? 30 };
    return this._chart({ measured: h.measured, forecast_past: h.forecast_past, sources: h.sources, status: a.status }, win)
      + `<div class="hint">${soEsc(this._t("nav_note"))}</div>`;
  }

  /** Day navigation: earlier, date, later, now (the integration keeps 30 days). */
  _nav() {
    const live = this._end == null;
    const keep = 30;
    const day = (t) => { const d = new Date(t); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
    const shown = live ? Date.now() : this._end - 1;
    const btn = (c, k, sym, dis) => `<button class="tnb so-${c}" type="button" aria-label="${soEsc(this._t(k))}" title="${soEsc(this._t(k))}"${dis ? " disabled" : ""}>${sym}</button>`;
    const fmt = (t) => new Date(t).toLocaleDateString(this._loc(), { weekday: "long", day: "numeric", month: "long" });
    return `<div class="tnav">${btn("back", "nav_back", "◀", false)}
        <input class="tnd so-date" type="date" aria-label="${soEsc(this._t("nav_date"))}" min="${day(Date.now() - keep * 864e5)}" max="${day(Date.now())}" value="${day(shown)}">
        ${btn("fwd", "nav_fwd", "▶", live)}${live ? "" : `<button class="tnb so-live" type="button">${soEsc(this._t("nav_live"))}</button>`}
        <span class="tper">${live ? soEsc(this._t("nav_keep", { n: keep })) : soEsc(fmt(this._end - 1))}</span></div>`;
  }

  /** Wire the day navigation: a whole local day per step. */
  _bindNav() {
    const r = this.shadowRoot;
    const midnight = (t) => { const d = new Date(t); d.setHours(0, 0, 0, 0); return d.getTime(); };
    const go = (end) => { this._end = end == null || end > Date.now() ? null : end; this._render(); };
    // Live: one step back shows yesterday; from an earlier day, the day before or after it.
    const cur = () => this._end ?? midnight(Date.now()) + 864e5;
    const shift = (n) => { const d = new Date(cur()); d.setDate(d.getDate() + n); return d.getTime(); };
    r.querySelector(".so-back")?.addEventListener("click", () => go(this._end == null ? midnight(Date.now()) : shift(-1)));
    r.querySelector(".so-fwd")?.addEventListener("click", () => go(shift(1)));
    r.querySelector(".so-live")?.addEventListener("click", () => go(null));
    r.querySelector(".so-date")?.addEventListener("change", (ev) => {
      const [y, m, d] = String(ev.target.value || "").split("-").map(Number);
      if (y && m && d) go(new Date(y, m - 1, d + 1).getTime());
    });
  }

  /** CSS (theme variables, container queries, accessibility layer). */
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
      .credit { margin-top: 8px; } .credit a { color: inherit; text-decoration: underline; }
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
      .lbar i { display: block; height: 100%; background: ${SO_ACCENT}; border-radius: 3px; }
      .lrow small { color: var(--secondary-text-color); font-size: 13px; }
      ha-card { overflow: hidden; display: block; }
      .head { background: ${SO_ACCENT}; color: #000; padding: 14px 18px 12px; display: flex; justify-content: space-between; align-items: center; gap: 12px; }
      .htitle { font-size: 20px; font-weight: 600; }
      .pill { background: rgba(255,255,255,.92); font-weight: 600; font-size: 13px; padding: 3px 10px; border-radius: 999px; white-space: nowrap; }
      .kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; padding: 12px 18px 4px; }
      .kpi { background: var(--secondary-background-color, rgba(127,127,127,.08)); border-radius: 10px; padding: 8px 10px; }
      .kpi span { display: block; color: var(--secondary-text-color); font-size: 13px; }
      .kpi b { font-size: 22px; } .kpi small { color: var(--secondary-text-color); margin-left: 3px; }
      .chart { padding: 8px 18px 0; } .chart svg { width: 100%; height: auto; display: block; }
      .grid { stroke: var(--divider-color, rgba(127,127,127,.2)); stroke-width: .5; }
      .tick { fill: var(--secondary-text-color); font-size: 13px; }
      .band { fill: ${SO_ACCENT}; opacity: .22; } .p50 { fill: none; stroke: ${SO_ACCENT}; stroke-width: 2.4; }
      .meas { fill: none; stroke: var(--primary-text-color); stroke-width: 1.8; }
      .src { fill: none; stroke-width: 1.2; stroke-dasharray: 4 3; opacity: .85; }
      .now { stroke: var(--primary-text-color); stroke-width: 1; opacity: .5; }
      .legend { display: flex; gap: 6px 14px; flex-wrap: wrap; font-size: 13px; color: var(--secondary-text-color); margin-top: 4px; }
      .sw { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }
      .sw.p50 { background: ${SO_ACCENT}; } .sw.band { background: ${SO_ACCENT}; opacity: .35; } .sw.meas { background: var(--primary-text-color); }
      .pastfc { fill: none; stroke: ${SO_ACCENT}; stroke-width: 2; stroke-dasharray: 5 3; }
      .sw.pastfc { background: repeating-linear-gradient(90deg, ${SO_ACCENT} 0 5px, transparent 5px 8px); }
      .cmp { margin-top: 4px; font-size: 15px; color: var(--amp-label, var(--secondary-text-color)); }
      .sec { padding: 10px 18px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); margin-top: 8px; }
      .rtitle { font-weight: 600; margin-bottom: 6px; }
      table { width: 100%; border-collapse: collapse; font-size: 15px; }
      th, td { text-align: left; padding: 5px 6px; vertical-align: top; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.12)); }
      thead th { color: var(--secondary-text-color); font-weight: 500; }
      td small { display: block; color: var(--secondary-text-color); font-size: 13px; }
      .hint { color: var(--secondary-text-color); font-size: 13px; margin-top: 6px; line-height: 1.35; }
      .tnav { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; padding: 8px 18px 0; }
      .tnb { min-height: 44px; min-width: 44px; padding: 0 10px; border-radius: 10px; font: inherit; cursor: pointer;
        border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: transparent; color: var(--primary-text-color); }
      .tnb:disabled { opacity: .35; cursor: default; }
      .tnd { min-height: 36px; padding: 0 8px; border-radius: 8px; font: inherit; color: var(--primary-text-color); color-scheme: light dark;
        background: transparent; border: 1px solid var(--divider-color, rgba(127,127,127,.3)); }
      .tnb:focus-visible, .tnd:focus-visible { outline: 2px solid var(--primary-color, #03a9f4); outline-offset: 2px; }
      .tper { font-size: 13px; color: var(--secondary-text-color); }
      .kpi.wide { display: inline-block; min-width: 200px; }
      .rlist { margin: 0 0 4px; padding-left: 20px; } .rlist li { margin: 2px 0; }
      .nnrow { display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: baseline; margin-top: 8px; font-size: 15px; }
      .nnrow span { color: var(--secondary-text-color); } .nnrow b { font-weight: 600; } .nnrow b.on { color: var(--success-color, #2e7d32); }
      ul.lights { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
      .srow { display: flex; gap: 10px; align-items: flex-start; }
      .srow small { display: block; color: var(--secondary-text-color); font-size: 13px; }
      .light { flex: none; width: 12px; height: 12px; border-radius: 50%; margin-top: 4px; border: 1px solid rgba(0,0,0,.25); }
      .light.green { background: var(--success-color, #43a047); } .light.yellow { background: var(--warning-color, #ffa600); }
      .light.red { background: var(--error-color, #db4437); } .light.off, .light.wait { background: var(--disabled-text-color, #9e9e9e); }
      .nodata, .notfound { padding: 12px 0; color: var(--secondary-text-color); } .notfound { padding: 16px; }
      @container (max-width: 380px) { .head, .kpis, .tnav, .chart, .sec { padding-left: 14px; padding-right: 14px; } }
      /* Accessibility layer (Apple HIG / WCAG AA): dark text on the amber header, labels ≥ 4.5:1. */
      @supports (color: color-mix(in srgb, red, blue)) {
        :host { --amp-label: color-mix(in srgb, var(--secondary-text-color, #727272) 78%, var(--primary-text-color, #212121)); }
        .kpi span, .kpi small, .legend, .hint, td small, thead th, .nodata, .notfound, .srow small { color: var(--amp-label); }
        .tick { fill: var(--amp-label); }
      }
      @media (prefers-reduced-motion: reduce) { *, *::before, *::after { transition: none !important; animation: none !important; } }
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
window.__sajKeepView(SajSolarCard.prototype, "_render");

if (!customElements.get("saj-solar-card")) customElements.define("saj-solar-card", SajSolarCard);
// Old name up to 3.8.0: dashboards that still use custom:ampere-solar-card keep working.
if (!customElements.get("ampere-solar-card")) customElements.define("ampere-solar-card", class extends SajSolarCard {});

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "saj-solar-card")) {
  const l = soLang({ locale: { language: navigator.language } });
  window.customCards.push({ type: "saj-solar-card", name: `SAJ H2 ${SO_TEXT[l].title}`, description: SO_TEXT[l].pick_desc, preview: false });
}
console.info(`%c SAJ-SOLAR-CARD %c ${SO_VERSION} `, "color:#000;background:#ffa600", "");
