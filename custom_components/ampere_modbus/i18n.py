"""Translations of all messages the integration produces at runtime.

Home Assistant translates entity names, options and actions itself from the
files in ``translations/``.  Texts that the integration builds while running
(plan messages, warnings, errors) come from this module instead.

Supported languages: German (de), English (en), Simplified Chinese (zh-Hans)
and Japanese (ja).  Every other language falls back to English.
"""

from __future__ import annotations

from typing import Any

# Languages with their own texts; the first entry is the fallback.
SUPPORTED = ("en", "de", "zh-Hans", "ja", "nl")


def normalize(language: str | None) -> str:
    """Map a Home Assistant language code to one of the supported languages."""
    # An empty or missing language means English.
    code = (language or "en").strip().lower().replace("_", "-")
    # Any German variant (de, de-ch, de-at …) uses German.
    if code.startswith("de"):
        return "de"
    # Any Chinese variant uses Simplified Chinese (the only Chinese we ship).
    if code.startswith("zh"):
        return "zh-Hans"
    # Japanese.
    if code.startswith("ja"):
        return "ja"
    # Dutch (also Flemish, nl-be).
    if code.startswith("nl"):
        return "nl"
    # Everything else: English.
    return "en"


def language_of(hass: Any) -> str:
    """Return the supported language that matches the system language of Home Assistant."""
    # hass.config.language is the language chosen under Settings → System → General.
    return normalize(getattr(getattr(hass, "config", None), "language", None))


def num(language: str, value: float | None, digits: int = 1) -> str:
    """Format a number for the given language (decimal comma for German and Dutch)."""
    # Missing values are shown as a dash in every language.
    if value is None:
        return "–"
    # Fixed number of decimals.
    text = f"{float(value):.{digits}f}"
    # German and Dutch use a decimal comma.
    return text.replace(".", ",") if language in ("de", "nl") else text


# Message catalogue: key → {language: template}.  Templates use str.format fields.
TEXTS: dict[str, dict[str, str]] = {
    # ------------------------------------------------------------ general
    "write_disabled": {
        "de": "Schreiben ist in den Optionen der Integration deaktiviert.",
        "en": "Writing is disabled in the integration options.",
        "zh-Hans": "集成选项中已禁用写入。",
        "ja": "統合のオプションで書き込みが無効になっています。",
    },
    "invalid_value": {
        "de": "Ungültiger Wert: {error}",
        "en": "Invalid value: {error}",
        "zh-Hans": "无效值：{error}",
        "ja": "無効な値です：{error}",
    },
    "modbus_write_error": {
        "de": "Modbus-Fehler beim Schreiben von {name}: {error}",
        "en": "Modbus error while writing {name}: {error}",
        "zh-Hans": "写入 {name} 时出现 Modbus 错误：{error}",
        "ja": "{name} の書き込み中に Modbus エラー：{error}",
    },
    "expert_locked": {
        "de": "{name}: Expertenmodus ist gesperrt – im Experten-Dashboard das Passwort eingeben.",
        "en": "{name}: expert mode is locked – enter the password in the expert dashboard.",
        "zh-Hans": "{name}：专家模式已锁定——请在专家仪表板中输入密码。",
        "ja": "{name}：エキスパートモードはロック中です――エキスパートダッシュボードでパスワードを入力してください。",
    },
    "expert_wrong_password": {
        "de": "Falsches Passwort.",
        "en": "Wrong password.",
        "zh-Hans": "密码错误。",
        "ja": "パスワードが違います。",
    },
    "expert_blocked": {
        "de": "Zu viele falsche Versuche – bitte {m} min warten.",
        "en": "Too many wrong attempts – please wait {m} min.",
        "zh-Hans": "错误次数过多——请等待 {m} 分钟。",
        "ja": "失敗が多すぎます――{m} 分お待ちください。",
    },
    "expert_no_password": {
        "de": "Für den Expertenmodus ist kein Passwort festgelegt – in den Optionen den Expertenmodus einschalten und ein Passwort vergeben.",
        "en": "No password is set for expert mode – switch expert mode on in the options and set a password.",
        "zh-Hans": "专家模式尚未设置密码——请在选项中开启专家模式并设置密码。",
        "ja": "エキスパートモードのパスワードが未設定です――オプションでエキスパートモードをオンにしてパスワードを設定してください。",
    },
    "grid_confirm_14a": {
        "de": "{name} = {value}: Dieser Wert muss der Vorgabe des Netzbetreibers nach § 14a EnWG (Dimmen des Netzbezugs) entsprechen. Zum Bestätigen denselben Wert innerhalb von 2 Minuten erneut setzen.",
        "en": "{name} = {value}: this value must match the grid operator's rule under § 14a EnWG (dimming of the grid draw). To confirm, set the same value again within 2 minutes.",
        "zh-Hans": "{name} = {value}：该值必须符合电网运营商依据 § 14a EnWG（调低电网取电）的规定。如需确认，请在 2 分钟内再次设置相同的值。",
        "ja": "{name} = {value}：この値は § 14a EnWG（系統受電の抑制）に基づく系統運用者の指定と一致していなければなりません。確認するには 2 分以内に同じ値を再設定してください。",
    },
    "grid_confirm_eeg9": {
        "de": "{name} = {value}: Dieser Wert muss der Vereinbarung mit dem Netzbetreiber entsprechen (Einspeisebegrenzung nach § 9 EEG bzw. Netzanschlussvertrag). Zum Bestätigen denselben Wert innerhalb von 2 Minuten erneut setzen.",
        "en": "{name} = {value}: this value must match the agreement with the grid operator (feed-in limit under § 9 EEG or the grid connection agreement). To confirm, set the same value again within 2 minutes.",
        "zh-Hans": "{name} = {value}：该值必须符合与电网运营商的约定（§ 9 EEG 馈网限制或并网合同）。如需确认，请在 2 分钟内再次设置相同的值。",
        "ja": "{name} = {value}：この値は系統運用者との取り決め（§ 9 EEG の売電制限または系統連系契約）と一致していなければなりません。確認するには 2 分以内に同じ値を再設定してください。",
    },
    "grid_setting_changed": {
        "de": "{name} auf {value} gesetzt. Der Wert muss der Vereinbarung mit dem Netzbetreiber entsprechen ({rule}).",
        "en": "{name} set to {value}. The value must match the agreement with the grid operator ({rule}).",
        "zh-Hans": "{name} 已设为 {value}。该值必须符合与电网运营商的约定（{rule}）。",
        "ja": "{name} を {value} に設定しました。この値は系統運用者との取り決め（{rule}）と一致していなければなりません。",
    },
    "expert_dashboard_ready": {
        "de": "Das Dashboard „Experte“ ist eingerichtet: [{url}]({url}) – in der Seitenleiste unten, nur für Administratoren. Falls es fehlt, die Seite neu laden.",
        "en": "The dashboard \"Expert\" is set up: [{url}]({url}) – at the bottom of the sidebar, administrators only. If it is missing, reload the page.",
        "zh-Hans": "“专家”仪表板已设置：[{url}]({url})——位于侧边栏底部，仅限管理员。如未显示，请重新加载页面。",
        "ja": "ダッシュボード「エキスパート」を設定しました：[{url}]({url})――サイドバーの下部、管理者のみ。表示されない場合はページを再読み込みしてください。",
    },
    "register_implausible": {
        "de": "{name}: Der Wechselrichter meldet {value} – außerhalb des dokumentierten Bereichs. Das Register wird von diesem Gerät vermutlich nicht genutzt und wird deshalb nicht geschrieben.",
        "en": "{name}: the inverter reports {value} – outside the documented range. This device most likely does not use the register, so it is not written.",
        "zh-Hans": "{name}：逆变器报告的值为 {value}——超出文档范围。该设备很可能不使用此寄存器，因此不会写入。",
        "ja": "{name}：インバーターの報告値は {value} で、文書の範囲外です。この機器ではおそらく使われていないレジスタのため、書き込みません。",
    },
    "expert_unlocked_msg": {
        "de": "Expertenmodus für {m} min entsperrt.",
        "en": "Expert mode unlocked for {m} min.",
        "zh-Hans": "专家模式已解锁 {m} 分钟。",
        "ja": "エキスパートモードを {m} 分間ロック解除しました。",
    },
    "expert_only": {
        "de": "{name}: nur im Expertenmodus schreibbar.",
        "en": "{name}: writable in expert mode only.",
        "zh-Hans": "{name}：仅在专家模式下可写。",
        "ja": "{name}：エキスパートモードでのみ書き込めます。",
    },
    "register_locked": {
        "de": "{name} ist gesperrt ({note}).",
        "en": "{name} is locked ({note}).",
        "zh-Hans": "{name} 已锁定（{note}）。",
        "ja": "{name} はロックされています（{note}）。",
    },
    "not_released": {
        "de": "nicht freigegeben", "en": "not released", "zh-Hans": "未开放", "ja": "未開放",
    },
    "sh_override": {
        "de": "Ladeleistungsgrenze wurde von außen auf {pct} % geändert – dieser Wert bleibt, die Bremse ist beendet.",
        "en": "The charge power limit was changed elsewhere to {pct} % – that value stays, the brake has ended.",
        "zh-Hans": "充电功率上限已被外部修改为 {pct} %——保留该值，限制已结束。",
        "ja": "充電電力の上限が外部で {pct} % に変更されました。この値を維持し、抑制を終了しました。",
    },
    "dashboard_off": {
        "de": "Das Dashboard „PV-Anlage“ ist nicht angelegt (Option „Dashboard automatisch anlegen“ ist aus, oder ein anderes Dashboard nutzt die Adresse /saj-pv).",
        "en": "The dashboard \"PV system\" is not set up (option \"Create dashboard automatically\" is off, or another dashboard uses the address /saj-pv).",
        "zh-Hans": "未创建“光伏系统”仪表板（“自动创建仪表板”选项已关闭，或其他仪表板正在使用地址 /saj-pv）。",
        "ja": "ダッシュボード「太陽光システム」は作成されていません（「ダッシュボードを自動作成」がオフ、または別のダッシュボードが /saj-pv を使用しています）。",
    },
    "admin_only": {
        "de": "Nur Administratoren dürfen Einstellungen ändern, die in den Wechselrichter schreiben (Option „Schreiben nur durch Administratoren“).",
        "en": "Only administrators may change settings that write to the inverter (option \"Writes only by administrators\").",
        "zh-Hans": "只有管理员才能修改会写入逆变器的设置（选项“仅管理员可写入”）。",
        "ja": "インバーターに書き込む設定を変更できるのは管理者だけです（オプション「管理者のみ書き込み可」）。",
    },
    "value_not_finite": {
        "de": "{name}: kein gültiger Zahlenwert.",
        "en": "{name}: not a valid number.",
        "zh-Hans": "{name}：不是有效的数值。",
        "ja": "{name}：有効な数値ではありません。",
    },
    "write_budget": {
        "de": "{name}: zu viele Schreibvorgänge (höchstens {hour} pro Stunde und {day} pro Tag) – Schreiben pausiert, um den Speicher des Wechselrichters zu schonen.",
        "en": "{name}: too many writes (at most {hour} per hour and {day} per day) – writing paused to protect the inverter's memory.",
        "zh-Hans": "{name}：写入次数过多（每小时最多 {hour} 次，每天最多 {day} 次）——已暂停写入以保护逆变器存储器。",
        "ja": "{name}：書き込みが多すぎます（1 時間に最大 {hour} 回、1 日に最大 {day} 回）。インバーターのメモリ保護のため書き込みを一時停止しました。",
    },
    "comm_paused": {
        "de": "Kommunikation pausiert nach Fehlern; Schreiben erst nach der nächsten erfolgreichen Abfrage.",
        "en": "Communication paused after errors; writing resumes after the next successful poll.",
        "zh-Hans": "通信因错误暂停；下一次成功轮询后才能写入。",
        "ja": "エラーのため通信を一時停止中です。次のポーリングが成功した後に書き込みできます。",
    },
    "verify_failed": {
        "de": "{name}: geschrieben {written}, zurückgelesen {read}. Ein anderes System (z. B. KiwiGrid-HEMS) könnte den Wert überschreiben.",
        "en": "{name}: wrote {written}, read back {read}. Another system (e.g. KiwiGrid HEMS) may be overwriting the value.",
        "zh-Hans": "{name}：写入 {written}，回读 {read}。可能有其他系统（如 KiwiGrid HEMS）覆盖了该值。",
        "ja": "{name}：{written} を書き込み、{read} を読み戻しました。別のシステム（例：KiwiGrid HEMS）が値を上書きしている可能性があります。",
    },
    "soc_rule_upper": {
        "de": "Ladegrenze {upper} % muss größer sein als Entladegrenze netzparallel {ongrid} % + 5.",
        "en": "Charge limit {upper} % must be greater than on-grid discharge limit {ongrid} % + 5.",
        "zh-Hans": "充电上限 {upper}% 必须大于并网放电下限 {ongrid}% + 5。",
        "ja": "充電上限 {upper}% は系統連系時の放電下限 {ongrid}% + 5 より大きくする必要があります。",
    },
    "soc_rule_ongrid": {
        "de": "Entladegrenze netzparallel {ongrid} % muss größer sein als Inselgrenze {offgrid} % + 5.",
        "en": "On-grid discharge limit {ongrid} % must be greater than off-grid limit {offgrid} % + 5.",
        "zh-Hans": "并网放电下限 {ongrid}% 必须大于离网下限 {offgrid}% + 5。",
        "ja": "系統連系時の放電下限 {ongrid}% は自立運転時の下限 {offgrid}% + 5 より大きくする必要があります。",
    },
    "clock_read_failed": {
        "de": "Uhrzeit konnte nicht gelesen werden: {error}",
        "en": "Could not read the inverter time: {error}",
        "zh-Hans": "无法读取逆变器时间：{error}",
        "ja": "インバーターの時刻を読み取れませんでした：{error}",
    },
    # ------------------------------------------------------------ grid charging plan
    "gc_off": {
        "de": "Netzladen ist aus.", "en": "Grid charging is off.",
        "zh-Hans": "电网充电已关闭。", "ja": "系統充電はオフです。",
    },
    "gc_no_prices": {
        "de": "Keine Preise für die nächsten Stunden verfügbar.",
        "en": "No prices available for the coming hours.",
        "zh-Hans": "未来几小时没有可用电价。",
        "ja": "今後数時間の電力価格がありません。",
    },
    "gc_no_data": {
        "de": "Ladezustand oder Kapazität des Speichers unbekannt.",
        "en": "Battery state of charge or capacity unknown.",
        "zh-Hans": "电池荷电状态或容量未知。",
        "ja": "蓄電池の充電率または容量が不明です。",
    },
    "gc_full": {
        "de": "Speicher hat das Ziel von {target} % erreicht – keine Netzladung nötig.",
        "en": "Battery has reached the target of {target} % – no grid charging needed.",
        "zh-Hans": "电池已达到 {target}% 的目标——无需电网充电。",
        "ja": "蓄電池は目標の {target}% に達しました。系統充電は不要です。",
    },
    "gc_why_limit": {
        "de": "unter der Preisgrenze von {limit} ct/kWh",
        "en": "below the price limit of {limit} ct/kWh",
        "zh-Hans": "低于 {limit} 欧分/kWh 的价格上限",
        "ja": "価格上限 {limit} ct/kWh 以下",
    },
    "gc_why_auto": {
        "de": "mindestens {spread} ct/kWh unter dem Niveau der teuren Stunden ({ref} ct/kWh, Wirkungsgrad eingerechnet)",
        "en": "at least {spread} ct/kWh below the level of the expensive hours ({ref} ct/kWh, efficiency included)",
        "zh-Hans": "比高价时段水平（{ref} 欧分/kWh，已计入效率）至少低 {spread} 欧分/kWh",
        "ja": "高価格時間帯の水準（{ref} ct/kWh、効率込み）より少なくとも {spread} ct/kWh 安い",
    },
    "gc_waiting": {
        "de": "Kein Preisintervall liegt {why}. Es wird nicht aus dem Netz geladen.",
        "en": "No price interval is {why}. No grid charging.",
        "zh-Hans": "没有任何价格时段{why}。不进行电网充电。",
        "ja": "条件（{why}）を満たす価格区間がありません。系統充電は行いません。",
    },
    "gc_charging": {
        "de": "Lädt aus dem Netz bis {end} Uhr – {why}.",
        "en": "Charging from the grid until {end} – {why}.",
        "zh-Hans": "正在从电网充电，直到 {end}（{why}）。",
        "ja": "{end} まで系統から充電中（{why}）。",
    },
    "gc_planned": {
        "de": "Nächste Netzladung {start}–{end} Uhr – {why}.",
        "en": "Next grid charging {start}–{end} – {why}.",
        "zh-Hans": "下次电网充电 {start}–{end}（{why}）。",
        "ja": "次回の系統充電 {start}–{end}（{why}）。",
    },
    "gc_short": {
        "de": " Die günstigen Intervalle decken nur {energy} von {needed} kWh.",
        "en": " The cheap intervals cover only {energy} of {needed} kWh.",
        "zh-Hans": "低价时段仅能覆盖 {needed} kWh 中的 {energy} kWh。",
        "ja": "安い区間では {needed} kWh のうち {energy} kWh しか賄えません。",
    },
    "gc_pred_enough": {
        "de": "Vorhersage: Der Speicher reicht bis zum Ende der bekannten Preise (tiefster Stand {soc} % um {at} Uhr). Es wird nicht aus dem Netz geladen.",
        "en": "Forecast: the battery lasts until the end of the known prices (lowest {soc} % at {at}). No grid charging.",
        "zh-Hans": "预测：电池电量足以维持到已知电价时段结束（最低 {soc} %，时间 {at}）。不进行电网充电。",
        "ja": "予測：蓄電池は既知の価格の終わりまで持ちます（最低 {soc} %、{at}）。系統充電は行いません。",
    },
    "gc_pred_empty": {
        "de": "Vorhersage: Der Speicher wäre um {at} Uhr leer, {kwh} kWh kämen dann aus dem Netz.",
        "en": "Forecast: the battery would be empty at {at}; {kwh} kWh would then come from the grid.",
        "zh-Hans": "预测：电池将在 {at} 耗尽，届时将有 {kwh} kWh 来自电网。",
        "ja": "予測：蓄電池は {at} に空になり、{kwh} kWh を系統から買うことになります。",
    },
    "gc_pred_note": {
        "de": "Vorhersage ohne Netzladen: Speicher um {at} Uhr leer, {kwh} kWh zu höheren Preisen aus dem Netz.",
        "en": "Forecast without grid charging: battery empty at {at}, {kwh} kWh from the grid at higher prices.",
        "zh-Hans": "不进行电网充电的预测：电池在 {at} 耗尽，{kwh} kWh 将以更高电价从电网获取。",
        "ja": "系統充電なしの予測：{at} に蓄電池が空になり、{kwh} kWh を高い価格で系統から買うことになります。",
    },
    "gc_pred_keep": {
        "de": "Vorhersage: Die Ladung ersetzt später teureren Netzstrom.",
        "en": "Forecast: the charge replaces more expensive grid power later.",
        "zh-Hans": "预测：本次充电将替代之后更贵的电网用电。",
        "ja": "予測：この充電は後のより高い系統電力を置き換えます。",
    },
    "gc_why_reserve": {
        "de": "um die Reserve von {soc} % bis {until} Uhr zu erreichen (günstigste bekannte Intervalle)",
        "en": "to reach the reserve of {soc} % by {until} (cheapest known intervals)",
        "zh-Hans": "以便在 {until} 前达到 {soc}% 的备用电量（选用已知最便宜的时段）",
        "ja": "{until} までに予備容量 {soc}% に達するため（既知の最も安い区間）",
    },
    "gc_reserve": {
        "de": "Reserve {soc} %: {kwh} kWh fehlen, sie werden bis {until} Uhr in den günstigsten Intervallen geladen.",
        "en": "Reserve {soc} %: {kwh} kWh missing, charged by {until} in the cheapest intervals.",
        "zh-Hans": "备用电量 {soc}%：缺少 {kwh} kWh，将在 {until} 前于最便宜的时段充入。",
        "ja": "予備容量 {soc}%：{kwh} kWh 不足しており、{until} までに最も安い区間で充電します。",
    },
    "gc_reserve_wait": {
        "de": "Reserve {soc} %: {kwh} kWh fehlen, aber bis {until} Uhr liegt kein Intervall unter dem Höchstpreis von {limit} ct/kWh.",
        "en": "Reserve {soc} %: {kwh} kWh missing, but no interval up to {until} is below the price cap of {limit} ct/kWh.",
        "zh-Hans": "备用电量 {soc}%：缺少 {kwh} kWh，但在 {until} 前没有低于 {limit} 欧分/kWh 价格上限的时段。",
        "ja": "予備容量 {soc}%：{kwh} kWh 不足していますが、{until} までに上限価格 {limit} ct/kWh 以下の区間がありません。",
    },
    "gc_hold": {
        "de": "Hält die Ladung bis {end} Uhr: Netzstrom ist jetzt günstig, der Speicher wird für die teureren Stunden aufgehoben.",
        "en": "Holding the charge until {end}: grid power is cheap now, the battery is kept for the dearer hours.",
        "zh-Hans": "保持电量至 {end}：当前电网电价便宜，电池电量留给之后更贵的时段。",
        "ja": "{end} まで充電量を保持：今は系統電力が安いため、蓄電池は後の高い時間帯に取っておきます。",
    },
    "gc_hold_next": {
        "de": "Nächstes Halten {start}–{end} Uhr.",
        "en": "Next hold {start}–{end}.",
        "zh-Hans": "下次保持 {start}–{end}。",
        "ja": "次回の保持 {start}–{end}。",
    },
    "pf_fetch_error": {
        "de": "Preisprognose: Internetdaten nicht verfügbar ({error}). Sie rechnet mit eigenen Preisen weiter; neuer Versuch um {at} Uhr.",
        "en": "Price forecast: internet data not available ({error}). It carries on with own prices; next try at {at}.",
        "zh-Hans": "电价预测：无法获取互联网数据（{error}）。继续使用自有电价；{at} 再次尝试。",
        "ja": "料金予測：インターネットのデータを取得できません（{error}）。自宅の料金で継続し、{at} に再試行します。",
    },
    "pf_spot_fallback": {
        "de": "Börsenpreise: Energy-Charts nicht erreichbar ({error}) – Preise von SMARD (Bundesnetzagentur) geholt.",
        "en": "Spot prices: Energy-Charts not reachable ({error}) – prices taken from SMARD (Bundesnetzagentur).",
        "zh-Hans": "现货价格：无法连接 Energy-Charts（{error}）——改从 SMARD（联邦网络局）获取。",
        "ja": "市場価格：Energy-Charts に接続できません（{error}）– SMARD（連邦ネットワーク庁）から取得。",
    },
    "pf_fetch_ok": {
        "de": "Preisprognose: Internetdaten wieder verfügbar ({d} Tage angelernt).",
        "en": "Price forecast: internet data available again ({d} days learned).",
        "zh-Hans": "电价预测：互联网数据已恢复（已学习 {d} 天）。",
        "ja": "料金予測：インターネットのデータが再び利用可能（{d} 日分を学習済み）。",
    },
    "pf_trained": {
        "de": "Preisprognose angelernt: {start} bis {end}, {n} Stunden; jetzt {d} Tage im Wettermodell (ab 14 nutzbar).",
        "en": "Price forecast trained: {start} to {end}, {n} hours; now {d} days in the weather model (usable from 14).",
        "zh-Hans": "电价预测已学习：{start} 至 {end}，{n} 小时；天气模型现有 {d} 天（14 天起可用）。",
        "ja": "料金予測を学習：{start}～{end}、{n} 時間。天気モデルは {d} 日分（14 日から利用可）。",
    },
    "pf_source": {
        "de": "Preisprognose rechnet jetzt mit „{to}“ statt „{frm}“.",
        "en": "Price forecast now uses “{to}” instead of “{frm}”.",
        "zh-Hans": "电价预测现在使用“{to}”而非“{frm}”。",
        "ja": "料金予測は「{frm}」に代えて「{to}」を使用。",
    },
    "pf_src_model": {"de": "Wettermodell", "en": "weather model", "zh-Hans": "天气模型", "ja": "気象モデル"},
    "pf_src_profile": {"de": "eigene Preise", "en": "own prices", "zh-Hans": "自有电价", "ja": "自宅の料金"},
    "pf_src_yesterday": {"de": "wie heute", "en": "like today", "zh-Hans": "与今天相同", "ja": "今日と同じ"},
    "pf_src_none": {"de": "keine Schätzung", "en": "no estimate", "zh-Hans": "无估计", "ja": "推定なし"},
    "pf_quality_ok": {
        "de": "Preisprognose geprüft: {d} Tage, Fehler {m} ct statt {b} ct bei „wie heute“ – kann im Plan genutzt werden.",
        "en": "Price forecast proven: {d} days, error {m} ct instead of {b} ct for “like today” – can be used in the plan.",
        "zh-Hans": "电价预测已验证：{d} 天，误差 {m} 分，“与今天相同”为 {b} 分——可用于计划。",
        "ja": "料金予測を検証：{d} 日、誤差 {m} ct（「今日と同じ」は {b} ct）– 計画に利用可能。",
    },
    "pf_quality_ok_bt": {
        "de": "Preisprognose im Nachtest geprüft: {d} Tage, Fehler {m} ct statt {b} ct bei „wie heute“ – kann im Plan genutzt werden; der laufende Test kann das wieder zurücknehmen.",
        "en": "Price forecast proven in the backtest: {d} days, error {m} ct instead of {b} ct for “like today” – can be used in the plan; the live check can withdraw this.",
        "zh-Hans": "电价预测已通过回测：{d} 天，误差 {m} 分，“与今天相同”为 {b} 分——可用于计划；实时检验可撤销此结论。",
        "ja": "料金予測をバックテストで検証：{d} 日、誤差 {m} ct（「今日と同じ」は {b} ct）– 計画に利用可能。実運用の検証で取り消される場合があります。",
    },
    "pf_level": {
        "de": "Preisprognose: Niveau {o} ct/kWh angepasst (aus {n} bekannten Stunden); Umrechnung Tarif = {a} ct + {b} × Börse ({p} Stundenpaare).",
        "en": "Price forecast: level adjusted by {o} ct/kWh (from {n} known hours); conversion tariff = {a} ct + {b} × spot ({p} hour pairs).",
        "zh-Hans": "电价预测：水平调整 {o} 分/kWh（来自 {n} 个已知小时）；换算 电价 = {a} 分 + {b} × 现货（{p} 对小时数据）。",
        "ja": "料金予測：水準を {o} ct/kWh 調整（既知の {n} 時間から）。換算 料金 = {a} ct + {b} × 市場価格（{p} 組）。",
    },
    "pf_quality_reset": {
        "de": "Gütetest der Preisprognose beginnt neu: Das Modell hat sich geändert, {n} alte Vergleiche zählen nicht mehr. Bis 14 neue Tage geprüft sind, kann der Nachtest freigeben.",
        "en": "Price forecast quality check starts again: the model changed, {n} old comparisons no longer count. Until 14 new days are checked, the backtest can approve.",
        "zh-Hans": "电价预测质量检验重新开始：模型已更改，{n} 条旧比较不再计入。在检验满 14 个新日之前，可由回测批准。",
        "ja": "料金予測の品質チェックをやり直し：モデルが変わり、古い比較 {n} 件は数えません。新しい 14 日を確認するまでは、バックテストで承認できます。",
    },
    "pf_retrain": {
        "de": "Preisprognose lernt neu an ({why}): zusätzliche Größe „Brückentag oder zwischen den Jahren“.",
        "en": "Price forecast learns again ({why}): additional feature “bridge day or holiday season”.",
        "zh-Hans": "电价预测重新学习（{why}）：新增特征“桥接日或年末假期”。",
        "ja": "料金予測を再学習（{why}）：特徴量「飛び石連休・年末年始」を追加。",
    },
    "pf_backtest_ok": {
        "de": "Nachtest der Preisprognose: {d} Tage, Fehler {m} ct statt {b} ct bei „wie heute“ – besser.",
        "en": "Backtest of the price forecast: {d} days, error {m} ct instead of {b} ct for “like today” – better.",
        "zh-Hans": "电价预测回测：{d} 天，误差 {m} 分，“与今天相同”为 {b} 分——更好。",
        "ja": "料金予測のバックテスト：{d} 日、誤差 {m} ct（「今日と同じ」は {b} ct）– より良い。",
    },
    "pf_backtest_bad": {
        "de": "Nachtest der Preisprognose: {d} Tage, Fehler {m} ct gegen {b} ct bei „wie heute“ – nicht besser; es zählt nur der laufende Test.",
        "en": "Backtest of the price forecast: {d} days, error {m} ct vs {b} ct for “like today” – not better; only the live check counts.",
        "zh-Hans": "电价预测回测：{d} 天，误差 {m} 分对“与今天相同”的 {b} 分——并不更好；仅以实时检验为准。",
        "ja": "料金予測のバックテスト：{d} 日、誤差 {m} ct 対「今日と同じ」{b} ct – 良くない。実運用の検証のみ有効。",
    },
    "pf_quality_lost": {
        "de": "Preisprognose nicht mehr besser als „wie heute“ ({d} Tage, Fehler {m} ct statt {b} ct) – zählt nicht im Plan.",
        "en": "Price forecast no longer better than “like today” ({d} days, error {m} ct vs {b} ct) – not used in the plan.",
        "zh-Hans": "电价预测不再优于“与今天相同”（{d} 天，误差 {m} 分对 {b} 分）——不计入计划。",
        "ja": "料金予測が「今日と同じ」より良くなくなりました（{d} 日、誤差 {m} ct 対 {b} ct）– 計画に反映しません。",
    },
    "pf_set_internet_on": {"de": "Preisprognose aus dem Internet eingeschaltet.", "en": "Price forecast from the internet switched on.",
                           "zh-Hans": "已开启从互联网获取电价预测。", "ja": "インターネットからの料金予測をオン。"},
    "pf_set_internet_off": {"de": "Preisprognose aus dem Internet ausgeschaltet – nur eigene Preise.", "en": "Price forecast from the internet switched off – own prices only.",
                            "zh-Hans": "已关闭从互联网获取电价预测——仅用自有电价。", "ja": "インターネットからの料金予測をオフ – 自宅の料金のみ。"},
    "pf_set_plan_on": {"de": "Preisprognose im Plan eingeschaltet (wirkt nur mit belegter Güte).", "en": "Price forecast in the plan switched on (works only with proven quality).",
                       "zh-Hans": "已在计划中开启电价预测（仅在质量已证实时生效）。", "ja": "計画での料金予測をオン（精度確認後のみ有効）。"},
    "pf_set_plan_off": {"de": "Preisprognose im Plan ausgeschaltet.", "en": "Price forecast in the plan switched off.",
                        "zh-Hans": "已在计划中关闭电价预测。", "ja": "計画での料金予測をオフ。"},
    "gc_shaped": {
        "de": "Leistung angepasst: {kw} kW statt {max} kW – gleich teure Intervalle teilen sich die Energie (mind. {min} kW).",
        "en": "Power adapted: {kw} kW instead of {max} kW – equally priced intervals share the energy (at least {min} kW).",
        "zh-Hans": "功率已调整：{kw} kW 而非 {max} kW——同价时段平分电量（至少 {min} kW）。",
        "ja": "出力を調整：{max} kW ではなく {kw} kW – 同じ価格の時間帯でエネルギーを分配（最低 {min} kW）。",
    },
    "gc_power_plan": {
        "de": "Ladeleistung geplant: {n} Ladeblöcke, zusammen {kwh} kWh aus dem Netz (höchstens {max} kW je Intervall).",
        "en": "Charging power planned: {n} charging blocks, {kwh} kWh from the grid in total (at most {max} kW per interval).",
        "zh-Hans": "已计划充电功率：{n} 个充电块，共从电网取电 {kwh} kWh（每个时段最多 {max} kW）。",
        "ja": "充電出力を計画：充電ブロック {n} 個、系統から合計 {kwh} kWh（各時間帯最大 {max} kW）。",
    },
    "gc_set_shape_on": {"de": "Leistung anpassen eingeschaltet.", "en": "Adapt power switched on.",
                        "zh-Hans": "已开启调整功率。", "ja": "出力調整をオン。"},
    "gc_set_shape_off": {"de": "Leistung anpassen ausgeschaltet – jedes Intervall mit voller Leistung.", "en": "Adapt power switched off – every interval at full power.",
                         "zh-Hans": "已关闭调整功率——每个时段满功率。", "ja": "出力調整をオフ – 各時間帯を最大出力で。"},
    "gc_est_used": {
        "de": "(Nach {at} Uhr mit geschätzten Preisen, vorsichtig gerechnet; geladen wird nur bei bekanntem Preis.)",
        "en": "(After {at} with estimated prices, valued cautiously; charging only at known prices.)",
        "zh-Hans": "（{at} 之后使用估计电价，按谨慎值计算；只在电价已知时充电。）",
        "ja": "（{at} 以降は推定料金を慎重に評価。充電は料金が確定した時間のみ。）",
    },
    "gc_pred_no_profile": {
        "de": "(Vorausschauend: noch kein Verbrauchsprofil – es gilt das Ziel-Laden.)",
        "en": "(Predictive: no consumption profile yet – target charging applies.)",
        "zh-Hans": "（预测充电：尚无用电曲线——按目标荷电状态充电。）",
        "ja": "（予測充電：消費プロファイルがまだないため、目標充電率で充電します。）",
    },
    # ------------------------------------------------------------ grid charging control
    "gc_no_tibber": {
        "de": "Tibber-Integration nicht gefunden (Aktion tibber.get_prices fehlt).",
        "en": "Tibber integration not found (action tibber.get_prices is missing).",
        "zh-Hans": "未找到 Tibber 集成（缺少 tibber.get_prices 动作）。",
        "ja": "Tibber 統合が見つかりません（tibber.get_prices アクションがありません）。",
    },
    "gc_tibber_failed": {
        "de": "Tibber-Preise nicht abrufbar: {error}",
        "en": "Could not fetch Tibber prices: {error}",
        "zh-Hans": "无法获取 Tibber 电价：{error}",
        "ja": "Tibber の価格を取得できません：{error}",
    },
    "gc_tibber_empty": {
        "de": "Tibber liefert keine Preise.", "en": "Tibber returns no prices.",
        "zh-Hans": "Tibber 未返回电价。", "ja": "Tibber から価格が返されません。",
    },
    "gc_tibber_home": {
        "de": "Tibber-Zuhause „{wanted}“ nicht gefunden, nutze „{used}“.",
        "en": "Tibber home “{wanted}” not found, using “{used}”.",
        "zh-Hans": "未找到 Tibber 住宅“{wanted}”，改用“{used}”。",
        "ja": "Tibber のホーム「{wanted}」が見つかりません。「{used}」を使用します。",
    },
    "gc_clock": {
        "de": "Uhr des Wechselrichters weicht {minutes} min ab – bitte „Uhrzeit synchronisieren“ drücken. Kein Ladefenster gesetzt.",
        "en": "Inverter clock is off by {minutes} min – please press “Sync inverter time”. No charge window set.",
        "zh-Hans": "逆变器时钟偏差 {minutes} 分钟——请按“同步时间”。未设置充电时段。",
        "ja": "インバーターの時計が {minutes} 分ずれています。「時刻を同期」を押してください。充電時間帯は設定していません。",
    },
    "gc_override": {
        "de": "Ein anderes System hat die Einstellungen überschrieben ({keys}). Steuerung wurde ausgeschaltet – bitte das preisbasierte Laden im anderen System deaktivieren.",
        "en": "Another system overwrote the settings ({keys}). Control was switched off – please disable price-based charging in the other system.",
        "zh-Hans": "其他系统覆盖了设置（{keys}）。控制已关闭——请在其他系统中停用按电价充电。",
        "ja": "別のシステムが設定を上書きしました（{keys}）。制御をオフにしました。もう一方のシステムの価格連動充電を無効にしてください。",
    },
    "gc_mode_unrestorable": {
        "de": "Betriebsart {mode} kann nicht wiederhergestellt werden – bitte am Wechselrichter eine Betriebsart 0–3 wählen",
        "en": "App mode {mode} cannot be restored – please select an app mode 0–3 on the inverter",
        "zh-Hans": "无法恢复运行模式 {mode}——请在逆变器上选择 0–3 的运行模式",
        "ja": "運転モード {mode} は元に戻せません。インバーターで運転モード 0〜3 を選択してください",
    },
    "gc_import_limited": {
        "de": "Hinweis: max. Netzbezug 0x364F steht auf {limit} % und begrenzt die Ladeleistung ({pct} % angefordert).",
        "en": "Note: max. grid import 0x364F is set to {limit} % and limits the charging power ({pct} % requested).",
        "zh-Hans": "提示：最大电网取电 0x364F 设为 {limit}%，会限制充电功率（请求 {pct}%）。",
        "ja": "注意：最大系統受電 0x364F が {limit}% に設定されており、充電電力を制限します（要求 {pct}%）。",
    },
    "gc_set_failed": {
        "de": "Ladefenster konnte nicht gesetzt werden: {error}",
        "en": "Could not set the charge window: {error}",
        "zh-Hans": "无法设置充电时段：{error}",
        "ja": "充電時間帯を設定できませんでした：{error}",
    },
    "gc_reset_failed": {
        "de": "Zurücksetzen fehlgeschlagen: {error}",
        "en": "Reset failed: {error}",
        "zh-Hans": "恢复失败：{error}",
        "ja": "元に戻せませんでした：{error}",
    },
    # ------------------------------------------------------------ forecast input
    "fc_start_missing": {
        "de": "start fehlt oder ist kein Zeitpunkt", "en": "start is missing or not a point in time",
        "zh-Hans": "缺少 start 或不是时间点", "ja": "start がないか、日時ではありません",
    },
    "fc_start_tz": {
        "de": "start braucht eine Zeitzone, z. B. 2026-12-28T00:00:00+01:00",
        "en": "start needs a time zone, e.g. 2026-12-28T00:00:00+01:00",
        "zh-Hans": "start 需要时区，例如 2026-12-28T00:00:00+01:00",
        "ja": "start にはタイムゾーンが必要です（例：2026-12-28T00:00:00+01:00）",
    },
    "fc_start_future": {
        "de": "start liegt mehr als zwei Tage in der Zukunft", "en": "start is more than two days in the future",
        "zh-Hans": "start 距今超过两天", "ja": "start が 2 日以上先です",
    },
    "fc_step": {
        "de": "step_minutes muss 5, 10, 15, 30 oder 60 sein", "en": "step_minutes must be 5, 10, 15, 30 or 60",
        "zh-Hans": "step_minutes 必须为 5、10、15、30 或 60", "ja": "step_minutes は 5、10、15、30、60 のいずれかにしてください",
    },
    "fc_list": {
        "de": "{key} muss eine nicht leere Liste sein", "en": "{key} must be a non-empty list",
        "zh-Hans": "{key} 必须是非空列表", "ja": "{key} は空でないリストである必要があります",
    },
    "fc_too_many": {
        "de": "{key}: höchstens {max} Werte", "en": "{key}: at most {max} values",
        "zh-Hans": "{key}：最多 {max} 个值", "ja": "{key}：値は最大 {max} 個までです",
    },
    "fc_not_number": {
        "de": "{key}[{index}] ist keine Zahl", "en": "{key}[{index}] is not a number",
        "zh-Hans": "{key}[{index}] 不是数字", "ja": "{key}[{index}] は数値ではありません",
    },
    "fc_range": {
        "de": "{key}[{index}] = {value} liegt außerhalb {lo} … {hi}", "en": "{key}[{index}] = {value} is outside {lo} … {hi}",
        "zh-Hans": "{key}[{index}] = {value} 超出 {lo} … {hi}", "ja": "{key}[{index}] = {value} は {lo} … {hi} の範囲外です",
    },
    "fc_nothing": {
        "de": "pv_kw oder dunkelflaute angeben", "en": "provide pv_kw or dunkelflaute",
        "zh-Hans": "请提供 pv_kw 或 dunkelflaute", "ja": "pv_kw または dunkelflaute を指定してください",
    },
    "fc_no_system": {
        "de": "Keine passende SAJ-Anlage gefunden.", "en": "No matching SAJ system found.",
        "zh-Hans": "未找到匹配的 SAJ 系统。", "ja": "一致する SAJ システムが見つかりません。",
    },
    "fc_rejected": {
        "de": "Prognose abgelehnt: {error}", "en": "Forecast rejected: {error}",
        "zh-Hans": "预测被拒绝：{error}", "ja": "予測を受け付けませんでした：{error}",
    },
    # ------------------------------------------------------------ daily balance
    "bl_no_recorder": {
        "de": "Recorder nicht verfügbar – ohne Langzeitstatistik kann nicht gelernt werden.",
        "en": "Recorder not available – learning needs the long-term statistics.",
        "zh-Hans": "记录器不可用——没有长期统计数据无法学习。",
        "ja": "レコーダーが利用できません。学習には長期統計が必要です。",
    },
    "bl_missing_sensors": {
        "de": "Energiesensoren fehlen: {keys}", "en": "Energy sensors missing: {keys}",
        "zh-Hans": "缺少能量传感器：{keys}", "ja": "エネルギーセンサーがありません：{keys}",
    },
    "bl_stats_failed": {
        "de": "Statistik nicht lesbar: {error}", "en": "Could not read statistics: {error}",
        "zh-Hans": "无法读取统计数据：{error}", "ja": "統計を読み取れません：{error}",
    },
    "bl_no_days": {
        "de": "Noch keine vollständigen Tage in der Statistik.", "en": "No complete days in the statistics yet.",
        "zh-Hans": "统计数据中还没有完整一天的数据。", "ja": "統計にまだ丸 1 日分のデータがありません。",
    },
    "bl_calendar_missing": {
        "de": "Kalender {entity} nicht gefunden.", "en": "Calendar {entity} not found.",
        "zh-Hans": "未找到日历 {entity}。", "ja": "カレンダー {entity} が見つかりません。",
    },
    "bl_calendar_failed": {
        "de": "Kalender nicht lesbar: {error}", "en": "Could not read the calendar: {error}",
        "zh-Hans": "无法读取日历：{error}", "ja": "カレンダーを読み取れません：{error}",
    },
    "bl_source": {
        "de": "Langzeitstatistik (stündlich)", "en": "Long-term statistics (hourly)",
        "zh-Hans": "长期统计（每小时）", "ja": "長期統計（1 時間ごと）",
    },
    # ------------------------------------------------------------ solar charge shifting
    "sh_off": {
        "de": "Solarverschiebung ist aus.", "en": "Solar charge shifting is off.",
        "zh-Hans": "光伏充电延后已关闭。", "ja": "太陽光充電シフトはオフです。",
    },
    "sh_no_data": {
        "de": "Noch keine Lerndaten oder kein Ladezustand – keine Verschiebung.",
        "en": "No learned data or state of charge yet – no shifting.",
        "zh-Hans": "尚无学习数据或荷电状态——不延后。",
        "ja": "学習データまたは充電率がまだありません。シフトしません。",
    },
    "sh_waiting": {
        "de": "Entscheidung, sobald die PV erzeugt (ab etwa {start} Uhr).",
        "en": "Decision as soon as PV produces (from about {start}).",
        "zh-Hans": "光伏开始发电后再决定（约 {start} 起）。",
        "ja": "太陽光の発電が始まり次第判断します（{start} 頃から）。",
    },
    "sh_done": {
        "de": "PV-Erzeugung für heute beendet.", "en": "PV generation has ended for today.",
        "zh-Hans": "今日光伏发电已结束。", "ja": "本日の太陽光発電は終了しました。",
    },
    "sh_not_type": {
        "de": "Heute keine Verschiebung: Tagestyp {type}.", "en": "No shifting today: day type {type}.",
        "zh-Hans": "今天不延后：日类型为{type}。", "ja": "本日はシフトしません：日タイプは{type}です。",
    },
    "sh_not_room": {
        "de": "Heute keine Verschiebung: Überschuss Ø {surplus} kWh reicht nicht für 1,5 × freien Speicher ({room} kWh).",
        "en": "No shifting today: average surplus {surplus} kWh is less than 1.5 × free battery capacity ({room} kWh).",
        "zh-Hans": "今天不延后：平均余电 {surplus} kWh不足电池可充空间（{room} kWh）的 1.5 倍。",
        "ja": "本日はシフトしません：平均余剰 {surplus} kWh が空き容量（{room} kWh）の 1.5 倍に足りません。",
    },
    "sh_active": {
        "de": "Verschiebung aktiv: volle Ladeleistung ab {time} Uhr.",
        "en": "Shifting active: full charging power from {time}.",
        "zh-Hans": "延后已启用：{time} 起全功率充电。",
        "ja": "シフト有効：{time} から最大電力で充電します。",
    },
    "sh_braking": {
        "de": "Morgens gebremst, volle Ladeleistung ab {time} Uhr.",
        "en": "Braked in the morning, full charging power from {time}.",
        "zh-Hans": "上午限功率充电，{time} 起全功率。",
        "ja": "午前は充電を抑制し、{time} から最大電力で充電します。",
    },
    "sh_released": {
        "de": "Freigegeben um {time} Uhr ({reason}).", "en": "Released at {time} ({reason}).",
        "zh-Hans": "已于 {time} 放开（{reason}）。", "ja": "{time} に解除（{reason}）。",
    },
    "sh_limit_low": {
        "de": "Ladeleistungsgrenze steht schon auf {pct} % – heute keine Bremse nötig.",
        "en": "Charge power limit is already {pct} % – no brake needed today.",
        "zh-Hans": "充电功率上限已为 {pct}%——今天无需限功率。",
        "ja": "充電電力上限はすでに {pct}% です。本日は抑制不要です。",
    },
    "sh_brake_failed": {
        "de": "Bremse konnte nicht gesetzt werden: {error}", "en": "Could not set the brake: {error}",
        "zh-Hans": "无法设置限功率：{error}", "ja": "抑制を設定できませんでした：{error}",
    },
    "sh_still_limited": {
        "de": "Ladeleistungsgrenze ist noch gedrosselt (vorher {pct} %) – bitte Schreiben erlauben, dann wird sie zurückgesetzt.",
        "en": "Charge power limit is still reduced (was {pct} %) – please allow writing so it can be restored.",
        "zh-Hans": "充电功率上限仍被限制（原为 {pct}%）——请允许写入以便恢复。",
        "ja": "充電電力上限はまだ抑制されています（元は {pct}%）。元に戻すため書き込みを許可してください。",
    },
    "sh_restore_failed": {
        "de": "Zurücksetzen der Ladeleistungsgrenze fehlgeschlagen: {error}",
        "en": "Restoring the charge power limit failed: {error}",
        "zh-Hans": "恢复充电功率上限失败：{error}",
        "ja": "充電電力上限を元に戻せませんでした：{error}",
    },
    # release reasons (stored as codes, shown translated)
    "reason_time": {"de": "Freigabezeit erreicht", "en": "release time reached", "zh-Hans": "到达放开时间", "ja": "解除時刻に到達"},
    "reason_export": {"de": "Einspeisung an der Einspeisegrenze", "en": "feed-in at the feed-in limit",
                      "zh-Hans": "馈网功率达到上限", "ja": "売電が上限に到達"},
    "reason_behind": {"de": "Ladezustand fällt hinter das Tagesziel zurück", "en": "state of charge falls behind the daily target",
                      "zh-Hans": "荷电状态落后于当日目标", "ja": "充電率が当日の目標に遅れている"},
    "reason_grid": {"de": "Netzladung läuft", "en": "grid charging running", "zh-Hans": "正在电网充电", "ja": "系統充電中"},
    "reason_mode_off": {"de": "Modus aus", "en": "mode off", "zh-Hans": "模式关闭", "ja": "モードオフ"},
    "reason_control_off": {"de": "Steuerung aus", "en": "control off", "zh-Hans": "控制关闭", "ja": "制御オフ"},
    "reason_end": {"de": "Bremsphase beendet", "en": "brake phase ended", "zh-Hans": "限功率阶段结束", "ja": "抑制期間終了"},
    "reason_stop": {"de": "Home Assistant wird beendet", "en": "Home Assistant is stopping",
                    "zh-Hans": "Home Assistant 正在停止", "ja": "Home Assistant を停止中"},
    "reason_unload": {"de": "Integration wird entladen", "en": "integration is unloading",
                      "zh-Hans": "集成正在卸载", "ja": "統合をアンロード中"},
    # day types
    "type_surplus": {"de": "Überschuss", "en": "surplus", "zh-Hans": "盈余", "ja": "余剰"},
    "type_tight": {"de": "knapp", "en": "tight", "zh-Hans": "紧张", "ja": "ぎりぎり"},
    "type_deficit": {"de": "Defizit", "en": "deficit", "zh-Hans": "不足", "ja": "不足"},
    "type_dark": {"de": "Dunkelflaute", "en": "dark doldrums", "zh-Hans": "无风无光", "ja": "暗い凪"},
    "type_learning": {"de": "noch lernend", "en": "still learning", "zh-Hans": "仍在学习", "ja": "学習中"},
    # learning results
    "learn_no_balance": {"de": "keine Tagesbilanz für den Tag", "en": "no daily balance for the day",
                         "zh-Hans": "该日没有日平衡数据", "ja": "その日の収支データなし"},
    "learn_not_braked": {"de": "nicht gebremst – Versatz unverändert", "en": "not braked – offset unchanged",
                         "zh-Hans": "未限功率——偏移不变", "ja": "抑制なし。オフセット変更なし"},
    "learn_early": {"de": "vorzeitig freigegeben ({reason}) – Versatz unverändert",
                    "en": "released early ({reason}) – offset unchanged",
                    "zh-Hans": "提前放开（{reason}）——偏移不变", "ja": "早期解除（{reason}）。オフセット変更なし"},
    "learn_later": {"de": "zu früh voll → später freigeben", "en": "full too early → release later",
                    "zh-Hans": "过早充满 → 推迟放开", "ja": "満充電が早すぎ → 解除を遅らせる"},
    "learn_earlier": {"de": "nicht voll geworden → früher freigeben", "en": "did not get full → release earlier",
                      "zh-Hans": "未充满 → 提前放开", "ja": "満充電にならず → 解除を早める"},
    # ------------------------------------------------------------ automatic target (reason in the activity log)
    "at_why_soc": {"de": "Der Speicher steht schon am Maximum ({max} %), mehr Laden ist nicht möglich.",
                   "en": "The battery is already at the maximum ({max} %); it cannot charge more.",
                   "zh-Hans": "电池已达上限（{max} %），无法再充。", "ja": "蓄電池はすでに上限（{max} %）で、これ以上充電できません。"},
    "at_why_covered": {"de": "Mit diesem Ziel reicht der Speicher laut Prognose ohne teuren Netzstrom bis zum nächsten günstigen Fenster; mehr Netzladen brächte nichts.",
                       "en": "With this target the forecast shows the battery lasting without expensive grid power until the next cheap window; more grid charging would gain nothing.",
                       "zh-Hans": "按预测，此目标下电池可在不用高价电网电的情况下撑到下一个低价时段；再多充电无益。",
                       "ja": "予測ではこの目標で、高い系統電力なしに次の安い時間帯まで蓄電池が持ちます。これ以上の系統充電は無駄です。"},
    "at_why_covered_pv": {"de": "Mit diesem Ziel reicht der Speicher laut Prognose ohne teuren Netzstrom, bis PV ihn wieder füllt (PV-Prognose {pv} kWh); höher würde nur Platz belegen, den die Sonne füllen kann.",
                          "en": "With this target the forecast shows the battery lasting without expensive grid power until PV refills it (PV forecast {pv} kWh); higher would only take room the sun can fill.",
                          "zh-Hans": "按预测，此目标下电池可在不用高价电网电的情况下撑到光伏再次充电（光伏预测 {pv} kWh）；更高只会占用阳光可填充的空间。",
                          "ja": "予測ではこの目標で、太陽光が再び充電するまで高い系統電力なしで持ちます（太陽光予測 {pv} kWh）。これ以上は太陽で満たせる容量をふさぐだけです。"},
    "at_why_partial": {"de": "Höher zu laden hilft nicht: auch mit dem Maximum ({max} %) kämen laut Prognose {s} kWh zu teuren Zeiten aus dem Netz.",
                       "en": "Charging higher does not help: even at the maximum ({max} %) the forecast shows {s} kWh from the grid at expensive times.",
                       "zh-Hans": "充得更高无济于事：即使到上限（{max} %），预测仍有 {s} kWh 需在高价时段从电网获取。",
                       "ja": "高く充電しても効果はありません。上限（{max} %）でも予測では {s} kWh を高い時間帯に系統から買います。"},
    "at_why_max": {"de": "Erst das eingestellte Maximum deckt den vorhergesagten Bedarf.",
                   "en": "Only the set maximum covers the forecast demand.",
                   "zh-Hans": "只有设定的上限才能满足预测需求。", "ja": "設定した上限でのみ予測需要を賄えます。"},
    "at_why_lower": {"de": " Mit {b} % kämen {e} kWh mehr zu teuren Zeiten aus dem Netz.",
                     "en": " At {b} % another {e} kWh would come from the grid at expensive times.",
                     "zh-Hans": " 若为 {b} %，将多出 {e} kWh 需在高价时段从电网获取。",
                     "ja": " {b} % なら、さらに {e} kWh を高い時間帯に系統から買うことになります。"},
    "at_why_cost": {"de": "Dieses Ziel ist laut Prognose am günstigsten: {c} € für Netzladen und späteren Netzbezug, abzüglich eingespeister PV (Vergütung {fi} ct/kWh).",
                    "en": "The forecast shows this target as the cheapest: €{c} for grid charging and later grid energy, minus PV fed in (tariff {fi} ct/kWh).",
                    "zh-Hans": "按预测，此目标最便宜：电网充电和之后购电共 {c} €，扣除光伏馈网收入（{fi} ct/kWh）。",
                    "ja": "予測ではこの目標が最も安価です。系統充電と後の買電で {c} €（売電 {fi} ct/kWh を差し引き）。"},
    "at_why_cost_max": {"de": " Mit dem Maximum ({max} %) wären es {cm} €, weil {sp} kWh PV nicht mehr in den Speicher passen und nur vergütet würden.",
                        "en": " At the maximum ({max} %) it would be €{cm}, because {sp} kWh of PV would no longer fit into the battery and would only be paid the tariff.",
                        "zh-Hans": " 若为上限（{max} %）则为 {cm} €，因为 {sp} kWh 光伏无法存入电池，只能按馈网价获得收入。",
                        "ja": " 上限（{max} %）では {cm} € になります。{sp} kWh の太陽光が蓄電池に入らず、売電価格しか得られないためです。"},
    "at_why_cost_below": {"de": " Mit {b} % wären es {cb} €, weil später mehr teurer Netzstrom nötig wäre.",
                          "en": " At {b} % it would be €{cb}, because more expensive grid power would be needed later.",
                          "zh-Hans": " 若为 {b} % 则为 {cb} €，因为之后需要更多高价电网电。",
                          "ja": " {b} % では {cb} € になります。後でより多くの高い系統電力が必要になるためです。"},
    "mis_caution_less": {"de": "Gestern {m} kWh Fehlladung (nachts aus dem Netz geladen, dann {s} kWh PV bei vollem Speicher eingespeist), kein Engpass: Vorsicht von {f} auf {t} gesenkt.",
                         "en": "Yesterday {m} kWh mis-charge (charged from the grid at night, then {s} kWh PV fed in with a full battery), no shortfall: caution lowered from {f} to {t}.",
                         "zh-Hans": "昨日误充 {m} kWh（夜间从电网充电，随后电池满时馈网 {s} kWh 光伏），无短缺：谨慎度从 {f} 降至 {t}。",
                         "ja": "昨日の誤充電 {m} kWh（夜に系統から充電し、満充電で太陽光 {s} kWh を売電）、不足なし：慎重度を {f} から {t} に下げました。"},
    "solar_nn_on": {"de": "Die Korrektur der Solarprognose ist jetzt aktiv: nach {d} Tagen senkt sie den mittleren Fehler von {r} % auf {n} % der Klarhimmel-Energie.",
                    "en": "The solar forecast correction is now active: after {d} days it lowers the mean error from {r} % to {n} % of clear-sky energy.",
                    "zh-Hans": "光伏预测修正现已启用：经过 {d} 天，它将平均误差从晴空能量的 {r} % 降至 {n} %。",
                    "ja": "太陽光予測の補正が有効になりました：{d} 日後、平均誤差を快晴時エネルギーの {r} % から {n} % に下げます。"},
    "solar_nn_off": {"de": "Die Korrektur der Solarprognose ist aus: sie bringt zurzeit keinen klaren Vorteil (Fehler {n} % mit, {r} % ohne Korrektur) oder wurde abgeschaltet.",
                     "en": "The solar forecast correction is off: it gives no clear gain at the moment (error {n} % with, {r} % without correction) or was switched off.",
                     "zh-Hans": "光伏预测修正已关闭：目前没有明显改善（修正后误差 {n} %，未修正 {r} %），或已被关闭。",
                     "ja": "太陽光予測の補正はオフです：現在明確な改善がない（補正あり {n} %、なし {r} %）か、オフにされました。"},
    "mis_caution_more": {"de": "Gestern {e} kWh aus dem Netz, während der Speicher leer war, keine Fehlladung: Vorsicht von {f} auf {t} erhöht.",
                         "en": "Yesterday {e} kWh from the grid while the battery was empty, no mis-charge: caution raised from {f} to {t}.",
                         "zh-Hans": "昨日电池空时从电网获取 {e} kWh，无误充：谨慎度从 {f} 升至 {t}。",
                         "ja": "昨日は蓄電池が空の間に系統から {e} kWh、誤充電なし：慎重度を {f} から {t} に上げました。"},
    "learn_ok": {"de": "passend", "en": "fine", "zh-Hans": "合适", "ja": "適切"},
    "learn_no_shift": {"de": "kein Verschiebetag", "en": "no shift day", "zh-Hans": "非延后日", "ja": "シフトなしの日"},
}


def _load_extra() -> dict[str, dict[str, str]]:
    """Texts of further languages, generated by tools/build_translations.py into i18n_extra.py."""
    # Inside the package a relative import works; loaded on its own (tests, tools) the file is read by path.
    try:
        from .i18n_extra import EXTRA  # type: ignore[import-not-found]
        return EXTRA
    except ImportError:
        pass
    import importlib.util
    from pathlib import Path
    path = Path(__file__).with_name("i18n_extra.py")
    if not path.exists():
        return {}
    spec = importlib.util.spec_from_file_location("ampere_i18n_extra", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, "EXTRA", {})


# Merge the further languages into the catalogue (unknown keys are ignored).
for _lang, _texts in _load_extra().items():
    for _key, _template in _texts.items():
        if _key in TEXTS:
            TEXTS[_key][_lang] = _template


def t(language: str, key: str, /, **params: Any) -> str:
    """Return the text for ``key`` in ``language`` with ``params`` filled in."""
    # Unknown keys are returned unchanged so a missing text never breaks anything.
    entry = TEXTS.get(key)
    if entry is None:
        return key
    # Use the requested language, else English.
    template = entry.get(normalize(language)) or entry["en"]
    # Fill in the placeholders; a missing parameter leaves the template as it is.
    try:
        return template.format(**params)
    except (KeyError, IndexError, ValueError):
        return template


# ---------------------------------------------------------------- language-neutral messages
# The backend runs in the Home Assistant *system* language, but every user can
# pick their own profile language in the frontend.  Messages are therefore kept
# as language-neutral parts and rendered for all supported languages; the cards
# show the one that matches the viewer.  Parts are JSON-serialisable so they can
# be stored (e.g. the daily decision of the solar shift).


# Texts that are also raised as errors; tools/build_translations.py copies them
# into the "exceptions" section so the frontend shows them in the viewer's language.
EXCEPTION_KEYS = (
    "dashboard_off", "write_disabled", "invalid_value", "modbus_write_error", "expert_only", "register_locked",
    "comm_paused", "admin_only", "value_not_finite", "write_budget", "verify_failed", "soc_rule_upper", "soc_rule_ongrid", "clock_read_failed",
    "fc_start_missing", "fc_start_tz", "fc_start_future", "fc_step", "fc_list", "fc_too_many",
    "fc_not_number", "fc_range", "fc_nothing", "fc_no_system",
    "expert_locked", "expert_wrong_password", "expert_blocked", "expert_no_password", "grid_confirm_14a", "grid_confirm_eeg9",
    "register_implausible",
)


def tagged(exc_type: type, language: str, key: str, **params: Any) -> Exception:
    """Exception with the text in ``language`` that also carries ``key`` and ``params``.

    Entities turn such errors into Home Assistant errors with a translation key,
    so the message is shown in the viewer's language.
    """
    err = exc_type(t(language, key, **params))
    err.i18n_key = key
    err.i18n_params = {k: str(v) for k, v in params.items()}
    return err


def msg(key: str, **params: Any) -> list:
    """One message part: a text key and its parameters (values may be fnum() or msg())."""
    return [key, params]


def fnum(value: float | None, digits: int = 1) -> dict:
    """A number that is formatted per language when the message is rendered."""
    return {"__num__": value, "d": digits}


def _resolve(language: str, value: Any) -> Any:
    """Turn fnum() values and nested msg() parts into text for ``language``."""
    if isinstance(value, dict) and "__num__" in value:
        return num(language, value["__num__"], value.get("d", 1))
    if isinstance(value, (list, tuple)) and len(value) == 2 and isinstance(value[0], str) and isinstance(value[1], dict):
        return render(language, value)
    return value


def render(language: str, *parts: Any) -> str:
    """Render message parts (or plain strings of older versions) as one text."""
    out = []
    for part in parts:
        if not part:
            continue
        # Plain text (stored by an older version): show it as it is.
        if isinstance(part, str):
            out.append(part)
            continue
        key, params = part
        out.append(t(language, key, **{k: _resolve(language, v) for k, v in params.items()}))
    return "".join(out)


def render_all(*parts: Any) -> dict[str, str]:
    """The message in every supported language, e.g. for a card attribute."""
    return {lang: render(lang, *parts) for lang in SUPPORTED}
