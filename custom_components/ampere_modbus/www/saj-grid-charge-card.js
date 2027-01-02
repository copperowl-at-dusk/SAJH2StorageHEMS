/*
 * SAJ H2 Grid Charge Card – charging the battery from the grid by electricity price
 * Part of SAJ H2 Storage HEMS. No third-party libraries.
 *
 * Configuration (all optional):
 *   type: custom:saj-grid-charge-card
 *   entity: sensor.<name>_grid_charging_plan   # otherwise found automatically
 *   title: Grid charging
 *   hours: 36                                  # visible price period
 *   history_hours: 48                          # backup reserve / dark-doldrums history
 */

const GC_VERSION = "1.10.0";

// UI texts per card language; backend texts arrive already translated.
const GC_TEXT = {
  de: {
    pick_desc: "Lädt den Speicher aus dem Netz, wenn Strom günstig ist (Tibber-Preise)",
    title: "Netzladen",
    off: "Aus", limit: "Preisgrenze", auto: "Automatisch",
    st_off: "Aus", st_no_prices: "Keine Preise", st_no_data: "Keine Daten", st_full: "Ziel erreicht",
    st_waiting: "Wartet", st_planned: "Geplant", st_charging: "Lädt",
     st_enough: "Reicht", st_holding: "Hält", lg_reserve: "Laden für die Reserve", lg_hold: "Halten (keine Entladung)", lg_est: "Schätzung (Mitte, Band 10–90 %)", pc_hint: "Tippe ins Diagramm, um die Werte einer Stunde zu sehen.", pc_est: "{d} · Schätzung {v} (Spanne {a}–{b})", pc_known: "{d} · {v}", pc_thr: "lohnt bis {v}", lg_thr_est: "lohnt bis, mit Schätzung", lg_thr_solid: "lohnt bis (entscheidet, bekannte Preise)", lg_est_mid: "Schätzung (Mitte)", lg_est_band: "Spanne 10–90 %", lg_est_band_cut: "Spanne 10–90 % (oben abgeschnitten)", lg_now: "jetzt", lg_cursor: "angetippte Stunde", lg_thr_show: "lohnt bis mit Schätzung (zählt nicht im Plan)", pc_thr_show: "mit Schätzung {v}", est_why: "Grund: {e} – neuer Versuch in 1 h", sp_t: "Leistung anpassen", sp_on: "Ein – günstigstes Intervall mit bis zu {max}, gleich teure teilen sich die Leistung (mind. {min})", sp_now: "; jetzt {kw}", sp_off: "Aus – jedes geplante Intervall mit {max}", pl_learn: "Gütetest: {d} von 14 Tagen geprüft – voraussichtlich ab {date} bereit.", pl_err: " Fehler bisher {m} ct, „wie heute“ {b} ct.", pl_ready: "Gütetest: bereit – {d} Tage geprüft, Fehler {m} ct statt {b} ct bei „wie heute“.", pl_readyOff: " Einschalten ist jetzt sinnvoll.", pl_worse: "Gütetest: {d} Tage geprüft, Fehler {m} ct – noch nicht besser als „wie heute“ ({b} ct). Bitte noch warten.", pf_net: "Preisprognose aus dem Internet", pf_netOn: "Ein – Börsenpreise und Wetter von Energy-Charts und Open-Meteo", pf_netOff: "Aus – nur eigene Preise, keine Abfragen", pf_plan: "Preisprognose im Plan nutzen", pf_planOn: "Ein – die Schätzung zählt im Plan", pf_planWait: "Ein – zählt, sobald die Güte belegt ist", pf_planOff: "Aus – Schätzung nur zur Anzeige", est_line: "Schätzung: {s} · {q} · {p}", src_model: "Wettermodell", src_level: "Wettermodell, Niveau {o} ct", src_profile: "eigene Preise der letzten Wochen", src_yesterday: "wie heute", q_ok: "geprüft ({d} Tage, Fehler {m} ct)", q_ok_bt: "geprüft im Nachtest ({d} Tage, Fehler {m} statt {b} ct)", pl_ready_bt: "Gütetest: bereit nach Nachtest – {d} Tage der gelernten Daten, Fehler {m} ct statt {b} ct bei „wie heute“; der laufende Test prüft weiter.", pl_bt_bad: " Nachtest: {d} Tage, Fehler {m} gegen {b} ct – nicht besser.", pl_veto: " Der laufende Test widerspricht dem Nachtest – es zählt nur der laufende Test.", q_learn: "geprüft an {d} von 14 Tagen", q_bad: "noch nicht besser als „morgen wie heute“", est_in_plan: "zählt im Plan", est_not_plan: "zählt nicht im Plan", est_offline: "Internet nicht erreichbar – eigene Preise", est_data: "Daten: {a}",
    slot: "lohnt bis (je Intervall)", below: "unter seiner Schwelle", crit_ok: "Intervall {t}: {p} ct – lohnt bis {thr} ct, also {d} ct Vorteil.", crit_no: "Bestes Intervall {t}: {p} ct – lohnt nur bis {thr} ct, also {d} ct zu teuer.", pred: "Vorausschauend laden", predOn: "Ein – Ladezustand wird aus dem gelernten Verbrauch vorhergesagt", predOff: "Aus – lädt bis zum Ziel-Ladezustand", predNoProfile: "Noch kein Verbrauchsprofil – gilt erst nach einigen Tagen Statistik", s_margin: "Verbrauchszuschlag", soc_fc: "Ladezustand (Prognose)", soc_with: "mit Plan", soc_without: "ohne Netzladen", empty: "leer um {t}", hint_pred: "Rechnet den Ladezustand bis zum Ende der bekannten Preise voraus und lädt nur so viel, wie später teurer Netzstrom ersetzt wird.",
    priceNow: "Preis jetzt", avgPrice: "Ø Ladepreis", gridKwh: "Netzbezug geplant", cost: "Kosten geplant",
    chart: "Strompreis", unit: "ct/kWh", planned: "geplante Ladung", line_limit: "Preisgrenze", line_auto: "Lohnt-Schwelle",
    settings: "Einstellungen",
    s_limit: "Preisgrenze", s_target: "Ziel-Ladezustand", s_power: "Ladeleistung höchstens", s_spread: "Mindestabstand",
    s_pv: "PV-Prognose anrechnen",
    control: "Am Wechselrichter umsetzen",
    controlOn: "Ein – Ladefenster wird gesetzt",
    controlOff: "Aus – nur Planung, kein Eingriff",
    controlLocked: "Schreiben ist in den Optionen der Integration gesperrt",
    socLine: "Ladezustand {soc} % → Ziel {target} %",
    pvLine: "PV-Prognose {pv} kWh senkt das Ziel auf {eff} %",
    source: "Preise: {src} · {step}-Minuten-Intervalle",
    notFound: "Kein Sensor „Netzladen Plan“ gefunden. Bitte Integration ab Version 1.8.0b1 verwenden oder entity angeben.",
    hint_limit: "Lädt in den günstigsten Intervallen unter deiner Preisgrenze – nur so viel, wie bis zum Ziel fehlt.",
    hint_auto: "Lädt nur, wenn der Preis deutlich unter den teuren Stunden liegt; Wirkungsgradverlust ist eingerechnet.",
    hint_off: "Der Speicher lädt nur mit Solarstrom.",
    r_title: "Backup-Reserve & Dunkelflaute",
    r_auto: "Reserve automatisch", r_autoOn: "berechnet – der Wechselrichter wird noch nicht verändert", r_autoOff: "von Hand – der Wert unten wird in den Wechselrichter geschrieben (Entladegrenze netzparallel)",
    r_soc: "Reserve von Hand",
    fb_title: "Rückmeldung Wechselrichter", fb_net: "Netz", fb_grid: "Netzbetrieb", fb_island: "Inselbetrieb – Stromausfall", fb_fault: "Störung", fb_other: "Zustand: {s}", st0: "Initialisierung", st1: "Warten", st2: "Läuft", st6: "Update", st7: "Test", st8: "Selbsttest", st9: "Neustart",
    fb_mode: "Betriebsart aktiv", fb_mode_set: "eingestellt: {m}", fb_soc: "Ladezustand {s} % · bei Stromausfall verfügbar ≈ {k}", fb_island_lbl: "Insel {v} %", fb_res_lbl: "Reserve {v} %",
    fb_stale: "gelesen vor mehr als 15 min", fb_warn_island_above: "Inselgrenze liegt über der Entladegrenze netzparallel", fb_warn_upper_below_target: "Ladegrenze liegt unter dem Ziel-Ladezustand – das Ziel wird nicht erreicht",
    b_mode: "Backup-Modus", b_modeOn: "Ein – Betriebsart Backup, der Wechselrichter hält die Reserve", b_modeOff: "Aus – Betriebsart wie vorher", b_soc: "Reserve im Backup-Modus",
    t_auto: "Ziel-Ladezustand automatisch", t_autoOn: "Ein – jetzt {v} aus der Prognose von Erzeugung und Verbrauch", t_autoWait: "Ein – wird beim nächsten Planungslauf berechnet", t_autoOff: "Aus – fester Ziel-Ladezustand", t_max: "Ziel-Ladezustand höchstens",
    a_caut: "Vorsicht lernen", a_cautOn: "Ein – Vorsicht jetzt {c} (1,0 = wie eingestellt)", a_cautOff: "Aus – Verbrauchszuschlag und PV-Prognose wie eingestellt", s_feedin: "Einspeisevergütung (0 = aus)", mis_title: "Fehlladung", mis_sum: "14 Tage: {k} kWh an {n} Tagen · Engpasstage {e}", mis_hint: "aus Netz = nachts aus dem Netz in den Speicher geladen; PV bei voll = am Tag darauf eingespeist, weil der Speicher voll war; Fehlladung = der kleinere der beiden Werte.", mis_day: "Tag", mis_grid: "aus Netz", mis_spill: "PV bei voll", mis_mis: "Fehlladung", mis_none: "Noch keine abgeschlossenen Tage.",
    tgt_auto: "Ziel automatisch {v} %", tgt_max: "höchstens {v} %", soc_same: "deckt sich mit Plan", lg_empty: "Speicher ohne Netzladen leer", 
    pv_reserved: "reservierte PV-Speicherung", 
    fb_limit: "Grenze", fb_target: "Soll", fb_actual: "Ist", fb_state: "Status", fb_read: "gelesen", fb_pending: "wird geprüft", fb_missing: "nicht gelesen",
    fb_mismatch: "abweichend", fb_changed: "von einem anderen System geändert", fb_not_written: "noch nicht geschrieben", fb_r_ongrid: "Entladegrenze netzparallel", fb_r_offgrid: "Inselgrenze",
    fb_r_upper: "Ladegrenze", fb_r_backup: "Reserve im Backup-Modus", fb_foot: "Zuletzt gelesen {t} · Grenzen alle 5 min, Netzzustand bei jeder Abfrage",
    m0: "Eigenverbrauch", m1: "Zeitsteuerung", m2: "Backup", m3: "Passiv", m14: "Alterungsmodus", r_written: "geschrieben {t}", r_locked: "Schreiben ist in den Optionen ausgeschaltet – der Wert wird erst geschrieben, wenn du es erlaubst.", r_err: "Nicht geschrieben: {e}",
    r_backup: "Backup-Reserve", r_min_on: "Mindestfüllstand netzgekoppelt", r_min_off: "Mindestfüllstand Inselbetrieb", r_min_hint: "Die Reserve sinkt nie unter {m} (Mindestfüllstand, einstellbar im Experten-Dashboard).", r_df: "Dunkelflaute", r_need: "Bedarf 12 h", r_max: "max. 48 h",
    r_past: "gemessen", r_future: "Prognose", r_threshold: "Schwelle",
    r_none: "Noch keine Verlaufs- oder Prognosedaten.",
    nav_back: "Früher", nav_fwd: "Später", nav_live: "Jetzt", nav_date: "Datum", nav_hourly: "Stundenwerte aus der Langzeitstatistik (Detailwerte für diesen Zeitraum nicht mehr gespeichert)",
    r_noForecast: "Keine aktuelle Prognose vom äußeren Regelkreis.",
  },
  en: {
    pick_desc: "Charge the battery from the grid when power is cheap (Tibber prices)",
    title: "Grid charging",
    off: "Off", limit: "Price limit", auto: "Automatic",
    st_off: "Off", st_no_prices: "No prices", st_no_data: "No data", st_full: "Target reached",
    st_waiting: "Waiting", st_planned: "Planned", st_charging: "Charging",
     st_enough: "Lasts", st_holding: "Holding", lg_reserve: "charging for the reserve", lg_hold: "holding (no discharge)", lg_est: "estimate (middle, 10–90 % band)", pc_hint: "Tap the chart to see the values of an hour.", pc_est: "{d} · estimate {v} (range {a}–{b})", pc_known: "{d} · {v}", pc_thr: "pays off up to {v}", lg_thr_est: "pays off up to, with estimate", lg_thr_solid: "pays off up to (decides, known prices)", lg_est_mid: "estimate (middle)", lg_est_band: "range 10–90 %", lg_est_band_cut: "range 10–90 % (cut at the top)", lg_now: "now", lg_cursor: "tapped hour", lg_thr_show: "pays off up to with estimate (not in the plan)", pc_thr_show: "with estimate {v}", est_why: "Reason: {e} – next try in 1 h", sp_t: "Adapt power", sp_on: "On – cheapest interval at up to {max}, equally priced ones share the power (at least {min})", sp_now: "; now {kw}", sp_off: "Off – every planned interval at {max}", pl_learn: "Quality check: {d} of 14 days checked – likely ready from {date} on.", pl_err: " Error so far {m} ct, “like today” {b} ct.", pl_ready: "Quality check: ready – {d} days checked, error {m} ct instead of {b} ct for “like today”.", pl_readyOff: " Switching on makes sense now.", pl_worse: "Quality check: {d} days checked, error {m} ct – not yet better than “like today” ({b} ct). Please wait.", pf_net: "Price forecast from the internet", pf_netOn: "On – spot prices and weather from Energy-Charts and Open-Meteo", pf_netOff: "Off – own prices only, no requests", pf_plan: "Use price forecast in the plan", pf_planOn: "On – the estimate counts in the plan", pf_planWait: "On – counts once the quality is proven", pf_planOff: "Off – estimate shown only", est_line: "Estimate: {s} · {q} · {p}", src_model: "weather model", src_level: "weather model, level {o} ct", src_profile: "own prices of recent weeks", src_yesterday: "like today", q_ok: "checked ({d} days, error {m} ct)", q_ok_bt: "proven in the backtest ({d} days, error {m} instead of {b} ct)", pl_ready_bt: "Quality check: ready after backtest – {d} days of the learned data, error {m} ct instead of {b} ct for “like today”; the live check goes on.", pl_bt_bad: " Backtest: {d} days, error {m} vs {b} ct – not better.", pl_veto: " The live check contradicts the backtest – only the live check counts.", q_learn: "checked on {d} of 14 days", q_bad: "not yet better than “tomorrow like today”", est_in_plan: "counts in the plan", est_not_plan: "does not count in the plan", est_offline: "internet not reachable – own prices", est_data: "Data: {a}",
    slot: "pays off up to (per interval)", below: "below its threshold", crit_ok: "Interval {t}: {p} ct – pays off up to {thr} ct, {d} ct to spare.", crit_no: "Best interval {t}: {p} ct – pays off only up to {thr} ct, {d} ct too expensive.", pred: "Predictive charging", predOn: "On – state of charge forecast from the learned consumption", predOff: "Off – charges up to the target state of charge", predNoProfile: "No consumption profile yet – needs a few days of statistics", s_margin: "Consumption margin", soc_fc: "State of charge (forecast)", soc_with: "with plan", soc_without: "without grid charging", empty: "empty at {t}", hint_pred: "Forecasts the state of charge up to the end of the known prices and charges only what replaces expensive grid power later.",
    priceNow: "Price now", avgPrice: "Avg. charge price", gridKwh: "Planned grid energy", cost: "Planned cost",
    chart: "Electricity price", unit: "ct/kWh", planned: "planned charging", line_limit: "Price limit", line_auto: "Worthwhile threshold",
    settings: "Settings",
    s_limit: "Price limit", s_target: "Target state of charge", s_power: "Charge power, maximum", s_spread: "Minimum spread",
    s_pv: "Credit PV forecast",
    control: "Apply on inverter",
    controlOn: "On – charge window is set",
    controlOff: "Off – planning only, no control",
    controlLocked: "Writing is disabled in the integration options",
    socLine: "State of charge {soc} % → target {target} %",
    pvLine: "PV forecast {pv} kWh lowers the target to {eff} %",
    source: "Prices: {src} · {step}-minute intervals",
    notFound: "No “grid charge plan” sensor found. Use integration 1.8.0b1 or newer, or set entity.",
    hint_limit: "Charges in the cheapest intervals below your price limit – only as much as is missing.",
    hint_auto: "Charges only when the price is clearly below the expensive hours; efficiency loss included.",
    hint_off: "The battery charges from solar only.",
    r_title: "Backup reserve & dark doldrums",
    r_auto: "Reserve automatic", r_autoOn: "calculated – the inverter is not changed yet", r_autoOff: "by hand – the value below is written to the inverter (on-grid discharge limit)",
    r_soc: "Reserve by hand",
    fb_title: "Inverter feedback", fb_net: "Grid", fb_grid: "On grid", fb_island: "Off grid – power cut", fb_fault: "Fault", fb_other: "State: {s}", st0: "Initialising", st1: "Waiting", st2: "Running", st6: "Update", st7: "Test", st8: "Self-check", st9: "Reset",
    fb_mode: "Active app mode", fb_mode_set: "set: {m}", fb_soc: "State of charge {s} % · available in a power cut ≈ {k}", fb_island_lbl: "Off-grid {v} %", fb_res_lbl: "Reserve {v} %",
    fb_stale: "read more than 15 min ago", fb_warn_island_above: "Off-grid limit is above the on-grid discharge limit", fb_warn_upper_below_target: "Charge limit is below the target state of charge – the target is not reached",
    b_mode: "Backup mode", b_modeOn: "On – app mode Backup, the inverter keeps the reserve", b_modeOff: "Off – app mode as before", b_soc: "Reserve in backup mode",
    t_auto: "Target state of charge automatic", t_autoOn: "On – now {v} from the forecast of generation and consumption", t_autoWait: "On – calculated at the next planning run", t_autoOff: "Off – fixed target state of charge", t_max: "Target state of charge at most",
    a_caut: "Learn caution", a_cautOn: "On – caution now {c} (1.0 = as set)", a_cautOff: "Off – consumption margin and PV forecast as set", s_feedin: "Feed-in tariff (0 = off)", mis_title: "Mis-charge", mis_sum: "14 days: {k} kWh on {n} days · short days {e}", mis_hint: "from grid = charged into the battery from the grid at night; PV at full = fed in the next day because the battery was full; mis-charge = the smaller of the two.", mis_day: "Day", mis_grid: "from grid", mis_spill: "PV at full", mis_mis: "Mis-charge", mis_none: "No finished days yet.",
    tgt_auto: "automatic target {v} %", tgt_max: "at most {v} %", soc_same: "same as plan", lg_empty: "battery empty without grid charging", 
    pv_reserved: "reserved for PV storage", 
    fb_limit: "Limit", fb_target: "Target", fb_actual: "Actual", fb_state: "Status", fb_read: "read", fb_pending: "checking", fb_missing: "not read",
    fb_mismatch: "differs", fb_changed: "changed by another system", fb_not_written: "not written yet", fb_r_ongrid: "On-grid discharge limit", fb_r_offgrid: "Off-grid limit",
    fb_r_upper: "Charge limit", fb_r_backup: "Reserve in backup mode", fb_foot: "Last read {t} · limits every 5 min, grid state at every poll",
    m0: "Self-use", m1: "Time mode", m2: "Backup", m3: "Passive", m14: "Ageing mode", r_written: "written {t}", r_locked: "Writing is off in the options – the value is written once you allow it.", r_err: "Not written: {e}",
    r_backup: "Backup reserve", r_min_on: "Minimum charge on the grid", r_min_off: "Minimum charge off-grid", r_min_hint: "The reserve never goes below {m} (minimum charge, set in the expert dashboard).", r_df: "Dark doldrums", r_need: "Need 12 h", r_max: "max. 48 h",
    r_past: "measured", r_future: "forecast", r_threshold: "Threshold",
    r_none: "No history or forecast data yet.",
    nav_back: "Earlier", nav_fwd: "Later", nav_live: "Now", nav_date: "Date", nav_hourly: "Hourly values from long-term statistics (detailed values for this period are no longer stored)",
    r_noForecast: "No current forecast from the outer control loop.",
  },
  zh: {
    pick_desc: "在电价低时从电网为电池充电（Tibber 电价）",
    title: "电网充电",
    off: "关闭", limit: "价格上限", auto: "自动",
    st_off: "关闭", st_no_prices: "无电价", st_no_data: "无数据", st_full: "已达目标",
    st_waiting: "等待中", st_planned: "已计划", st_charging: "充电中",
     st_enough: "充足", st_holding: "保持中", lg_reserve: "为备用电量充电", lg_hold: "保持（不放电）", lg_est: "估计（中值，10–90% 区间）", pc_hint: "点击图表查看某一小时的数值。", pc_est: "{d} · 估计 {v}（范围 {a}–{b}）", pc_known: "{d} · {v}", pc_thr: "划算上限 {v}", lg_thr_est: "划算上限（含估计）", lg_thr_solid: "划算上限（用于决策，已知电价）", lg_est_mid: "估计（中值）", lg_est_band: "范围 10–90 %", lg_est_band_cut: "范围 10–90 %（顶部截断）", lg_now: "现在", lg_cursor: "所点的小时", lg_thr_show: "划算上限（含估计，不计入计划）", pc_thr_show: "含估计 {v}", est_why: "原因：{e} – 1 小时后重试", sp_t: "调整功率", sp_on: "开 – 最便宜的时段最高 {max}，电价相同的时段平分功率（至少 {min}）", sp_now: "；当前 {kw}", sp_off: "关 – 每个计划时段均为 {max}", pl_learn: "质量检验：已验证 {d} / 14 天——预计 {date} 起可用。", pl_err: " 目前误差 {m} 分，“与今天相同” {b} 分。", pl_ready: "质量检验：已就绪——已验证 {d} 天，误差 {m} 分，“与今天相同”为 {b} 分。", pl_readyOff: " 现在可以打开。", pl_worse: "质量检验：已验证 {d} 天，误差 {m} 分——尚未优于“与今天相同”（{b} 分）。请再等等。", pf_net: "从互联网获取电价预测", pf_netOn: "开 – 来自 Energy-Charts 和 Open-Meteo 的现货价格与天气", pf_netOff: "关 – 仅用自有电价，不发出请求", pf_plan: "在计划中使用电价预测", pf_planOn: "开 – 估计值计入计划", pf_planWait: "开 – 质量证实后计入", pf_planOff: "关 – 估计值仅作显示", est_line: "估计：{s} · {q} · {p}", src_model: "天气模型", src_level: "天气模型，水平 {o} 分", src_profile: "近几周的自有电价", src_yesterday: "与今天相同", q_ok: "已验证（{d} 天，误差 {m} 分）", q_ok_bt: "回测已验证（{d} 天，误差 {m} 分，基准 {b} 分）", pl_ready_bt: "质量检验：回测后已就绪——学习数据 {d} 天，误差 {m} 分，“与今天相同”为 {b} 分；实时检验继续进行。", pl_bt_bad: " 回测：{d} 天，误差 {m} 对 {b} 分——并不更好。", pl_veto: " 实时检验与回测矛盾——仅以实时检验为准。", q_learn: "已验证 {d} / 14 天", q_bad: "尚未优于“明天同今天”", est_in_plan: "计入计划", est_not_plan: "不计入计划", est_offline: "无法连接互联网——使用自有电价", est_data: "数据：{a}",
    slot: "划算上限（每个时段）", below: "低于其阈值", crit_ok: "时段 {t}：{p} 欧分——划算上限 {thr} 欧分，富余 {d} 欧分。", crit_no: "最接近的时段 {t}：{p} 欧分——仅在 {thr} 欧分以下划算，贵了 {d} 欧分。", pred: "预测充电", predOn: "开——根据学习到的用电量预测荷电状态", predOff: "关——充电至目标荷电状态", predNoProfile: "尚无用电曲线——需要几天的统计数据", s_margin: "用电余量", soc_fc: "荷电状态（预测）", soc_with: "按计划", soc_without: "不进行电网充电", empty: "{t} 耗尽", hint_pred: "预测直到已知电价结束时的荷电状态，只充入之后能替代高价电网用电的电量。",
    priceNow: "当前电价", avgPrice: "平均充电电价", gridKwh: "计划购电量", cost: "计划费用",
    chart: "电价", unit: "欧分/kWh", planned: "计划充电", line_limit: "价格上限", line_auto: "划算阈值",
    settings: "设置",
    s_limit: "价格上限", s_target: "目标荷电状态", s_power: "最大充电功率", s_spread: "最小价差",
    s_pv: "抵扣光伏预测",
    control: "在逆变器上执行",
    controlOn: "开——已设置充电时段",
    controlOff: "关——仅计划，不控制",
    controlLocked: "集成选项中已禁用写入",
    socLine: "荷电状态 {soc}% → 目标 {target}%",
    pvLine: "光伏预测 {pv} kWh 将目标降至 {eff}%",
    source: "电价：{src} · {step} 分钟时段",
    notFound: "未找到“电网充电计划”传感器。请使用集成 1.8.0b1 或更新版本，或设置 entity。",
    hint_limit: "在低于价格上限的最便宜时段充电——只充到目标所缺的电量。",
    hint_auto: "只有当电价明显低于高价时段时才充电；已计入效率损失。",
    hint_off: "电池只用光伏充电。",
    r_title: "备用电量与无风无光",
    r_auto: "备用电量自动", r_autoOn: "计算值——暂不修改逆变器", r_autoOff: "手动——下方数值将写入逆变器（并网放电下限）",
    r_soc: "手动备用电量",
    fb_title: "逆变器反馈", fb_net: "电网", fb_grid: "并网运行", fb_island: "离网运行——停电", fb_fault: "故障", fb_other: "状态：{s}", st0: "初始化", st1: "等待", st2: "运行", st6: "升级", st7: "测试", st8: "自检", st9: "复位",
    fb_mode: "当前工作模式", fb_mode_set: "设定：{m}", fb_soc: "荷电状态 {s} % · 停电时可用 ≈ {k}", fb_island_lbl: "离网 {v} %", fb_res_lbl: "备用 {v} %",
    fb_stale: "读取已超过 15 分钟", fb_warn_island_above: "离网下限高于并网放电下限", fb_warn_upper_below_target: "充电上限低于目标荷电状态——无法达到目标",
    b_mode: "备用模式", b_modeOn: "开——运行模式为备用，逆变器保持备用电量", b_modeOff: "关——运行模式恢复为之前", b_soc: "备用模式备用电量",
    t_auto: "目标荷电状态自动", t_autoOn: "开——当前 {v}，来自发电和用电预测", t_autoWait: "开——在下次规划时计算", t_autoOff: "关——固定目标荷电状态", t_max: "目标荷电状态上限",
    a_caut: "学习谨慎度", a_cautOn: "开——当前谨慎度 {c}（1.0 = 按设定）", a_cautOff: "关——用电附加和光伏预测按设定", s_feedin: "馈网电价（0 = 关）", mis_title: "误充", mis_sum: "14 天：{n} 天共 {k} kWh · 短缺天数 {e}", mis_hint: "误充 = 夜间从电网充电，次日电池满时光伏馈网。", mis_day: "日期", mis_grid: "来自电网", mis_spill: "满时光伏", mis_mis: "误充", mis_none: "尚无完整的日子。",
    tgt_auto: "自动目标 {v} %", tgt_max: "上限 {v} %", soc_same: "与计划相同", lg_empty: "不进行电网充电时电池耗尽", 
    pv_reserved: "预留给光伏储能", 
    fb_limit: "限值", fb_target: "目标", fb_actual: "实际", fb_state: "状态", fb_read: "已读取", fb_pending: "检查中", fb_missing: "未读取",
    fb_mismatch: "不一致", fb_changed: "已被其他系统修改", fb_not_written: "尚未写入", fb_r_ongrid: "并网放电下限", fb_r_offgrid: "离网下限",
    fb_r_upper: "充电上限", fb_r_backup: "备用模式下的备用电量", fb_foot: "最近读取 {t} · 限值每 5 分钟，电网状态每次轮询",
    m0: "自发自用", m1: "时段模式", m2: "备用", m3: "被动", m14: "老化模式", r_written: "已写入 {t}", r_locked: "选项中已关闭写入——允许后才会写入该数值。", r_err: "未写入：{e}",
    r_backup: "备用电量", r_min_on: "并网最低电量", r_min_off: "离网最低电量", r_min_hint: "备用电量绝不低于 {m}（最低电量，可在专家仪表板中设置）。", r_df: "无风无光", r_need: "12 小时需求", r_max: "48 小时最高",
    r_past: "实测", r_future: "预测", r_threshold: "阈值",
    r_none: "尚无历史或预测数据。",
    nav_back: "更早", nav_fwd: "更晚", nav_live: "现在", nav_date: "日期", nav_hourly: "来自长期统计的小时值（该时段的详细数据已不再保存）",
    r_noForecast: "外部控制回路没有当前预测。",
  },
  ja: {
    pick_desc: "電気が安いときに系統から蓄電池を充電します（Tibber の価格）",
    title: "系統充電",
    off: "オフ", limit: "価格上限", auto: "自動",
    st_off: "オフ", st_no_prices: "価格なし", st_no_data: "データなし", st_full: "目標達成",
    st_waiting: "待機中", st_planned: "計画済み", st_charging: "充電中",
     st_enough: "十分", st_holding: "保持中", lg_reserve: "予備容量のための充電", lg_hold: "保持（放電しない）", lg_est: "推定（中央値、10–90% の幅）", pc_hint: "グラフをタップすると、その時間の値が表示されます。", pc_est: "{d} · 推定 {v}（幅 {a}–{b}）", pc_known: "{d} · {v}", pc_thr: "{v} まで有利", lg_thr_est: "有利な上限（推定を含む）", lg_thr_solid: "有利な上限（判断用・既知の価格）", lg_est_mid: "推定（中央値）", lg_est_band: "幅 10–90 %", lg_est_band_cut: "幅 10–90 %（上部を省略）", lg_now: "現在", lg_cursor: "タップした時間", lg_thr_show: "有利な上限（推定を含む・計画に反映しない）", pc_thr_show: "推定込み {v}", est_why: "理由：{e} – 1 時間後に再試行", sp_t: "出力を調整", sp_on: "オン – 最も安い時間帯は最大 {max}、同じ価格の時間帯で出力を分配（最低 {min}）", sp_now: "、現在 {kw}", sp_off: "オフ – 計画した各時間帯を {max} で充電", pl_learn: "精度検証：14 日中 {d} 日検証済み – {date} 頃から利用可能の見込み。", pl_err: " これまでの誤差 {m} ct、「今日と同じ」{b} ct。", pl_ready: "精度検証：準備完了 – {d} 日検証、誤差 {m} ct（「今日と同じ」は {b} ct）。", pl_readyOff: " 今オンにするのが適切です。", pl_worse: "精度検証：{d} 日検証、誤差 {m} ct – まだ「今日と同じ」（{b} ct）より良くありません。もう少しお待ちください。", pf_net: "インターネットから料金予測", pf_netOn: "オン – Energy-Charts と Open-Meteo の市場価格と天気", pf_netOff: "オフ – 自宅の料金のみ、問い合わせなし", pf_plan: "計画に料金予測を使用", pf_planOn: "オン – 推定を計画に反映", pf_planWait: "オン – 精度が確認されたら反映", pf_planOff: "オフ – 推定は表示のみ", est_line: "推定：{s} · {q} · {p}", src_model: "気象モデル", src_level: "気象モデル、水準 {o} ct", src_profile: "直近数週間の自宅料金", src_yesterday: "今日と同じ", q_ok: "検証済み（{d} 日、誤差 {m} ct）", q_ok_bt: "バックテストで検証済み（{d} 日、誤差 {m} ct、基準 {b} ct）", pl_ready_bt: "精度検証：バックテスト後に準備完了 – 学習データ {d} 日、誤差 {m} ct（「今日と同じ」は {b} ct）。実運用の検証を継続。", pl_bt_bad: " バックテスト：{d} 日、誤差 {m} 対 {b} ct – 良くない。", pl_veto: " 実運用の検証がバックテストと矛盾 – 実運用の検証のみ有効。", q_learn: "14 日中 {d} 日を検証", q_bad: "まだ「明日も今日と同じ」より良くない", est_in_plan: "計画に反映", est_not_plan: "計画に反映しない", est_offline: "インターネットに接続できません – 自宅の料金を使用", est_data: "データ：{a}",
    slot: "割安上限（区間ごと）", below: "しきい値未満", crit_ok: "区間 {t}：{p} ct ― {thr} ct まで割安、{d} ct の余裕。", crit_no: "最も近い区間 {t}：{p} ct ― 割安なのは {thr} ct まで、{d} ct 高すぎます。", pred: "予測充電", predOn: "オン ― 学習した消費から充電率を予測", predOff: "オフ ― 目標充電率まで充電", predNoProfile: "消費プロファイルがまだありません（数日分の統計が必要）", s_margin: "消費マージン", soc_fc: "充電率（予測）", soc_with: "計画あり", soc_without: "系統充電なし", empty: "{t} に空", hint_pred: "既知の価格の終わりまで充電率を予測し、後の高い系統電力を置き換える分だけ充電します。",
    priceNow: "現在の価格", avgPrice: "平均充電価格", gridKwh: "予定買電量", cost: "予定コスト",
    chart: "電力価格", unit: "ct/kWh", planned: "計画充電", line_limit: "価格上限", line_auto: "採算しきい値",
    settings: "設定",
    s_limit: "価格上限", s_target: "目標充電率", s_power: "最大充電電力", s_spread: "最小価格差",
    s_pv: "太陽光予測を見込む",
    control: "インバーターに反映",
    controlOn: "オン：充電時間帯を設定します",
    controlOff: "オフ：計画のみ、制御しません",
    controlLocked: "統合のオプションで書き込みが無効です",
    socLine: "充電率 {soc}% → 目標 {target}%",
    pvLine: "太陽光予測 {pv} kWh により目標を {eff}% に下げます",
    source: "価格：{src} · {step} 分区間",
    notFound: "「系統充電の計画」センサーが見つかりません。統合 1.8.0b1 以降を使うか、entity を設定してください。",
    hint_limit: "価格上限以下の最も安い区間で、目標まで足りない分だけ充電します。",
    hint_auto: "高価格時間帯より明らかに安いときだけ充電します。効率損失を含みます。",
    hint_off: "蓄電池は太陽光だけで充電します。",
    r_title: "バックアップ残量と暗い凪",
    r_auto: "残量の自動設定", r_autoOn: "計算値 – インバーターはまだ変更しません", r_autoOff: "手動 – 下の値をインバーターに書き込みます（系統連系時の放電下限）",
    r_soc: "手動の残量",
    fb_title: "インバーターからの応答", fb_net: "系統", fb_grid: "系統連系運転", fb_island: "自立運転 – 停電", fb_fault: "異常", fb_other: "状態：{s}", st0: "初期化", st1: "待機", st2: "運転", st6: "更新", st7: "テスト", st8: "自己診断", st9: "リセット",
    fb_mode: "有効な運転モード", fb_mode_set: "設定：{m}", fb_soc: "充電率 {s} % · 停電時に使用可能 ≈ {k}", fb_island_lbl: "自立 {v} %", fb_res_lbl: "残量 {v} %",
    fb_stale: "読み取りから15分以上経過", fb_warn_island_above: "自立運転の下限が系統連系時の放電下限より高い", fb_warn_upper_below_target: "充電上限が目標充電率より低い – 目標に届きません",
    b_mode: "バックアップモード", b_modeOn: "オン – 運転モードはバックアップ、インバーターが予備容量を保持", b_modeOff: "オフ – 運転モードは元に戻る", b_soc: "バックアップモードの予備容量",
    t_auto: "目標充電率を自動設定", t_autoOn: "オン – 発電と消費の予測から現在 {v}", t_autoWait: "オン – 次の計画時に計算", t_autoOff: "オフ – 固定の目標充電率", t_max: "目標充電率の上限",
    a_caut: "慎重度を学習", a_cautOn: "オン – 現在の慎重度 {c}（1.0 = 設定どおり）", a_cautOff: "オフ – 消費の余裕と太陽光予測は設定どおり", s_feedin: "売電価格（0 = オフ）", mis_title: "誤充電", mis_sum: "14 日間：{n} 日で {k} kWh · 不足日 {e}", mis_hint: "誤充電 = 夜に系統から充電し、翌日満充電で太陽光を売電。", mis_day: "日", mis_grid: "系統から", mis_spill: "満充電時の太陽光", mis_mis: "誤充電", mis_none: "完了した日はまだありません。",
    tgt_auto: "自動目標 {v} %", tgt_max: "上限 {v} %", soc_same: "計画と同じ", lg_empty: "系統充電なしで電池が空", 
    pv_reserved: "PV充電用に確保", 
    fb_limit: "限度", fb_target: "目標", fb_actual: "実際", fb_state: "状態", fb_read: "読み取り済み", fb_pending: "確認中", fb_missing: "未読み取り",
    fb_mismatch: "不一致", fb_changed: "他のシステムが変更", fb_not_written: "まだ書き込まれていません", fb_r_ongrid: "系統連系時の放電下限", fb_r_offgrid: "自立運転の下限",
    fb_r_upper: "充電上限", fb_r_backup: "バックアップモードの残量", fb_foot: "最終読み取り {t} · 限度は 5 分ごと、系統状態は毎回のポーリング",
    m0: "自家消費", m1: "時間モード", m2: "バックアップ", m3: "パッシブ", m14: "劣化モード", r_written: "書き込み {t}", r_locked: "オプションで書き込みがオフです。許可すると書き込まれます。", r_err: "書き込めませんでした：{e}",
    r_backup: "バックアップ残量", r_min_on: "系統連系時の最低残量", r_min_off: "自立運転時の最低残量", r_min_hint: "予備容量は {m} を下回りません（最低残量、エキスパートダッシュボードで設定）。", r_df: "暗い凪", r_need: "12 時間の必要量", r_max: "48 時間最大",
    r_past: "実測", r_future: "予測", r_threshold: "しきい値",
    r_none: "履歴や予測のデータはまだありません。",
    nav_back: "前へ", nav_fwd: "次へ", nav_live: "現在", nav_date: "日付", nav_hourly: "長期統計の1時間値（この期間の詳細値はもう保存されていません）",
    r_noForecast: "外側の制御ループからの最新予測がありません。",
  },
  // nl:begin GC_TEXT (generated by tools/build_translations.py)
  "nl": {
    "pick_desc": "De batterij uit het net laden als stroom goedkoop is (Tibber-prijzen)",
    "title": "Laden uit het net",
    "off": "Uit",
    "limit": "Prijsgrens",
    "auto": "Automatisch",
    "st_off": "Uit",
    "st_no_prices": "Geen prijzen",
    "st_no_data": "Geen gegevens",
    "st_full": "Doel bereikt",
    "st_waiting": "Wacht",
    "st_planned": "Gepland",
    "st_charging": "Laden",
    "st_enough": "Houdt het vol",
    "st_holding": "Vasthouden",
    "lg_reserve": "laden voor de reserve",
    "lg_hold": "vasthouden (niet ontladen)",
    "lg_est": "schatting (midden, band 10–90 %)",
    "pc_hint": "Tik in de grafiek om de waarden van een uur te zien.",
    "pc_est": "{d} · schatting {v} (spreiding {a}–{b})",
    "pc_known": "{d} · {v}",
    "pc_thr": "loont tot {v}",
    "lg_thr_est": "loont tot, met schatting",
    "lg_thr_solid": "loont tot (beslist, bekende prijzen)",
    "lg_est_mid": "schatting (midden)",
    "lg_est_band": "bereik 10–90 %",
    "lg_est_band_cut": "bereik 10–90 % (bovenaan afgesneden)",
    "lg_now": "nu",
    "lg_cursor": "aangetikt uur",
    "lg_thr_show": "loont tot met schatting (telt niet in het plan)",
    "pc_thr_show": "met schatting {v}",
    "est_why": "Reden: {e} – nieuwe poging over 1 u",
    "sp_t": "Vermogen aanpassen",
    "sp_on": "Aan – goedkoopste interval met tot {max}, even dure intervallen delen het vermogen (minstens {min})",
    "sp_now": "; nu {kw}",
    "sp_off": "Uit – elk gepland interval met {max}",
    "pl_learn": "Kwaliteitscontrole: {d} van 14 dagen gecontroleerd – waarschijnlijk vanaf {date} klaar.",
    "pl_err": " Afwijking tot nu toe {m} ct, „zoals vandaag” {b} ct.",
    "pl_ready": "Kwaliteitscontrole: klaar – {d} dagen gecontroleerd, afwijking {m} ct in plaats van {b} ct bij „zoals vandaag”.",
    "pl_readyOff": " Inschakelen is nu zinvol.",
    "pl_worse": "Kwaliteitscontrole: {d} dagen gecontroleerd, afwijking {m} ct – nog niet beter dan „zoals vandaag” ({b} ct). Nog even wachten.",
    "pf_net": "Prijsprognose via internet",
    "pf_netOn": "Aan – beursprijzen en weer van Energy-Charts en Open-Meteo",
    "pf_netOff": "Uit – alleen eigen prijzen, geen aanvragen",
    "pf_plan": "Prijsprognose in het plan gebruiken",
    "pf_planOn": "Aan – de schatting telt mee in het plan",
    "pf_planWait": "Aan – telt mee zodra de kwaliteit bewezen is",
    "pf_planOff": "Uit – schatting alleen ter informatie",
    "est_line": "Schatting: {s} · {q} · {p}",
    "src_model": "weermodel",
    "src_level": "weermodel, niveau {o} ct",
    "src_profile": "eigen prijzen van de afgelopen weken",
    "src_yesterday": "zoals vandaag",
    "q_ok": "gecontroleerd ({d} dagen, afwijking {m} ct)",
    "q_ok_bt": "bewezen in de nabeoordeling ({d} dagen, afwijking {m} in plaats van {b} ct)",
    "pl_ready_bt": "Kwaliteitscontrole: klaar na nabeoordeling – {d} dagen van de geleerde gegevens, afwijking {m} ct in plaats van {b} ct bij „zoals vandaag”; de lopende controle gaat door.",
    "pl_bt_bad": " Nabeoordeling: {d} dagen, afwijking {m} tegen {b} ct – niet beter.",
    "pl_veto": " De lopende controle spreekt de nabeoordeling tegen – alleen de lopende controle telt.",
    "q_learn": "gecontroleerd op {d} van 14 dagen",
    "q_bad": "nog niet beter dan „morgen zoals vandaag”",
    "est_in_plan": "telt mee in het plan",
    "est_not_plan": "telt niet mee in het plan",
    "est_offline": "internet niet bereikbaar – eigen prijzen",
    "est_data": "Gegevens: {a}",
    "slot": "loont tot (per interval)",
    "below": "onder de drempel",
    "crit_ok": "Interval {t}: {p} ct – loont tot {thr} ct, {d} ct marge.",
    "crit_no": "Beste interval {t}: {p} ct – loont alleen tot {thr} ct, {d} ct te duur.",
    "pred": "Vooruitziend laden",
    "predOn": "Aan – prognose van het laadniveau uit het geleerde verbruik",
    "predOff": "Uit – laadt tot het doel-laadniveau",
    "predNoProfile": "Nog geen verbruiksprofiel – daarvoor zijn een paar dagen statistieken nodig",
    "s_margin": "Verbruiksmarge",
    "soc_fc": "Laadniveau (prognose)",
    "soc_with": "met plan",
    "soc_without": "zonder laden uit het net",
    "empty": "leeg om {t}",
    "hint_pred": "Voorspelt het laadniveau tot het einde van de bekende prijzen en laadt alleen wat later dure netstroom vervangt.",
    "priceNow": "Prijs nu",
    "avgPrice": "Gem. laadprijs",
    "gridKwh": "Geplande netenergie",
    "cost": "Geplande kosten",
    "chart": "Stroomprijs",
    "unit": "ct/kWh",
    "planned": "gepland laden",
    "line_limit": "Prijsgrens",
    "line_auto": "Rendabiliteitsdrempel",
    "settings": "Instellingen",
    "s_limit": "Prijsgrens",
    "s_target": "Doel-laadniveau",
    "s_power": "Laadvermogen, maximaal",
    "s_spread": "Minimaal prijsverschil",
    "s_pv": "Zonneprognose meetellen",
    "control": "Op omvormer toepassen",
    "controlOn": "Aan – laadvenster is ingesteld",
    "controlOff": "Uit – alleen plannen, geen sturing",
    "controlLocked": "Schrijven is uitgeschakeld in de opties van de integratie",
    "socLine": "Laadniveau {soc} % → doel {target} %",
    "pvLine": "Zonneprognose {pv} kWh verlaagt het doel naar {eff} %",
    "source": "Prijzen: {src} · intervallen van {step} minuten",
    "notFound": "Geen sensor “Laadplan net” gevonden. Gebruik integratie 1.8.0b1 of nieuwer, of stel entity in.",
    "hint_limit": "Laadt in de goedkoopste intervallen onder je prijsgrens – alleen zoveel als er ontbreekt.",
    "hint_auto": "Laadt alleen als de prijs duidelijk onder de dure uren ligt; rendementsverlies inbegrepen.",
    "hint_off": "De batterij laadt alleen met zonnestroom.",
    "r_title": "Back-upreserve & donkere windstilte",
    "r_auto": "Reserve automatisch",
    "r_autoOn": "berekend – de omvormer wordt nog niet gewijzigd",
    "r_autoOff": "handmatig – de waarde hieronder wordt naar de omvormer geschreven (ontlaadgrens net)",
    "r_soc": "Reserve handmatig",
    "fb_title": "Terugmelding omvormer",
    "fb_net": "Net",
    "fb_grid": "Op het net",
    "fb_island": "Los van het net – stroomstoring",
    "fb_fault": "Storing",
    "fb_other": "Toestand: {s}",
    "st0": "Initialiseren",
    "st1": "Wacht",
    "st2": "In bedrijf",
    "st6": "Bijwerken",
    "st7": "Test",
    "st8": "Zelftest",
    "st9": "Resetten",
    "fb_mode": "Actieve app-modus",
    "fb_mode_set": "ingesteld: {m}",
    "fb_soc": "Laadniveau {s} % · beschikbaar bij stroomstoring ≈ {k}",
    "fb_island_lbl": "Eilandbedrijf {v} %",
    "fb_res_lbl": "Reserve {v} %",
    "fb_stale": "meer dan 15 min geleden gelezen",
    "fb_warn_island_above": "De grens voor eilandbedrijf ligt boven de ontlaadgrens net",
    "fb_warn_upper_below_target": "De laadgrens ligt onder het doel-laadniveau – het doel wordt niet bereikt",
    "b_mode": "Back-upmodus",
    "b_modeOn": "Aan – app-modus Back-up, de omvormer houdt de reserve vast",
    "b_modeOff": "Uit – app-modus zoals voorheen",
    "b_soc": "Reserve in back-upmodus",
    "t_auto": "Doel-laadniveau automatisch",
    "t_autoOn": "Aan – nu {v} uit de prognose van opwek en verbruik",
    "t_autoWait": "Aan – berekend bij de volgende planning",
    "t_autoOff": "Uit – vast doel-laadniveau",
    "t_max": "Doel-laadniveau maximaal",
    "a_caut": "Voorzichtigheid leren",
    "a_cautOn": "Aan – voorzichtigheid nu {c} (1,0 = zoals ingesteld)",
    "a_cautOff": "Uit – verbruiksmarge en zonneprognose zoals ingesteld",
    "s_feedin": "Terugleververgoeding (0 = uit)",
    "mis_title": "Onnodige netlading",
    "mis_sum": "14 dagen: {k} kWh op {n} dagen · tekortdagen {e}",
    "mis_hint": "uit het net = ’s nachts uit het net in de batterij geladen; PV bij vol = de volgende dag teruggeleverd omdat de batterij vol was; onnodige netlading = de kleinste van de twee.",
    "mis_day": "Dag",
    "mis_grid": "uit het net",
    "mis_spill": "PV bij volle batterij",
    "mis_mis": "Onnodige netlading",
    "mis_none": "Nog geen afgeronde dagen.",
    "tgt_auto": "automatisch doel {v} %",
    "tgt_max": "maximaal {v} %",
    "soc_same": "gelijk aan plan",
    "lg_empty": "batterij leeg zonder laden uit het net",
    "pv_reserved": "gereserveerd voor zonnestroom",
    "fb_limit": "Grens",
    "fb_target": "Doel",
    "fb_actual": "Werkelijk",
    "fb_state": "Status",
    "fb_read": "gelezen",
    "fb_pending": "wordt gecontroleerd",
    "fb_missing": "niet gelezen",
    "fb_mismatch": "wijkt af",
    "fb_changed": "gewijzigd door een ander systeem",
    "fb_not_written": "nog niet geschreven",
    "fb_r_ongrid": "Ontlaadgrens net",
    "fb_r_offgrid": "Grens eilandbedrijf",
    "fb_r_upper": "Laadgrens",
    "fb_r_backup": "Reserve in back-upmodus",
    "fb_foot": "Laatst uitgelezen {t} · grenzen elke 5 min, nettoestand bij elke uitlezing",
    "m0": "Eigen verbruik",
    "m1": "Tijdmodus",
    "m2": "Back-up",
    "m3": "Passief",
    "m14": "Verouderingsmodus",
    "r_written": "geschreven {t}",
    "r_locked": "Schrijven staat uit in de opties – de waarde wordt geschreven zodra je het toestaat.",
    "r_err": "Niet geschreven: {e}",
    "r_backup": "Back-upreserve",
    "r_min_on": "Minimale lading aan het net",
    "r_min_off": "Minimale lading eilandbedrijf",
    "r_min_hint": "De reserve komt nooit onder {m} (minimale lading, in te stellen in het expertdashboard).",
    "r_df": "Donkere windstilte",
    "r_need": "Behoefte 12 u",
    "r_max": "max. 48 u",
    "r_past": "gemeten",
    "r_future": "prognose",
    "r_threshold": "Drempel",
    "r_none": "Nog geen geschiedenis of prognosegegevens.",
    "nav_back": "Eerder",
    "nav_fwd": "Later",
    "nav_live": "Nu",
    "nav_date": "Datum",
    "nav_hourly": "Uurwaarden uit de langetermijnstatistieken (gedetailleerde waarden voor deze periode zijn niet meer opgeslagen)",
    "r_noForecast": "Geen actuele prognose van de buitenste regelkring.",
  },
  // nl:end GC_TEXT
};

// Card language: German, Chinese, Japanese or English (every other language → English).
const GC_LOCALES = { de: "de-DE", en: "en-US", zh: "zh-CN", ja: "ja-JP", nl: "nl-NL" };
// Help button: opens the user guide (served by the integration) at the section of this card.
function gcHelp(lang, section) {
  const page = lang === "de" ? "de" : lang === "zh" ? "zh-Hans" : lang === "nl" ? "nl" : "en";
  const label = ({ de: "Hilfe", en: "Help", zh: "帮助", ja: "ヘルプ", nl: "Help" })[lang] || "Help";
  return `<a class="help" href="/ampere_modbus/help/${page}.html#${section}" target="_blank" rel="noopener" aria-label="${label}" title="${label}"><span aria-hidden="true">?</span></a>`;
}

function gcLang(hass) {
  const code = String(hass?.locale?.language || hass?.language || "en").toLowerCase();
  if (code.startsWith("de")) return "de";
  if (code.startsWith("zh")) return "zh";
  if (code.startsWith("ja")) return "ja";
  if (code.startsWith("nl")) return "nl";
  return "en";
}

// Theme colours: accent for planned charging and reserve, purple for dark doldrums.
const GC_ACCENT = "var(--primary-color, #03a9f4)";
const GC_DF = "var(--purple-color, #926bc7)";
// Charging only for the reserve, and holding the charge in cheap intervals.
const GC_RESV = "var(--orange-color, #ff9800)";
const GC_HOLD = "var(--teal-color, #009688)";
// Colour of the status pill per plan state (always shown with its text).
const GC_STATUS_COLOR = {
  charging: "var(--success-color, #43a047)", planned: GC_ACCENT, waiting: "var(--warning-color, #ffa600)",
  holding: GC_HOLD,
  full: "var(--success-color, #43a047)", enough: "var(--success-color, #43a047)", off: "var(--disabled-text-color, #9e9e9e)",
  no_prices: "var(--error-color, #db4437)", no_data: "var(--error-color, #db4437)",
};

const gcEsc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// Learning progress: one bar per learner (format from learning.py: id, pct, have, need, unit).
const GC_LEARN_TEXT = {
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
  // nl:begin GC_LEARN_TEXT (generated by tools/build_translations.py)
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
  // nl:end GC_LEARN_TEXT
};
function gcLearn(items, lang, esc, num) {
  if (!Array.isArray(items) || !items.length) return "";
  const T = GC_LEARN_TEXT[lang] || GC_LEARN_TEXT.en;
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

class SajGridChargeCard extends HTMLElement {
  /** Default configuration for the card picker (everything is found automatically). */
  static getStubConfig() { return {}; }

  /** Store the YAML configuration of the card. */
  setConfig(config) {
    this._config = { hours: 36, history_hours: 48, ...(config || {}) };
    this._rEnd = null;   // end of the shown reserve history in ms; null = live with forecast
    this._hist = null;
    this._histAt = 0;
    this._dragging = false;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }

  /** Approximate height in rows for the masonry dashboard. */
  getCardSize() { return 9; }

  /** Card added to the page: create the shadow DOM and watch the width. */
  connectedCallback() {
    if (!this._ro && window.ResizeObserver) {
      this._ro = new ResizeObserver(() => {
        const w = this.clientWidth;
        if (w && Math.abs(w - (this._lastW || 0)) > 8 && !this._dragging) { this._lastW = w; this._render(); }
      });
    }
    this._ro?.observe(this);
  }

  /** Card removed: stop observers and timers. */
  disconnectedCallback() { this._ro?.disconnect(); }
  /** Size hints for the sections dashboard. */
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

  /** Home Assistant pushes a new state object; re-render only if our data changed. */
  set hass(hass) {
    this._hass = hass;
    const id = this._entityId();
    const st = id ? hass.states[id] : undefined;
    // Also re-render when the own price forecast or its switches change (separate entities).
    const e = st?.attributes?.entities || {};
    const more = [this._pfId, e.price_internet, e.price_plan].map((x) => (x ? hass.states[x] : undefined));
    if (st === this._lastState && this._rendered && more.every((m, i) => m === this._lastMore?.[i])) return;
    this._lastState = st;
    this._lastMore = more;
    if (this._dragging) return;
    this._render();
  }

  /** Card language (de/en/zh/ja) from the viewer's profile. */
  _lang() { return gcLang(this._hass); }
  /** Locale for number, date and time formatting. */
  _loc() { return GC_LOCALES[this._lang()]; }
  // Backend texts come in every language; show the viewer's, else the system language.
  _msg(all, fallback) { return (all && all[{ zh: "zh-Hans" }[this._lang()] || this._lang()]) || fallback || ""; }
  /** Translated UI text for key, with {placeholders} filled in. */
  _t(k, vars) {
    let s = GC_TEXT[this._lang()][k] ?? GC_TEXT.en[k] ?? k;
    if (vars) for (const [a, b] of Object.entries(vars)) s = s.replace(`{${a}}`, b);
    return s;
  }

  /** Entity id of the plan sensor (configured or found by its marker attribute). */
  _entityId() {
    if (this._config?.entity) return this._config.entity;
    if (this._autoId && this._hass?.states[this._autoId]) return this._autoId;
    const hit = Object.values(this._hass?.states || {}).find((s) => s.attributes?.ampere_grid_charge === true);
    this._autoId = hit?.entity_id;
    return this._autoId;
  }

  /** Attributes of the own price forecast sensor (R05), or null. */
  _priceFc() {
    if (this._pfId && this._hass?.states[this._pfId]) return this._hass.states[this._pfId].attributes;
    const hit = Object.values(this._hass?.states || {}).find((s) => s.attributes?.ampere_price_forecast === true);
    this._pfId = hit?.entity_id;
    return hit?.attributes || null;
  }

  /** Number formatted for the card language, optionally with unit; '–' for missing values. */
  _num(v, d = 1, unit = "") {
    if (v === null || v === undefined || v === "" || Number.isNaN(Number(v))) return "–";
    const s = Number(v).toLocaleString(this._loc(), { minimumFractionDigits: d, maximumFractionDigits: d });
    return unit ? `${s} ${unit}` : s;
  }

  /** Clock time (hh:mm) in the card locale. */
  _time(iso) {
    const d = new Date(iso);
    return d.toLocaleTimeString(this._loc(), { hour: "2-digit", minute: "2-digit" });
  }

  // ------------------------------------------------------------------ actions
  _call(domain, service, data) {
    return this._hass.callService(domain, service, data)
      // Success: an old error must not hide the live status any more.
      .then(() => { if (this._error) { this._error = null; this._render(); } })
      .catch((err) => {
        this._error = err?.message || String(err);
        // The same value may be sent again right away after an error.
        if (this._sent) for (const k of Object.keys(this._sent)) if (this._attrs?.entities?.[k] === data?.entity_id) delete this._sent[k];
        this._render();
      });
  }

  /** Switch the mode select (sends the option key off/limit/auto). */
  _setMode(mode) {
    const id = this._attrs?.entities?.mode;
    if (!id) return;
    this._error = null;
    this._call("select", "select_option", { entity_id: id, option: mode });
  }

  /** Set one number entity from a slider. */
  _setNumber(key, value) {
    const id = this._attrs?.entities?.[key];
    if (!id) return;
    // The slider reports the end of a drag more than once (change, pointer up, blur): send each value once.
    const v = Number(value), now = Date.now(), last = (this._sent ||= {})[key];
    if (last && last.v === v && now - last.t < 3000) return;
    this._sent[key] = { v, t: now };
    this._error = null;
    this._call("number", "set_value", { entity_id: id, value: v });
  }

  /** Switch predictive charging on or off. */
  _setPredictive(on) {
    const id = this._attrs?.entities?.predictive;
    if (id) { this._error = null; this._call("switch", on ? "turn_on" : "turn_off", { entity_id: id }); }
  }

  /** Turn the control switch on or off. */
  _setActive(on) {
    const id = this._attrs?.entities?.active;
    if (id) { this._error = null; this._call("switch", on ? "turn_on" : "turn_off", { entity_id: id }); }
  }

  // ------------------------------------------------------------------ chart
  _chart(a) {
    // Plan mark: 1 charging for price, 2 charging for the reserve, 3 holding.
    const rows = (a.prices || []).map(([t, p, sel, thr, kw]) => ({ t: new Date(t), p: Number(p),
      sel: sel === 1 || sel === 2 || sel === true, resv: sel === 2, hold: sel === 3,
      thr: thr === null || thr === undefined ? null : Number(thr),
      kw: kw === null || kw === undefined ? null : Number(kw) }));
    const now = new Date();
    const until = new Date(now.getTime() + this._config.hours * 3600e3);
    const data = rows.filter((r) => r.t <= until);
    if (!data.length) return `<div class="empty">–</div>`;
    // Own price forecast (R05) after the known prices: band P10–P90 and dashed middle (P50).
    const pf = this._priceFc();
    const knownEnd = rows[rows.length - 1].t.getTime() + (rows.length > 1 ? rows[1].t - rows[0].t : 3600e3);
    // The estimate gets its own stretch after the known prices (at least 24 h, at most 48 h from now),
    // so it stays visible also after tomorrow's prices are published (then known for about 35 h).
    const estUntil = Math.max(until.getTime(), Math.min(now.getTime() + 48 * 3600e3, knownEnd + 24 * 3600e3));
    const est = (pf?.points || []).map(([t, p10, p50, p90]) => ({ t: new Date(t).getTime(), p10: Number(p10), p50: Number(p50), p90: Number(p90) }))
      .filter((e) => e.t >= knownEnd && e.t < estUntil && [e.p10, e.p50, e.p90].every(Number.isFinite));
    // width in real pixels so the text is not distorted
    const host = this.clientWidth || 600;
    const W = Math.max(260, Math.round((host >= 700 ? host * 0.6 : host) - 36));
    const H = host >= 700 ? 220 : 190, L = 30, R = 6, T = 10, B = 24;
    // Limit mode: one line; automatic mode: each interval's own "pays off up to" price as steps.
    const line = a.mode === "limit" ? Number(a.price_limit) : null;
    const steps = a.mode === "auto" ? data.filter((r) => r.thr != null && Number.isFinite(r.thr)) : [];
    const t0Known = data[0].t.getTime();
    const step = data.length > 1 ? data[1].t - data[0].t : 3600e3;
    // "Pays off up to" for the estimated hours (only while the estimate counts in the plan): dotted.
    const estThr = a.mode === "auto" ? (a.est_thresholds || []).map(([t, v]) => ({ t: new Date(t).getTime(), v: Number(v) }))
      .filter((r) => Number.isFinite(r.t) && Number.isFinite(r.v) && r.t >= knownEnd && r.t < estUntil) : [];
    // Estimate not in the plan: the same line over the known intervals as it would be with the estimate.
    const showThr = a.mode === "auto" ? (a.show_thresholds || []).map(([t, v]) => ({ t: new Date(t).getTime(), v: Number(v) }))
      .filter((r) => Number.isFinite(r.t) && Number.isFinite(r.v) && r.t >= t0Known && r.t < knownEnd
        && r.t >= (steps.length ? steps[steps.length - 1].t.getTime() + step : t0Known)) : [];
    const vals = data.map((r) => r.p).concat(line != null && !Number.isNaN(line) ? [line] : [], steps.map((r) => r.thr), estThr.map((r) => r.v), showThr.map((r) => r.v),
      est.map((e) => e.p50), est.map((e) => e.p10));
    let lo = Math.min(0, ...vals), hi = Math.max(...vals);
    // The 90 % edge of the band counts only up to 1.3 × the rest; above that the band is cut at the top.
    const p90max = est.length ? Math.max(...est.map((e) => e.p90)) : -Infinity;
    const clipped = p90max > hi * 1.3;
    hi = Math.max(hi, Math.min(p90max, hi * 1.3));
    if (hi - lo < 1) hi = lo + 1;
    hi += (hi - lo) * 0.08;
    const y = (v) => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
    const t0 = data[0].t.getTime();
    const t1 = Math.max(data[data.length - 1].t.getTime() + step, est.length ? est[est.length - 1].t + 3600e3 : 0);
    const x = (t) => L + (W - L - R) * ((t - t0) / (t1 - t0));
    const bw = Math.max(1, x(t0 + step) - x(t0) - (step <= 900e3 ? 0.6 : 1.5));
    const bars = data.map((r) => {
      const x0 = x(r.t.getTime()), yv = y(r.p), y0 = y(Math.max(lo, 0));
      const top = Math.min(yv, y0), h = Math.max(1, Math.abs(y0 - yv));
      // Unselected intervals below their own threshold are marked as "would pay off".
      const lim = a.mode === "limit" ? line : r.thr;
      const below = !r.sel && lim != null && Number.isFinite(lim) && r.p <= lim;
      const cls = r.resv ? "bar sel resv" : r.sel ? "bar sel" : r.hold ? "bar hold"
        : r.t.getTime() + step < now.getTime() ? "bar past" : below ? "bar ok" : "bar";
      const tip = `${this._time(r.t)} · ${this._num(r.p, 1, "ct/kWh")}${r.thr != null && a.mode === "auto" ? ` · ${this._t("slot")} ${this._num(r.thr, 1)}` : ""}`;
      return `<rect class="${cls}" x="${x0.toFixed(1)}" y="${top.toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}"><title>${gcEsc(tip)}</title></rect>`;
    }).join("");
    const ticks = [];
    const first = new Date(t0); first.setMinutes(0, 0, 0);
    for (let t = first.getTime(); t <= t1; t += 3600e3) {
      const d = new Date(t);
      // Every 3 h; every 6 h when the chart spans more than 40 h (estimate shown), so labels do not overlap.
      if (t < t0 || d.getHours() % (t1 - t0 > 40 * 3600e3 ? 6 : 3)) continue;
      const lbl = d.getHours() === 0 ? d.toLocaleDateString(this._loc(), { weekday: "short" }) : `${String(d.getHours()).padStart(2, "0")}`;
      ticks.push(`<line class="grid" x1="${x(t)}" x2="${x(t)}" y1="${T}" y2="${H - B}"/><text class="tick" x="${x(t)}" y="${H - 8}" text-anchor="middle">${gcEsc(lbl)}</text>`);
    }
    const nowX = now.getTime() >= t0 && now.getTime() <= t1 ? `<line class="now" x1="${x(now.getTime())}" x2="${x(now.getTime())}" y1="${T - 4}" y2="${H - B}"/>` : "";
    let lineSvg = line != null && !Number.isNaN(line)
      ? `<line class="limit" x1="${L}" x2="${W - R}" y1="${y(line)}" y2="${y(line)}"/><text class="limit-t" x="${W - R}" y="${y(line) - 4}" text-anchor="end">${gcEsc(this._t("line_limit"))} ${gcEsc(this._num(line, 1))}</text>`
      : "";
    if (steps.length) {
      // Stepped line: horizontal over each interval, vertical between them.
      let d = "";
      steps.forEach((r, i) => {
        const xa = x(r.t.getTime()), xb = x(r.t.getTime() + step), yy = y(r.thr).toFixed(1);
        d += `${i === 0 || r.t.getTime() - steps[i - 1].t.getTime() > step ? "M" : "L"}${xa.toFixed(1)},${yy}L${xb.toFixed(1)},${yy}`;
      });
      lineSvg = `<path class="limit steps" d="${d}"/>`;
    }
    if (estThr.length || showThr.length) {
      // One dotted line: over the known intervals (if the estimate does not count in the plan) and on
      // over the estimated hours; otherwise it starts where the last solid step ends.
      // It starts where the last solid step ends (same height) and goes on as steps, so the line has no gap.
      const last = steps.length ? steps[steps.length - 1] : null;
      const pts = showThr.map((r) => ({ a: r.t, b: r.t + step, v: r.v })).concat(estThr.map((r) => ({ a: r.t, b: r.t + 3600e3, v: r.v })));
      let d = "", endT = null;
      if (last && pts.length && pts[0].a - (last.t.getTime() + step) <= 60e3) {
        d = `M${x(last.t.getTime() + step).toFixed(1)},${y(last.thr).toFixed(1)}`;
        endT = last.t.getTime() + step;
      }
      pts.forEach((r) => {
        const yy = y(r.v).toFixed(1);
        d += `${!d || (endT != null && r.a - endT > 60e3) ? "M" : "L"}${x(r.a).toFixed(1)},${yy}L${x(r.b).toFixed(1)},${yy}`;
        endT = r.b;
      });
      lineSvg += `<path class="limit steps estthr" d="${d}"/>`;
    }
    let estSvg = "";
    if (est.length) {
      const band = est.map((e) => { const top = y(Math.min(e.p90, hi)); return `<rect class="estband" x="${x(e.t).toFixed(1)}" y="${top.toFixed(1)}" width="${Math.max(1, x(e.t + 3600e3) - x(e.t)).toFixed(1)}" height="${Math.max(1, y(e.p10) - top).toFixed(1)}"><title>${gcEsc(`${this._time(new Date(e.t))} · ${this._num(e.p50, 1, "ct/kWh")} (${this._num(e.p10, 1)}–${this._num(e.p90, 1)})`)}</title></rect>`; }).join("");
      let d = "";
      est.forEach((e, i) => { d += `${i ? "L" : "M"}${x(e.t).toFixed(1)},${y(e.p50).toFixed(1)}L${x(e.t + 3600e3).toFixed(1)},${y(e.p50).toFixed(1)}`; });
      estSvg = `${band}<path class="estmid" d="${d}"/>`;
    }
    const yt = [0, 0.25, 0.5, 0.75, 1].map((f) => lo + (hi - lo) * f).map((v) => `<text class="tick" x="${L - 5}" y="${y(v) + 4}" text-anchor="end">${Math.round(v)}</text>`).join("");
    // Tap readout: remember the scale; the chosen hour stays marked across re-renders.
    this._pc = { t0, t1, L, R, W };
    const sel = this._pcSel != null && this._pcSel >= t0 && this._pcSel < t1 ? this._pcSel : null;
    let readout = this._t("pc_hint"), cursor = "";
    if (sel != null) {
      const k = data.find((r) => r.t.getTime() <= sel && sel < r.t.getTime() + step);
      const e = k ? null : est.find((p) => p.t <= sel && sel < p.t + 3600e3);
      const at = k ? k.t : e ? new Date(e.t) : null;
      if (at) {
        const d = `${at.toLocaleDateString(this._loc(), { weekday: "short" })} ${this._time(at)}`;
        if (k) {
          const lim = a.mode === "limit" ? line : k.thr;
          readout = this._t("pc_known", { d, v: this._num(k.p, 1, "ct/kWh") })
            + (k.sel ? ` · ${this._t("planned")}${k.kw != null ? ` ${this._num(k.kw, 1, "kW")}` : ""}` : k.hold ? ` · ${this._t("lg_hold")}` : "")
            + (lim != null && Number.isFinite(lim) ? ` · ${this._t("pc_thr", { v: this._num(lim, 1) })}` : "")
            + ((st) => st ? ` · ${this._t("pc_thr_show", { v: this._num(st.v, 1) })}` : "")(showThr.find((r) => r.t === k.t.getTime()));
        } else {
          const et = estThr.find((r) => r.t === e.t);
          readout = this._t("pc_est", { d, v: this._num(e.p50, 1, "ct/kWh"), a: this._num(e.p10, 1), b: this._num(e.p90, 1) })
            + (et ? ` · ${this._t("pc_thr", { v: this._num(et.v, 1) })}` : "");
        }
        const cx = x(at.getTime() + (k ? step : 3600e3) / 2).toFixed(1);
        cursor = `<line class="cursor" x1="${cx}" x2="${cx}" y1="${T}" y2="${H - B}"/>`;
      }
    }
    return `<div class="readout" aria-live="polite">${gcEsc(readout)}</div>
      <svg class="pchart" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${gcEsc(this._t("chart"))}">
      ${ticks.join("")}${yt}<line class="axis" x1="${L}" x2="${W - R}" y1="${y(Math.max(lo, 0))}" y2="${y(Math.max(lo, 0))}"/>
      ${bars}${estSvg}${lineSvg}${nowX}${cursor}</svg>
      <div class="legend">
        <span><i class="sw"></i>${gcEsc(this._t("chart"))} (${gcEsc(this._t("unit"))})</span>
        ${rows.some((r) => r.sel && !r.resv) ? `<span><i class="sw sel"></i>${gcEsc(this._t("planned"))}</span>` : ""}
        ${rows.some((r) => r.resv) ? `<span><i class="sw resv"></i>${gcEsc(this._t("lg_reserve"))}</span>` : ""}
        ${rows.some((r) => r.hold) ? `<span><i class="sw hold"></i>${gcEsc(this._t("lg_hold"))}</span>` : ""}
        ${bars.includes('class="bar ok"') ? `<span><i class="sw ok"></i>${gcEsc(this._t("below"))}</span>` : ""}
        ${line != null && !Number.isNaN(line) ? `<span><i class="sw line lim"></i>${gcEsc(this._t("line_limit"))}</span>` : ""}
        ${steps.length ? `<span><i class="sw line"></i>${gcEsc(this._t("lg_thr_solid"))}</span>` : ""}
        ${estThr.length || showThr.length ? `<span><i class="sw line dot"></i>${gcEsc(this._t((a.show_thresholds || []).length ? "lg_thr_show" : "lg_thr_est"))}</span>` : ""}
        ${est.length ? `<span><i class="sw estmid"></i>${gcEsc(this._t("lg_est_mid"))}</span><span><i class="sw est"></i>${gcEsc(this._t(clipped ? "lg_est_band_cut" : "lg_est_band"))}</span>` : ""}
        ${nowX ? `<span><i class="sw vline"></i>${gcEsc(this._t("lg_now"))}</span>` : ""}
        ${cursor ? `<span><i class="sw vline dotv"></i>${gcEsc(this._t("lg_cursor"))}</span>` : ""}</div>
      ${est.length ? this._estLine(pf) : ""}
      ${this._socChart(a, x, t0, t1, W, L, R)}`;
  }

  /** Switch row of the power shaping: full power in the cheapest interval, shared power in equally priced ones. */
  _shapeRow(a) {
    const v = { max: this._num(a.charge_kw, 1, "kW"), min: this._num(a.min_charge_kw, 1, "kW") };
    const sub = a.shape_power
      ? this._t("sp_on", v) + (a.charge_kw_now != null ? this._t("sp_now", { kw: this._num(a.charge_kw_now, 1, "kW") }) : "")
      : this._t("sp_off", v);
    return `<label class="ctrl"><span class="ctext"><b>${gcEsc(this._t("sp_t"))}</b><small>${gcEsc(sub)}</small></span>
        <input type="checkbox" class="toggle sptoggle" ${a.shape_power ? "checked" : ""}></label>`;
  }

  /** Switch rows of the own price forecast (R05): internet and use in the plan. */
  _priceRows(a) {
    const e = a.entities || {}, st = (id) => this._hass?.states[id]?.state;
    if (!e.price_internet && !e.price_plan) return "";
    const pf = this._priceFc() || {};
    const net = st(e.price_internet) === "on", plan = st(e.price_plan) === "on";
    const row = (cls, title, sub, on, more = "") => `<label class="ctrl"><span class="ctext"><b>${gcEsc(title)}</b><small>${gcEsc(sub)}</small>${more ? `<span class="learn">${gcEsc(more)}</span>` : ""}</span>
        <input type="checkbox" class="toggle ${cls}" ${on ? "checked" : ""}></label>`;
    return (e.price_internet ? row("pftoggle", this._t("pf_net"), this._t(net ? "pf_netOn" : "pf_netOff"), net) : "")
      + (e.price_plan ? row("pptoggle", this._t("pf_plan"), !plan ? this._t("pf_planOff") : pf.quality_ok ? this._t("pf_planOn") : this._t("pf_planWait"), plan, this._learnLine(pf, plan)) : "");
  }

  /** Learning state of the price forecast: days checked, error against "like today", expected ready date. */
  _learnLine(pf, plan) {
    const d = Number(pf.quality_days) || 0, m = Number(pf.mae_ct), b = Number(pf.mae_base_ct);
    const err = Number.isFinite(m) && Number.isFinite(b);
    const v = { d, m: this._num(m, 1), b: this._num(b, 1) };
    const bv = { d: Number(pf.backtest_days) || 0, m: this._num(pf.backtest_mae_ct, 1), b: this._num(pf.backtest_mae_base_ct, 1) };
    if (pf.quality_ok && pf.quality_basis === "backtest") return this._t("pl_ready_bt", bv) + (plan ? "" : this._t("pl_readyOff"));
    if (pf.quality_ok) return this._t("pl_ready", v) + (plan ? "" : this._t("pl_readyOff"));
    const btNote = pf.quality_veto ? this._t("pl_veto") : bv.d > 0 && !pf.backtest_ok ? this._t("pl_bt_bad", bv) : "";
    if (d >= 14) return (err ? this._t("pl_worse", v) : "") + btNote;
    // One checked day per day of use: ready in (14 − d) days at the earliest.
    const at = new Date(Date.now() + (14 - d) * 86400e3);
    const date = at.toLocaleDateString(this._loc(), { weekday: "short", day: "numeric", month: "numeric" });
    return this._t("pl_learn", { d, date }) + (err ? this._t("pl_err", v) : "") + btNote;
  }

  /** One line under the price chart: source, quality and use of the own price forecast, then the data credit. */
  _estLine(pf) {
    const lvl = Number(pf.level_offset_ct);
    const src = pf.source === "model" && Number(pf.level_hours) >= 12 && Math.abs(lvl) >= 0.05
      ? this._t("src_level", { o: (lvl > 0 ? "+" : "−") + this._num(Math.abs(lvl), 1) })
      : this._t(pf.internet_ok === false && pf.source !== "model" ? "est_offline" : "src_" + pf.source);
    const q = pf.quality_ok && pf.quality_basis === "backtest"
      ? this._t("q_ok_bt", { d: pf.backtest_days, m: this._num(pf.backtest_mae_ct, 1), b: this._num(pf.backtest_mae_base_ct, 1) })
      : pf.quality_ok ? this._t("q_ok", { d: pf.quality_days, m: this._num(pf.mae_ct, 1) })
      : Number(pf.quality_days) < 14 ? this._t("q_learn", { d: pf.quality_days ?? 0 }) : this._t("q_bad");
    const use = this._t(pf.use_in_plan && pf.quality_ok ? "est_in_plan" : "est_not_plan");
    const link = pf.weather_link === "https://open-meteo.com/" ? ` <a href="https://open-meteo.com/" target="_blank" rel="noopener noreferrer">open-meteo.com</a>` : "";
    const data = pf.use_internet && pf.trained_days > 0 && pf.attribution ? `<div class="credit">${gcEsc(this._t("est_data", { a: pf.attribution }))}${link}</div>` : "";
    const why = pf.internet_ok === false && pf.use_internet && pf.last_error ? `<div class="credit">${gcEsc(this._t("est_why", { e: pf.last_error }))}</div>` : "";
    return `<div class="hint estline">${gcEsc(this._t("est_line", { s: src, q, p: use }))}</div>${why}${data}`;
  }

  /** Forecast state of charge (predictive charging): with the plan and without grid charging. */
  _socChart(a, x, t0, t1, W, L, R) {
    // Own time axis: the forecast can reach beyond the known prices (PV of the next day).
    const conv = (rows) => (rows || []).map(([t, v]) => ({ t: new Date(t).getTime(), v: Number(v) }))
      .filter((p) => p.t >= t0 && Number.isFinite(p.v));
    const withPlan = conv(a.soc_forecast), base = conv(a.soc_forecast_base);
    if (!a.predictive_used || withPlan.length < 2) return "";
    const e1 = Math.max(t1, withPlan[withPlan.length - 1].t, base.length ? base[base.length - 1].t : 0);
    const xs = (t) => L + (W - L - R) * (t - t0) / Math.max(1, e1 - t0);
    // Taller than before, the title above the chart, labels never on top of each other.
    const H = 190, T = 8, B = 20;
    const y = (v) => T + (H - T - B) * (1 - v / 100);
    const path = (pts) => pts.map((p, i) => `${i ? "L" : "M"}${xs(p.t).toFixed(1)},${y(p.v).toFixed(1)}`).join("");
    const empty = a.empty_at ? new Date(a.empty_at).getTime() : null;
    const showEmpty = empty && empty >= t0 && empty <= e1;
    // "empty at" sits at the foot of its line, inside the chart, right of the line (left of it near the end).
    const ex = showEmpty ? xs(empty) : 0, eRight = ex < W - R - 110;
    const mark = showEmpty
      ? `<line class="empty" x1="${ex}" x2="${ex}" y1="${T}" y2="${H - B}"/><text class="tick lbl" x="${eRight ? ex + 4 : ex - 4}" y="${H - B - 6}" text-anchor="${eRight ? "start" : "end"}">${gcEsc(this._t("empty", { t: this._time(new Date(empty)) }))}</text>` : "";
    // Time ticks every 6 h (local), day name at midnight.
    const ticks = [];
    const d = new Date(t0); d.setMinutes(0, 0, 0); d.setHours(Math.ceil(d.getHours() / 6) * 6);
    for (; d.getTime() <= e1; d.setHours(d.getHours() + 6)) {
      const tx = xs(d.getTime());
      const lbl = d.getHours() === 0 ? d.toLocaleDateString(this._loc(), { weekday: "short" }) : String(d.getHours()).padStart(2, "0");
      ticks.push(`<line class="grid" x1="${tx}" x2="${tx}" y1="${T}" y2="${H - B}"/><text class="tick" x="${tx}" y="${H - 4}" text-anchor="middle">${gcEsc(lbl)}</text>`);
    }
    // Automatic target (dashed), set maximum (dotted) and the band up to the battery maximum
    // (charge limit 0x3646, else 100 %) that is kept free for PV.
    const auto = a.target_auto && a.target_auto_soc != null ? Number(a.target_auto_soc) : null;
    const upRow = (this._hass.states[a.entities?.backup]?.attributes?.feedback?.rows || []).find((r) => r.key === "charge_upper_limit");
    const top = Number.isFinite(Number(upRow?.actual)) ? Number(upRow.actual) : 100;
    const maxSoc = Number(a.target_soc);
    const showMax = auto != null && maxSoc > auto;
    // Labels right-aligned under their line; if two would touch, the lower one moves down.
    const lines = [];
    if (showMax) lines.push({ v: maxSoc, cls: "tgtmax", lbl: this._t("tgt_max", { v: this._num(maxSoc, 0) }) });
    if (auto != null) lines.push({ v: auto, cls: "tgt", lbl: this._t("tgt_auto", { v: this._num(auto, 0) }) });
    let lastY = -Infinity;
    const tgt = lines.map((l) => {
      let ly = Math.max(y(l.v) + 14, lastY + 15);
      if (ly > H - B - 4) ly = Math.max(T + 11, y(l.v) - 5);
      lastY = ly;
      return `<line class="${l.cls}" x1="${L}" x2="${W - R}" y1="${y(l.v).toFixed(1)}" y2="${y(l.v).toFixed(1)}"/><text class="tick lbl" x="${W - R - 4}" y="${ly.toFixed(1)}" text-anchor="end">${gcEsc(l.lbl)}</text>`;
    }).join("");
    const band = auto != null && top > auto ? `<rect class="pvres" x="${L}" y="${y(top).toFixed(1)}" width="${W - L - R}" height="${(y(auto) - y(top)).toFixed(1)}"/>` : "";
    const yl = [0, 25, 50, 75, 100].map((v) => `<text class="tick" x="${L - 5}" y="${(y(v) + 4).toFixed(1)}" text-anchor="end">${v}</text>`).join("");
    const sameAsPlan = base.length === withPlan.length && base.every((p, i) => Math.abs(p.v - withPlan[i].v) < 0.05);
    const leg = [
      `<span><i class="sw ln socp"></i>${gcEsc(this._t("soc_with"))}</span>`,
      `<span><i class="sw ln socb"></i>${gcEsc(this._t("soc_without"))}${sameAsPlan ? ` (${gcEsc(this._t("soc_same"))})` : ""}</span>`,
      auto != null ? `<span><i class="sw tgtsw"></i>${gcEsc(this._t("tgt_auto", { v: this._num(auto, 0) }))}</span>` : "",
      showMax ? `<span><i class="sw ln maxsw"></i>${gcEsc(this._t("tgt_max", { v: this._num(maxSoc, 0) }))}</span>` : "",
      band ? `<span><i class="sw pvsw"></i>${gcEsc(this._t("pv_reserved"))}</span>` : "",
      showEmpty ? `<span><i class="sw vln emptysw"></i>${gcEsc(this._t("lg_empty"))}</span>` : "",
    ].join("");
    return `<div class="ctitle">${gcEsc(this._t("soc_fc"))} (%)</div>
      <svg class="socfc" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${gcEsc(this._t("soc_fc"))}">
      <rect class="socbg" x="${L}" y="${T}" width="${W - L - R}" height="${H - T - B}"/>${band}${ticks.join("")}${yl}
      <path class="soc base" d="${path(base)}"/><path class="soc plan" d="${path(withPlan)}"/>${mark}${tgt}</svg>
      <div class="legend">${leg}</div>`;
  }

  // ------------------------------------------------------------------ reserve & dark doldrums
  _maybeFetchHistory(a) {
    const ids = [a.entities?.backup, a.entities?.dunkelflaute].filter(Boolean);
    if (!ids.length || !this._hass?.callWS || this._histBusy) return;
    const key = ids.join() + "|" + (this._rEnd ?? "live");
    if (this._histKey === key && (this._rEnd != null || Date.now() - this._histAt < 10 * 60e3)) return;
    this._histBusy = true;
    const end = new Date(this._rEnd ?? Date.now());
    const start = new Date(end.getTime() - Number(this._config.history_hours) * 3600e3);
    this._hass.callWS({
      type: "history/history_during_period", start_time: start.toISOString(), end_time: end.toISOString(),
      entity_ids: ids, minimal_response: true, no_attributes: true, significant_changes_only: false,
    }).then((res) => {
      const out = {};
      for (const id of ids) {
        out[id] = (res?.[id] || []).map((p) => ({ t: Number(p.lu ?? p.lc ?? 0) * 1000, v: parseFloat(p.s) }))
          .filter((p) => p.t > 0);
      }
      if (ids.every((id) => !out[id].length)) return this._tstats(ids, start, end).then((st) => ({ out: st, hourly: true }));
      return { out, hourly: false };
    }).then(({ out, hourly }) => {
      this._hist = out; this._rHourly = hourly && ids.some((id) => out[id]?.length);
      this._histAt = Date.now(); this._histKey = key;
    }).catch(() => { this._histAt = Date.now(); this._histKey = key; })
      .finally(() => { this._histBusy = false; if (!this._dragging) this._render(); });
  }

  /** Backup reserve and dark-doldrums block: key figures and chart. */
  _reserveSection(a) {
    const bId = a.entities?.backup, dId = a.entities?.dunkelflaute;
    if (!bId && !dId) return "";
    const bs = this._hass.states[bId], ds = this._hass.states[dId];
    const ba = bs?.attributes || {}, da = ds?.attributes || {};
    const live = this._rEnd == null;
    const now = this._rEnd ?? Date.now();
    const past = (id, f = 1) => (this._hist?.[id] || []).map((p) => ({ t: p.t, v: Number.isFinite(p.v) ? p.v * f : null }));
    const bPast = past(bId).concat(live && bs && Number.isFinite(parseFloat(bs.state)) ? [{ t: now, v: parseFloat(bs.state) }] : []);
    const dPast = past(dId).concat(live && ds && Number.isFinite(parseFloat(ds.state)) ? [{ t: now, v: parseFloat(ds.state) }] : []);
    const fut = (pts, f = 1) => (pts || []).map(([t, v]) => ({ t: new Date(t).getTime(), v: v == null ? null : Number(v) * f }));
    // An earlier period shows the measured values only.
    const bFut = live ? fut(ba.forecast_points) : [], dFut = live ? fut(da.points, 100) : [];
    const kpi = `<div class="rk">
        <span><i class="ln" style="background:${GC_ACCENT}"></i>${gcEsc(this._t("r_backup"))} <b>${gcEsc(this._num(bs?.state, 1, "kWh"))}</b></span>
        <span>${gcEsc(this._t("r_need"))} <b>${gcEsc(this._num(ba.need_12h_kwh, 1, "kWh"))}</b></span>
        <span><i class="ln" style="background:${GC_DF}"></i>${gcEsc(this._t("r_df"))} <b>${gcEsc(this._num(ds?.state, 0, "%"))}</b></span>
        <span>${gcEsc(this._t("r_max"))} <b>${gcEsc(this._num(da.max_48h_pct, 0, "%"))}</b></span>
      </div>
      <div class="rk rmin">
        <span>${gcEsc(this._t("r_min_on"))} <b>${gcEsc(this._num(ba.min_soc_ongrid, 0, "%"))}</b></span>
        <span>${gcEsc(this._t("r_min_off"))} <b>${gcEsc(this._num(ba.min_soc_offgrid, 0, "%"))}</b></span>
      </div>
      <div class="hint">${gcEsc(this._t("r_min_hint", { m: this._num(Math.max(Number(ba.min_soc_floor || 10), Number(ba.min_soc_ongrid || 0)), 0, "%") }))}</div>`;
    const any = bPast.length + dPast.length + bFut.length + dFut.length;
    const note = live && !dFut.length ? `<div class="hint">${gcEsc(this._t("r_noForecast"))}</div>` : "";
    // Automatic or manual reserve: switch row, and the manual value as slider.
    let rctl = "";
    if (a.entities?.reserve_auto) {
      const manual = ba.reserve_mode === "manual";
      const soc = Number(ba.manual_soc ?? ba.reserve_soc ?? 20);
      const kwh = Number.isFinite(Number(ba.capacity_kwh)) ? Math.max(0, (soc - Number(ba.offgrid_soc || 0)) / 100 * Number(ba.capacity_kwh)) : null;
      const err = ba.manual_error === "write_disabled" ? this._t("r_locked") : ba.manual_error ? this._t("r_err", { e: ba.manual_error }) : "";
      rctl = `<label class="ctrl">
          <span class="ctext"><b>${gcEsc(this._t("r_auto"))}</b><small>${gcEsc(manual ? this._t("r_autoOff") : this._t("r_autoOn"))}</small></span>
          <input type="checkbox" class="toggle rtoggle" ${manual ? "" : "checked"}>
        </label>
        ${manual ? this._slider("reserve_soc", this._t("r_soc") + (kwh != null ? ` (≈ ${this._num(kwh, 1, "kWh")})` : ""), soc, Math.max(Number(ba.min_soc_floor || 10), Number(ba.min_soc_ongrid || 0)), 95, 1, "%", 0) : ""}
        ${manual && ba.manual_written && !err ? `<div class="hint">${gcEsc(this._t("r_written", { t: this._time(ba.manual_written) }))}</div>` : ""}
        ${manual && err ? `<div class="hint warn">${gcEsc(err)}</div>` : ""}`;
    }
    if (a.entities?.backup_mode) {
      const on = !!ba.backup_mode_on;
      const bsoc = Number(ba.backup_mode_soc ?? (ba.feedback?.rows || []).find((r) => r.key === "backup_reserve_soc")?.actual ?? 80);
      rctl += `<label class="ctrl">
          <span class="ctext"><b>${gcEsc(this._t("b_mode"))}</b><small>${gcEsc(on ? this._t("b_modeOn") : this._t("b_modeOff"))}</small></span>
          <input type="checkbox" class="toggle btoggle" ${on ? "checked" : ""}>
        </label>
        ${this._slider("backup_mode_soc", this._t("b_soc"), bsoc, 10, 100, 1, "%", 0)}`;
    }
    return `<div class="rsec"><div class="rtitle">${gcEsc(this._t("r_title"))}</div>${kpi}${rctl}${this._feedback(ba)}
      ${this._tnav("rh", now - Number(this._config.history_hours) * 3600e3, now, live, this._rHourly)}
      ${any ? this._reserveChart(bPast, bFut, dPast, dFut, Number(ba.dunkelflaute_threshold), Number(ba.capacity_kwh)) : `<div class="hint">${gcEsc(this._t("r_none"))}</div>`}
      ${note}</div>`;
  }

  /** Inverter feedback: grid state, active app mode, state-of-charge bar with limits, limits target against actual. */
  _feedback(ba) {
    const f = ba.feedback;
    if (!f) return "";
    const net = { grid: ["ok", "fb_grid", "plug-connected"], island: ["warn", "fb_island", "plug-connected-x"],
      fault: ["bad", "fb_fault", "alert-triangle"] }[f.grid] || ["", "fb_other", ""];
    const netText = net[1] === "fb_other" ? this._t("fb_other", { s: f.status_raw == null ? "–" : (GC_TEXT[this._lang()]?.["st" + f.status_raw] ?? GC_TEXT.en["st" + f.status_raw] ?? f.status_raw) }) : this._t(net[1]);
    const mode = (m) => (m == null ? "–" : this._t("m" + m) !== "m" + m ? this._t("m" + m) : String(m));
    const kwh = f.available_kwh != null ? this._num(f.available_kwh, 1, "kWh") : "–";
    const rows = f.rows || [];
    const val = (k) => rows.find((r) => r.key === k)?.actual;
    const pct = (v) => Math.max(0, Math.min(100, Number(v) || 0));
    // Reserve label above the bar, off-grid label below, kept inside the bar so they never overlap.
    const marker = (v, cls, lbl) => (v == null ? "" : `<i class="fbm ${cls}" style="left:${pct(v)}%"></i><span class="fbl ${cls}" style="left:${Math.max(10, Math.min(90, pct(v)))}%">${gcEsc(this._t(lbl, { v: this._num(v, 0) }))}</span>`);
    const bar = f.soc == null ? "" : `<div class="fbsoc">${gcEsc(this._t("fb_soc", { s: this._num(f.soc, 0), k: kwh }))}</div>
      <div class="fbbar" role="img" aria-label="${gcEsc(this._t("fb_soc", { s: this._num(f.soc, 0), k: kwh }))}"><i class="fbfill" style="width:${pct(f.soc)}%"></i>
      ${marker(val("offgrid_discharge_depth"), "isl", "fb_island_lbl")}${marker(val("ongrid_discharge_depth"), "res", "fb_res_lbl")}</div>`;
    const names = { ongrid_discharge_depth: "fb_r_ongrid", offgrid_discharge_depth: "fb_r_offgrid", charge_upper_limit: "fb_r_upper", backup_reserve_soc: "fb_r_backup" };
    const st = (r) => {
      if (r.state === "ok") return `<span class="fbok">✓ ${r.confirmed ? gcEsc(this._time(r.confirmed)) : ""}</span>`;
      if (r.state === "mismatch") return `<span class="fbbad">✗ ${gcEsc(this._t("fb_mismatch"))}</span>`;
      const when = r.read_at ? ` ${gcEsc(this._time(r.read_at))}` : "";
      if (r.state === "read") {
        // Only read: green when fresh and consistent, yellow when stale or not fitting the other limits.
        const tip = r.check === "stale" ? this._t("fb_stale") : r.hint ? this._t("fb_warn_" + r.hint) : this._t("fb_read");
        if (r.check === "warn" || r.check === "stale") return `<span class="fbwarn" title="${gcEsc(tip)}">⚠${when}<span class="sr">${gcEsc(tip)}</span></span>`;
        return `<span class="fbok" title="${gcEsc(tip)}">✓${when}<span class="sr">${gcEsc(tip)}</span></span>`;
      }
      if (r.state === "missing") return `<span class="fbbad">✗ ${gcEsc(this._t("fb_missing"))}</span>`;
      return `<span class="fbwarn">${gcEsc(this._t("fb_pending"))}</span>`;
    };
    const warns = rows.filter((r) => r.check === "warn" && r.hint).map((r) => this._t("fb_warn_" + r.hint));
    const why = rows.filter((r) => r.state === "mismatch").map((r) => r.reason === "changed" ? this._t("fb_changed")
      : r.reason === "not_written" ? this._t("fb_not_written")
      : r.reason === "write_disabled" ? this._t("r_locked") : this._t("r_err", { e: r.reason })).join(" ");
    const trs = rows.map((r) => `<tr><td>${gcEsc(this._t(names[r.key]))}<small>${gcEsc(r.address)}</small></td>
      <td class="n">${r.target == null ? "–" : gcEsc(this._num(r.target, 0, "%"))}</td><td class="n">${r.actual == null ? "–" : gcEsc(this._num(r.actual, 0, "%"))}</td><td class="n">${st(r)}</td></tr>`).join("");
    return `<div class="fb"><div class="fbt">${gcEsc(this._t("fb_title"))}</div>
      <div class="fbtiles"><div class="fbtile ${net[0]}"><span>${gcEsc(this._t("fb_net"))}</span><b>${gcEsc(netText)}</b></div>
        <div class="fbtile${f.app_mode_differs ? " warn" : ""}"><span>${gcEsc(this._t("fb_mode"))}</span><b>${gcEsc(mode(f.app_mode_active ?? f.app_mode))}</b>
          ${f.app_mode_differs ? `<small>${gcEsc(this._t("fb_mode_set", { m: mode(f.app_mode) }))}</small>` : ""}</div></div>
      ${bar}
      <table class="fbtab"><thead><tr><th>${gcEsc(this._t("fb_limit"))}</th><th class="n">${gcEsc(this._t("fb_target"))}</th><th class="n">${gcEsc(this._t("fb_actual"))}</th><th class="n">${gcEsc(this._t("fb_state"))}</th></tr></thead><tbody>${trs}</tbody></table>
      ${why ? `<div class="hint warn">${gcEsc(why)}</div>` : ""}
      ${warns.length ? `<div class="hint warn">${gcEsc(warns.join(" · "))}</div>` : ""}
      ${f.limits_read_at ? `<div class="hint">${gcEsc(this._t("fb_foot", { t: this._time(f.limits_read_at) }))}</div>` : ""}</div>`;
  }

  /** Chart of the reserve (kWh, left axis) and probability (%, right axis): measured past, forecast ahead. */
  _reserveChart(bPast, bFut, dPast, dFut, thr, cap) {
    const live = this._rEnd == null;
    const now = this._rEnd ?? Date.now();
    const host = this.clientWidth || 600;
    const W = Math.max(260, Math.round(host - 36)), H = host >= 700 ? 200 : 170, L = 34, R = 34, T = 10, B = 24;
    const t0 = now - Number(this._config.history_hours) * 3600e3;
    const lastF = Math.max(now + 3600e3, ...bFut.map((p) => p.t), ...dFut.map((p) => p.t));
    const t1 = live ? Math.min(lastF + 15 * 60e3, now + 48 * 3600e3) : now;
    const x = (t) => L + (W - L - R) * ((Math.min(Math.max(t, t0), t1) - t0) / (t1 - t0));
    const kv = [...bPast, ...bFut].map((p) => p.v).filter((v) => Number.isFinite(v));
    const kMax = Math.max(1, ...kv) * 1.15;
    const yk = (v) => T + (H - T - B) * (1 - v / kMax);
    const yp = (v) => T + (H - T - B) * (1 - v / 100);
    const step = (pts, y) => {
      const p = pts.filter((q) => Number.isFinite(q.v) && q.t >= t0 - 864e5 && q.t <= t1).sort((m, n) => m.t - n.t);
      if (!p.length) return "";
      let d = `M${x(p[0].t).toFixed(1)},${y(p[0].v).toFixed(1)}`;
      for (let i = 1; i < p.length; i++) d += `H${x(p[i].t).toFixed(1)}V${y(p[i].v).toFixed(1)}`;
      return d;
    };
    const futStep = (pts, y) => step(pts.map((q) => ({ ...q, t: Math.max(q.t, now) })), y);
    const ticks = [];
    const first = new Date(t0); first.setMinutes(0, 0, 0);
    for (let t = first.getTime(); t <= t1; t += 3600e3) {
      const d = new Date(t);
      if (t < t0 || d.getHours() % (W < 500 ? 12 : 6)) continue;
      const lbl = d.getHours() === 0 ? d.toLocaleDateString(this._loc(), { weekday: "short" }) : String(d.getHours()).padStart(2, "0");
      ticks.push(`<line class="grid" x1="${x(t)}" x2="${x(t)}" y1="${T}" y2="${H - B}"/><text class="tick" x="${x(t)}" y="${H - 8}" text-anchor="middle">${gcEsc(lbl)}</text>`);
    }
    const thrLine = Number.isFinite(thr) ? `<line class="thr" x1="${L}" x2="${W - R}" y1="${yp(thr)}" y2="${yp(thr)}"/><text class="thr-t" x="${W - R - 2}" y="${yp(thr) - 3}" text-anchor="end">${gcEsc(this._t("r_threshold"))} ${Math.round(thr)} %</text>` : "";
    const capLine = Number.isFinite(cap) && cap < kMax ? `<line class="grid" x1="${L}" x2="${W - R}" y1="${yk(cap)}" y2="${yk(cap)}"/>` : "";
    const yl = [0, kMax / 2, kMax].map((v) => `<text class="tick" x="${L - 5}" y="${yk(v) + 4}" text-anchor="end">${this._num(v, 0)}</text>`).join("");
    const yr = [0, 50, 100].map((v) => `<text class="tick" x="${W - R + 5}" y="${yp(v) + 4}">${v}</text>`).join("");
    const futBg = !live ? "" : `<rect class="futbg" x="${x(now)}" y="${T}" width="${Math.max(0, x(t1) - x(now))}" height="${H - T - B}"/>`;
    return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${gcEsc(this._t("r_title"))}">
      ${futBg}${ticks.join("")}${capLine}${yl}${yr}
      <text class="tick" x="${L - 5}" y="${T - 1}" text-anchor="end">kWh</text><text class="tick" x="${W - R + 5}" y="${T - 1}">%</text>
      ${thrLine}
      <path class="lb" d="${step(bPast, yk)}"/><path class="lb fut" d="${futStep(bFut, yk)}"/>
      <path class="ld" d="${step(dPast, yp)}"/><path class="ld fut" d="${futStep(dFut, yp)}"/>
      ${!live ? "" : `<line class="now" x1="${x(now)}" x2="${x(now)}" y1="${T - 4}" y2="${H - B}"/>`}
    </svg>
    <div class="legend"><span><i class="ln" style="background:${GC_ACCENT}"></i>${gcEsc(this._t("r_backup"))} (kWh)</span>
      <span><i class="ln" style="background:${GC_DF}"></i>${gcEsc(this._t("r_df"))} (%)</span>
      <span>— ${gcEsc(this._t("r_past"))} · - - ${gcEsc(this._t("r_future"))}</span></div>`;
  }

  /** Period navigation (earlier, date, later, now) with classes "<p>-back" etc.; shown period when not live. */
  _tnav(p, t0, t1, live, hourly) {
    const day = (t) => { const d = new Date(t); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
    const fmt = (t) => new Date(t).toLocaleString(this._loc(), { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
    const btn = (c, k, sym, dis) => `<button class="tnb ${p}-${c}" type="button" aria-label="${gcEsc(this._t(k))}" title="${gcEsc(this._t(k))}"${dis ? " disabled" : ""}>${sym}</button>`;
    return `<div class="tnav">${btn("back", "nav_back", "◀", false)}
        <input class="tnd ${p}-date" type="date" aria-label="${gcEsc(this._t("nav_date"))}" max="${day(Date.now())}" value="${day(t1 - 1)}">
        ${btn("fwd", "nav_fwd", "▶", live)}${live ? "" : `<button class="tnb ${p}-live" type="button">${gcEsc(this._t("nav_live"))}</button>`}</div>
      ${live ? "" : `<div class="tper">${gcEsc(fmt(t0))} – ${gcEsc(fmt(t1))}</div>`}${hourly ? `<div class="tper">${gcEsc(this._t("nav_hourly"))}</div>` : ""}`;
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

  // ------------------------------------------------------------------ sliders
  _slider(key, label, value, min, max, step, unit, digits) {
    return `<div class="srow">
      <div class="slabel"><span>${gcEsc(label)}</span><b id="v-${key}">${gcEsc(this._num(value, digits, unit))}</b></div>
      <input type="range" aria-label="${gcEsc(label)}" data-key="${key}" data-unit="${gcEsc(unit)}" data-digits="${digits}" min="${Number(min)}" max="${Number(max)}" step="${Number(step)}" value="${Number(value)}">
    </div>`;
  }

  /** Mis-charge of the last finished days: summary and the last seven days. */
  _misload(m) {
    if (!m) return "";
    const rows = (m.days || []).slice(0, 7);
    const head = `<div class="mis"><div class="mtitle">${gcEsc(this._t("mis_title"))}</div>`;
    if (!rows.length) return `${head}<small>${gcEsc(this._t("mis_none"))}</small><small>${gcEsc(this._t("mis_hint"))}</small></div>`;
    const day = (d) => new Date(`${d}T12:00:00`).toLocaleDateString(this._loc(), { day: "numeric", month: "numeric" });
    const tr = rows.map(([d, g, sp, e, mi]) => `<tr${mi >= 0.5 ? ' class="hot"' : ""}><td>${gcEsc(day(d))}</td><td>${gcEsc(this._num(g, 1))}</td><td>${gcEsc(this._num(sp, 1))}</td><td><b>${gcEsc(this._num(mi, 1))}</b></td></tr>`).join("");
    return `<div class="mis"><div class="mtitle">${gcEsc(this._t("mis_title"))} (kWh)</div><div class="msum">${gcEsc(this._t("mis_sum", { k: this._num(m.mis_kwh, 1), n: m.mis_days, e: m.short_days }))}</div>
      <table><thead><tr><th>${gcEsc(this._t("mis_day"))}</th><th>${gcEsc(this._t("mis_grid"))}</th><th>${gcEsc(this._t("mis_spill"))}</th><th>${gcEsc(this._t("mis_mis"))}</th></tr></thead><tbody>${tr}</tbody></table>
      <small>${gcEsc(this._t("mis_hint"))}</small></div>`;
  }

  /** Build the whole card from the current state. */
  _render() {
    if (!this.shadowRoot || !this._hass) return;
    // Without the plan sensor only a hint is shown.
    const id = this._entityId();
    const st = id ? this._hass.states[id] : undefined;
    if (!st) {
      this.shadowRoot.innerHTML = `<ha-card><div class="notfound">${gcEsc(this._t("notFound"))}</div></ha-card>${this._style()}`;
      return;
    }
    // Plan attributes; the reserve history is fetched in the background.
    const a = (this._attrs = st.attributes || {});
    this._maybeFetchHistory(a);
    const status = st.state;
    const mode = a.mode || "off";
    const rated = Number(this._hass.states[a.entities?.charge_kw]?.attributes?.max ?? 10);
    // Mode buttons (option keys, labels translated).
    const segs = ["off", "limit", "auto"].map((m) =>
      `<button class="seg${m === mode ? " on" : ""}" aria-pressed="${m === mode}" data-mode="${m}">${gcEsc(this._t(m))}</button>`).join("");

    // Only the sliders that matter in the current mode.
    const sliders = [];
    if (mode === "limit") sliders.push(this._slider("price_limit", this._t("s_limit"), a.price_limit,
      Math.min(-10, Math.floor(Number(a.price_limit))), Math.max(60, Math.ceil(Number(a.price_limit))), 0.5, "ct/kWh", 1));
    if (mode === "auto") sliders.push(this._slider("min_spread", this._t("s_spread"), a.min_spread, 0, 20, 0.5, "ct/kWh", 1));
    if (mode !== "off") {
      if (a.predictive) {
        const m = this._hass.states[a.entities?.pred_margin];
        sliders.push(this._slider("pred_margin", this._t("s_margin"), m ? Number(m.state) : Number(a.pred_margin ?? 10), 0, 50, 5, "%", 0));
      }
      const auto = a.predictive && a.target_auto;
      if (auto && a.entities?.feedin_price) sliders.push(this._slider("feedin_price", this._t("s_feedin"), Number(a.feedin_price ?? 0), 0, 20, 0.1, "ct/kWh", 1));
      sliders.push(this._slider("target_soc", this._t(auto ? "t_max" : "s_target"), a.target_soc, 10, 100, 5, "%", 0));
      sliders.push(this._slider("charge_kw", this._t("s_power"), a.charge_kw, 0.5, rated, 0.1, "kW", 1));
      if (a.pv_entity) {
        const pv = this._hass.states[a.entities?.pv_credit];
        sliders.push(this._slider("pv_credit", this._t("s_pv"), pv ? Number(pv.state) : 50, 0, 100, 5, "%", 0));
      }
    }

    // Control switch; the whole row is the touch target, locked without write permission.
    const locked = !a.write_allowed;
    const ctrl = `<label class="ctrl${locked ? " locked" : ""}">
        <span class="ctext"><b>${gcEsc(this._t("control"))}</b>
        <small>${gcEsc(locked ? this._t("controlLocked") : a.active ? this._t("controlOn") : this._t("controlOff"))}</small></span>
        <input type="checkbox" class="toggle" ${a.active ? "checked" : ""} ${locked ? "disabled" : ""}>
      </label>`;

    // Predictive charging switch (own row like the control switch).
    const pctrl = `<label class="ctrl">
        <span class="ctext"><b>${gcEsc(this._t("pred"))}</b>
        <small>${gcEsc(!a.predictive ? this._t("predOff") : a.predictive_used ? this._t("predOn") : this._t("predNoProfile"))}</small></span>
        <input type="checkbox" class="toggle ptoggle" ${a.predictive ? "checked" : ""}>
      </label>${a.predictive && a.entities?.target_auto ? `<label class="ctrl">
        <span class="ctext"><b>${gcEsc(this._t("t_auto"))}</b>
        <small>${gcEsc(!a.target_auto ? this._t("t_autoOff") : a.target_auto_soc != null ? this._t("t_autoOn", { v: this._num(a.target_auto_soc, 0, "%") }) : this._t("t_autoWait"))}</small></span>
        <input type="checkbox" class="toggle ttoggle" ${a.target_auto ? "checked" : ""}>
      </label>` : ""}${a.predictive && a.entities?.adapt_caution ? `<label class="ctrl">
        <span class="ctext"><b>${gcEsc(this._t("a_caut"))}</b>
        <small>${gcEsc(a.adapt_caution ? this._t("a_cautOn", { c: this._num(a.caution, 1) }) : this._t("a_cautOff"))}</small></span>
        <input type="checkbox" class="toggle atoggle" ${a.adapt_caution ? "checked" : ""}>
      </label>` : ""}${a.entities?.shape_power ? this._shapeRow(a) : ""}${a.predictive ? this._priceRows(a) : ""}${a.predictive ? this._misload(a.misload) : ""}`;
    // Criterion: the next planned interval, else the coming interval closest to paying off
    // (largest "pays off up to" minus price) – its price against its own threshold.
    let crit = "";
    if (mode !== "off") {
      const nowMs = Date.now(), len = (Number(a.interval_minutes) || 60) * 60e3;
      const fut = (a.prices || []).map(([t, p, sel, thr]) => ({ t: new Date(t), p: Number(p), sel: sel === 1 || sel === 2 || sel === true,
        thr: mode === "limit" ? Number(a.price_limit) : thr }))
        .filter((r) => r.t.getTime() + len > nowMs && r.thr != null && Number.isFinite(Number(r.thr)));
      if (fut.length) {
        const planned = fut.filter((r) => r.sel);
        const best = planned.length ? planned[0]
          : fut.reduce((m, r) => (Number(r.thr) - r.p > Number(m.thr) - m.p ? r : m), fut[0]);
        const diff = Number(best.thr) - best.p;
        const day = best.t.toDateString() === new Date().toDateString() ? "" : best.t.toLocaleDateString(this._loc(), { weekday: "short" }) + " ";
        crit = this._t(diff >= 0 ? "crit_ok" : "crit_no", { t: day + this._time(best.t), p: this._num(best.p, 1),
          thr: this._num(best.thr, 1), d: this._num(Math.abs(diff), 1) });
      }
    }

    // Footer lines and the error text (local action error first, else backend problem).
    const socLine = a.soc != null ? this._t("socLine", { soc: this._num(a.soc, 0), target: this._num(a.target_soc, 0) }) : "";
    const pvLine = a.pv_forecast_kwh != null && a.target_eff != null && Number(a.target_eff) < Number(a.target_soc)
      ? this._t("pvLine", { pv: this._num(a.pv_forecast_kwh, 1), eff: this._num(a.target_eff, 0) }) : "";
    const err = this._error || this._msg(a.errors, a.error);

    // Header (title, status, plan text), modes, key figures + chart, settings, reserve, footer.
    this.shadowRoot.innerHTML = `
      <ha-card>
        <div class="head">
          <div class="htop">
            <span class="tgrp"><span class="htitle">${gcEsc(this._config.title || this._t("title"))}</span>${gcHelp(this._lang(), "s4-1")}</span>
            <span class="pill" style="--pc:${GC_STATUS_COLOR[status] || GC_ACCENT}">${gcEsc(this._t("st_" + status))}</span>
          </div>
          <div class="hmsg">${gcEsc(this._msg(a.plan_messages, a.plan_message) || this._msg(a.messages, a.message) || "")}</div>
        </div>
        <div class="segs" role="group" aria-label="${gcEsc(this._t("title"))}">${segs}</div>
        <div class="layout">
          <div class="col">
            <div class="kpis">
              <div class="kpi"><span>${gcEsc(this._t("priceNow"))}</span><b>${gcEsc(this._num(a.current_price, 1))}</b><small>ct/kWh</small></div>
              <div class="kpi"><span>${gcEsc(this._t("avgPrice"))}</span><b>${gcEsc(this._num(a.avg_price, 1))}</b><small>ct/kWh</small></div>
              <div class="kpi"><span>${gcEsc(this._t("gridKwh"))}</span><b>${gcEsc(this._num(mode === "off" ? null : a.grid_kwh, 1))}</b><small>kWh</small></div>
              <div class="kpi"><span>${gcEsc(this._t("cost"))}</span><b>${gcEsc(this._num(mode === "off" ? null : a.est_cost_eur, 2))}</b><small>€</small></div>
            </div>
            <div class="chart grp">${this._chart(a)}</div>
          </div>
          <div class="col side">
            <div class="grp"><div class="hint">${gcEsc(this._t(mode !== "off" && a.predictive ? "hint_pred" : "hint_" + mode))}</div>
            ${crit ? `<div class="crit">${gcEsc(crit)}</div>` : ""}</div>
            ${mode !== "off" ? `<div class="grp">${pctrl}</div>` : ""}
            ${sliders.length ? `<div class="grp">${sliders.join("")}</div>` : ""}
            ${mode !== "off" ? `<div class="grp">${ctrl}</div>` : ""}
            ${err ? `<div class="err">${gcEsc(err)}</div>` : ""}
          </div>
        </div>
        ${this._reserveSection(a)}
        ${gcLearn([...(a.predictive ? a.learning || [] : []), ...(this._hass.states[a.entities?.backup]?.attributes?.learning || [])], this._lang(), gcEsc, (v, d) => this._num(v, d))}
        <div class="foot">
          <span>${gcEsc(socLine)}${pvLine ? " · " + gcEsc(pvLine) : ""}</span>
          <span>${a.interval_minutes ? gcEsc(this._t("source", { src: a.price_source || "–", step: a.interval_minutes })) : ""}</span>
        </div>
      </ha-card>${this._style()}`;
    this._rendered = true;
    this._bind();
  }

  /** Attach event handlers after rendering. */
  _bind() {
    const root = this.shadowRoot;
    root.querySelectorAll(".seg").forEach((b) => b.addEventListener("click", () => this._setMode(b.dataset.mode)));
    this._tbind(root, "rh", this._rEnd, Number(this._config.history_hours) * 3600e3, (e) => {
      this._rEnd = e; this._hist = null; this._rHourly = false; this._render();
    });
    root.querySelectorAll('input[type="range"]').forEach((el) => {
      const key = el.dataset.key;
      el.addEventListener("input", () => {
        this._dragging = true;
        const v = root.getElementById(`v-${key}`);
        if (v) v.textContent = this._num(el.value, Number(el.dataset.digits), el.dataset.unit);
      });
      el.addEventListener("change", () => {
        this._dragging = false;
        this._setNumber(key, el.value);
      });
      const done = () => { if (this._dragging) { this._dragging = false; this._setNumber(key, el.value); } };
      el.addEventListener("pointerup", () => setTimeout(done, 300));
      el.addEventListener("blur", done);
    });
    const tg = root.querySelector(".toggle:not(.ptoggle):not(.rtoggle):not(.btoggle):not(.ttoggle):not(.atoggle):not(.pftoggle):not(.pptoggle):not(.sptoggle)");
    const at = root.querySelector(".atoggle");
    if (at) at.addEventListener("change", () => {
      const id = this._attrs?.entities?.adapt_caution;
      if (id) { this._error = null; this._call("switch", at.checked ? "turn_on" : "turn_off", { entity_id: id }); }
    });
    if (tg) tg.addEventListener("change", () => this._setActive(tg.checked));
    const rt = root.querySelector(".rtoggle");
    if (rt) rt.addEventListener("change", () => {
      const id = this._attrs?.entities?.reserve_auto;
      if (id) { this._error = null; this._call("switch", rt.checked ? "turn_on" : "turn_off", { entity_id: id }); }
    });
    const bt = root.querySelector(".btoggle");
    if (bt) bt.addEventListener("change", () => {
      const id = this._attrs?.entities?.backup_mode;
      if (id) { this._error = null; this._call("switch", bt.checked ? "turn_on" : "turn_off", { entity_id: id }); }
    });
    const tt = root.querySelector(".ttoggle");
    if (tt) tt.addEventListener("change", () => {
      const id = this._attrs?.entities?.target_auto;
      if (id) { this._error = null; this._call("switch", tt.checked ? "turn_on" : "turn_off", { entity_id: id }); }
    });
    for (const [cls, key] of [[".pftoggle", "price_internet"], [".pptoggle", "price_plan"], [".sptoggle", "shape_power"]]) {
      const el = root.querySelector(cls);
      if (el) el.addEventListener("change", () => {
        const id = this._attrs?.entities?.[key];
        if (id) { this._error = null; this._call("switch", el.checked ? "turn_on" : "turn_off", { entity_id: id }); }
      });
    }
    // Price chart: tap (or drag) shows the values of the hour under the finger.
    const pc = root.querySelector(".pchart");
    if (pc && this._pc) {
      const pick = (ev) => {
        const r = pc.getBoundingClientRect(), { t0, t1, L, R, W } = this._pc;
        const vx = ((ev.clientX - r.left) / r.width) * W;
        if (vx < L || vx > W - R) return;
        const t = t0 + ((vx - L) / (W - L - R)) * (t1 - t0);
        this._pcSel = t;
        this._render();
      };
      pc.addEventListener("pointerdown", (ev) => { pick(ev); });
    }
    const pt = root.querySelector(".ptoggle");
    if (pt) pt.addEventListener("change", () => this._setPredictive(pt.checked));
  }

  /** CSS of the card (theme variables, container queries, accessibility layer). */
  _style() {
    return `<style>
      ha-card { font-size: 16px; line-height: 1.4; }
      .mis { margin: 8px 0 4px; padding: 10px 12px; border-radius: 12px; background: var(--secondary-background-color, #f3f3f3);
        display: flex; flex-direction: column; gap: 6px; }
      .mis .mtitle { font-weight: 600; } .mis small { font-size: 13px; color: var(--secondary-text-color); }
      .mis table { border-collapse: collapse; font-size: 13px; width: 100%; }
      .mis th { text-align: right; font-weight: 500; white-space: nowrap; color: var(--secondary-text-color); padding: 2px 4px; }
      .mis td { text-align: right; padding: 2px 4px; font-variant-numeric: tabular-nums; }
      .mis th:first-child, .mis td:first-child { text-align: left; }
      .mis tr.hot td { color: var(--warning-color, #b26a00); }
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
      .ctext .learn { border-top: 0; }
      /* HIG: related content forms a group; groups are divided by a hairline and spacing. */
      .grp { border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); margin-top: 14px; padding-top: 14px; }
      .grp > :first-child { margin-top: 0; }
      .ltitle { font-weight: 600; margin-bottom: 6px; }
      ul.lrows { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); }
      .lhead { display: flex; justify-content: space-between; gap: 8px; font-size: 15px; }
      .lbar { height: 6px; border-radius: 3px; background: var(--divider-color, rgba(127,127,127,.25)); overflow: hidden; margin: 3px 0 2px; }
      .lbar i { display: block; height: 100%; background: ${GC_ACCENT}; border-radius: 3px; }
      .lrow small { color: var(--secondary-text-color); font-size: 13px; }
      ha-card { overflow: hidden; display: block; }
      .head { background: ${GC_ACCENT}; color: var(--text-primary-color, #fff); padding: 14px 18px 12px; }
      .htop { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
      .htitle { font-size: 20px; font-weight: 600; }
      .pill { background: rgba(255,255,255,.92); color: var(--pc); font-weight: 600; font-size: 13px;
              padding: 3px 10px; border-radius: 999px; white-space: nowrap; }
      .hmsg { margin-top: 6px; font-size: 16px; opacity: .95; line-height: 1.35; }
      .segs { display: flex; gap: 6px; padding: 12px 18px 4px; }
      .seg { flex: 1; border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: transparent;
             color: var(--primary-text-color); padding: 8px 6px; border-radius: 10px; font: inherit; cursor: pointer; }
      .seg.on { background: ${GC_ACCENT}; border-color: ${GC_ACCENT}; color: var(--text-primary-color, #fff); font-weight: 600; }
      .layout { display: block; }
      .col { min-width: 0; padding: 8px 18px; }
      .kpis { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
      .kpi { background: var(--secondary-background-color, rgba(127,127,127,.08)); border-radius: 10px; padding: 8px 10px; }
      .kpi span { display: block; color: var(--secondary-text-color); font-size: 13px; }
      .kpi b { font-size: 22px; } .kpi small { color: var(--secondary-text-color); margin-left: 3px; }
      .chart { margin-top: 10px; }
      .chart svg { width: 100%; height: auto; display: block; }
      .bar { fill: var(--secondary-text-color); opacity: .35; } .bar.past { opacity: .15; }
      .bar.sel { fill: ${GC_ACCENT}; opacity: 1; }
      .bar.resv { fill: ${GC_RESV}; } .bar.hold { fill: ${GC_HOLD}; opacity: .85; }
      .grid { stroke: var(--divider-color, rgba(127,127,127,.2)); stroke-width: .5; }
      .axis { stroke: var(--secondary-text-color); stroke-width: .6; opacity: .6; }
      .tick { fill: var(--secondary-text-color); font-size: 13px; }
      .limit { stroke: var(--warning-color, #ffa600); stroke-width: 1.2; stroke-dasharray: 5 4; }
      .limit-t { fill: var(--warning-color, #ffa600); font-size: 13px; font-weight: 600; }
      .now { stroke: var(--primary-text-color); stroke-width: 1; opacity: .7; }
      .legend { display: flex; gap: 14px; font-size: 13px; color: var(--secondary-text-color); margin-top: 2px; flex-wrap: wrap; }
      .sw { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: -1px;
            background: var(--secondary-text-color); opacity: .45; }
      .sw.sel { background: ${GC_ACCENT}; opacity: 1; }
      .sw.resv { background: ${GC_RESV}; opacity: 1; } .sw.hold { background: ${GC_HOLD}; opacity: .85; }
      .estband { fill: ${GC_ACCENT}; opacity: .28; }
      .ctext .learn { display: block; margin: 4px 0 0; padding: 0; font-size: 13px; line-height: 1.35; color: var(--secondary-text-color); }
      .pchart { touch-action: pan-y; cursor: crosshair; }
      .cursor { stroke: var(--primary-text-color); stroke-width: 1.2; stroke-dasharray: 2 2; }
      .readout { min-height: 20px; margin: 0 0 4px; font-size: 13px; line-height: 1.4; color: var(--primary-text-color); font-variant-numeric: tabular-nums; }
      .estmid { fill: none; stroke: ${GC_ACCENT}; stroke-width: 1.6; stroke-dasharray: 4 3; }
      .sw.est { background: ${GC_ACCENT}; opacity: .3; border: 1px dashed ${GC_ACCENT}; box-sizing: border-box; }
      .estline { margin: 6px 0 0; font-size: 13px; }
      .credit a { color: var(--primary-color, #03a9f4); }
      .credit { color: var(--secondary-text-color); font-size: 12px; line-height: 1.3; }
      .hint { color: var(--secondary-text-color); font-size: 15px; line-height: 1.35; margin-bottom: 6px; }
      .tnav { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; margin: 6px 0 2px; grid-column: 1 / -1; }
      .tnb { min-height: 44px; min-width: 44px; padding: 0 10px; border-radius: 10px; font: inherit; cursor: pointer;
        border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: transparent; color: var(--primary-text-color); }
      .tnb:disabled { opacity: .35; cursor: default; }
      .tnd { min-height: 36px; padding: 0 8px; border-radius: 8px; font: inherit; color: var(--primary-text-color); color-scheme: light dark;
        background: transparent; border: 1px solid var(--divider-color, rgba(127,127,127,.3)); }
      .tnb:focus-visible, .tnd:focus-visible { outline: 2px solid var(--primary-color, #03a9f4); outline-offset: 2px; }
      .tper { font-size: 13px; color: var(--secondary-text-color); margin: 2px 0; grid-column: 1 / -1; }
      .hint.warn { color: var(--error-color, #db4437); }
      .fb { margin-top: 12px; padding-top: 10px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
      .fbt { font-weight: 600; margin-bottom: 8px; }
      .fbtiles { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-bottom: 12px; }
      .fbtile { background: var(--secondary-background-color, rgba(127,127,127,.08)); border-radius: 10px; padding: 8px 10px; }
      .fbtile span, .fbtile small { display: block; font-size: 13px; color: var(--secondary-text-color); }
      .fbtile b { font-size: 16px; }
      .fbtile.ok { background: color-mix(in srgb, var(--success-color, #43a047) 16%, transparent); }
      .fbtile.warn { background: color-mix(in srgb, var(--warning-color, #ffa600) 20%, transparent); }
      .fbtile.bad { background: color-mix(in srgb, var(--error-color, #db4437) 16%, transparent); }
      .fbsoc { font-size: 15px; color: var(--secondary-text-color); margin-bottom: 4px; }
      .fbbar { position: relative; height: 14px; border-radius: 7px; background: var(--divider-color, rgba(127,127,127,.25)); margin: 26px 0 26px; }
      .fbfill { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 7px; background: ${GC_ACCENT}; }
      .fbm { position: absolute; top: -4px; bottom: -4px; width: 2px; margin-left: -1px; }
      .fbl { position: absolute; font-size: 13px; transform: translateX(-50%); white-space: nowrap; }
      .fbl.isl { top: 19px; } .fbl.res { bottom: 19px; }
      .fbm.isl { background: var(--warning-color, #ffa600); } .fbl.isl { color: var(--secondary-text-color); }
      .fbm.res { background: var(--error-color, #db4437); } .fbl.res { color: var(--primary-text-color); font-weight: 600; }
      table.fbtab { width: 100%; border-collapse: collapse; font-size: 15px; margin-bottom: 6px; }
      .fbtab th { text-align: left; font-weight: 500; color: var(--secondary-text-color); padding: 4px 0; }
      .fbtab td { border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); padding: 6px 0; vertical-align: top; }
      .fbtab td small { display: block; color: var(--secondary-text-color); font-size: 13px; }
      .fbtab .n { text-align: right; padding-left: 8px; white-space: nowrap; }
      .fbok { color: var(--success-color, #2e7d32); font-weight: 600; } .fbbad { color: var(--error-color, #db4437); font-weight: 600; }
      .fbmuted { color: var(--secondary-text-color); }
      .fbwarn { color: var(--warning-color, #b26a00); font-weight: 600; }
      .socfc .tgt { stroke: var(--success-color, #2e7d32); stroke-width: 1.5; stroke-dasharray: 5 3; }
      .socfc .tgtmax { stroke: var(--secondary-text-color); stroke-width: 1; stroke-dasharray: 1 3; }
      .socfc .pvres { fill: #e9d8b4; opacity: .55; }
      .socfc .grid { stroke: var(--divider-color, rgba(127,127,127,.25)); stroke-width: .5; }
      .sw.pvsw { background: #e9d8b4; }
      .sw.tgtsw { background: none; border-top: 2px dashed var(--success-color, #2e7d32); height: 0; }
      .sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
      .srow { padding: 6px 0; }
      .slabel { display: flex; justify-content: space-between; gap: 10px; font-size: 16px; }
      input[type="range"] { width: 100%; accent-color: ${GC_ACCENT}; margin: 6px 0 0; }
      .ctrl { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 10px; padding: 10px 12px;
              border-radius: 10px; border: 1px solid var(--divider-color, rgba(127,127,127,.3)); cursor: pointer; }
      .ctrl.locked { opacity: .6; cursor: not-allowed; }
      .ctext small { display: block; color: var(--secondary-text-color); margin-top: 2px; }
      .toggle { appearance: none; width: 40px; height: 22px; border-radius: 11px; background: var(--disabled-text-color, #bbb);
                position: relative; flex: 0 0 auto; cursor: inherit; transition: background .2s; }
      .toggle::after { content: ""; position: absolute; top: 3px; left: 3px; width: 16px; height: 16px; border-radius: 50%;
                       background: #fff; transition: left .2s; }
      .toggle:checked { background: ${GC_ACCENT}; } .toggle:checked::after { left: 21px; }
      .err { margin-top: 10px; color: var(--error-color, #db4437); font-size: 15px; }
      .foot { border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; color: var(--secondary-text-color);
              font-size: 13px; padding: 10px 18px 14px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
      .rsec { padding: 10px 18px 6px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
      .rsec svg { width: 100%; height: auto; display: block; margin-top: 6px; }
      .rtitle { font-weight: 600; margin-bottom: 6px; }
      .rk { display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 15px; color: var(--secondary-text-color); }
      .rk.rmin { margin-top: 6px; }
      .rk b { color: var(--primary-text-color); }
      .ln { display: inline-block; width: 12px; height: 3px; border-radius: 2px; margin-right: 5px; vertical-align: 3px; }
      .lb, .ld { fill: none; stroke-width: 2; stroke-linejoin: round; }
      .lb { stroke: ${GC_ACCENT}; } .ld { stroke: ${GC_DF}; }
      .fut { stroke-dasharray: 5 4; opacity: .85; }
      .futbg { fill: var(--secondary-text-color); opacity: .06; }
      .thr { stroke: ${GC_DF}; stroke-width: 1; stroke-dasharray: 2 3; opacity: .7; }
      .limit.steps { fill: none; stroke-dasharray: none; stroke-width: 1.6; }
      .limit.steps.estthr { stroke-dasharray: 1.5 3.5; stroke-linecap: round; stroke-width: 2; }
      .bar.ok { fill: color-mix(in srgb, ${GC_ACCENT} 45%, var(--disabled-text-color, #bdbdbd)); opacity: .85; }
      .sw.ok { background: color-mix(in srgb, ${GC_ACCENT} 35%, var(--disabled-text-color, #bdbdbd)); }
      .sw.line { height: 2px; vertical-align: 3px; background: var(--warning-color, #ffa600); }
      .sw.line.dot { background: repeating-linear-gradient(90deg, var(--warning-color, #ffa600) 0 2px, transparent 2px 5px); }
      .sw.line, .sw.estmid { width: 16px; }
      .sw.estmid { height: 0; border-radius: 0; border-top: 2px dashed ${GC_ACCENT}; vertical-align: 3px; background: none; }
      .sw.line.lim { background: repeating-linear-gradient(90deg, var(--warning-color, #ffa600) 0 5px, transparent 5px 9px); }
      .sw.vline { width: 0; height: 12px; border-radius: 0; border-left: 1.5px solid var(--primary-text-color); background: none; opacity: .7; vertical-align: -2px; }
      .sw.vline.dotv { border-left-style: dotted; opacity: 1; }
      .legend { row-gap: 6px; }
      .crit { margin: 6px 0 4px; padding: 8px 10px; border-radius: 10px; font-size: 15px; line-height: 1.35;
              background: var(--secondary-background-color, rgba(127,127,127,.08)); }
      .socfc { display: block; margin-top: 4px; }
      .ctitle { font-size: 13px; font-weight: 600; color: var(--secondary-text-color); margin-top: 14px; }
      .socfc .lbl { font-size: 11px; }
      .sw.ln { width: 16px; height: 0; border-radius: 0; background: none; vertical-align: 3px; }
      .sw.ln.socp { border-top: 2px solid var(--success-color, #43a047); opacity: 1; }
      .sw.ln.socb { border-top: 1.5px dashed var(--secondary-text-color, #8a8a8a); opacity: 1; }
      .sw.ln.maxsw { border-top: 1.5px dotted var(--secondary-text-color, #8a8a8a); opacity: 1; }
      .sw.vln { width: 0; height: 12px; border-radius: 0; background: none; vertical-align: -2px; }
      .sw.emptysw { border-left: 1.5px dashed var(--error-color, #db4437); }
      .socbg { fill: var(--secondary-text-color); opacity: .06; }
      .soc { fill: none; stroke-width: 2; } .soc.plan { stroke: var(--success-color, #43a047); }
      .soc.base { stroke: var(--secondary-text-color); stroke-dasharray: 4 3; stroke-width: 1.4; }
      .empty { stroke: var(--error-color, #db4437); stroke-width: 1; stroke-dasharray: 2 2; }
      .sw.socp { background: var(--success-color, #43a047); } .sw.socb { background: var(--secondary-text-color); opacity: .6; }
      .thr-t { fill: ${GC_DF}; font-size: 13px; }
      .notfound, .empty { padding: 16px; color: var(--secondary-text-color); }
      @container (min-width: 700px) {
        .layout { display: grid; grid-template-columns: 3fr 2fr; }
        .col.side { border-left: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
        .kpis { grid-template-columns: repeat(4, 1fr); }
        .segs { max-width: 460px; }
      }
      @container (max-width: 380px) {
        .head, .segs, .col, .foot, .rsec { padding-left: 14px; padding-right: 14px; }
        .seg { padding: 8px 2px; font-size: 15px; }
      }
      /* Accessibility layer (Apple HIG / WCAG AA): text on filled accent surfaces
         ≥ 4.5:1, labels ≥ 4.5:1 in light and dark themes, text ≥ 11 px, touch
         targets ≥ 44 px, visible keyboard focus, no motion when reduced motion is set. */
      /* Older browsers without color-mix() keep the original colours. */
      @supports (color: color-mix(in srgb, red, blue)) {
        :host {
          --amp-fill: color-mix(in srgb, ${GC_ACCENT} 72%, #000);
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
window.__sajKeepView(SajGridChargeCard.prototype, "_render");

if (!customElements.get("saj-grid-charge-card")) customElements.define("saj-grid-charge-card", SajGridChargeCard);
// Old name up to 3.8.0: dashboards that still use custom:ampere-grid-charge-card keep working.
if (!customElements.get("ampere-grid-charge-card")) customElements.define("ampere-grid-charge-card", class extends SajGridChargeCard {});

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "saj-grid-charge-card")) {
  window.customCards.push({
    type: "saj-grid-charge-card",
    name: `SAJ H2 ${GC_TEXT[gcLang({ locale: { language: navigator.language } })].title}`,
    description: GC_TEXT[gcLang({ locale: { language: navigator.language } })].pick_desc,
    preview: false,
  });
}
console.info(`%c SAJ-GRID-CHARGE-CARD %c ${GC_VERSION} `, "color:#fff;background:#03a9f4", "");
