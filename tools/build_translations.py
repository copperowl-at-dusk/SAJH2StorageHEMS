"""Build strings.json and translations/{en,de,zh-Hans,ja,nl}.json from one table.

Why: four translation files with ~150 entries each drift apart quickly when
edited by hand.  This script is the single source; run it after changing a
text and commit the generated files.

    python3 tools/build_translations.py

Each entry is (English, German, Simplified Chinese, Japanese).  Further
languages (``EXTRA_LANGS``) come from the catalogues ``tools/lang/<code>.json``,
which map each English text to its translation (missing entries stay English).
The script also writes ``i18n_extra.py`` (runtime messages) and the text tables
of the cards for those languages.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib

# Output order of the languages in every tuple below.
LANGS = ("en", "de", "zh-Hans", "ja")
# Languages kept as catalogues keyed by the English text.
EXTRA_LANGS = ("nl",)
LANG_DIR = pathlib.Path(__file__).resolve().parent / "lang"
ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ampere_modbus"

# Runtime texts of the integration; the ones raised as errors become the
# "exceptions" section, so the frontend can translate error messages.
_spec = importlib.util.spec_from_file_location("i18n", ROOT / "i18n.py")
I18N = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(I18N)

# ---------------------------------------------------------------- config / options
FIELDS = {
    "host": ("IP address", "IP-Adresse", "IP 地址", "IP アドレス"),
    "name": ("Name", "Name", "名称", "名前"),
    "port": ("Modbus TCP port", "Modbus-TCP-Port", "Modbus TCP 端口", "Modbus TCP ポート"),
    "unit": ("Unit ID", "Unit-ID", "从站地址", "ユニット ID"),
    "scan_interval": ("Polling interval in seconds", "Abfrageintervall in Sekunden", "轮询间隔（秒）", "ポーリング間隔（秒）"),
    "battery_nominal_capacity_kwh": ("Battery nominal capacity (kWh)", "Batterie-Nennkapazität (kWh)", "电池额定容量（kWh）", "蓄電池の定格容量（kWh）"),
    "pv_nominal_power_kw": ("PV nominal power (kW)", "PV-Nennleistung (kW)", "光伏额定功率（kW）", "太陽光の定格出力（kW）"),
    "inverter_nominal_power_kw": ("Inverter nominal power (kW)", "Wechselrichter-Nennleistung (kW)", "逆变器额定功率（kW）", "インバーターの定格出力（kW）"),
    "pv_feed_in_limit_percent": ("PV feed-in limit (%)", "PV-Einspeisegrenze (%)", "光伏馈网上限（%）", "太陽光の売電上限（%）"),
    "base_load_kw": ("Base load (kW)", "Grundlast (kW)", "基础负荷（kW）", "ベース負荷（kW）"),
    "flexible_load_available_kw": ("Flexible load available (kW)", "Verfügbare flexible Last (kW)", "可用柔性负荷（kW）", "利用可能な柔軟負荷（kW）"),
    "max_storage_charge_power_kw": ("Max storage charge power (kW)", "Max. Speicher-Ladeleistung (kW)", "储能最大充电功率（kW）", "蓄電池の最大充電電力（kW）"),
    "clipping_safety_reserve_kw": ("Clipping safety reserve (kW)", "Sicherheitsreserve Abregelung (kW)", "限发安全余量（kW）", "出力抑制の安全余裕（kW）"),
    "shadow_deadband_kw": ("Shadow balance: tolerance per poll (kW) – battery→grid up to this power counts as regulation overshoot", "Schattenbilanz: Toleranz je Abfrage (kW) – Speicher→Netz bis zu dieser Leistung gilt als Regelabweichung", "影子平衡：每次读取的容差（kW）——不超过此功率的电池→电网视为调节偏差", "シャドー収支：読み取りごとの許容値（kW）――この電力以下の蓄電池→系統は制御偏差とみなす"),
    "shadow_tolerance_kwh": ("Shadow balance: warn above this energy per day (kWh)", "Schattenbilanz: Warnung ab dieser Menge je Tag (kWh)", "影子平衡：每天超过此电量时警告（kWh）", "シャドー収支：1 日あたりこの量を超えたら警告（kWh）"),
    "shadow_tolerance_pct": ("Shadow balance: … and above this share of the day's discharge (%)", "Schattenbilanz: … und ab diesem Anteil der Tagesentladung (%)", "影子平衡：……且超过当天放电量的此比例（%）", "シャドー収支：……かつ当日の放電量のこの割合を超えたら（%）"),
    "extended_read": ("Read all registers (extended)", "Alle Register lesen (erweitert)", "读取全部寄存器（扩展）", "すべてのレジスタを読む（拡張）"),
    "write_enabled": ("Allow writing (operation registers)", "Schreiben erlauben (Betriebsregister)", "允许写入（运行寄存器）", "書き込みを許可（運用レジスタ）"),
    "expert_write": ("Expert mode (device settings, only with password in the expert dashboard)", "Expertenmodus (Geräteeinstellungen, nur mit Passwort im Experten-Dashboard)", "专家模式（设备设置，仅可在专家仪表板中凭密码操作）", "エキスパートモード（機器設定、エキスパートダッシュボードでパスワード入力時のみ）"),
    "expert_password_change": ("Change expert password (asks for the current one)", "Expertenpasswort ändern (fragt das bisherige ab)", "更改专家密码（需输入当前密码）", "エキスパートパスワードを変更（現在のパスワードが必要）"),
    "write_admin_only": ("Writes only by administrators (users without admin rights can only read)", "Schreiben nur durch Administratoren (Nutzer ohne Admin-Rechte können nur lesen)", "仅管理员可写入（非管理员用户只能读取）", "管理者のみ書き込み可（管理者以外のユーザーは読み取りのみ）"),
    "dashboard_auto": ("Create dashboard \"PV system\" in the sidebar automatically", "Dashboard „PV-Anlage“ automatisch in der Seitenleiste anlegen", "在侧边栏自动创建“光伏系统”仪表板", "サイドバーにダッシュボード「太陽光システム」を自動作成"),
    "dashboard_admin_only": ("Show that dashboard to administrators only", "Dieses Dashboard nur Administratoren zeigen", "仅向管理员显示该仪表板", "このダッシュボードを管理者のみに表示"),
    "tibber_home": ("Tibber home (optional, nickname)", "Tibber-Zuhause (optional, Spitzname)", "Tibber 家庭（可选，昵称）", "Tibber のホーム（任意、ニックネーム）"),
    "pv_forecast_entity": ("PV forecast sensor in kWh (optional, e.g. remaining today)", "PV-Prognose-Sensor in kWh (optional, z. B. Rest heute)", "光伏预测传感器，单位 kWh（可选，例如今日剩余）", "太陽光予測センサー（kWh、任意、例：本日の残り）"),
    "absence_calendar": ("Absence calendar (optional)", "Abwesenheitskalender (optional)", "外出日历（可选）", "不在カレンダー（任意）"),
    "extra_calendar": ("Higher-demand calendar (optional)", "Kalender Mehrbedarfe (optional)", "高用电日历（可选）", "電力増加カレンダー（任意）"),
}
TITLE = ("SAJ H2 storage setup", "SAJ-H2-Speicher einrichten", "SAJ H2 储能设置", "SAJ H2 蓄電システムの設定")
OPTIONS_DESC = (
    "Writing stays off until you enable it. Disable the KiwiGrid/EKD HEMS before writing, otherwise both systems overwrite each other.",
    "Schreiben ist ausgeschaltet, bis du es aktivierst. Vor dem Schreiben das KiwiGrid-/EKD-HEMS abschalten, sonst überschreiben sich beide Systeme gegenseitig.",
    "写入功能默认关闭，需手动启用。写入前请停用 KiwiGrid/EKD HEMS，否则两个系统会相互覆盖。",
    "有効にするまで書き込みはオフのままです。書き込む前に KiwiGrid/EKD の HEMS を無効にしてください。そうしないと両方のシステムが互いに上書きします。",
)
ALREADY = ("Device is already configured", "Gerät ist bereits konfiguriert", "设备已配置", "デバイスはすでに設定されています")
INVALID_HOST = ("Invalid host", "Ungültige Adresse", "无效的地址", "無効なアドレスです")
# Guided options: menu, solar forecast and Solcast steps.
MENU = {
    "general": ("Connection, plant and grid charging", "Verbindung, Anlage und Netzladen", "连接、电站和电网充电", "接続・設備・系統充電"),
    "solar": ("Solar forecast: switch and sources without account", "Solarprognose: Schalter und Quellen ohne Konto", "光伏预测：开关和无需账户的数据源", "太陽光予測：スイッチとアカウント不要のソース"),
    "solcast": ("Solar forecast: add Solcast (free account)", "Solarprognose: Solcast hinzufügen (kostenloses Konto)", "光伏预测：添加 Solcast（免费账户）", "太陽光予測：Solcast を追加（無料アカウント）"),
}
MENU_DESC = ("Choose what to set up. Each part is saved on its own, so you can add the forecast sources one at a time.",
             "Wähle, was du einrichten möchtest. Jeder Teil wird für sich gespeichert – die Prognosequellen lassen sich so Schritt für Schritt hinzufügen.",
             "选择要设置的内容。每部分单独保存，因此可以逐个添加预测数据源。",
             "設定する項目を選んでください。各項目は個別に保存されるため、予測ソースを 1 つずつ追加できます。")
SOLAR_TITLE = ("Own solar forecast", "Eigene Solarprognose", "自有光伏预测", "独自の太陽光予測")
SOLAR_DESC = ("Step 1: switch on and describe the module plane. Open-Meteo and Forecast.Solar need no account – with one of them on, the forecast starts working right away. Solcast can be added later in its own step. The forecast feeds grid charging directly; the field “PV forecast sensor” (now: {current}) is only a fallback for the 24 h sum – if it does not show this forecast yet, the last switch enters it.",
              "Schritt 1: einschalten und die Modulfläche beschreiben. Open-Meteo und Forecast.Solar brauchen kein Konto – sobald eine davon an ist, arbeitet die Prognose. Solcast lässt sich später im eigenen Schritt hinzufügen. Die Prognose speist das Netzladen direkt; das Feld „PV-Prognose-Sensor“ (jetzt: {current}) ist nur Ersatz für die 24-h-Summe – steht dort noch nicht diese Prognose, trägt der letzte Schalter sie ein.",
              "第 1 步：开启并描述组件平面。Open-Meteo 和 Forecast.Solar 无需账户——只要开启其中一个，预测即开始工作。Solcast 可稍后在单独步骤中添加。预测直接用于电网充电；“光伏预测传感器”字段（当前：{current}）仅作为 24 小时总量的备用——若尚未填入此预测，最后一个开关会将其填入。",
              "ステップ 1：オンにしてモジュール面を指定します。Open-Meteo と Forecast.Solar はアカウント不要で、どちらかをオンにすれば予測がすぐに動作します。Solcast は後で別のステップで追加できます。予測は系統充電に直接使われます。「PV 予測センサー」欄（現在：{current}）は 24 時間合計の予備にすぎず、まだこの予測が入っていなければ、最後のスイッチで入力します。")
SOLAR_FIELDS = {
    "solar_forecast_enabled": ("Own solar forecast on", "Eigene Solarprognose an", "开启自有光伏预测", "独自の太陽光予測をオン"),
    "pv_tilt": ("Module tilt in degrees (0 = flat)", "Modulneigung in Grad (0 = flach)", "组件倾角（度，0 = 水平）", "モジュール傾斜角（度、0 = 水平）"),
    "pv_azimuth": ("Module azimuth in degrees (0 = south, −90 = east, 90 = west)", "Modulausrichtung in Grad (0 = Süd, −90 = Ost, 90 = West)", "组件方位角（度，0 = 南，−90 = 东，90 = 西）", "モジュール方位角（度、0 = 南、−90 = 東、90 = 西）"),
    "solar_use_open_meteo": ("Open-Meteo DWD ICON (no account)", "Open-Meteo DWD ICON (ohne Konto)", "Open-Meteo DWD ICON（无需账户）", "Open-Meteo DWD ICON（アカウント不要）"),
    "pv_forecast_link": ("Enter this forecast in the field “PV forecast sensor”", "Diese Prognose im Feld „PV-Prognose-Sensor“ eintragen", "将此预测填入“光伏预测传感器”字段", "この予測を「PV 予測センサー」欄に入力"),
    "solar_use_forecast_solar": ("Forecast.Solar public (no account)", "Forecast.Solar Public (ohne Konto)", "Forecast.Solar 公共接口（无需账户）", "Forecast.Solar 公開版（アカウント不要）"),
    "solar_nn_correction": ("Learned correction of the forecast (neural network, used only once it is clearly better)", "Gelernte Korrektur der Prognose (neuronales Netz, nur genutzt, wenn sie klar besser ist)", "预测的学习修正（神经网络，仅在明显更好时使用）", "予測の学習補正（ニューラルネット、明らかに良い場合のみ使用）"),
}
SOLCAST_TITLE = ("Add Solcast", "Solcast hinzufügen", "添加 Solcast", "Solcast を追加")
SOLCAST_DESC = ("1. Create a free hobbyist account: {url} (activation can take up to 24 h). 2. In the Solcast toolkit add your rooftop (tilt, azimuth, peak power) and delete any sample sites. 3. Copy the API key from the account page and paste it here. The key is checked right away; next you choose the rooftop. A stored key is not shown again: leave the field empty to keep it, or tick “Remove Solcast”.",
                "1. Kostenloses Hobbyist-Konto anlegen: {url} (die Freischaltung kann bis zu 24 h dauern). 2. Im Solcast-Toolkit deine Dachfläche eintragen (Neigung, Ausrichtung, Spitzenleistung) und Beispiel-Dachflächen löschen. 3. Den API-Schlüssel von der Kontoseite kopieren und hier einfügen. Der Schlüssel wird sofort geprüft, danach wählst du die Dachfläche. Ein gespeicherter Schlüssel wird nicht mehr angezeigt: Feld leer lassen, um ihn zu behalten, oder „Solcast entfernen“ ankreuzen.",
                "1. 创建免费个人账户：{url}（激活最多可能需要 24 小时）。2. 在 Solcast 工具中添加屋顶（倾角、方位角、峰值功率），并删除示例站点。3. 从账户页面复制 API 密钥并粘贴到此处。密钥会立即验证，然后选择屋顶。已保存的密钥不会再次显示：留空即保留，或勾选“移除 Solcast”。",
                "1. 無料の個人アカウントを作成：{url}（有効化に最大 24 時間かかる場合があります）。2. Solcast ツールキットで屋根（傾斜・方位・ピーク出力）を登録し、サンプルサイトを削除します。3. アカウントページの API キーをコピーしてここに貼り付けます。キーはすぐに確認され、次に屋根を選びます。保存済みのキーは再表示されません。空欄のままにすると保持し、「Solcast を削除」にチェックすると削除します。")
SOLCAST_SITE_TITLE = ("Choose the Solcast rooftop", "Solcast-Dachfläche wählen", "选择 Solcast 屋顶", "Solcast の屋根を選択")
SOLCAST_SITE_DESC = ("The key works. Choose the rooftop to use; the forecast includes Solcast from the next request on.",
                     "Der Schlüssel funktioniert. Wähle die Dachfläche; ab dem nächsten Abruf fließt Solcast in die Prognose ein.",
                     "密钥有效。请选择要使用的屋顶；从下一次请求起，Solcast 将纳入预测。",
                     "キーは有効です。使用する屋根を選んでください。次回の取得から Solcast が予測に加わります。")
EXPERT_PW_TITLE = ("Expert mode password", "Passwort für den Expertenmodus", "专家模式密码", "エキスパートモードのパスワード")
EXPERT_PW_DESC = ("Expert settings concern only the device (battery wake-up, restart, clearing the fault history). They can be changed only in the expert dashboard after entering this password (unlocked for 15 minutes). At least 8 characters. Only a salted hash is stored. The password stays stored when expert mode is switched off; it can be changed later only with the current one.",
                  "Experteneinstellungen betreffen nur das Gerät (Batterie aus dem Ruhezustand wecken, Neustart, Fehlerhistorie löschen). Sie lassen sich nur im Experten-Dashboard ändern, nachdem dieses Passwort eingegeben wurde (15 Minuten entsperrt). Mindestens 8 Zeichen. Gespeichert wird nur ein gesalzener Hash. Das Passwort bleibt gespeichert, auch wenn der Expertenmodus ausgeschaltet wird; ändern lässt es sich später nur mit dem bisherigen.",
                  "专家设置只涉及设备本身（唤醒电池、重启、清除故障历史）。只有在专家仪表板中输入此密码后才能更改（解锁 15 分钟）。至少 8 个字符。只保存加盐哈希值。关闭专家模式后密码仍会保留；以后只能凭当前密码更改。",
                  "エキスパート設定は機器だけに関わります（蓄電池の起動、再起動、故障履歴の消去）。このパスワードをエキスパートダッシュボードで入力した後にのみ変更できます（15 分間ロック解除）。8 文字以上。保存されるのはソルト付きハッシュのみです。エキスパートモードをオフにしてもパスワードは保持され、後から変更するには現在のパスワードが必要です。")
EXPERT_PW_CHANGE_TITLE = ("Change expert password", "Expertenpasswort ändern", "更改专家密码", "エキスパートパスワードの変更")
EXPERT_PW_CHANGE_DESC = ("Enter the current password, then the new one twice. Forgotten the password? Remove the integration and set it up again.",
                         "Erst das bisherige Passwort, dann das neue zweimal eingeben. Passwort vergessen? Integration entfernen und neu einrichten.",
                         "先输入当前密码，再输入两次新密码。忘记密码？请删除本集成并重新设置。",
                         "現在のパスワードを入力し、次に新しいパスワードを 2 回入力します。パスワードを忘れた場合は、統合を削除して設定し直してください。")
EXPERT_PW_FIELDS = {
    "expert_password": ("Password", "Passwort", "密码", "パスワード"),
    "expert_password_repeat": ("Repeat password", "Passwort wiederholen", "再次输入密码", "パスワード（確認）"),
}
EXPERT_PW_CHANGE_FIELDS = {
    "expert_password_current": ("Current password", "Bisheriges Passwort", "当前密码", "現在のパスワード"),
    "expert_password": ("New password", "Neues Passwort", "新密码", "新しいパスワード"),
    "expert_password_repeat": ("Repeat new password", "Neues Passwort wiederholen", "再次输入新密码", "新しいパスワード（確認）"),
}
FLOW_ERRORS = {
    "expert_wrong_current": ("The current password is wrong.", "Das bisherige Passwort ist falsch.", "当前密码错误。", "現在のパスワードが違います。"),
    "expert_blocked_flow": ("Too many wrong attempts – please wait 15 minutes.", "Zu viele Fehlversuche – bitte 15 Minuten warten.", "错误次数过多——请等待 15 分钟。", "誤りが多すぎます――15 分お待ちください。"),
    "expert_password_short": ("The password needs at least 8 characters.", "Das Passwort braucht mindestens 8 Zeichen.", "密码至少需要 8 个字符。", "パスワードは 8 文字以上必要です。"),
    "expert_password_mismatch": ("The two passwords differ.", "Die beiden Passwörter stimmen nicht überein.", "两次输入的密码不一致。", "2 つのパスワードが一致しません。"),
    "no_source": ("Switch on at least one source (or add Solcast first).", "Mindestens eine Quelle einschalten (oder zuerst Solcast hinzufügen).", "请至少开启一个数据源（或先添加 Solcast）。", "少なくとも 1 つのソースをオンにしてください（または先に Solcast を追加）。"),
    "solcast_auth": ("Solcast rejected the API key.", "Solcast hat den API-Schlüssel abgelehnt.", "Solcast 拒绝了该 API 密钥。", "Solcast が API キーを拒否しました。"),
    "solcast_connect": ("Solcast could not be reached – try again later.", "Solcast nicht erreichbar – später erneut versuchen.", "无法连接 Solcast——请稍后重试。", "Solcast に接続できません。後でもう一度お試しください。"),
    "solcast_no_sites": ("The account has no rooftop yet – add it in the Solcast toolkit first.", "Das Konto hat noch keine Dachfläche – zuerst im Solcast-Toolkit anlegen.", "该账户尚无屋顶——请先在 Solcast 工具中添加。", "アカウントに屋根がまだありません。先に Solcast ツールキットで登録してください。"),
}

# ---------------------------------------------------------------- action set_forecast
SERVICE = {
    "name": ("Set forecast", "Prognose übergeben", "设置预测", "予測を設定"),
    "description": (
        "Outer control loop: PV forecast and dark-doldrums probability as time series (default 15 min, up to two days).",
        "Äußerer Regelkreis: PV-Prognose und Dunkelflaute-Wahrscheinlichkeit als Zeitreihe (Standard 15 min, bis zwei Tage).",
        "外部控制回路：光伏预测和无风无光概率的时间序列（默认 15 分钟，最多两天）。",
        "外側の制御ループ：太陽光予測と暗い凪の確率を時系列で渡します（既定 15 分、最大 2 日）。",
    ),
}
SERVICE_REBUILD = {
    "name": ("Rebuild dashboard", "Dashboard neu aufbauen", "重建仪表板", "ダッシュボードを再構築"),
    "description": ("Sets the dashboard \"PV system\" back to the layout of this version. Changes made by hand are lost. Administrators only.",
                    "Setzt das Dashboard „PV-Anlage“ auf das Layout dieser Version zurück. Eigene Änderungen gehen verloren. Nur für Administratoren.",
                    "将“光伏系统”仪表板恢复为此版本的布局。手动所做的更改将丢失。仅限管理员。",
                    "ダッシュボード「太陽光システム」をこのバージョンのレイアウトに戻します。手動の変更は失われます。管理者のみ。"),
}
SERVICE_FIELDS = {
    "config_entry_id": (("System", "Anlage", "系统", "システム"),
                        ("Optional; without it the forecast applies to all systems.", "Optional; ohne Angabe gilt die Prognose für alle Anlagen.",
                         "可选；不填写时预测适用于所有系统。", "任意。省略するとすべてのシステムに適用されます。")),
    "start": (("Start", "Beginn", "开始", "開始"),
              ("Start of the first interval, ISO 8601 with time zone.", "Beginn des ersten Intervalls, ISO 8601 mit Zeitzone.",
               "第一个时段的开始时间，ISO 8601 格式并含时区。", "最初の区間の開始時刻（ISO 8601、タイムゾーン付き）。")),
    "step_minutes": (("Interval", "Intervall", "时段", "区間"),
                     ("Interval length in minutes (default 15).", "Länge eines Intervalls in Minuten (Standard 15).",
                      "每个时段的长度（分钟，默认 15）。", "区間の長さ（分、既定 15）。")),
    "pv_kw": (("PV power", "PV-Leistung", "光伏功率", "太陽光出力"),
              ("List of mean PV power per interval in kW.", "Liste der mittleren PV-Leistung je Intervall in kW.",
               "每个时段的平均光伏功率列表（kW）。", "区間ごとの平均太陽光出力のリスト（kW）。")),
    "dunkelflaute": (("Dark doldrums", "Dunkelflaute", "无风无光", "暗い凪"),
                     ("List of probabilities per interval, 0 to 1.", "Liste der Wahrscheinlichkeiten je Intervall, 0 bis 1.",
                      "每个时段的概率列表，0 到 1。", "区間ごとの確率のリスト（0〜1）。")),
    "source": (("Source", "Quelle", "来源", "ソース"),
               ("Name of the forecast model.", "Name des Prognosemodells.", "预测模型的名称。", "予測モデルの名前。")),
}

# ---------------------------------------------------------------- repair issues
ISSUE_LEGACY = (
    ("Old mode texts in your configuration",
     "Alte Modus-Texte in der Konfiguration",
     "配置中仍在使用旧的模式文本",
     "設定に古いモードの文字列が残っています"),
    ("Since 1.9.0b4 the mode selects ({entities}) use the values `off`, `limit` and `auto` instead of \"Aus\", \"Preisgrenze\" and \"Automatisch\". They are found together in: {files}. Replace the old texts there; this message disappears after the next restart.",
     "Seit 1.9.0b4 nutzen die Modus-Auswahlen ({entities}) die Werte `off`, `limit` und `auto` statt „Aus“, „Preisgrenze“ und „Automatisch“. Beides kommt zusammen vor in: {files}. Bitte die alten Texte dort ersetzen; der Hinweis verschwindet nach dem nächsten Neustart.",
     "自 1.9.0b4 起，模式选择（{entities}）使用 `off`、`limit` 和 `auto`，不再使用 “Aus”“Preisgrenze”“Automatisch”。以下文件中同时出现了两者：{files}。请在其中替换旧文本；下次重启后此提示会消失。",
     "1.9.0b4 以降、モード選択（{entities}）は「Aus」「Preisgrenze」「Automatisch」の代わりに `off`、`limit`、`auto` を使います。次のファイルで両方が見つかりました：{files}。古い文字列を置き換えてください。次回の再起動後にこのメッセージは消えます。"),
)

# ---------------------------------------------------------------- entity names
# Main sensors of the original integration (translation key = description key).
SENSORS = {
    "devicetype": ("Device type", "Gerätetyp", "设备类型", "デバイスタイプ"),
    "subtype": ("Subtype", "Untertyp", "子类型", "サブタイプ"),
    "commver": ("Comms protocol version", "Version Kommunikationsprotokoll", "通信协议版本", "通信プロトコルのバージョン"),
    "serialnumber": ("Serial number", "Seriennummer", "序列号", "シリアル番号"),
    "productcode": ("Product code", "Produktcode", "产品代码", "製品コード"),
    "dv": ("Display software version", "Softwareversion Display", "显示板软件版本", "ディスプレイのソフトウェアバージョン"),
    "mcv": ("Master control software version", "Softwareversion Hauptsteuerung", "主控软件版本", "メイン制御のソフトウェアバージョン"),
    "scv": ("Slave control software version", "Softwareversion Nebensteuerung", "从控软件版本", "サブ制御のソフトウェアバージョン"),
    "disphwversion": ("Display board hardware version", "Hardwareversion Displayplatine", "显示板硬件版本", "ディスプレイ基板のハードウェアバージョン"),
    "ctrlhwversion": ("Control board hardware version", "Hardwareversion Steuerplatine", "控制板硬件版本", "制御基板のハードウェアバージョン"),
    "powerhwversion": ("Power board hardware version", "Hardwareversion Leistungsplatine", "功率板硬件版本", "電源基板のハードウェアバージョン"),
    "batteryvoltage": ("Battery voltage", "Batteriespannung", "电池电压", "蓄電池の電圧"),
    "batterycurrent": ("Battery current", "Batteriestrom", "电池电流", "蓄電池の電流"),
    "batterypower": ("Battery power", "Batterieleistung", "电池功率", "蓄電池の電力"),
    "batterytemperature": ("Battery temperature", "Batterietemperatur", "电池温度", "蓄電池の温度"),
    "batterypercent": ("Battery state of charge", "Batterie-Ladezustand", "电池荷电状态", "蓄電池の充電率"),
    "battery_module_count": ("Battery module count", "Anzahl Batteriemodule", "电池模块数量", "蓄電池モジュール数"),
    "battery_capacity_ah": ("Battery capacity (Ah)", "Batteriekapazität (Ah)", "电池容量（Ah）", "蓄電池の容量（Ah）"),
    "battery_available_capacity": ("Battery available capacity", "Verfügbare Batteriekapazität", "电池可用容量", "蓄電池の利用可能容量"),
    "battery_online_mask": ("Battery online mask", "Batterie-Onlinemaske", "电池在线掩码", "蓄電池オンラインマスク"),
    "battery_1_soc": ("Battery stack state of charge", "Batteriestapel Ladezustand", "电池堆荷电状态", "蓄電池スタックの充電率"),
    "battery_1_soh": ("Battery stack state of health", "Batteriestapel Gesundheitszustand", "电池堆健康状态", "蓄電池スタックの健全度"),
    "battery_1_voltage": ("Battery stack voltage", "Batteriestapel Spannung", "电池堆电压", "蓄電池スタックの電圧"),
    "battery_1_current": ("Battery stack current", "Batteriestapel Strom", "电池堆电流", "蓄電池スタックの電流"),
    "battery_1_temperature": ("Battery stack temperature", "Batteriestapel Temperatur", "电池堆温度", "蓄電池スタックの温度"),
    "battery_1_cycles": ("Battery stack cycles", "Batteriestapel Zyklen", "电池堆循环次数", "蓄電池スタックのサイクル数"),
    "pv1volt": ("PV1 voltage", "PV1 Spannung", "PV1 电压", "PV1 電圧"),
    "pv1curr": ("PV1 current", "PV1 Strom", "PV1 电流", "PV1 電流"),
    "pv1power": ("PV1 power", "PV1 Leistung", "PV1 功率", "PV1 出力"),
    "pv2volt": ("PV2 voltage", "PV2 Spannung", "PV2 电压", "PV2 電圧"),
    "pv2curr": ("PV2 current", "PV2 Strom", "PV2 电流", "PV2 電流"),
    "pv2power": ("PV2 power", "PV2 Leistung", "PV2 功率", "PV2 出力"),
    "totalpvpower": ("Total PV power", "PV-Gesamtleistung", "光伏总功率", "太陽光の合計出力"),
    "gridpower": ("Grid power", "Netzleistung", "电网功率", "系統電力"),
    "dailypvgeneration": ("PV generation today", "PV-Erzeugung heute", "今日光伏发电量", "本日の太陽光発電量"),
    "monthpvgeneration": ("PV generation this month", "PV-Erzeugung Monat", "本月光伏发电量", "今月の太陽光発電量"),
    "yearpvgeneration": ("PV generation this year", "PV-Erzeugung Jahr", "今年光伏发电量", "今年の太陽光発電量"),
    "totalpvgeneration": ("PV generation total", "PV-Erzeugung gesamt", "光伏累计发电量", "太陽光の累計発電量"),
    "dailychargebattery": ("Battery charge today", "Batterieladung heute", "今日电池充电量", "本日の蓄電池充電量"),
    "monthchargebattery": ("Battery charge this month", "Batterieladung Monat", "本月电池充电量", "今月の蓄電池充電量"),
    "yearchargebattery": ("Battery charge this year", "Batterieladung Jahr", "今年电池充电量", "今年の蓄電池充電量"),
    "totalchargebattery": ("Battery charge total", "Batterieladung gesamt", "电池累计充电量", "蓄電池の累計充電量"),
    "dailydischargebattery": ("Battery discharge today", "Batterieentladung heute", "今日电池放电量", "本日の蓄電池放電量"),
    "monthdischargebattery": ("Battery discharge this month", "Batterieentladung Monat", "本月电池放电量", "今月の蓄電池放電量"),
    "yeardischargebattery": ("Battery discharge this year", "Batterieentladung Jahr", "今年电池放电量", "今年の蓄電池放電量"),
    "totaldischargebattery": ("Battery discharge total", "Batterieentladung gesamt", "电池累计放电量", "蓄電池の累計放電量"),
    "pvflowtext": ("PV flow text", "PV-Fluss Text", "光伏流向文本", "太陽光フローのテキスト"),
    "pvflow": ("PV flow", "PV-Fluss", "光伏流向", "太陽光フロー"),
    "batteryflowtext": ("Battery flow text", "Batteriefluss Text", "电池流向文本", "蓄電池フローのテキスト"),
    "batteryflow": ("Battery flow", "Batteriefluss", "电池流向", "蓄電池フロー"),
    "gridflowtext": ("Grid flow text", "Netzfluss Text", "电网流向文本", "系統フローのテキスト"),
    "gridflow": ("Grid flow", "Netzfluss", "电网流向", "系統フロー"),
    "devicestatus": ("Device status", "Gerätestatus", "设备状态", "デバイスの状態"),
    "devicestatus_raw": ("Device status raw", "Gerätestatus Rohwert", "设备状态原始值", "デバイスの状態（生値）"),
    "deviceerror": ("Device error", "Gerätefehler", "设备故障", "デバイスのエラー"),
    "grid_voltage_l1": ("Grid voltage L1", "Netzspannung L1", "电网电压 L1", "系統電圧 L1"),
    "grid_voltage_l2": ("Grid voltage L2", "Netzspannung L2", "电网电压 L2", "系統電圧 L2"),
    "grid_voltage_l3": ("Grid voltage L3", "Netzspannung L3", "电网电压 L3", "系統電圧 L3"),
    "grid_frequency": ("Grid frequency", "Netzfrequenz", "电网频率", "系統周波数"),
    "dailygridimportenergy": ("Grid import today", "Netzbezug heute", "今日购电量", "本日の買電量"),
    "monthgridimportenergy": ("Grid import this month", "Netzbezug Monat", "本月购电量", "今月の買電量"),
    "yeargridimportenergy": ("Grid import this year", "Netzbezug Jahr", "今年购电量", "今年の買電量"),
    "totalgridimportenergy": ("Grid import total", "Netzbezug gesamt", "累计购电量", "累計買電量"),
    "dailygridexportenergy": ("Grid feed-in today", "Netzeinspeisung heute", "今日馈网电量", "本日の売電量"),
    "monthgridexportenergy": ("Grid feed-in this month", "Netzeinspeisung Monat", "本月馈网电量", "今月の売電量"),
    "yeargridexportenergy": ("Grid feed-in this year", "Netzeinspeisung Jahr", "今年馈网电量", "今年の売電量"),
    "totalgridexportenergy": ("Grid feed-in total", "Netzeinspeisung gesamt", "累计馈网电量", "累計売電量"),
    # Feature sensors.
    "battery_health": ("Battery health", "Batteriezustand", "电池健康", "蓄電池の健全性"),
    "gridcharge_plan": ("Grid charging plan", "Netzladen Plan", "电网充电计划", "系統充電の計画"),
    "price_forecast": ("Price forecast", "Preisprognose", "电价预测", "電気料金の予測"),
    "forecast_pv": ("PV forecast 24 h", "PV-Prognose 24 h", "光伏预测 24 小时", "太陽光予測 24 時間"),
    "forecast_dunkelflaute": ("Dark-doldrums probability", "Dunkelflaute-Wahrscheinlichkeit", "无风无光概率", "暗い凪の確率"),
    "balance_model": ("Daily balance", "Tagesbilanz", "日能量平衡", "1 日の電力収支"),
    "balance_night": ("Night need", "Nachtbedarf", "夜间需求", "夜間の必要量"),
    "balance_surplus": ("Solar surplus", "Solarüberschuss", "光伏余电", "太陽光の余剰"),
    "shift_status": ("Solar charge shifting", "Solarverschiebung", "光伏充电延后", "太陽光充電シフト"),
    "activity": ("Activity log", "Aktivitätsprotokoll", "运行记录", "動作ログ"),
    "signal_archive": ("Signal archive", "Signalarchiv", "信号存档", "信号アーカイブ"),
    "flow_pv": ("PV power (overview)", "PV-Leistung (Übersicht)", "光伏功率（总览）", "太陽光発電電力（概要）"),
    "flow_battery": ("Battery power (+ charge / − discharge)", "Batterieleistung (+ Laden / − Entladen)",
                     "电池功率（+ 充电 / − 放电）", "蓄電池電力（+ 充電 / − 放電）"),
    "flow_grid": ("Grid power (+ import / − export)", "Netzleistung (+ Bezug / − Einspeisung)",
                  "电网功率（+ 取电 / − 馈网）", "系統電力（+ 買電 / − 売電）"),
    "flow_house": ("House consumption", "Hausverbrauch", "家庭用电", "家庭の消費電力"),
    "solar_forecast": ("Solar forecast 24 h", "Solarprognose 24 h", "自有光伏预测 24 小时", "独自の太陽光予測 24 時間"),
    "solar_kwp": ("Effective peak power", "Wirksame Spitzenleistung", "有效峰值功率", "実効ピーク出力"),
    "shadow_grid_share": ("Battery grid share (shadow balance)", "Netzanteil im Speicher (Schattenbilanz)", "电池中电网电量占比（影子平衡）", "蓄電池の系統電力比率（シャドー収支）"),
    "shadow_grid_to_bat": ("Battery charged from the grid (shadow balance)", "Speicher aus dem Netz geladen (Schattenbilanz)", "电池电网充电量（影子平衡）", "系統から蓄電池へ充電（シャドー収支）"),
    "shadow_pv_to_bat": ("Battery charged from PV (shadow balance)", "Speicher aus PV geladen (Schattenbilanz)", "电池光伏充电量（影子平衡）", "太陽光から蓄電池へ充電（シャドー収支）"),
    "shadow_bat_to_house_grid": ("House supplied with stored grid energy (shadow balance)", "Haus aus gespeichertem Netzstrom versorgt (Schattenbilanz)", "由储存的电网电量供给家庭（影子平衡）", "蓄えた系統電力で家庭へ供給（シャドー収支）"),
    "shadow_bat_to_house_pv": ("House supplied with stored PV energy (shadow balance)", "Haus aus gespeichertem PV-Strom versorgt (Schattenbilanz)", "由储存的光伏电量供给家庭（影子平衡）", "蓄えた太陽光電力で家庭へ供給（シャドー収支）"),
    "shadow_bat_to_grid_tol": ("Battery to grid within tolerance (shadow balance)", "Speicher ins Netz innerhalb der Toleranz (Schattenbilanz)", "容差范围内的电池馈网量（影子平衡）", "許容範囲内の蓄電池から系統へ（シャドー収支）"),
    "shadow_pv_to_grid": ("PV fed into the grid (shadow balance)", "PV ins Netz eingespeist (Schattenbilanz)", "光伏馈网量（影子平衡）", "太陽光から系統へ売電（シャドー収支）"),
    "shadow_bat_to_grid": ("Battery fed into the grid (shadow balance)", "Speicher ins Netz eingespeist (Schattenbilanz)", "电池馈网量（影子平衡）", "蓄電池から系統へ放電（シャドー収支）"),
    "inverter_clock_offset": ("Inverter clock offset", "Uhrzeitabweichung Wechselrichter", "逆变器时钟偏差", "インバーターの時計のずれ"),
    "backup_reserve": ("Backup reserve", "Backup-Reserve", "备用电量", "バックアップ残量"),
    "backup_energy": ("Backup energy available", "Verfügbare Notstromenergie", "可用备用电能", "利用可能な非常用電力量"),
}
# Translated states of text sensors.
SENSOR_STATES = {
    "battery_health": {
        "ok": ("OK", "OK", "正常", "正常"),
        "warning": ("Warning", "Warnung", "警告", "警告"),
        "fault": ("Fault", "Störung", "故障", "故障"),
    },
    "gridcharge_plan": {
        "off": ("Off", "Aus", "关闭", "オフ"),
        "no_prices": ("No prices", "Keine Preise", "无电价", "価格なし"),
        "no_data": ("No data", "Keine Daten", "无数据", "データなし"),
        "full": ("Target reached", "Ziel erreicht", "已达目标", "目標達成"),
        "waiting": ("Waiting for cheap prices", "Wartet auf günstige Preise", "等待低价", "安い価格を待機中"),
        "enough": ("Battery lasts", "Speicher reicht", "电量充足", "蓄電池で足りる"),
        "planned": ("Planned", "Geplant", "已计划", "計画済み"),
        "charging": ("Charging from grid", "Lädt aus dem Netz", "正在电网充电", "系統から充電中"),
        "holding": ("Holding the charge", "Hält die Ladung", "保持电量", "充電量を保持中"),
    },
    "balance_model": {
        "surplus": ("Surplus", "Überschuss", "盈余", "余剰"),
        "tight": ("Tight", "Knapp", "紧张", "ぎりぎり"),
        "deficit": ("Deficit", "Defizit", "不足", "不足"),
        "dark": ("Dark doldrums", "Dunkelflaute", "无风无光", "暗い凪"),
        "learning": ("Learning", "Lernt noch", "学习中", "学習中"),
    },
    "shift_status": {
        "off": ("Off", "Aus", "关闭", "オフ"),
        "no_data": ("No data", "Keine Daten", "无数据", "データなし"),
        "waiting_pv": ("Waiting for PV", "Wartet auf PV", "等待光伏", "太陽光を待機中"),
        "not_today": ("Not today", "Heute nicht", "今天不延后", "本日はなし"),
        "braking": ("Braking", "Bremst", "限功率中", "抑制中"),
        "released": ("Released", "Freigegeben", "已放开", "解除済み"),
        "done": ("Done for today", "Für heute fertig", "今日已结束", "本日は終了"),
    },
}
BINARY_SENSORS = {
    "island_mode": ("Island mode", "Inselbetrieb", "离网模式", "自立運転"),
    "grid_mode": ("Grid mode", "Netzbetrieb", "并网模式", "系統連系運転"),
    "backup_reserve_mismatch": ("Backup reserve not confirmed", "Backup-Reserve nicht bestätigt", "备用电量未确认", "バックアップ残量が未確認"),
}
SWITCHES = {
    "gridcharge_active": ("Grid charging control", "Netzladen Steuerung", "电网充电控制", "系統充電の制御"),
    "shift_active": ("Solar shift control", "Solarverschiebung Steuerung", "光伏充电延后控制", "太陽光充電シフトの制御"),
    "gridcharge_predictive": ("Grid charging predictive", "Netzladen vorausschauend", "电网充电预测模式", "系統充電の予測モード"),
    "gridcharge_reserve_charge": ("Grid charging fill reserve", "Netzladen Reserve füllen", "电网充电补足备用电量", "系統充電で予備容量を充電"),
    "gridcharge_hold": ("Grid charging hold in cheap hours", "Netzladen Halten in Billigphasen", "低价时段保持电量", "安い時間帯に充電量を保持"),
    "gridcharge_target_auto": ("Grid charging target automatic", "Netzladen Ziel-Ladezustand automatisch", "电网充电目标自动", "系統充電の目標を自動設定"),
    "backup_mode_active": ("Backup mode", "Backup-Modus", "备用模式", "バックアップモード"),
    "backup_reserve_auto": ("Backup reserve automatic", "Backup-Reserve automatisch", "备用电量自动", "バックアップ残量の自動設定"),
    "gridcharge_adapt_caution": ("Grid charging learn caution", "Netzladen Vorsicht lernen", "电网充电学习谨慎度", "系統充電の慎重さを学習"),
    "gridcharge_shape_power": ("Grid charging adapt power", "Netzladen Leistung anpassen", "电网充电调整功率", "系統充電の出力を調整"),
    "price_forecast_internet": ("Price forecast from the internet", "Preisprognose aus dem Internet", "从互联网获取电价预测", "インターネットから料金予測"),
    "price_forecast_plan": ("Use price forecast in the plan", "Preisprognose im Plan nutzen", "在计划中使用电价预测", "計画に料金予測を使用"),
}
OFF = ("Off", "Aus", "关闭", "オフ")
AUTO = ("Automatic", "Automatisch", "自动", "自動")
SELECTS = {
    "gridcharge_mode": (("Grid charging mode", "Netzladen Modus", "电网充电模式", "系統充電モード"),
                        {"off": OFF, "limit": ("Price limit", "Preisgrenze", "价格上限", "価格上限"), "auto": AUTO}),
    "shift_mode": (("Solar shift mode", "Solarverschiebung Modus", "光伏充电延后模式", "太陽光充電シフトのモード"),
                   {"off": OFF, "auto": AUTO}),
}
NUMBERS = {
    "gridcharge_price_limit": ("Grid charging price limit", "Netzladen Preisgrenze", "电网充电价格上限", "系統充電の価格上限"),
    "gridcharge_target_soc": ("Grid charging target state of charge", "Netzladen Ziel-Ladezustand", "电网充电目标荷电状态", "系統充電の目標充電率"),
    "gridcharge_charge_kw": ("Grid charging power maximum", "Netzladen Ladeleistung höchstens", "电网充电最大功率", "系統充電の最大電力"),
    "gridcharge_min_spread": ("Grid charging minimum spread", "Netzladen Mindestabstand", "电网充电最小价差", "系統充電の最小価格差"),
    "gridcharge_efficiency": ("Grid charging efficiency", "Netzladen Wirkungsgrad", "电网充电效率", "系統充電の効率"),
    "gridcharge_pv_credit": ("Grid charging PV credit", "Netzladen PV-Anrechnung", "电网充电光伏抵扣", "系統充電の太陽光見込み"),
    "gridcharge_price_offset": ("Grid charging price surcharge", "Netzladen Preiszuschlag", "电网充电价格附加", "系統充電の価格加算"),
    "gridcharge_pred_margin": ("Grid charging consumption margin", "Netzladen Verbrauchszuschlag", "电网充电用电余量", "系統充電の消費マージン"),
    "gridcharge_reserve_hours": ("Grid charging reserve reached within", "Netzladen Reserve erreichen in", "电网充电达到备用电量时限", "予備容量に達するまでの時間"),
    "gridcharge_reserve_max_price": ("Grid charging reserve price cap", "Netzladen Höchstpreis Reserve", "电网充电备用电量价格上限", "予備容量充電の上限価格"),
    "gridcharge_feedin_price": ("Grid charging feed-in tariff", "Netzladen Einspeisevergütung", "电网充电上网电价", "系統充電の売電単価"),
    "shift_brake_kw": ("Solar shift brake power", "Solarverschiebung Bremsleistung", "光伏充电延后限制功率", "太陽光充電シフトの抑制電力"),
    "shift_latest_release": ("Solar shift latest release", "Solarverschiebung späteste Freigabe", "光伏充电延后最晚放开时间", "太陽光充電シフトの最終解除時刻"),
    "shift_export_limit_pct": ("Solar shift feed-in limit", "Solarverschiebung Einspeisegrenze", "光伏充电延后馈网上限", "太陽光充電シフトの売電上限"),
    "dunkelflaute_threshold": ("Dark-doldrums threshold", "Dunkelflaute-Schwelle", "无风无光阈值", "暗い凪のしきい値"),
    "backup_mode_soc": ("Backup mode reserve", "Reserve im Backup-Modus", "备用模式备用电量", "バックアップモードの予備容量"),
    "min_soc_ongrid": ("Minimum charge on the grid", "Mindestfüllstand netzgekoppelt", "并网最低电量", "系統連系時の最低残量"),
    "min_soc_offgrid": ("Minimum charge off-grid", "Mindestfüllstand Inselbetrieb", "离网最低电量", "自立運転時の最低残量"),
    "backup_reserve_manual_soc": ("Backup reserve manual", "Backup-Reserve manuell", "手动备用电量", "バックアップ残量（手動）"),
}
BUTTONS = {
    "clear_current_fault": ("Clear current fault", "Aktuellen Fehler quittieren", "清除当前故障", "現在のエラーを解除"),
    "clear_fault_history": ("Clear fault history", "Fehlerspeicher löschen", "清除故障记录", "エラー履歴を消去"),
    "sync_time": ("Sync inverter time", "Uhrzeit synchronisieren", "同步时间", "時刻を同期"),
    "restart": ("Restart inverter", "Wechselrichter neu starten", "重启逆变器", "インバーターを再起動"),
    "read_time": ("Read inverter time", "Uhrzeit abrufen", "读取时间", "時刻を読み取る"),
    "balance_relearn": ("Re-learn daily balance", "Tagesbilanz neu anlernen", "重新学习日能量平衡", "1 日の電力収支を再学習"),
    "shift_reset": ("Reset solar shift learning", "Solarverschiebung Lernstand zurücksetzen", "重置光伏充电延后学习", "太陽光充電シフトの学習をリセット"),
}
# Operation-tier register controls (number, select and time platforms).  The
# slot entities share one text with a {slot} placeholder.
CONTROLS = {
    "charge_slot_enable": ("Charge slots enable mask", "Ladefenster Freigabemaske", "充电时段启用掩码", "充電時間帯の有効化マスク"),
    "discharge_slot_enable": ("Discharge slots enable mask", "Entladefenster Freigabemaske", "放电时段启用掩码", "放電時間帯の有効化マスク"),
    "charge_slot_start": ("Charge slot {slot} start", "Ladefenster {slot} Beginn", "充电时段 {slot} 开始", "充電時間帯 {slot} 開始"),
    "charge_slot_end": ("Charge slot {slot} end", "Ladefenster {slot} Ende", "充电时段 {slot} 结束", "充電時間帯 {slot} 終了"),
    "charge_slot_days": ("Charge slot {slot} weekdays", "Ladefenster {slot} Wochentage", "充电时段 {slot} 星期", "充電時間帯 {slot} 曜日"),
    "charge_slot_power": ("Charge slot {slot} power", "Ladefenster {slot} Leistung", "充电时段 {slot} 功率", "充電時間帯 {slot} 電力"),
    "discharge_slot_start": ("Discharge slot {slot} start", "Entladefenster {slot} Beginn", "放电时段 {slot} 开始", "放電時間帯 {slot} 開始"),
    "discharge_slot_end": ("Discharge slot {slot} end", "Entladefenster {slot} Ende", "放电时段 {slot} 结束", "放電時間帯 {slot} 終了"),
    "discharge_slot_days": ("Discharge slot {slot} weekdays", "Entladefenster {slot} Wochentage", "放电时段 {slot} 星期", "放電時間帯 {slot} 曜日"),
    "discharge_slot_power": ("Discharge slot {slot} power", "Entladefenster {slot} Leistung", "放电时段 {slot} 功率", "放電時間帯 {slot} 電力"),
    "buzzer": ("Buzzer", "Summer", "蜂鸣器", "ブザー"),
    "passive_grid_charge_power": ("Passive grid charge power", "Passiv Netzbezugsleistung", "被动电网取电功率", "パッシブ系統受電電力"),
    "passive_bat_charge_power": ("Passive battery charge power", "Passiv Batterieladeleistung", "被动电池充电功率", "パッシブ蓄電池充電電力"),
    "ongrid_discharge_depth": ("On-grid discharge limit", "Entladegrenze netzparallel", "并网放电下限", "系統連系時の放電下限"),
    "offgrid_discharge_depth": ("Off-grid discharge limit", "Entladegrenze Inselbetrieb", "离网放电下限", "自立運転時の放電下限"),
    "charge_upper_limit": ("Charge upper limit", "Ladegrenze", "充电上限", "充電上限"),
    "app_mode": ("App mode", "Betriebsart", "运行模式", "運転モード"),
    "bat_charge_power_limit": ("Battery charge power limit", "Batterie-Ladeleistungsgrenze", "电池充电功率上限", "蓄電池の充電電力上限"),
    "bat_discharge_power_limit": ("Battery discharge power limit", "Batterie-Entladeleistungsgrenze", "电池放电功率上限", "蓄電池の放電電力上限"),
    "grid_max_charge_power": ("Grid max import power", "Max. Netzbezugsleistung", "电网最大取电功率", "系統の最大受電電力"),
    "backup_reserve_soc": ("Backup reserve state of charge", "Backup-Reserve Ladezustand", "备用电量 SOC", "バックアップ残量の設定"),
    "tou_outside_mode": ("Mode outside time slots", "Betrieb außerhalb der Zeitfenster", "时段外运行方式", "時間帯外の運転"),
    "led_mode": ("LED ring", "LED-Ring", "LED 灯环", "LED リング"),
    "forced_charge_power": ("Forced charge power", "Zwangsladeleistung", "强制充电功率", "強制充電電力"),
}


def catalogue(lang: str) -> dict[str, str]:
    """English → translation for one of EXTRA_LANGS."""
    return json.loads((LANG_DIR / f"{lang}.json").read_text(encoding="utf-8"))


def picker(lang: str):
    """Function that returns the text of one table entry in ``lang``."""
    if lang in LANGS:
        index = LANGS.index(lang)
        return lambda entry: entry[index]
    cat = catalogue(lang)
    return lambda entry: cat.get(entry[0], entry[0])


def build(lang_code: str) -> dict:
    """Return the full translation dict for one language."""
    pick = picker(lang_code)
    data = {key: pick(v) for key, v in FIELDS.items()}
    out: dict = {
        # Setup dialog and options dialog share the field texts.
        "config": {
            "step": {"user": {"title": pick(TITLE), "data": data},
                     "expert_password": {"title": pick(EXPERT_PW_TITLE), "description": pick(EXPERT_PW_DESC),
                                         "data": {k: pick(v) for k, v in EXPERT_PW_FIELDS.items()}}},
            "error": {"already_configured": pick(ALREADY), "invalid_host": pick(INVALID_HOST),
                      "expert_password_short": pick(FLOW_ERRORS["expert_password_short"]),
                      "expert_password_mismatch": pick(FLOW_ERRORS["expert_password_mismatch"])},
            "abort": {"already_configured": pick(ALREADY)},
        },
        "options": {
            "step": {
                "init": {"title": pick(TITLE), "description": pick(MENU_DESC),
                         "menu_options": {k: pick(v) for k, v in MENU.items()}},
                "general": {"title": pick(MENU["general"]), "description": pick(OPTIONS_DESC), "data": data},
                "expert_password": {"title": pick(EXPERT_PW_TITLE), "description": pick(EXPERT_PW_DESC),
                                    "data": {k: pick(v) for k, v in EXPERT_PW_FIELDS.items()}},
                "expert_password_change": {"title": pick(EXPERT_PW_CHANGE_TITLE), "description": pick(EXPERT_PW_CHANGE_DESC),
                                           "data": {k: pick(v) for k, v in EXPERT_PW_CHANGE_FIELDS.items()}},
                "solar": {"title": pick(SOLAR_TITLE), "description": pick(SOLAR_DESC),
                          "data": {k: pick(v) for k, v in SOLAR_FIELDS.items()}},
                "solcast": {"title": pick(SOLCAST_TITLE), "description": pick(SOLCAST_DESC),
                            "data": {"solcast_api_key": pick(("API key", "API-Schlüssel", "API 密钥", "API キー")),
                                     "solcast_remove": pick(("Remove Solcast", "Solcast entfernen", "移除 Solcast", "Solcast を削除"))}},
                "solcast_site": {"title": pick(SOLCAST_SITE_TITLE), "description": pick(SOLCAST_SITE_DESC),
                                 "data": {"solcast_site_id": pick(("Rooftop", "Dachfläche", "屋顶", "屋根"))}},
            },
            "error": {"invalid_host": pick(INVALID_HOST), **{k: pick(v) for k, v in FLOW_ERRORS.items()}},
        },
        # Entity names and states.
        "entity": {
            "sensor": {k: {"name": pick(v)} for k, v in SENSORS.items()},
            "binary_sensor": {k: {"name": pick(v)} for k, v in BINARY_SENSORS.items()},
            "switch": {k: {"name": pick(v)} for k, v in SWITCHES.items()},
            "select": {k: {"name": pick(n), "state": {s: pick(t) for s, t in states.items()}}
                       for k, (n, states) in SELECTS.items()},
            "number": {k: {"name": pick(v)} for k, v in NUMBERS.items()},
            "button": {k: {"name": pick(v)} for k, v in BUTTONS.items()},
            "time": {},
        },
        # The action of the outer control loop.
        "services": {"set_forecast": {
            "name": pick(SERVICE["name"]), "description": pick(SERVICE["description"]),
            "fields": {k: {"name": pick(n), "description": pick(d)} for k, (n, d) in SERVICE_FIELDS.items()},
        }, "rebuild_dashboard": {
            "name": pick(SERVICE_REBUILD["name"]), "description": pick(SERVICE_REBUILD["description"]),
        }, "unlock_expert": {
            "name": pick(("Unlock expert mode", "Expertenmodus entsperren", "解锁专家模式", "エキスパートモードのロック解除")),
            "description": pick(("Checks the expert password and unlocks the device settings for 15 minutes (administrators only).",
                                 "Prüft das Expertenpasswort und entsperrt die Geräteeinstellungen für 15 Minuten (nur Administratoren).",
                                 "验证专家密码并解锁设备设置 15 分钟（仅限管理员）。",
                                 "エキスパートパスワードを確認し、機器設定を 15 分間ロック解除します（管理者のみ）。")),
            "fields": {"password": {"name": pick(EXPERT_PW_FIELDS["expert_password"]), "description": pick(("Expert password", "Expertenpasswort", "专家密码", "エキスパートパスワード"))},
                       "config_entry_id": {"name": pick(("System", "Anlage", "系统", "システム")), "description": pick(("Only this system (empty = all)", "Nur diese Anlage (leer = alle)", "仅此系统（留空 = 全部）", "このシステムのみ（空 = すべて）"))}},
        }, "lock_expert": {
            "name": pick(("Lock expert mode", "Expertenmodus sperren", "锁定专家模式", "エキスパートモードをロック")),
            "description": pick(("Locks the device settings again at once.", "Sperrt die Geräteeinstellungen sofort wieder.", "立即重新锁定设备设置。", "機器設定をすぐに再ロックします。")),
            "fields": {"config_entry_id": {"name": pick(("System", "Anlage", "系统", "システム")), "description": pick(("Only this system (empty = all)", "Nur diese Anlage (leer = alle)", "仅此系统（留空 = 全部）", "このシステムのみ（空 = すべて）"))}},
        }},
    }
    # Repair issue for old mode texts (title uses the first variant of the tuple).
    out["issues"] = {"legacy_mode_options": {"title": pick(ISSUE_LEGACY[0]), "description": pick(ISSUE_LEGACY[1])}}
    # Error messages (Home Assistant shows them in the viewer's language).
    out["exceptions"] = {key: {"message": I18N.TEXTS[key].get(lang_code) or I18N.TEXTS[key]["en"]}
                         for key in I18N.EXCEPTION_KEYS}
    # States of text sensors.
    for key, states in SENSOR_STATES.items():
        out["entity"]["sensor"][key]["state"] = {s: pick(t) for s, t in states.items()}
    # Register controls exist on number, select and time; each platform gets all keys.
    for platform in ("number", "select", "time"):
        for key, value in CONTROLS.items():
            out["entity"][platform].setdefault(f"reg_{key}", {"name": pick(value)})
    return out


def write_extra() -> None:
    """Write i18n_extra.py: runtime message templates of EXTRA_LANGS keyed by text key."""
    extra = {}
    for lang in EXTRA_LANGS:
        cat = catalogue(lang)
        extra[lang] = {key: cat[entry["en"]] for key, entry in I18N.TEXTS.items()
                       if entry["en"] in cat and set(entry) <= {"en", "de", "zh-Hans", "ja", *EXTRA_LANGS}}
    body = json.dumps(extra, ensure_ascii=False, indent=1, sort_keys=True)
    (ROOT / "i18n_extra.py").write_text(
        '"""Runtime texts of further languages. Generated by tools/build_translations.py – do not edit."""\n\n'
        f"EXTRA = {body}\n", encoding="utf-8")


# Card files and their text tables (keyed by card language: de, en, zh, ja, …).
CARD_TABLES = {
    "saj-balance-card.js": ["BL_TEXT", "BL_LEARN_TEXT"],
    "saj-battery-card.js": ["TEXT"],
    "saj-clock-card.js": ["CK_TEXT"],
    "saj-signal-card.js": ["SG_TEXT"],
    "saj-grid-charge-card.js": ["GC_TEXT", "GC_LEARN_TEXT"],
    "saj-house-card.js": ["HC_TEXT"],
    "saj-overview-card.js": ["OV_TEXT"],
    "saj-shift-card.js": ["SH_TEXT", "SH_LEARN_TEXT"],
    "saj-solar-card.js": ["SO_TEXT", "SO_LEARN_TEXT"],
    "saj-wall-card.js": ["WC_TEXT"],
    "saj-expert-card.js": ["EX_TEXT"],
}


def _table_end(src: str, name: str) -> int:
    """Index of the closing brace of ``const <name> = {…}`` (strings and comments skipped)."""
    i = src.index("{", src.index(f"const {name} = {{"))
    depth, j, quote = 0, i, None
    while j < len(src):
        c = src[j]
        if quote:
            if c == "\\":
                j += 2
                continue
            if c == quote:
                quote = None
        elif c in "\"'`":
            quote = c
        elif src.startswith("//", j):
            j = src.index("\n", j)
            continue
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return j
        j += 1
    raise ValueError(name)


def write_cards() -> None:
    """Insert or refresh the generated blocks of EXTRA_LANGS in the card text tables."""
    import re
    import subprocess
    sys_path = pathlib.Path(__file__).resolve().parent
    import sys
    sys.path.insert(0, str(sys_path))
    from i18n_catalog import card_tables  # noqa: E402 - tool next to this one
    tables = card_tables()
    for file, names in CARD_TABLES.items():
        path = ROOT / "www" / file
        src = path.read_text(encoding="utf-8")
        for name in names:
            for lang in EXTRA_LANGS:
                # Drop an earlier generated block, then add a fresh one before the closing brace.
                src = re.sub(rf"\n  // {lang}:begin {name}.*?// {lang}:end {name}\n", "\n", src, flags=re.S)
                cat = catalogue(lang)
                en = tables[file][name]["en"]
                lines = [f"  // {lang}:begin {name} (generated by tools/build_translations.py)",
                         f"  {json.dumps(lang)}: {{"]
                lines += [f"    {json.dumps(k)}: {json.dumps(cat.get(v, v), ensure_ascii=False)}," for k, v in en.items()]
                lines += ["  },", f"  // {lang}:end {name}"]
                end = _table_end(src, name)
                head = src[:end].rstrip()
                if not head.endswith(","):
                    head += ","
                src = head + "\n" + "\n".join(lines) + "\n" + src[end:]
        path.write_text(src, encoding="utf-8")
        subprocess.run(["node", "--check", str(path)], check=True)


def main() -> None:
    """Write strings.json (English) and one file per language."""
    write_extra()
    for lang in (*LANGS, *EXTRA_LANGS):
        text = json.dumps(build(lang), ensure_ascii=False, indent=2) + "\n"
        (ROOT / "translations" / f"{lang}.json").write_text(text, encoding="utf-8")
        if lang == "en":
            (ROOT / "strings.json").write_text(text, encoding="utf-8")
        if lang == "zh-Hans":
            # Traditional Chinese systems get the Simplified texts, like the cards and messages.
            (ROOT / "translations" / "zh-Hant.json").write_text(text, encoding="utf-8")
    write_cards()
    print("written:", ", ".join((*LANGS, *EXTRA_LANGS)))


if __name__ == "__main__":
    main()
