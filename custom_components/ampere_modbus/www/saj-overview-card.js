/*
 * SAJ H2 Overview Card – when, how and why the battery charged or discharged
 * Part of SAJ H2 Storage HEMS. No third-party libraries.
 *
 * Configuration (all optional):
 *   type: custom:saj-overview-card
 *   entity: sensor.<name>_activity_log   # otherwise found automatically (id follows the system language)
 *   title: Overview
 *   hours: 24                            # initial period: 12, 24 or 48
 *   events: 8                            # events shown before "Show all"
 *   show_events: true                    # false: no event list (it then has its own view)
 *   view: log                            # the activity log alone, with three levels of detail:
 *                                        # 1 results, 2 results and reasons, 3 plus the state data
 *
 * Earlier periods: arrows, date field and "Now" below the period buttons. Periods without
 * detailed history (recorder purge, default 10 days) use hourly long-term statistics.
 */

const OV_VERSION = "1.6.2";
const OV_RANGES = [12, 24, 48];
const OV_LOG_RANGES = [12, 24, 48, 168, 720];   // log view: up to 30 days on one page
const OV_LOG_KEEP_DAYS = 180;                   // the backend keeps the log this long
const OV_LOG_SHOWN_MS = 3 * 24 * 3600e3 - 600e3; // the sensor itself carries the last 3 days
const OV_LOG_FILTERS = ["all", "grid", "shift", "system", "warn"];

// UI texts per card language; reasons from the backend arrive in every language.
const OV_TEXT = {
  de: {
    ev_system_solar_nn_on: "Korrektur der Solarprognose aktiv", ev_system_solar_nn_off: "Korrektur der Solarprognose aus", ev_system_grid_setting: "Netzbetreiber-Einstellung geändert", ev_system_expert_unlock: "Expertenmodus entsperrt", ev_system_expert_unlock_failed: "Expertenmodus: Entsperren fehlgeschlagen", ev_system_expert_lock: "Expertenmodus gesperrt",
    var_help: "Erklärung im Handbuch",
    pick_desc: "Zeigt, wann, wie und warum der Speicher geladen und entladen wurde",
    log_title: "Protokoll", lvl: "Detailstufe", lvl_n: "Stufe {n}", lvl1: "Ergebnisse", lvl2: "Begründung", lvl3: "Zustandsdaten", data: "Zustandsdaten",
    title: "Übersicht",
    now_grid: "Lädt aus dem Netz", now_pv: "Lädt mit Solarstrom", now_dis: "Entlädt", now_idle: "Ruht", now_unknown: "Keine Daten",
    pv: "PV", house: "Haus", battery: "Batterie", grid: "Netz", soc: "Ladezustand",
    why_grid: "Netzladen", why_shift: "Solarverschiebung",
    h: "{n} h", chart: "Leistungen", d: "{n} Tage", f_label: "Filter", f_all: "Alle", f_grid: "Netzladen", f_shift: "Solar", f_system: "System", f_warn: "Warnungen", q_ph: "Suchen: Titel, Begründung, Variable", q_label: "Protokoll durchsuchen", n_of: "{n} von {m} Einträgen", loading: "Ältere Einträge werden geladen …", load_err: "Ältere Einträge konnten nicht geladen werden.", keep_note: "Das Protokoll reicht {n} Tage zurück.", chart_soc: "Ladezustand",
    band_grid: "Netzladefenster", band_brake: "Solarbremse",
    sum_charged: "Geladen", sum_from_grid: "davon aus dem Netz ≈", sum_discharged: "Entladen",
    sum_import: "Bezug", sum_export: "Einspeisung", sum_pv: "PV-Erzeugung",
    events: "Ereignisse", show_all: "Alle {n} anzeigen", show_less: "Weniger anzeigen", none: "Keine Ereignisse im Zeitraum.",
    no_hist: "Noch keine Verlaufsdaten – die Kurven entstehen ab der Installation von Version 2.1.",
    notFound: "Kein Sensor „Aktivitätsprotokoll“ gefunden. Bitte Integration ab Version 2.1.0b1 verwenden oder entity angeben.",
    today: "Heute", yesterday: "Gestern",
    ev_grid_start: "Netzladen gestartet", ev_grid_change: "Netzladen angepasst", ev_grid_stop: "Netzladen beendet", ev_grid_power_plan: "Ladeleistung geplant", d_pp_row: "{a}–{b} · {kw} kW · {kwh} kWh · {ct} ct",
    ev_grid_override: "Anderes System hat übernommen", ev_grid_problem: "Netzladen: Problem", ev_grid_target_auto: "Ziel-Ladezustand automatisch angepasst", ev_grid_caution: "Vorsicht beim Netzladen angepasst", d_caution: "Vorsicht {f} → {t}", d_target_auto: "{f} → {t} % (höchstens {m} %)",
    ev_shift_decision_on: "Solarverschiebung geplant", ev_shift_decision_off: "Heute keine Solarverschiebung",
    ev_shift_brake: "Laden gebremst (Solarverschiebung)", ev_shift_change: "Bremse angepasst",
    ev_shift_release: "Volle Ladeleistung freigegeben", ev_shift_override: "Ladeleistungsgrenze von außen geändert", ev_shift_learn: "Solarverschiebung gelernt",
    ev_shift_reset: "Lernstand zurückgesetzt", ev_shift_problem: "Solarverschiebung: Problem",
    ev_system_island_start: "Stromausfall – Inselbetrieb", ev_system_island_end: "Netz wieder da", ev_system_reserve_set: "Backup-Reserve geschrieben – bestätigt", ev_system_reserve_mismatch: "Backup-Reserve abweichend", ev_system_backup_mode_on: "Backup-Modus eingeschaltet", ev_system_backup_mode_off: "Backup-Modus ausgeschaltet",
    d_island_end: "Dauer {m} min", d_reserve: "Soll {t} % · Ist {a} %", d_reserve_set: "Entladegrenze netzparallel {t} %", band_island: "Inselbetrieb",
    ev_system_start: "Home Assistant gestartet", ev_system_price_fetch_error: "Preisprognose: Internetdaten fehlen", ev_system_price_fetch_ok: "Preisprognose: Internetdaten da", ev_system_price_trained: "Preisprognose angelernt", ev_system_price_source: "Preisprognose: andere Quelle", ev_system_price_quality: "Preisprognose: Güte geändert", ev_system_price_setting: "Preisprognose: Einstellung geändert", ev_system_price_spot_fallback: "Börsenpreise von SMARD", ev_system_price_backtest: "Preisprognose: Nachtest", ev_system_price_level: "Preisprognose: Niveau angepasst", ev_system_price_retrain: "Preisprognose lernt neu an", ev_system_price_quality_reset: "Gütetest der Preisprognose beginnt neu", ev_grid_setting: "Netzladen: Einstellung geändert", d_trained: "{s} – {e} · {n} h · {d} Tage", d_pf_quality: "{d} Tage · Fehler {m} / {b} ct", d_kw_shape: "{kw} von {max} kW", ev_system_relearn: "Tagesbilanz neu angelernt",
    d_window: "{start}–{end} · {kw} kW", d_price: "Preis {p} ct · Schwelle {thr} ct", d_limit: "Preis {p} ct · Preisgrenze {thr} ct", d_need: "fehlen {need} kWh",
    d_brake: "{kw} kW bis {at}", d_offset: "Versatz {n} min", d_soc: "Ladezustand {soc} %",
    stop_plan: "kein Ladefenster mehr im Plan", stop_error: "Fehler beim Setzen", stop_stop: "Home Assistant wird beendet",
    stop_unload: "Integration neu geladen", stop_other: "beendet",
    stop_override: "anderes System hat übernommen", stop_off: "Steuerung ausgeschaltet",
    hist_error: "Verlaufsdaten konnten nicht geladen werden.",
    nav_back: "Früher", nav_fwd: "Später", nav_live: "Jetzt", nav_date: "Datum", nav_hourly: "Stundenwerte aus der Langzeitstatistik (Detailwerte für diesen Zeitraum nicht mehr gespeichert)",
    how_manual: "von Hand", how_auto: "automatisch",
  },
  en: {
    ev_system_solar_nn_on: "Solar forecast correction active", ev_system_solar_nn_off: "Solar forecast correction off", ev_system_grid_setting: "Grid operator setting changed", ev_system_expert_unlock: "Expert mode unlocked", ev_system_expert_unlock_failed: "Expert mode: unlock failed", ev_system_expert_lock: "Expert mode locked",
    var_help: "Explanation in the guide",
    pick_desc: "Show when, how and why the battery charged and discharged",
    log_title: "Activity log", lvl: "Level of detail", lvl_n: "Level {n}", lvl1: "Results", lvl2: "Reasons", lvl3: "State data", data: "State data",
    title: "Overview",
    now_grid: "Charging from the grid", now_pv: "Charging from solar", now_dis: "Discharging", now_idle: "Idle", now_unknown: "No data",
    pv: "PV", house: "House", battery: "Battery", grid: "Grid", soc: "State of charge",
    why_grid: "Grid charging", why_shift: "Solar shift",
    h: "{n} h", chart: "Power", d: "{n} days", f_label: "Filter", f_all: "All", f_grid: "Grid charging", f_shift: "Solar", f_system: "System", f_warn: "Warnings", q_ph: "Search: title, reason, variable", q_label: "Search the log", n_of: "{n} of {m} entries", loading: "Loading older entries …", load_err: "Older entries could not be loaded.", keep_note: "The log goes back {n} days.", chart_soc: "State of charge",
    band_grid: "Grid charge window", band_brake: "Solar brake",
    sum_charged: "Charged", sum_from_grid: "from the grid ≈", sum_discharged: "Discharged",
    sum_import: "Import", sum_export: "Export", sum_pv: "PV production",
    events: "Events", show_all: "Show all {n}", show_less: "Show less", none: "No events in this period.",
    no_hist: "No history yet – the curves start once version 2.1 is installed.",
    notFound: "No “activity log” sensor found. Use integration 2.1.0b1 or newer, or set entity.",
    today: "Today", yesterday: "Yesterday",
    ev_grid_start: "Grid charging started", ev_grid_change: "Grid charging adjusted", ev_grid_stop: "Grid charging ended", ev_grid_power_plan: "Charging power planned", d_pp_row: "{a}–{b} · {kw} kW · {kwh} kWh · {ct} ct",
    ev_grid_override: "Another system took over", ev_grid_problem: "Grid charging: problem", ev_grid_target_auto: "Automatic target state of charge changed", ev_grid_caution: "Grid charging caution adjusted", d_caution: "caution {f} → {t}", d_target_auto: "{f} → {t} % (at most {m} %)",
    ev_shift_decision_on: "Solar shift planned", ev_shift_decision_off: "No solar shift today",
    ev_shift_brake: "Charging slowed (solar shift)", ev_shift_change: "Brake adjusted",
    ev_shift_release: "Full charge power released", ev_shift_override: "Charge power limit changed elsewhere", ev_shift_learn: "Solar shift learned",
    ev_shift_reset: "Learning reset", ev_shift_problem: "Solar shift: problem",
    ev_system_island_start: "Power cut – off-grid operation", ev_system_island_end: "Grid back", ev_system_reserve_set: "Backup reserve written – confirmed", ev_system_reserve_mismatch: "Backup reserve differs", ev_system_backup_mode_on: "Backup mode on", ev_system_backup_mode_off: "Backup mode off",
    d_island_end: "duration {m} min", d_reserve: "target {t} % · actual {a} %", d_reserve_set: "on-grid discharge limit {t} %", band_island: "Off-grid",
    ev_system_start: "Home Assistant started", ev_system_price_fetch_error: "Price forecast: internet data missing", ev_system_price_fetch_ok: "Price forecast: internet data available", ev_system_price_trained: "Price forecast trained", ev_system_price_source: "Price forecast: other source", ev_system_price_quality: "Price forecast: quality changed", ev_system_price_setting: "Price forecast: setting changed", ev_system_price_spot_fallback: "Spot prices from SMARD", ev_system_price_backtest: "Price forecast: backtest", ev_system_price_level: "Price forecast: level adjusted", ev_system_price_retrain: "Price forecast learns again", ev_system_price_quality_reset: "Price forecast quality check starts again", ev_grid_setting: "Grid charging: setting changed", d_trained: "{s} – {e} · {n} h · {d} days", d_pf_quality: "{d} days · error {m} / {b} ct", d_kw_shape: "{kw} of {max} kW", ev_system_relearn: "Daily balance re-learned",
    d_window: "{start}–{end} · {kw} kW", d_price: "Price {p} ct · threshold {thr} ct", d_limit: "Price {p} ct · price limit {thr} ct", d_need: "{need} kWh missing",
    d_brake: "{kw} kW until {at}", d_offset: "Offset {n} min", d_soc: "State of charge {soc} %",
    stop_plan: "no charge window left in the plan", stop_error: "error while setting", stop_stop: "Home Assistant is stopping",
    stop_unload: "integration reloaded", stop_other: "ended",
    stop_override: "another system took over", stop_off: "control switched off",
    hist_error: "History could not be loaded.",
    nav_back: "Earlier", nav_fwd: "Later", nav_live: "Now", nav_date: "Date", nav_hourly: "Hourly values from long-term statistics (detailed values for this period are no longer stored)",
    how_manual: "manual", how_auto: "automatic",
  },
  zh: {
    ev_system_solar_nn_on: "光伏预测修正已启用", ev_system_solar_nn_off: "光伏预测修正已关闭", ev_system_grid_setting: "电网运营商设置已更改", ev_system_expert_unlock: "专家模式已解锁", ev_system_expert_unlock_failed: "专家模式：解锁失败", ev_system_expert_lock: "专家模式已锁定",
    var_help: "手册中的说明",
    pick_desc: "显示电池何时、如何以及为何充电和放电",
    title: "总览",
    now_grid: "正在从电网充电", now_pv: "正在用光伏充电", now_dis: "正在放电", now_idle: "空闲", now_unknown: "无数据",
    pv: "光伏", house: "家庭", battery: "电池", grid: "电网", soc: "荷电状态",
    why_grid: "电网充电", why_shift: "光伏充电延后",
    h: "{n} 小时", chart: "功率", d: "{n} 天", f_label: "筛选", f_all: "全部", f_grid: "电网充电", f_shift: "光伏", f_system: "系统", f_warn: "警告", q_ph: "搜索：标题、原因、变量", q_label: "搜索日志", n_of: "{m} 条中的 {n} 条", loading: "正在加载较早的条目……", load_err: "无法加载较早的条目。", keep_note: "日志可追溯 {n} 天。", chart_soc: "荷电状态",
    band_grid: "电网充电时段", band_brake: "光伏限功率",
    sum_charged: "已充电", sum_from_grid: "其中来自电网 ≈", sum_discharged: "已放电",
    sum_import: "取电", sum_export: "馈网", sum_pv: "光伏发电",
    events: "事件", show_all: "显示全部 {n} 条", show_less: "收起", none: "此时段内没有事件。",
    no_hist: "尚无历史数据——曲线从安装 2.1 版本后开始记录。",
    notFound: "未找到“运行记录”传感器。请使用 2.1.0b1 或更新版本的集成，或设置 entity。",
    today: "今天", yesterday: "昨天",
    ev_grid_start: "电网充电已开始", ev_grid_change: "电网充电已调整", ev_grid_stop: "电网充电已结束", ev_grid_power_plan: "已计划充电功率", d_pp_row: "{a}–{b} · {kw} kW · {kwh} kWh · {ct} 分",
    ev_grid_override: "其他系统已接管", ev_grid_problem: "电网充电：问题", ev_grid_target_auto: "自动目标荷电状态已调整", ev_grid_caution: "电网充电谨慎度已调整", d_caution: "谨慎度 {f} → {t}", d_target_auto: "{f} → {t} %（上限 {m} %）",
    ev_shift_decision_on: "已计划光伏充电延后", ev_shift_decision_off: "今天不延后光伏充电",
    ev_shift_brake: "充电已限功率（光伏充电延后）", ev_shift_change: "限功率已调整",
    ev_shift_release: "已放开全部充电功率", ev_shift_override: "充电功率上限已被外部修改", ev_shift_learn: "光伏充电延后已学习",
    ev_shift_reset: "学习状态已重置", ev_shift_problem: "光伏充电延后：问题",
    ev_system_island_start: "停电——离网运行", ev_system_island_end: "电网恢复", ev_system_reserve_set: "备用电量已写入——已确认", ev_system_reserve_mismatch: "备用电量不一致", ev_system_backup_mode_on: "备用模式已开启", ev_system_backup_mode_off: "备用模式已关闭",
    d_island_end: "持续 {m} 分钟", d_reserve: "目标 {t} % · 实际 {a} %", d_reserve_set: "并网放电下限 {t} %", band_island: "离网运行",
    ev_system_start: "Home Assistant 已启动", ev_system_price_fetch_error: "电价预测：缺少互联网数据", ev_system_price_fetch_ok: "电价预测：互联网数据可用", ev_system_price_trained: "电价预测已学习", ev_system_price_source: "电价预测：来源变更", ev_system_price_quality: "电价预测：质量变化", ev_system_price_setting: "电价预测：设置已更改", ev_system_price_spot_fallback: "现货价格来自 SMARD", ev_system_price_backtest: "电价预测：回测", ev_system_price_level: "电价预测：水平已调整", ev_system_price_retrain: "电价预测重新学习", ev_system_price_quality_reset: "电价预测质量检验重新开始", ev_grid_setting: "电网充电：设置已更改", d_trained: "{s} – {e} · {n} 小时 · {d} 天", d_pf_quality: "{d} 天 · 误差 {m} / {b} 分", d_kw_shape: "{kw} / {max} kW", ev_system_relearn: "日能量平衡已重新学习",
    d_window: "{start}–{end} · {kw} kW", d_price: "电价 {p} 欧分 · 阈值 {thr} 欧分", d_limit: "电价 {p} 欧分 · 价格上限 {thr} 欧分", d_need: "缺少 {need} kWh",
    d_brake: "{kw} kW 至 {at}", d_offset: "偏移 {n} 分钟", d_soc: "荷电状态 {soc} %",
    stop_plan: "计划中已无充电时段", stop_error: "设置时出错", stop_stop: "Home Assistant 正在停止",
    stop_unload: "集成已重新加载", stop_other: "已结束",
    stop_override: "其他系统已接管", stop_off: "控制已关闭",
    hist_error: "无法加载历史数据。",
    nav_back: "更早", nav_fwd: "更晚", nav_live: "现在", nav_date: "日期", nav_hourly: "来自长期统计的小时值（该时段的详细数据已不再保存）",
    how_manual: "手动", how_auto: "自动",
  },
  ja: {
    ev_system_solar_nn_on: "太陽光予測の補正が有効", ev_system_solar_nn_off: "太陽光予測の補正がオフ", ev_system_grid_setting: "系統運用者の設定を変更", ev_system_expert_unlock: "エキスパートモードをロック解除", ev_system_expert_unlock_failed: "エキスパートモード：ロック解除に失敗", ev_system_expert_lock: "エキスパートモードをロック",
    var_help: "ガイドの説明",
    log_title: "アクティビティログ", lvl: "詳細レベル", lvl_n: "レベル {n}", lvl1: "結果", lvl2: "理由", lvl3: "状態データ", data: "状態データ",
    pick_desc: "蓄電池がいつ、どのように、なぜ充放電したかを表示",
    log_title: "日志", lvl: "详细程度", lvl_n: "第 {n} 级", lvl1: "结果", lvl2: "原因", lvl3: "状态数据", data: "状态数据",
    title: "概要",
    now_grid: "系統から充電中", now_pv: "太陽光で充電中", now_dis: "放電中", now_idle: "待機中", now_unknown: "データなし",
    pv: "太陽光", house: "家庭", battery: "蓄電池", grid: "系統", soc: "充電率",
    why_grid: "系統充電", why_shift: "太陽光充電シフト",
    h: "{n} 時間", chart: "電力", d: "{n} 日", f_label: "フィルター", f_all: "すべて", f_grid: "系統充電", f_shift: "太陽光", f_system: "システム", f_warn: "警告", q_ph: "検索：タイトル、理由、変数", q_label: "ログを検索", n_of: "{m} 件中 {n} 件", loading: "以前の記録を読み込み中…", load_err: "以前の記録を読み込めませんでした。", keep_note: "ログは {n} 日前まで保存されます。", chart_soc: "充電率",
    band_grid: "系統充電の時間帯", band_brake: "太陽光の充電抑制",
    sum_charged: "充電量", sum_from_grid: "うち系統から ≈", sum_discharged: "放電量",
    sum_import: "買電", sum_export: "売電", sum_pv: "太陽光発電量",
    events: "イベント", show_all: "すべて表示（{n} 件）", show_less: "折りたたむ", none: "この期間のイベントはありません。",
    no_hist: "履歴データはまだありません。曲線はバージョン 2.1 のインストール後に記録されます。",
    notFound: "「動作ログ」センサーが見つかりません。統合 2.1.0b1 以降を使うか、entity を指定してください。",
    today: "今日", yesterday: "昨日",
    ev_grid_start: "系統充電を開始", ev_grid_change: "系統充電を調整", ev_grid_stop: "系統充電を終了", ev_grid_power_plan: "充電出力を計画", d_pp_row: "{a}–{b} · {kw} kW · {kwh} kWh · {ct} ct",
    ev_grid_override: "別のシステムが制御を引き継ぎました", ev_grid_problem: "系統充電：問題", ev_grid_target_auto: "目標充電率を自動調整", ev_grid_caution: "系統充電の慎重度を調整", d_caution: "慎重度 {f} → {t}", d_target_auto: "{f} → {t} %（上限 {m} %）",
    ev_shift_decision_on: "太陽光充電シフトを予定", ev_shift_decision_off: "今日は太陽光充電シフトなし",
    ev_shift_brake: "充電を抑制（太陽光充電シフト）", ev_shift_change: "抑制を調整",
    ev_shift_release: "充電電力の制限を解除", ev_shift_override: "充電電力の上限が外部で変更", ev_shift_learn: "太陽光充電シフトを学習",
    ev_shift_reset: "学習状態をリセット", ev_shift_problem: "太陽光充電シフト：問題",
    ev_system_island_start: "停電 – 自立運転", ev_system_island_end: "系統が復旧", ev_system_reserve_set: "バックアップ残量を書き込み – 確認済み", ev_system_reserve_mismatch: "バックアップ残量が不一致", ev_system_backup_mode_on: "バックアップモード オン", ev_system_backup_mode_off: "バックアップモード オフ",
    d_island_end: "継続 {m} 分", d_reserve: "目標 {t} % · 実際 {a} %", d_reserve_set: "系統連系時の放電下限 {t} %", band_island: "自立運転",
    ev_system_start: "Home Assistant を起動", ev_system_price_fetch_error: "料金予測：インターネットのデータなし", ev_system_price_fetch_ok: "料金予測：インターネットのデータあり", ev_system_price_trained: "料金予測を学習", ev_system_price_source: "料金予測：ソース変更", ev_system_price_quality: "料金予測：精度が変化", ev_system_price_setting: "料金予測：設定を変更", ev_system_price_spot_fallback: "市場価格を SMARD から取得", ev_system_price_backtest: "料金予測：バックテスト", ev_system_price_level: "料金予測：水準を調整", ev_system_price_retrain: "料金予測を再学習", ev_system_price_quality_reset: "料金予測の品質チェックをやり直し", ev_grid_setting: "系統充電：設定を変更", d_trained: "{s} – {e} · {n} 時間 · {d} 日", d_pf_quality: "{d} 日 · 誤差 {m} / {b} ct", d_kw_shape: "{kw} / {max} kW", ev_system_relearn: "1 日の電力収支を再学習",
    d_window: "{start}–{end} · {kw} kW", d_price: "価格 {p} ct · しきい値 {thr} ct", d_limit: "価格 {p} ct · 価格上限 {thr} ct", d_need: "不足 {need} kWh",
    d_brake: "{at} まで {kw} kW", d_offset: "オフセット {n} 分", d_soc: "充電率 {soc} %",
    stop_plan: "計画に充電時間帯がなくなりました", stop_error: "設定中のエラー", stop_stop: "Home Assistant を停止中",
    stop_unload: "統合を再読み込み", stop_other: "終了",
    stop_override: "別のシステムが制御を引き継ぎました", stop_off: "制御をオフにしました",
    hist_error: "履歴を読み込めませんでした。",
    nav_back: "前へ", nav_fwd: "次へ", nav_live: "現在", nav_date: "日付", nav_hourly: "長期統計の1時間値（この期間の詳細値はもう保存されていません）",
    how_manual: "手動", how_auto: "自動",
  },
  // nl:begin OV_TEXT (generated by tools/build_translations.py)
  "nl": {
    "ev_system_solar_nn_on": "Correctie van de zonneprognose actief",
    "ev_system_solar_nn_off": "Correctie van de zonneprognose uit",
    "ev_system_grid_setting": "Instelling van de netbeheerder gewijzigd",
    "ev_system_expert_unlock": "Expertmodus ontgrendeld",
    "ev_system_expert_unlock_failed": "Expertmodus: ontgrendelen mislukt",
    "ev_system_expert_lock": "Expertmodus vergrendeld",
    "var_help": "Uitleg in de handleiding",
    "pick_desc": "Tonen wanneer, hoe en waarom de batterij laadde en ontlaadde",
    "log_title": "Activiteitenlogboek",
    "lvl": "Detailniveau",
    "lvl_n": "Niveau {n}",
    "lvl1": "Resultaten",
    "lvl2": "Redenen",
    "lvl3": "Toestandsgegevens",
    "data": "Toestandsgegevens",
    "title": "Overzicht",
    "now_grid": "Laden uit het net",
    "now_pv": "Laden met zonnestroom",
    "now_dis": "Ontladen",
    "now_idle": "Stand-by",
    "now_unknown": "Geen gegevens",
    "pv": "PV",
    "house": "Huis",
    "battery": "Batterij",
    "grid": "Net",
    "soc": "Laadniveau",
    "why_grid": "Laden uit het net",
    "why_shift": "Zonneverschuiving",
    "h": "{n} u",
    "chart": "Vermogen",
    "d": "{n} dagen",
    "f_label": "Filter",
    "f_all": "Alle",
    "f_grid": "Laden uit het net",
    "f_shift": "Zon",
    "f_system": "Systeem",
    "f_warn": "Waarschuwingen",
    "q_ph": "Zoeken: titel, reden, variabele",
    "q_label": "Logboek doorzoeken",
    "n_of": "{n} van {m} regels",
    "loading": "Oudere regels worden geladen …",
    "load_err": "Oudere regels konden niet worden geladen.",
    "keep_note": "Het logboek gaat {n} dagen terug.",
    "chart_soc": "Laadniveau",
    "band_grid": "Laadvenster net",
    "band_brake": "Zonnerem",
    "sum_charged": "Geladen",
    "sum_from_grid": "uit het net ≈",
    "sum_discharged": "Ontladen",
    "sum_import": "Afname",
    "sum_export": "Teruglevering",
    "sum_pv": "PV-opwek",
    "events": "Gebeurtenissen",
    "show_all": "Alle {n} tonen",
    "show_less": "Minder tonen",
    "none": "Geen gebeurtenissen in deze periode.",
    "no_hist": "Nog geen geschiedenis – de curves beginnen zodra versie 2.1 is geïnstalleerd.",
    "notFound": "Geen sensor “Activiteitenlogboek” gevonden. Gebruik integratie 2.1.0b1 of nieuwer, of stel entity in.",
    "today": "Vandaag",
    "yesterday": "Gisteren",
    "ev_grid_start": "Laden uit het net gestart",
    "ev_grid_change": "Laden uit het net aangepast",
    "ev_grid_stop": "Laden uit het net beëindigd",
    "ev_grid_power_plan": "Laadvermogen gepland",
    "d_pp_row": "{a}–{b} · {kw} kW · {kwh} kWh · {ct} ct",
    "ev_grid_override": "Ander systeem heeft de sturing overgenomen",
    "ev_grid_problem": "Laden uit het net: probleem",
    "ev_grid_target_auto": "Automatisch doel-laadniveau gewijzigd",
    "ev_grid_caution": "Voorzichtigheid laden uit het net aangepast",
    "d_caution": "voorzichtigheid {f} → {t}",
    "d_target_auto": "{f} → {t} % (maximaal {m} %)",
    "ev_shift_decision_on": "Zonneverschuiving gepland",
    "ev_shift_decision_off": "Vandaag geen zonneverschuiving",
    "ev_shift_brake": "Laden vertraagd (zonneverschuiving)",
    "ev_shift_change": "Rem aangepast",
    "ev_shift_release": "Vol laadvermogen vrijgegeven",
    "ev_shift_override": "Grens laadvermogen elders gewijzigd",
    "ev_shift_learn": "Zonneverschuiving geleerd",
    "ev_shift_reset": "Leren gereset",
    "ev_shift_problem": "Zonneverschuiving: probleem",
    "ev_system_island_start": "Stroomstoring – eilandbedrijf",
    "ev_system_island_end": "Net hersteld",
    "ev_system_reserve_set": "Back-upreserve geschreven – bevestigd",
    "ev_system_reserve_mismatch": "Back-upreserve wijkt af",
    "ev_system_backup_mode_on": "Back-upmodus aan",
    "ev_system_backup_mode_off": "Back-upmodus uit",
    "d_island_end": "duur {m} min",
    "d_reserve": "doel {t} % · werkelijk {a} %",
    "d_reserve_set": "ontlaadgrens net {t} %",
    "band_island": "Eilandbedrijf",
    "ev_system_start": "Home Assistant gestart",
    "ev_system_price_fetch_error": "Prijsprognose: internetgegevens ontbreken",
    "ev_system_price_fetch_ok": "Prijsprognose: internetgegevens beschikbaar",
    "ev_system_price_trained": "Prijsprognose getraind",
    "ev_system_price_source": "Prijsprognose: andere bron",
    "ev_system_price_quality": "Prijsprognose: kwaliteit gewijzigd",
    "ev_system_price_setting": "Prijsprognose: instelling gewijzigd",
    "ev_system_price_spot_fallback": "Beursprijzen van SMARD",
    "ev_system_price_backtest": "Prijsprognose: nabeoordeling",
    "ev_system_price_level": "Prijsprognose: niveau aangepast",
    "ev_system_price_retrain": "Prijsprognose leert opnieuw",
    "ev_system_price_quality_reset": "Kwaliteitstoets van de prijsprognose begint opnieuw",
    "ev_grid_setting": "Laden uit het net: instelling gewijzigd",
    "d_trained": "{s} – {e} · {n} u · {d} dagen",
    "d_pf_quality": "{d} dagen · afwijking {m} / {b} ct",
    "d_kw_shape": "{kw} van {max} kW",
    "ev_system_relearn": "Dagbalans opnieuw geleerd",
    "d_window": "{start}–{end} · {kw} kW",
    "d_price": "Prijs {p} ct · drempel {thr} ct",
    "d_limit": "Prijs {p} ct · prijsgrens {thr} ct",
    "d_need": "{need} kWh ontbreekt",
    "d_brake": "{kw} kW tot {at}",
    "d_offset": "Afwijking {n} min",
    "d_soc": "Laadniveau {soc} %",
    "stop_plan": "geen laadvenster meer in het plan",
    "stop_error": "fout bij het instellen",
    "stop_stop": "Home Assistant stopt",
    "stop_unload": "integratie opnieuw geladen",
    "stop_other": "beëindigd",
    "stop_override": "ander systeem heeft de sturing overgenomen",
    "stop_off": "sturing uitgeschakeld",
    "hist_error": "Geschiedenis kon niet worden geladen.",
    "nav_back": "Eerder",
    "nav_fwd": "Later",
    "nav_live": "Nu",
    "nav_date": "Datum",
    "nav_hourly": "Uurwaarden uit de langetermijnstatistieken (gedetailleerde waarden voor deze periode zijn niet meer opgeslagen)",
    "how_manual": "handmatig",
    "how_auto": "automatisch",
  },
  // nl:end OV_TEXT
};

// Card language: German, Chinese, Japanese or English (every other language → English).
const OV_LOCALES = { de: "de-DE", en: "en-US", zh: "zh-CN", ja: "ja-JP", nl: "nl-NL" };
// Help button: opens the user guide (served by the integration) at the section of this card.
function ovHelpPage(lang) {
  return lang === "de" ? "de" : lang === "zh" ? "zh-Hans" : lang === "nl" ? "nl" : "en";
}
function ovHelp(lang, section) {
  const page = ovHelpPage(lang);
  const label = ({ de: "Hilfe", en: "Help", zh: "帮助", ja: "ヘルプ", nl: "Help" })[lang] || "Help";
  return `<a class="help" href="/ampere_modbus/help/${page}.html#${section}" target="_blank" rel="noopener" aria-label="${label}" title="${label}"><span aria-hidden="true">?</span></a>`;
}

function ovLang(hass) {
  const code = String(hass?.locale?.language || hass?.language || "en").toLowerCase();
  if (code.startsWith("de")) return "de";
  if (code.startsWith("zh")) return "zh";
  if (code.startsWith("ja")) return "ja";
  if (code.startsWith("nl")) return "nl";
  return "en";
}

// Colours of the four flows (theme variables with fallbacks) and of the bands.
const OV_ACCENT = "var(--primary-color, #03a9f4)";
const OV_COLOR = {
  pv: "var(--warning-color, #ffa600)", house: "var(--primary-text-color, #212121)",
  battery: "var(--success-color, #43a047)", grid: "var(--error-color, #db4437)",
  soc: "var(--success-color, #43a047)",
};
const OV_SRC_COLOR = { grid: OV_ACCENT, shift: "var(--warning-color, #ffa600)", system: "var(--secondary-text-color, #727272)" };
const OV_STATUS_COLOR = {
  grid: OV_ACCENT, pv: "var(--warning-color, #ffa600)", dis: "var(--success-color, #43a047)",
  idle: "var(--disabled-text-color, #9e9e9e)", unknown: "var(--disabled-text-color, #9e9e9e)",
};

const ovEsc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/**
 * Time-weighted mean of a step series per bucket.
 * points: [{t, v}] sorted by t (each value holds until the next point).
 * Returns [{t, v}] with one value per bucket start (null where no data).
 */
function ovBucket(points, t0, t1, step) {
  // A value holds until the next point (the recorder stores changes only);
  // "unavailable" arrives as NaN and makes a gap.
  const HOLD = Infinity;
  const out = [];
  let i = 0;
  for (let b = t0; b < t1; b += step) {
    const e = Math.min(t1, b + step);
    // Skip points whose hold time ended before this bucket.
    while (i < points.length && Math.min(i + 1 < points.length ? points[i + 1].t : t1, points[i].t + HOLD) <= b) i++;
    let sum = 0, dur = 0;
    for (let j = i; j < points.length && points[j].t < e; j++) {
      const v = points[j].v;
      if (!Number.isFinite(v)) continue;
      const end = Math.min(j + 1 < points.length ? points[j + 1].t : t1, points[j].t + HOLD);
      const s0 = Math.max(b, points[j].t), s1 = Math.min(e, end);
      if (s1 > s0) { sum += v * (s1 - s0); dur += s1 - s0; }
    }
    out.push({ t: b, v: dur > (e - b) * 0.2 ? sum / dur : null });
  }
  return out;
}

/**
 * Step segments [from, to, value] of a raw series inside t0…t1 (each value holds
 * until the next point; NaN values are gaps).
 */
function ovSegments(points, t0, t1) {
  const out = [];
  for (let j = 0; j < points.length; j++) {
    const a = Math.max(t0, points[j].t), b = Math.min(t1, j + 1 < points.length ? points[j + 1].t : t1);
    if (b > a && Number.isFinite(points[j].v)) out.push([a, b, points[j].v]);
  }
  return out;
}

/**
 * Energy in kWh of the positive (sign 1) or negative (sign −1) part of a raw
 * series.  Raw points are used, so a charge and a discharge within one chart
 * bucket do not cancel out.
 */
function ovEnergy(points, t0, t1, sign) {
  let wh = 0;
  for (const [a, b, v] of ovSegments(points, t0, t1)) if (v * sign > 0) wh += Math.abs(v) * (b - a) / 3600e3;
  return wh / 1000;
}

/** Energy in kWh charged while importing: min(charge, import) over the merged timeline. */
function ovFromGrid(battery, grid, t0, t1) {
  const sa = ovSegments(battery, t0, t1), sb = ovSegments(grid, t0, t1);
  let i = 0, j = 0, wh = 0;
  while (i < sa.length && j < sb.length) {
    const a = Math.max(sa[i][0], sb[j][0]), b = Math.min(sa[i][1], sb[j][1]);
    if (b > a && sa[i][2] > 0 && sb[j][2] > 0) wh += Math.min(sa[i][2], sb[j][2]) * (b - a) / 3600e3;
    if (sa[i][1] <= sb[j][1]) i++; else j++;
  }
  return wh / 1000;
}

class SajOverviewCard extends HTMLElement {
  /** Default configuration for the card picker (everything is found automatically). */
  static getStubConfig() { return {}; }

  /** Store the YAML configuration of the card. */
  setConfig(config) {
    this._config = { hours: 24, events: 8, show_events: true, ...(config || {}) };
    this._isLog = this._config.view === "log";
    let lvl = 2;
    try { lvl = Number(window.localStorage.getItem("saj-log-level") ?? window.localStorage.getItem("ampere-log-level")) || 2; } catch (e) { /* storage blocked */ }
    this._level = [1, 2, 3].includes(lvl) ? lvl : 2;
    const ranges = this._isLog ? OV_LOG_RANGES : OV_RANGES;
    this._hours = ranges.includes(Number(this._config.hours)) ? Number(this._config.hours) : 24;
    let flt = "all";
    try { flt = window.localStorage.getItem("saj-log-filter") || "all"; } catch (e) { /* storage blocked */ }
    this._filter = OV_LOG_FILTERS.includes(flt) ? flt : "all";
    this._q = "";
    this._arch = new Map();   // older log periods from the backend: key → {events, at} | {error}
    this._hist = null;
    this._histAt = 0;
    this._end = null;      // end of the shown period in ms; null = live up to now
    this._showAll = false;
    this._hover = null;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }

  /** Approximate height in rows for the masonry dashboard. */
  getCardSize() { return 10; }
  /** Size hints for the sections dashboard. */
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

  /** Card added to the page: re-render when the width changes. */
  connectedCallback() {
    if (!this._ro && window.ResizeObserver) {
      this._ro = new ResizeObserver(() => {
        const w = this.clientWidth;
        if (w && Math.abs(w - (this._lastW || 0)) > 8) { this._lastW = w; this._render(); }
      });
    }
    this._ro?.observe(this);
  }

  /** Card removed: stop the observer. */
  disconnectedCallback() { this._ro?.disconnect(); }

  /** Home Assistant pushes a new state object; re-render only when our entities changed. */
  set hass(hass) {
    this._hass = hass;
    const id = this._entityId();
    const st = id ? hass.states[id] : undefined;
    const ids = st?.attributes?.entities || {};
    // The flows change every few seconds; the card follows them at most every 30 s.
    const key = [st, hass.states[ids.plan], hass.states[ids.shift]];
    const changed = key.some((s, i) => s !== this._lastKey?.[i]);
    // While someone types in the log search, a state update must not take the focus away.
    if (this._isLog && this._rendered && this.shadowRoot?.activeElement?.classList?.contains("q")) return;
    if (!changed && this._rendered && (this._hovering || Date.now() - (this._renderedAt || 0) < 30e3)) return;
    this._lastKey = key;
    this._render();
  }

  /** Card language (de/en/zh/ja) from the viewer's profile. */
  _lang() { return ovLang(this._hass); }
  /** Locale for number, date and time formatting. */
  _loc() { return OV_LOCALES[this._lang()]; }
  /** Backend text in the viewer's language (texts come in every language). */
  _msg(all, fallback) { return (all && all[{ zh: "zh-Hans" }[this._lang()] || this._lang()]) || fallback || ""; }
  /** Translated UI text for key, with {placeholders} filled in. */
  _t(k, vars) {
    let s = OV_TEXT[this._lang()][k] ?? OV_TEXT.en[k] ?? k;
    if (vars) for (const [a, b] of Object.entries(vars)) s = s.split(`{${a}}`).join(b);
    return s;
  }

  /** Entity id of the activity sensor (configured or found by its marker attribute). */
  _entityId() {
    if (this._config?.entity) return this._config.entity;
    if (this._autoId && this._hass?.states[this._autoId]) return this._autoId;
    const hit = Object.values(this._hass?.states || {}).find((s) => s.attributes?.ampere_activity === true);
    this._autoId = hit?.entity_id;
    return this._autoId;
  }

  /** Number formatted for the card language, optionally with unit; '–' for missing values. */
  _num(v, d = 1, unit = "") {
    if (v === null || v === undefined || v === "" || Number.isNaN(Number(v))) return "–";
    const s = Number(v).toLocaleString(this._loc(), { minimumFractionDigits: d, maximumFractionDigits: d });
    return unit ? `${s} ${unit}` : s;
  }

  /** Clock time (hh:mm) in the card locale. */
  _time(t) { return new Date(t).toLocaleTimeString(this._loc(), { hour: "2-digit", minute: "2-digit" }); }

  /** Day label: today, yesterday or the weekday and date. */
  _day(t) {
    const d = new Date(t), now = new Date();
    const same = (a, b) => a.toDateString() === b.toDateString();
    if (same(d, now)) return this._t("today");
    if (same(d, new Date(now.getTime() - 864e5))) return this._t("yesterday");
    return d.toLocaleDateString(this._loc(), { weekday: "short", day: "numeric", month: "short" });
  }

  /** Current numeric state of an entity, or null. */
  _val(id) {
    const v = parseFloat(this._hass?.states[id]?.state);
    return Number.isFinite(v) ? v : null;
  }

  // ------------------------------------------------------------------ history
  /** Fetch the flow and state-of-charge history (again after 5 minutes or a new period). */
  _maybeFetch(ids) {
    const list = ["pv", "house", "battery", "grid", "soc"].map((k) => k === "soc" ? (ids.soc || ids.soc_alt) : ids[k]).filter(Boolean);
    if (!list.length || !this._hass?.callWS || this._busy) return;
    const key = list.join() + "|" + this._hours + "|" + (this._end ?? "live");
    // Live: refresh every 5 minutes; an earlier period does not change and is loaded once.
    if (this._histKey === key && (this._end != null || Date.now() - this._histAt < 5 * 60e3)) return;
    this._busy = true;
    const end = new Date(this._t1()), start = new Date(end.getTime() - this._hours * 3600e3);
    this._hass.callWS({
      type: "history/history_during_period", start_time: start.toISOString(), end_time: end.toISOString(),
      entity_ids: list, minimal_response: true, no_attributes: true, significant_changes_only: false,
    }).then((res) => {
      const out = {};
      for (const id of list) {
        out[id] = (res?.[id] || []).map((p) => ({ t: Number(p.lu ?? p.lc ?? 0) * 1000, v: parseFloat(p.s) }))
          .filter((p) => p.t > 0).sort((a, b) => a.t - b.t);
      }
      // Detailed history purged (recorder keeps 10 days by default): hourly means from long-term statistics.
      if (list.every((id2) => !out[id2].length)) return this._fetchStats(list, start, end).then((st) => ({ out: st, hourly: true }));
      return { out, hourly: false };
    }).then(({ out, hourly }) => {
      this._hist = out; this._hourly = hourly; this._histKey = key; this._histAt = Date.now(); this._histError = false;
    }).catch(() => { this._histAt = Date.now(); this._histKey = key; this._histError = true; })
      .finally(() => { this._busy = false; this._render(); });
  }

  /** Hourly mean values of the long-term statistics, in the same shape as the history. */
  _fetchStats(list, start, end) {
    return this._hass.callWS({
      type: "recorder/statistics_during_period", start_time: start.toISOString(), end_time: end.toISOString(),
      statistic_ids: list, period: "hour", types: ["mean"],
    }).then((res) => {
      const out = {};
      for (const id of list) {
        // "start" is in ms (newer Home Assistant) or an ISO text; the value stands for the middle of the hour.
        out[id] = (res?.[id] || []).map((p) => ({ t: (typeof p.start === "number" ? p.start : Date.parse(p.start)) + 1800e3, v: Number(p.mean) }))
          .filter((p) => Number.isFinite(p.t) && Number.isFinite(p.v)).sort((a, b) => a.t - b.t);
      }
      return out;
    });
  }

  /** End of the shown period in ms: the chosen time or now. */
  _t1() { return this._end ?? Date.now(); }

  /** Move the shown period: back or forward by one period, to a day, or back to live. */
  _goto(end) {
    // The log goes back OV_LOG_KEEP_DAYS days: the period never starts before that.
    const oldest = Date.now() - OV_LOG_KEEP_DAYS * 864e5;
    if (this._isLog && end != null) end = Math.max(end, oldest + this._hours * 3600e3);
    this._end = end == null || end >= Date.now() - 60e3 ? null : end;
    this._showAll = false;
    this._render();
  }

  /** Bucketed series for the chart period: {pv, house, battery, grid, soc, t0, t1, step}. */
  _series(ids) {
    const t1 = this._t1(), t0 = t1 - this._hours * 3600e3;
    // One bucket per ~3 px, at least one minute.
    const step = Math.max(60e3, Math.round((t1 - t0) / 300 / 60e3) * 60e3);
    const out = { t0, t1, step, empty: true };
    for (const k of ["pv", "house", "battery", "grid", "soc"]) {
      const id = k === "soc" ? (ids.soc || ids.soc_alt) : ids[k];
      const pts = (this._hist?.[id] || []).slice();
      // The live value closes the series up to now (only in the live view).
      const live = this._end == null ? this._val(id) : null;
      if (live != null) pts.push({ t: t1 - 1, v: live });
      out[k] = ovBucket(pts, t0, t1, step);
      out.raw = out.raw || {};
      out.raw[k] = pts;
      if (k !== "soc" && out[k].some((b) => b.v != null)) out.empty = false;
    }
    return out;
  }

  // ------------------------------------------------------------------ events and bands
  /** Events of the activity sensor, oldest first, with time as number. */
  _events(a) {
    return (a.events || []).map((e) => ({ ...e, ts: new Date(e.t).getTime(), data: e.data || {} }))
      .filter((e) => Number.isFinite(e.ts)).sort((x, y) => x.ts - y.ts);
  }

  /** Time bands of grid charge windows and solar brake phases from the events. */
  _bands(events, now) {
    const bands = [];
    let grid = null, brake = null, island = null;
    for (const e of events) {
      if (e.src === "grid" && (e.kind === "start" || e.kind === "change")) { if (!grid) grid = { kind: "grid", from: e.ts, ev: e }; }
      else if (e.src === "grid" && (e.kind === "stop" || e.kind === "override")) { if (grid) { bands.push({ ...grid, to: e.ts }); grid = null; } }
      else if (e.src === "shift" && (e.kind === "brake" || e.kind === "change")) { if (!brake) brake = { kind: "brake", from: e.ts, ev: e }; }
      else if (e.src === "shift" && (e.kind === "release" || e.kind === "reset" || e.kind === "override")) { if (brake) { bands.push({ ...brake, to: e.ts }); brake = null; } }
      else if (e.src === "system" && e.kind === "island_start") { if (!island) island = { kind: "island", from: e.ts, ev: e }; }
      else if (e.src === "system" && e.kind === "island_end") { if (island) { bands.push({ ...island, to: e.ts }); island = null; } }
      else if (e.src === "system" && e.kind === "start") {
        // A restart restores the inverter settings first: open bands end there.
        if (grid) { bands.push({ ...grid, to: e.ts }); grid = null; }
        // The grid state after a restart is logged again (off-grid on the first poll), so an open off-grid band ends here.
        if (island) { bands.push({ ...island, to: e.ts }); island = null; }
      }
    }
    if (grid) bands.push({ ...grid, to: now, open: true });
    if (brake) bands.push({ ...brake, to: now, open: true });
    if (island) bands.push({ ...island, to: now, open: true });
    return bands;
  }

  /** Title of an event in the card language. */
  _evTitle(e) {
    if (e.src === "shift" && e.kind === "decision") return this._t(e.data.shift ? "ev_shift_decision_on" : "ev_shift_decision_off");
    return this._t(`ev_${e.src}_${e.kind}`);
  }

  /** Detail line of an event: numbers from its data plus the backend reason. */
  _evDetail(e) {
    const d = e.data, bits = [];
    if (e.src === "grid" && (e.kind === "start" || e.kind === "change")) {
      bits.push(this._t("d_window", { start: d.start || "–", end: d.end || "–", kw: this._num(d.kw, 1) }));
      if (d.price != null) bits.push(this._t(d.mode === "limit" ? "d_limit" : "d_price", { p: this._num(d.price, 1), thr: this._num(d.threshold, 1) }));
      if (d.need_kwh != null) bits.push(this._t("d_need", { need: this._num(d.need_kwh, 1) }));
      if (d.shaped) bits.push(this._t("d_kw_shape", { kw: this._num(d.kw, 1), max: this._num(d.kw_max, 1) }));
    } else if (e.src === "grid" && e.kind === "power_plan") {
      bits.push(this._ppRows(d.power_plan).join("; "));
    } else if (e.src === "system" && e.kind === "price_trained") {
      bits.push(this._t("d_trained", { s: d.start || "–", e: d.end || "–", n: d.hours ?? 0, d: d.trained_days ?? 0 }));
    } else if (e.src === "system" && (e.kind === "price_quality" || e.kind === "price_backtest")) {
      bits.push(this._t("d_pf_quality", { d: d.days ?? 0, m: d.mae_ct != null ? this._num(d.mae_ct, 1) : "–", b: d.mae_base_ct != null ? this._num(d.mae_base_ct, 1) : "–" }));
    } else if (e.src === "grid" && e.kind === "stop") {
      if (d.reason && d.reason !== "plan") bits.push(this._t(`stop_${d.reason}`));
      if (d.soc != null) bits.push(this._t("d_soc", { soc: this._num(d.soc, 0) }));
    } else if (e.src === "shift" && (e.kind === "brake" || e.kind === "change")) {
      bits.push(this._t("d_brake", { kw: this._num(d.kw, 1), at: d.release_at ? this._time(d.release_at) : "–" }));
    } else if (e.src === "shift" && e.kind === "learn" && d.offset_min != null) {
      bits.push(this._t("d_offset", { n: (d.offset_min > 0 ? "+" : "") + d.offset_min }));
    } else if (e.src === "system" && e.kind === "island_end" && d.minutes != null) {
      bits.push(this._t("d_island_end", { m: d.minutes }));
    } else if (e.src === "system" && e.kind === "reserve_mismatch") {
      bits.push(this._t("d_reserve", { t: this._num(d.target, 0), a: this._num(d.actual, 0) }));
    } else if (e.src === "grid" && e.kind === "target_auto") {
      bits.push(this._t("d_target_auto", { f: d.frm != null ? this._num(d.frm, 0) : "–", t: this._num(d.to, 0), m: this._num(d.max, 0) }));
    } else if (e.src === "grid" && e.kind === "caution") {
      bits.push(this._t("d_caution", { f: this._num(d.frm, 1), t: this._num(d.to, 1) }));
    } else if (e.src === "system" && e.kind === "reserve_set") {
      bits.push(this._t("d_reserve_set", { t: this._num(d.target, 0) }));
    } else if (d.how) {
      bits.push(this._t(`how_${d.how}`));
    }
    const why = this._msg(e.texts, "");
    return { nums: bits.join(" · "), why };
  }

  // ------------------------------------------------------------------ header
  /** What the battery does right now: status key and power. */
  _now(ids) {
    const bat = this._val(ids.battery), grid = this._val(ids.grid);
    if (bat == null) return { key: "unknown", w: null };
    if (bat > 50) return { key: grid != null && grid > 50 && grid >= bat * 0.5 ? "grid" : "pv", w: bat };
    if (bat < -50) return { key: "dis", w: -bat };
    return { key: "idle", w: 0 };
  }

  // ------------------------------------------------------------------ chart
  /** SVG chart: bands, four power lines, events, state-of-charge strip and hover line. */
  _chart(s, bands, events) {
    const host = this.clientWidth || 600;
    const W = Math.max(280, Math.round(host - 36));
    const H = host >= 700 ? 250 : 210, L = 38, R = 8, T = 16, B = 22;
    const SH = 46, SG = 10;            // state-of-charge strip height and gap
    const total = H + SG + SH + B;
    const x = (t) => L + (W - L - R) * ((t - s.t0) / (s.t1 - s.t0));
    const vals = [];
    for (const k of ["pv", "house", "battery", "grid"]) for (const b of s[k]) if (b.v != null) vals.push(b.v / 1000);
    let lo = Math.min(0, ...vals), hi = Math.max(1, ...vals);
    const pad = (hi - lo) * 0.08; lo -= lo < 0 ? pad : 0; hi += pad;
    const y = (v) => T + (H - T) * (1 - (v - lo) / (hi - lo));
    const yS = (v) => H + SG + SH * (1 - v / 100);
    // Bands behind everything.
    const bandSvg = bands.map((b) => {
      const x0 = x(Math.max(s.t0, b.from)), x1 = x(Math.min(s.t1, b.to));
      if (x1 <= L || x0 >= W - R || x1 - x0 < 0.5) return "";
      return `<rect class="band ${b.kind}" x="${x0.toFixed(1)}" y="${T}" width="${(x1 - x0).toFixed(1)}" height="${(H - T).toFixed(1)}"><title>${ovEsc(this._t("band_" + b.kind))} ${ovEsc(this._time(b.from))}–${ovEsc(b.open ? "…" : this._time(b.to))}</title></rect>`;
    }).join("");
    // Time ticks every 2 h (12 h), 3 h (24 h) or 6 h (48 h).
    const every = this._hours > 24 ? 6 : this._hours > 12 ? 3 : 2;
    const ticks = [];
    const first = new Date(s.t0); first.setMinutes(0, 0, 0);
    for (let t = first.getTime() + 3600e3; t < s.t1; t += 3600e3) {
      const d = new Date(t);
      if (d.getHours() % every) continue;
      const lbl = d.getHours() === 0 ? d.toLocaleDateString(this._loc(), { weekday: "short" }) : String(d.getHours()).padStart(2, "0");
      ticks.push(`<line class="grid" x1="${x(t)}" x2="${x(t)}" y1="${T}" y2="${H + SG + SH}"/><text class="tick" x="${x(t)}" y="${total - 6}" text-anchor="middle">${ovEsc(lbl)}</text>`);
    }
    // kW axis.
    const yt = [];
    const stepKw = (hi - lo) > 8 ? 2 : (hi - lo) > 4 ? 1 : 0.5;
    for (let v = Math.ceil(lo / stepKw) * stepKw; v <= hi; v += stepKw) {
      yt.push(`<line class="grid h" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text class="tick" x="${L - 5}" y="${y(v) + 4}" text-anchor="end">${ovEsc(this._num(v, stepKw < 1 ? 1 : 0))}</text>`);
    }
    // Lines (gaps where there is no data).
    const path = (arr, f) => {
      let d = "", pen = false;
      for (const b of arr) {
        if (b.v == null) { pen = false; continue; }
        d += `${pen ? "L" : "M"}${x(b.t + s.step / 2).toFixed(1)},${f(b.v).toFixed(1)}`; pen = true;
      }
      return d;
    };
    const area = (arr) => {
      const pts = arr.filter((b) => b.v != null);
      if (!pts.length) return "";
      const top = path(arr, (v) => y(Math.max(0, v / 1000)));
      return `<path class="pvarea" d="${top}L${x(pts[pts.length - 1].t + s.step / 2).toFixed(1)},${y(0).toFixed(1)}L${x(pts[0].t + s.step / 2).toFixed(1)},${y(0).toFixed(1)}Z"/>`;
    };
    const lines = `${area(s.pv)}
      <path class="ln pv" d="${path(s.pv, (v) => y(v / 1000))}"/>
      <path class="ln house" d="${path(s.house, (v) => y(v / 1000))}"/>
      <path class="ln grid" d="${path(s.grid, (v) => y(v / 1000))}"/>
      <path class="ln battery" d="${path(s.battery, (v) => y(v / 1000))}"/>`;
    // State of charge strip.
    const soc = `<rect class="socbg" x="${L}" y="${H + SG}" width="${W - L - R}" height="${SH}"/>
      <path class="ln soc" d="${path(s.soc, yS)}"/>
      <text class="tick" x="${L - 5}" y="${yS(100) + 9}" text-anchor="end">100</text>
      <text class="tick" x="${L - 5}" y="${yS(0)}" text-anchor="end">0</text>
      <text class="tick strip" x="${L + 4}" y="${H + SG + 11}">${ovEsc(this._t("chart_soc"))} %</text>`;
    // Event markers on top, numbered like the list.
    const marks = events.filter((e) => e.ts >= s.t0 && e.ts <= s.t1 && e.src !== "system").map((e) =>
      `<g class="mark ${ovEsc(e.src)}"><line x1="${x(e.ts).toFixed(1)}" x2="${x(e.ts).toFixed(1)}" y1="${T - 2}" y2="${H}"/><circle cx="${x(e.ts).toFixed(1)}" cy="${T - 6}" r="4"/><title>${ovEsc(this._time(e.ts))} · ${ovEsc(this._evTitle(e))}</title></g>`).join("");
    const zero = `<line class="axis" x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}"/>`;
    this._geom = { L, R, W, T, H, SG, SH, t0: s.t0, t1: s.t1, step: s.step };
    return `<div class="chartwrap"><svg viewBox="0 0 ${W} ${total}" width="${W}" height="${total}" role="img" aria-label="${ovEsc(this._t("chart"))}">
      <text class="tick" x="${L - 5}" y="${T - 6}" text-anchor="end">kW</text>
      ${bandSvg}${ticks.join("")}${yt.join("")}${zero}${lines}${soc}${marks}
      <line class="hover" x1="0" x2="0" y1="${T}" y2="${H + SG + SH}" style="display:none"/>
      <rect class="hit" x="${L}" y="0" width="${W - L - R}" height="${H + SG + SH}"/></svg>
      <div class="tip" style="display:none"></div></div>
      <div class="legend">
        <span><i class="sw pv"></i>${ovEsc(this._t("pv"))}</span>
        <span><i class="sw house"></i>${ovEsc(this._t("house"))}</span>
        <span><i class="sw battery"></i>${ovEsc(this._t("battery"))} (+/−)</span>
        <span><i class="sw grid"></i>${ovEsc(this._t("grid"))} (+/−)</span>
        <span><i class="sw band grid"></i>${ovEsc(this._t("band_grid"))}</span>
        <span><i class="sw band brake"></i>${ovEsc(this._t("band_brake"))}</span>
        ${bands.some((b) => b.kind === "island") ? `<span><i class="sw band island"></i>${ovEsc(this._t("band_island"))}</span>` : ""}
      </div>`;
  }

  /** Tooltip text for the time under the pointer: values and active band. */
  _tipHtml(t, s, bands) {
    const i = Math.min(s.pv.length - 1, Math.max(0, Math.floor((t - s.t0) / s.step)));
    const kw = (k) => s[k][i]?.v == null ? "–" : this._num(s[k][i].v / 1000, 2, "kW");
    const band = bands.find((b) => t >= b.from && t <= b.to);
    const why = band ? `<div class="tb">${ovEsc(this._t("band_" + band.kind))}${band.ev?.texts ? ": " + ovEsc(this._msg(band.ev.texts)) : ""}</div>` : "";
    return `<b>${ovEsc(this._time(t))}</b>
      <div><i class="sw pv"></i>${ovEsc(this._t("pv"))} ${ovEsc(kw("pv"))}</div>
      <div><i class="sw house"></i>${ovEsc(this._t("house"))} ${ovEsc(kw("house"))}</div>
      <div><i class="sw battery"></i>${ovEsc(this._t("battery"))} ${ovEsc(kw("battery"))}</div>
      <div><i class="sw grid"></i>${ovEsc(this._t("grid"))} ${ovEsc(kw("grid"))}</div>
      <div>${ovEsc(this._t("soc"))} ${ovEsc(s.soc[i]?.v == null ? "–" : this._num(s.soc[i].v, 0, "%"))}</div>${why}`;
  }

  // ------------------------------------------------------------------ totals
  /** Energy totals of the period from the raw points; the grid share of charging is an estimate. */
  _totals(s) {
    const r = s.raw || {};
    const e = (k, sign) => ovEnergy(r[k] || [], s.t0, s.t1, sign);
    return {
      charged: e("battery", 1), discharged: e("battery", -1), import: e("grid", 1), export: e("grid", -1),
      pv: e("pv", 1), fromGrid: ovFromGrid(r.battery || [], r.grid || [], s.t0, s.t1),
    };
  }

  /** Period navigation: earlier, date, later, now; and the shown period when it is not live. */
  _nav(s) {
    const live = this._end == null;
    const day = (t) => { const d = new Date(t); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
    const fmt = (t) => new Date(t).toLocaleString(this._loc(), { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
    const btn = (cls, label, sym, dis) => `<button class="b nb ${cls}" type="button" aria-label="${ovEsc(this._t(label))}" title="${ovEsc(this._t(label))}"${dis ? " disabled" : ""}>${sym}</button>`;
    return `<div class="nav">
        ${btn("nav-back", "nav_back", "◀", this._isLog && s.t0 <= Date.now() - OV_LOG_KEEP_DAYS * 864e5 + 60e3)}
        <input class="nav-date" type="date" aria-label="${ovEsc(this._t("nav_date"))}"${this._isLog ? ` min="${day(Date.now() - OV_LOG_KEEP_DAYS * 864e5)}"` : ""} max="${day(Date.now())}" value="${day(s.t1 - 1)}">
        ${btn("nav-fwd", "nav_fwd", "▶", live)}
        ${live ? "" : `<button class="b nb nav-live" type="button">${ovEsc(this._t("nav_live"))}</button>`}
      </div>
      ${live ? "" : `<div class="period">${ovEsc(fmt(s.t0))} – ${ovEsc(fmt(s.t1))}</div>`}
      ${this._hourly && !s.empty ? `<div class="period">${ovEsc(this._t("nav_hourly"))}</div>` : ""}`;
  }

  // ------------------------------------------------------------------ render
  _render() {
    if (!this._hass || !this._config) return;
    this._renderedAt = Date.now();
    const id = this._entityId();
    const st = id ? this._hass.states[id] : undefined;
    if (!st) {
      this.shadowRoot.innerHTML = `<ha-card><div class="notfound">${ovEsc(this._t("notFound"))}</div></ha-card>${this._style()}`;
      this._rendered = true;
      return;
    }
    const a = st.attributes || {}, ids = a.entities || {};
    if (this._isLog) { this._renderLog(a); return; }
    this._maybeFetch(ids);
    const now = Date.now();
    const events = this._events(a);
    const bands = this._bands(events, now);
    const s = this._series(ids);
    this._s = s; this._bandsCache = bands;
    // Header: what happens now and why.
    const cur = this._now(ids);
    const plan = this._hass.states[ids.plan], shift = this._hass.states[ids.shift];
    const why = [];
    const pm = this._msg(plan?.attributes?.messages, plan?.attributes?.message);
    const sm = this._msg(shift?.attributes?.messages, shift?.attributes?.message);
    if (pm) why.push(`<div class="why"><span>${ovEsc(this._t("why_grid"))}</span>${ovEsc(pm)}</div>`);
    if (sm) why.push(`<div class="why"><span>${ovEsc(this._t("why_shift"))}</span>${ovEsc(sm)}</div>`);
    const kv = (k, id2, d = 2) => {
      const v = this._val(id2);
      return `<div class="kpi"><span><i class="sw ${k}"></i>${ovEsc(this._t(k))}</span><b>${ovEsc(v == null ? "–" : this._num(v / 1000, d))}</b><small>kW</small></div>`;
    };
    const socV = this._val(ids.soc || ids.soc_alt);
    const tot = this._totals(s);
    const sum = (k, v, sub) => `<div class="sum"><span>${ovEsc(this._t(k))}</span><b>${ovEsc(this._num(v, 1))}</b><small>kWh</small>${sub || ""}</div>`;
    // Event list, newest first, within the period.
    const inRange = events.filter((e) => e.ts >= s.t0 && e.ts <= s.t1).reverse();
    const limit = this._showAll ? inRange.length : Number(this._config.events) || 8;
    let lastDay = "";
    const items = inRange.slice(0, limit).map((e) => {
      const day = this._day(e.ts);
      const head = day !== lastDay ? `<li class="day">${ovEsc(day)}</li>` : "";
      lastDay = day;
      const det = this._evDetail(e);
      return `${head}<li class="ev ${ovEsc(e.src)}${e.kind === "problem" || e.kind === "override" ? " warn" : ""}">
        <time>${ovEsc(this._time(e.ts))}</time><i class="dot"></i>
        <div><b>${ovEsc(this._evTitle(e))}</b>${det.nums ? `<small>${ovEsc(det.nums)}</small>` : ""}${det.why ? `<p>${ovEsc(det.why)}</p>` : ""}</div></li>`;
    }).join("");
    const more = inRange.length > (Number(this._config.events) || 8)
      ? `<button class="b more" type="button">${ovEsc(this._showAll ? this._t("show_less") : this._t("show_all", { n: inRange.length }))}</button>` : "";
    const ranges = OV_RANGES.map((h) => `<button class="seg${h === this._hours ? " on" : ""}" type="button" data-h="${h}" aria-pressed="${h === this._hours}">${ovEsc(this._t("h", { n: h }))}</button>`).join("");
    this.shadowRoot.innerHTML = `
      <ha-card>
        <div class="head">
          <div class="htop"><span class="tgrp"><span class="htitle">${ovEsc(this._config.title || this._t("title"))}</span>${ovHelp(this._lang(), "s4-6")}</span>
            <span class="pill" style="--pc:${OV_STATUS_COLOR[cur.key]}">${ovEsc(this._t("now_" + cur.key))}${cur.w ? " · " + ovEsc(this._num(cur.w / 1000, 1, "kW")) : ""}</span></div>
          ${why.join("")}
        </div>
        <div class="kpis">
          ${kv("pv", ids.pv)}${kv("house", ids.house)}${kv("battery", ids.battery)}${kv("grid", ids.grid)}
          <div class="kpi"><span>${ovEsc(this._t("soc"))}</span><b>${ovEsc(this._num(socV, 0))}</b><small>%</small></div>
        </div>
        <div class="grp"><div class="segs" role="group" aria-label="${ovEsc(this._t("chart"))}">${ranges}</div>
        ${this._nav(s)}
        <div class="chart">${s.empty ? `<div class="nodata">${ovEsc(this._t(this._histError ? "hist_error" : "no_hist"))}</div>` : this._chart(s, bands, events)}</div>
        </div>
        ${s.empty ? "" : `<div class="sums grp">
          ${sum("sum_charged", tot.charged, `<em>${ovEsc(this._t("sum_from_grid"))} ${ovEsc(this._num(tot.fromGrid, 1))}</em>`)}
          ${sum("sum_discharged", tot.discharged)}${sum("sum_import", tot.import)}${sum("sum_export", tot.export)}${sum("sum_pv", tot.pv)}
        </div>`}
        ${this._config.show_events === false ? "" : `<div class="evsec">
          <div class="rtitle">${ovEsc(this._t("events"))}</div>
          ${items ? `<ul>${items}</ul>${more}` : `<div class="nodata">${ovEsc(this._t("none"))}</div>`}
        </div>`}
      </ha-card>${this._style()}`;
    this._rendered = true;
    this._bind();
  }

  /** Rows of a power plan ([[start, end, kW, kWh, ct], ...]) as readable text, one per block. */
  _ppRows(rows) {
    return (Array.isArray(rows) ? rows : []).filter(Array.isArray).map(([a, b, kw, kwh, ct]) => this._t("d_pp_row", {
      a: a ?? "–", b: b ?? "–", kw: this._num(kw, 1), kwh: this._num(kwh, 1), ct: ct != null ? this._num(ct, 1) : "–" }));
  }

  /** State data of an event for level 3: every number and flag the decision used, as name = value. */
  _evData(e) {
    const d = e.data || {};
    const fmt = (v, k) => k === "power_plan" ? this._ppRows(v).join("; ") : typeof v === "number" ? this._num(v, Number.isInteger(v) ? 0 : 2)
      : Array.isArray(v) ? v.join(" – ") : typeof v === "object" && v ? JSON.stringify(v) : String(v);
    // Each name links to its row in the inventory of the guide (Appendix B, id "v-<name>").
    const page = ovHelpPage(this._lang());
    return Object.keys(d).sort().map((k) => `<span><a class="var" href="/ampere_modbus/help/${page}.html#v-${encodeURIComponent(k)}" target="_blank" rel="noopener" title="${ovEsc(this._t("var_help"))}"><code>${ovEsc(k)}</code></a> = ${ovEsc(fmt(d[k], k))}</span>`).join("");
  }

  /** Events of the log period: the sensor's last days plus older ones read from the backend. */
  _logEvents(a, t0, t1) {
    const own = this._events(a);
    if (t0 >= Date.now() - OV_LOG_SHOWN_MS) return { events: own, state: "ok" };
    // Older periods: one request per period of at most 31 days, kept for 5 minutes.
    // Live view: one key per period length (refreshed every 5 min), not a new request every minute.
    const key = this._end == null ? `live|${this._hours}` : `${Math.floor(t0 / 60e3)}|${Math.ceil(t1 / 60e3)}`;
    const got = this._arch.get(key);
    if (!got || (got.at && Date.now() - got.at > 300e3 && !got.busy)) this._fetchLog(a, key, t0, t1);
    if (!got || got.busy) return { events: own, state: "loading" };
    if (got.error) return { events: own, state: "error" };
    const seen = new Set(own.map((e) => `${e.t}|${e.src}|${e.kind}`));
    const old = this._events({ events: got.events }).filter((e) => !seen.has(`${e.t}|${e.src}|${e.kind}`));
    return { events: old.concat(own).sort((x, y) => x.ts - y.ts), state: "ok" };
  }

  /** Read an older period of the log from the backend (WebSocket, read only). */
  _fetchLog(a, key, t0, t1) {
    const id = this._entityId();
    if (!id || !this._hass?.callWS) { this._arch.set(key, { error: true, at: Date.now() }); return; }
    this._arch.set(key, { busy: true, events: [], at: Date.now() });
    if (this._arch.size > 12) this._arch.delete(this._arch.keys().next().value);
    this._hass.callWS({ type: "ampere_modbus/activity_events", entity_id: id,
      start: new Date(t0).toISOString(), end: new Date(t1).toISOString() })
      .then((r) => { this._arch.set(key, { events: r?.events || [], at: Date.now() }); this._render(); })
      .catch(() => { this._arch.set(key, { error: true, at: Date.now() }); this._render(); });
  }

  /** True if an event passes the chosen source filter and the search text. */
  _logMatch(e) {
    const f = this._filter;
    const warn = e.kind === "problem" || e.kind === "override" || e.kind === "price_fetch_error" || e.kind === "reserve_mismatch";
    if (f === "warn" ? !warn : f !== "all" && e.src !== f) return false;
    const q = (this._q || "").trim().toLowerCase();
    if (!q) return true;
    const det = this._evDetail(e);
    const hay = [this._evTitle(e), det.nums, det.why, ...Object.entries(e.data || {}).map(([k, v]) => `${k} ${JSON.stringify(v)}`)]
      .join(" ").toLowerCase();
    return q.split(/\s+/).every((w) => hay.includes(w));
  }

  /** List of log entries (newest first) with day headings, the count and the "show all" button. */
  _logList(a, t0, t1) {
    const got = this._logEvents(a, t0, t1);
    const inRange = got.events.filter((e) => e.ts >= t0 && e.ts <= t1);
    const events = inRange.filter((e) => this._logMatch(e)).reverse();
    const limit = this._showAll ? events.length : Math.max(30, Number(this._config.events) || 0);
    let lastDay = "";
    const items = events.slice(0, limit).map((e) => {
      const day = this._day(e.ts);
      const head = day !== lastDay ? `<li class="day">${ovEsc(day)}</li>` : "";
      lastDay = day;
      const det = this._evDetail(e);
      const data = this._level >= 3 ? this._evData(e) : "";
      return `${head}<li class="ev ${ovEsc(e.src)}${e.kind === "problem" || e.kind === "override" ? " warn" : ""}">
        <time>${ovEsc(this._time(e.ts))}</time><i class="dot"></i>
        <div><b>${ovEsc(this._evTitle(e))}</b>${det.nums ? `<small>${ovEsc(det.nums)}</small>` : ""}
          ${this._level >= 2 && det.why ? `<p>${ovEsc(det.why)}</p>` : ""}
          ${data ? `<div class="evdata" aria-label="${ovEsc(this._t("data"))}">${data}</div>` : ""}</div></li>`;
    }).join("");
    const more = events.length > limit || this._showAll
      ? `<button class="b more" type="button">${ovEsc(this._showAll ? this._t("show_less") : this._t("show_all", { n: events.length }))}</button>` : "";
    const filtered = this._filter !== "all" || (this._q || "").trim();
    const count = filtered && inRange.length ? `<div class="period" aria-live="polite">${ovEsc(this._t("n_of", { n: events.length, m: inRange.length }))}</div>` : "";
    const state = got.state === "loading" ? `<div class="period" aria-live="polite">${ovEsc(this._t("loading"))}</div>`
      : got.state === "error" ? `<div class="period warn">${ovEsc(this._t("load_err"))}</div>` : "";
    const atEnd = t0 <= Date.now() - OV_LOG_KEEP_DAYS * 864e5 + 60e3
      ? `<div class="period">${ovEsc(this._t("keep_note", { n: OV_LOG_KEEP_DAYS }))}</div>` : "";
    return `${state}${count}${items ? `<ul>${items}</ul>${more}` : got.state === "loading" ? "" : `<div class="nodata">${ovEsc(this._t("none"))}</div>`}${atEnd}`;
  }

  /** The activity log alone: period, level of detail (1 results, 2 + reasons, 3 + state data), filter, search and the events. */
  _renderLog(a) {
    const t1 = this._t1(), t0 = Math.max(t1 - this._hours * 3600e3, Date.now() - OV_LOG_KEEP_DAYS * 864e5);
    const s = { t0, t1, empty: true };
    this._logA = a;
    const label = (h) => h >= 48 && h % 24 === 0 && h > 48 ? this._t("d", { n: h / 24 }) : this._t("h", { n: h });
    const ranges = OV_LOG_RANGES.map((h) => `<button class="seg rng${h === this._hours ? " on" : ""}" type="button" data-h="${h}" aria-pressed="${h === this._hours}">${ovEsc(label(h))}</button>`).join("");
    const levels = [1, 2, 3].map((n) => `<button class="seg lvl${n === this._level ? " on" : ""}" type="button" data-l="${n}" aria-pressed="${n === this._level}"><b>${ovEsc(this._t("lvl_n", { n }))}</b><small>${ovEsc(this._t("lvl" + n))}</small></button>`).join("");
    const filters = OV_LOG_FILTERS.map((f) => `<button class="seg flt${f === this._filter ? " on" : ""}" type="button" data-f="${f}" aria-pressed="${f === this._filter}">${ovEsc(this._t("f_" + f))}</button>`).join("");
    this.shadowRoot.innerHTML = `
      <ha-card>
        <div class="head"><div class="htop"><span class="tgrp"><span class="htitle">${ovEsc(this._config.title || this._t("log_title"))}</span>${ovHelp(this._lang(), "s4-6")}</span></div></div>
        <div class="segs" role="group" aria-label="${ovEsc(this._t("lvl"))}">${levels}</div>
        <div class="grp"><div class="segs wide" role="group" aria-label="${ovEsc(this._t("chart"))}">${ranges}</div>
        ${this._nav(s)}</div>
        <div class="grp"><div class="segs wide flts" role="group" aria-label="${ovEsc(this._t("f_label"))}">${filters}</div>
        <div class="qrow"><input class="q" type="search" enterkeyhint="search" autocomplete="off" spellcheck="false"
          aria-label="${ovEsc(this._t("q_label"))}" placeholder="${ovEsc(this._t("q_ph"))}" value="${ovEsc(this._q || "")}"></div></div>
        <div class="evsec">${this._logList(a, t0, t1)}</div>
      </ha-card>${this._style()}`;
    this._logT = [t0, t1];
    this._rendered = true;
    this._bind();
  }

  /** Redraw only the entries (typing in the search keeps the focus in the field). */
  _renderLogList() {
    const sec = this.shadowRoot.querySelector(".evsec");
    if (!sec || !this._logA || !this._logT) { this._render(); return; }
    sec.innerHTML = this._logList(this._logA, this._logT[0], this._logT[1]);
    sec.querySelector(".more")?.addEventListener("click", () => { this._showAll = !this._showAll; this._renderLogList(); });
  }

  /** Attach event handlers after rendering. */
  _bind() {
    const root = this.shadowRoot;
    root.querySelectorAll(".seg[data-h]").forEach((b) => b.addEventListener("click", () => {
      this._hours = Number(b.dataset.h);
      this._render();
    }));
    root.querySelectorAll(".seg[data-l]").forEach((b) => b.addEventListener("click", () => {
      this._level = Number(b.dataset.l);
      try { window.localStorage.setItem("saj-log-level", String(this._level)); } catch (e) { /* storage blocked */ }
      this._render();
    }));
    root.querySelector(".nav-back")?.addEventListener("click", () => this._goto(this._t1() - this._hours * 3600e3));
    root.querySelector(".nav-fwd")?.addEventListener("click", () => this._goto(this._t1() + this._hours * 3600e3));
    root.querySelector(".nav-live")?.addEventListener("click", () => this._goto(null));
    root.querySelector(".nav-date")?.addEventListener("change", (ev) => {
      const [y, m, d] = String(ev.target.value || "").split("-").map(Number);
      if (!y || !m || !d) return;
      // A day is shown whole: at least 24 h, ending at midnight after the chosen day.
      if (this._hours < 24) this._hours = 24;
      this._goto(new Date(y, m - 1, d + 1).getTime());
    });
    root.querySelector(".more")?.addEventListener("click", () => { this._showAll = !this._showAll; this._render(); });
    root.querySelectorAll(".seg[data-f]").forEach((b) => b.addEventListener("click", () => {
      this._filter = b.dataset.f;
      this._showAll = false;
      try { window.localStorage.setItem("saj-log-filter", this._filter); } catch (e) { /* storage blocked */ }
      this._render();
    }));
    const q = root.querySelector("input.q");
    q?.addEventListener("input", () => { this._q = q.value; this._showAll = false; this._renderLogList(); });
    q?.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && q.value) { q.value = ""; this._q = ""; this._renderLogList(); } });
    // Hover or tap on the chart: vertical line and tooltip with the values at that time.
    const svg = root.querySelector(".chartwrap svg"), tip = root.querySelector(".tip");
    const hit = root.querySelector(".hit"), line = root.querySelector(".hover");
    if (!svg || !hit || !this._geom) return;
    const g = this._geom;
    const show = (ev) => {
      const r = svg.getBoundingClientRect();
      const px = (ev.clientX - r.left) * (g.W / r.width);
      const t = g.t0 + (px - g.L) / (g.W - g.L - g.R) * (g.t1 - g.t0);
      if (t < g.t0 || t > g.t1) return;
      line.setAttribute("x1", px); line.setAttribute("x2", px); line.style.display = "";
      tip.innerHTML = this._tipHtml(t, this._s, this._bandsCache);
      tip.style.display = "";
      // Keep the tooltip inside the card.
      const left = ev.clientX - r.left;
      tip.style.left = `${Math.min(Math.max(4, left + 12), r.width - tip.offsetWidth - 4)}px`;
    };
    const hide = () => { line.style.display = "none"; tip.style.display = "none"; this._hovering = false; };
    hit.addEventListener("pointermove", (ev) => { this._hovering = true; show(ev); });
    hit.addEventListener("pointerdown", (ev) => { this._hovering = true; show(ev); });
    hit.addEventListener("pointerleave", hide);
  }

  /** CSS of the card (theme variables, container queries, accessibility layer). */
  _style() {
    return `<style>
      /* HIG: related content forms a group; groups are divided by a hairline and spacing. */
      .grp { border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); margin-top: 14px; padding-top: 14px; }
      .grp > :first-child { margin-top: 0; }
      .seg.lvl { display: flex; flex-direction: column; align-items: center; gap: 2px; line-height: 1.2; }
      .seg.lvl small { font-size: 13px; }
      .evdata { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-top: 6px; font-size: 13px; color: var(--secondary-text-color); }
      .evdata a.var { color: inherit; text-decoration: underline dotted; text-underline-offset: 3px; }
      .evdata a.var:focus-visible { outline: 3px solid var(--primary-color); outline-offset: 2px; border-radius: 4px; }
      .evdata code { font-family: ui-monospace, "SF Mono", Menlo, monospace; font-size: 13px; color: var(--primary-text-color); }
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
      .head { background: ${OV_ACCENT}; color: var(--text-primary-color, #fff); padding: 14px 18px 12px; }
      .htop { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
      .htitle { font-size: 20px; font-weight: 600; }
      .pill { background: rgba(255,255,255,.92); color: var(--pc); font-weight: 600; font-size: 13px;
              padding: 3px 10px; border-radius: 999px; white-space: nowrap; }
      .why { margin-top: 6px; font-size: 15px; line-height: 1.35; opacity: .95; }
      .why span { font-weight: 600; margin-right: 6px; }
      .why span::after { content: ":"; }
      .kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; padding: 12px 18px 4px; }
      .kpi, .sum { background: var(--secondary-background-color, rgba(127,127,127,.08)); border-radius: 10px; padding: 8px 10px; }
      .kpi span, .sum span { display: block; color: var(--secondary-text-color); font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
      .kpi b, .sum b { font-size: 22px; } .kpi small, .sum small { color: var(--secondary-text-color); margin-left: 3px; }
      .sum em { display: block; font-style: normal; font-size: 13px; color: var(--secondary-text-color); }
      .segs { display: flex; gap: 6px; padding: 8px 18px 0; max-width: 360px; }
      .segs.wide { max-width: 560px; flex-wrap: wrap; }
      .segs.wide .seg { flex: 1 0 auto; min-width: 64px; }
      .qrow { padding: 8px 18px 0; max-width: 560px; }
      input.q { box-sizing: border-box; width: 100%; min-height: 44px; padding: 0 12px; border-radius: 10px; font: inherit;
        color: var(--primary-text-color); background: var(--secondary-background-color, rgba(127,127,127,.08));
        border: 1px solid var(--divider-color, rgba(127,127,127,.3)); }
      input.q:focus-visible { outline: 2px solid var(--amp-fill, var(--primary-color, #03a9f4)); outline-offset: 2px; }
      .period.warn { color: var(--error-color, #db4437); }
      .nav { display: flex; gap: 6px; align-items: center; padding: 8px 18px 0; flex-wrap: wrap; }
      .nb { min-width: 44px; padding: 0 10px; margin-top: 0; }
      .nb:disabled { opacity: .35; cursor: default; }
      .nav-date { min-height: 36px; padding: 0 8px; border-radius: 8px; font: inherit; color: var(--primary-text-color);
        background: transparent; border: 1px solid var(--divider-color, rgba(127,127,127,.3)); color-scheme: light dark; }
      .period { padding: 4px 18px 0; font-size: 13px; color: var(--secondary-text-color); }
      .seg { flex: 1; border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: transparent;
             color: var(--primary-text-color); padding: 6px; border-radius: 10px; font: inherit; cursor: pointer; }
      .seg.on { background: ${OV_ACCENT}; border-color: ${OV_ACCENT}; color: var(--text-primary-color, #fff); font-weight: 600; }
      .chart { padding: 8px 18px 0; }
      .chartwrap { position: relative; }
      .chart svg { width: 100%; height: auto; display: block; touch-action: pan-y; }
      .grid { stroke: var(--divider-color, rgba(127,127,127,.2)); stroke-width: .5; }
      .grid.h { stroke-dasharray: 2 3; }
      .axis { stroke: var(--secondary-text-color); stroke-width: .8; opacity: .7; }
      .tick { fill: var(--secondary-text-color); font-size: 13px; }
      .ln { fill: none; stroke-width: 1.8; stroke-linejoin: round; stroke-linecap: round; }
      .ln.pv { stroke: ${OV_COLOR.pv}; } .ln.house { stroke: ${OV_COLOR.house}; stroke-width: 1.4; opacity: .8; }
      .ln.battery { stroke: ${OV_COLOR.battery}; stroke-width: 2.2; } .ln.grid { stroke: ${OV_COLOR.grid}; }
      .ln.soc { stroke: ${OV_COLOR.soc}; stroke-width: 2; }
      .pvarea { fill: ${OV_COLOR.pv}; opacity: .16; }
      .socbg { fill: var(--secondary-text-color); opacity: .06; }
      .band.grid { fill: ${OV_ACCENT}; opacity: .16; } .band.brake { fill: var(--warning-color, #ffa600); opacity: .16; }
      .band.island { fill: var(--error-color, #db4437); opacity: .14; }
      .mark line { stroke-width: 1; stroke-dasharray: 2 2; opacity: .6; }
      .mark circle { stroke: var(--card-background-color, #fff); stroke-width: 1.5; }
      .mark.grid line, .mark.grid circle { stroke: ${OV_SRC_COLOR.grid}; } .mark.grid circle { fill: ${OV_SRC_COLOR.grid}; }
      .mark.shift line { stroke: ${OV_SRC_COLOR.shift}; } .mark.shift circle { fill: ${OV_SRC_COLOR.shift}; }
      .mark circle { stroke: var(--card-background-color, #fff); }
      .hover { stroke: var(--primary-text-color); stroke-width: 1; opacity: .7; }
      .hit { fill: transparent; cursor: crosshair; }
      .tip { position: absolute; top: 8px; pointer-events: none; background: var(--card-background-color, #fff);
             color: var(--primary-text-color); border: 1px solid var(--divider-color, rgba(127,127,127,.3));
             border-radius: 8px; padding: 6px 9px; font-size: 13px; line-height: 1.45; box-shadow: 0 2px 8px rgba(0,0,0,.18);
             max-width: 260px; }
      .tip .tb { margin-top: 3px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.3)); padding-top: 3px; }
      .legend { display: flex; gap: 6px 14px; font-size: 13px; color: var(--secondary-text-color); margin-top: 4px; flex-wrap: wrap; }
      .sw { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }
      .sw.pv { background: ${OV_COLOR.pv}; } .sw.house { background: ${OV_COLOR.house}; opacity: .8; }
      .sw.battery { background: ${OV_COLOR.battery}; } .sw.grid { background: ${OV_COLOR.grid}; }
      .sw.band.grid { background: ${OV_ACCENT}; opacity: .35; } .sw.band.brake { background: var(--warning-color, #ffa600); opacity: .35; }
      .sw.band.island { background: var(--error-color, #db4437); opacity: .35; }
      .sums { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; padding: 10px 18px 4px; }
      .evsec { padding: 10px 18px 14px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); margin-top: 8px; }
      .rtitle { font-weight: 600; margin-bottom: 4px; }
      ul { list-style: none; margin: 0; padding: 0; }
      li.day { font-size: 13px; font-weight: 600; color: var(--secondary-text-color); margin: 10px 0 2px; text-transform: uppercase; letter-spacing: .03em; }
      li.ev { display: grid; grid-template-columns: 46px 14px 1fr; align-items: start; gap: 4px; padding: 6px 0;
              border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.12)); }
      li.ev time { font-variant-numeric: tabular-nums; color: var(--secondary-text-color); font-size: 15px; padding-top: 1px; }
      li.ev .dot { width: 9px; height: 9px; border-radius: 50%; margin-top: 5px; background: ${OV_SRC_COLOR.system}; }
      li.ev.grid .dot { background: ${OV_SRC_COLOR.grid}; } li.ev.shift .dot { background: ${OV_SRC_COLOR.shift}; }
      li.ev.warn .dot { background: var(--error-color, #db4437); }
      li.ev b { display: block; font-weight: 600; }
      li.ev small { display: block; color: var(--secondary-text-color); font-size: 13px; margin-top: 1px; }
      li.ev p { margin: 2px 0 0; font-size: 15px; line-height: 1.35; }
      .b { margin-top: 8px; border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: transparent;
           color: var(--primary-text-color); padding: 8px 14px; border-radius: 10px; font: inherit; cursor: pointer; }
      .nodata, .notfound { padding: 12px 0; color: var(--secondary-text-color); }
      .notfound { padding: 16px; }
      @container (min-width: 700px) {
        .kpis { grid-template-columns: repeat(5, 1fr); }
        .sums { grid-template-columns: repeat(5, 1fr); }
      }
      @container (max-width: 380px) {
        .head, .kpis, .segs, .nav, .period, .chart, .sums, .evsec { padding-left: 14px; padding-right: 14px; }
      }
      /* Accessibility layer (Apple HIG / WCAG AA): text on filled accent surfaces
         ≥ 4.5:1, labels ≥ 4.5:1 in light and dark themes, text ≥ 11 px, touch
         targets ≥ 44 px, visible keyboard focus, no motion when reduced motion is set. */
      /* Older browsers without color-mix() keep the original colours. */
      @supports (color: color-mix(in srgb, red, blue)) {
        :host {
          --amp-fill: color-mix(in srgb, ${OV_ACCENT} 72%, #000);
          --amp-label: color-mix(in srgb, var(--secondary-text-color, #727272) 78%, var(--primary-text-color, #212121));
          --amp-tile: color-mix(in srgb, var(--primary-text-color, #212121) 5%, transparent);
        }
        .head, .seg.on { background: var(--amp-fill); border-color: var(--amp-fill); }
        .pill { color: color-mix(in srgb, var(--pc, #03a9f4) 58%, #000); }
        .kpi, .sum { background: var(--amp-tile); }
        .kpi span, .kpi small, .sum span, .sum small, .sum em, .legend, li.day, li.ev time, li.ev small, .nodata, .notfound { color: var(--amp-label); }
        .tick { fill: var(--amp-label); }
      }
      /* Sizes apply in every browser. */
      .tick { font-size: 13px; }
      .seg, .b { min-height: 44px; }
      .seg:focus-visible, .b:focus-visible, .nav-date:focus-visible { outline: 2px solid var(--amp-fill, var(--primary-color, #03a9f4)); outline-offset: 2px; }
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
window.__sajKeepView(SajOverviewCard.prototype, "_render");

if (!customElements.get("saj-overview-card")) customElements.define("saj-overview-card", SajOverviewCard);
// Old name up to 3.8.0: dashboards that still use custom:ampere-overview-card keep working.
if (!customElements.get("ampere-overview-card")) customElements.define("ampere-overview-card", class extends SajOverviewCard {});

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "saj-overview-card")) {
  window.customCards.push({
    type: "saj-overview-card",
    name: `SAJ H2 ${OV_TEXT[ovLang({ locale: { language: navigator.language } })].title}`,
    description: OV_TEXT[ovLang({ locale: { language: navigator.language } })].pick_desc,
    preview: false,
  });
}
console.info(`%c SAJ-OVERVIEW-CARD %c ${OV_VERSION} `, "color:#fff;background:#03a9f4", "");
