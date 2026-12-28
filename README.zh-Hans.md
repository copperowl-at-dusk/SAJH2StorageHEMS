[English](README.md) · [Deutsch](README.de.md) · **简体中文**

# MAG-Ampere-Storage-Pro-Connect

用于 **Ampere Storage Pro / SAJ H2 / SAJ HS2** 储能混合逆变器的本地 Home Assistant 集成，通过 Modbus TCP 通信——无需云端，不依赖第三方库。

**一览**

| | |
|---|---|
| 读取 | SAJ H2 协议的全部寄存器：光伏、电池/BMS、电网、电量计数器、电表、设置（约 450 个实体，大多数默认停用） |
| 控制（可选） | 充放电时段、限值、运行模式——在你启用之前写入保持**关闭** |
| 计划 | 在 Tibber 低电价时从电网充电、将光伏充电延后到中午高峰、为无风无光期预留备用电量 |
| 学习 | 基于 Home Assistant 长期统计的日能量平衡（夜间需求、光伏余电、日类型），支持外出日历 |
| 显示 | 五张适用于电脑和手机的仪表盘卡片，四种语言，无障碍（Apple HIG / WCAG AA） |
| 语言 | 德语、英语、简体中文、日语；其他语言显示英语 |

所有会改变逆变器设置的功能**默认只做计划**：你先看到将会发生什么，信任之后再开启控制。

---

## 目录
1. [卡片](#卡片)
2. [前提条件](#前提条件)
3. [安装](#安装)
4. [设置](#设置)
5. [功能](#功能)——总览 · 电网充电 · 光伏充电延后 · 日能量平衡 · 重新学习 · 备用电量与预测输入 · 逆变器时钟 · 电池健康 · 寄存器访问
6. [安全以及与 KiwiGrid/EKD 并行运行](#安全以及与-kiwigridekd-并行运行)
7. [语言与无障碍](#语言与无障碍)
8. [升级](#升级)
9. [故障排除](#故障排除)
10. [开发](#开发)
11. [许可与致谢](#许可与致谢)

---

## 卡片

完整的仪表盘（四个标签页：总览、参数设置、光伏充电延后、维护）位于 [`dashboards/pv-anlage.yaml`](dashboards/pv-anlage.yaml)：打开一个空仪表盘 → ⋮ → *编辑* → ⋮ → *原始配置编辑器*，粘贴内容，并把实体前缀替换为你自己的前缀。截图使用演示数据。

| 卡片 | 电脑 | 手机 |
|---|---|---|
| 总览 `ampere-overview-card` | ![](docs/images/overview-card-desktop.zh-Hans.png) | ![](docs/images/overview-card-phone.zh-Hans.png) |
| 电网充电 `ampere-grid-charge-card` | ![](docs/images/grid-charge-card-desktop.zh-Hans.png) | ![](docs/images/grid-charge-card-phone.zh-Hans.png) |
| 光伏充电延后 `ampere-shift-card` | ![](docs/images/shift-card-desktop.zh-Hans.png) | ![](docs/images/shift-card-phone.zh-Hans.png) |
| 日能量平衡 `ampere-balance-card` | ![](docs/images/balance-card-desktop.zh-Hans.png) | ![](docs/images/balance-card-phone.zh-Hans.png) |
| 电池健康 `ampere-battery-card` | ![](docs/images/battery-card-desktop.zh-Hans.png) | ![](docs/images/battery-card-phone.zh-Hans.png) |
| 逆变器时钟 `ampere-clock-card` | ![](docs/images/clock-card-desktop.zh-Hans.png) | ![](docs/images/clock-card-phone.zh-Hans.png) |

卡片随集成一起提供，启动时自动添加为仪表盘资源（设置 → 仪表盘 → 资源）。每张卡片会自动找到对应的传感器；所有选项都是可选的：

```yaml
type: custom:ampere-grid-charge-card   # 另有：ampere-overview-card、ampere-shift-card、
title: 电网充电                         #       ampere-balance-card、ampere-battery-card、ampere-clock-card
# entity: sensor.<设备>_grid_charging_plan
# hours: 36            （电网充电：显示的电价时段）
# history_hours: 48    （电网充电：备用电量/无风无光历史）
# days: 21             （日能量平衡：显示天数，最多 28）
# history_days: 30     （电池：SOH/温度趋势）
# events: 8            （总览：“显示全部”之前的事件数；hours: 12/24/48 = 初始时段，默认 24）
```

## 前提条件

- Home Assistant 2025.1 或更新版本（测试环境 2026.2；日常运行于当前版本）。
- 可通过 Modbus TCP 访问的 Ampere Storage Pro / SAJ H2 或 HS2 逆变器（端口 502，从站地址通常为 2）——直接连接或通过 SAJ 通信模块。
- 可选：**Tibber** 集成（电网充电所需电价）、用于外出的日历（例如 *本地日历*）、光伏预测传感器或你自己的预测模型。
- 不需要任何 Python 包：Modbus 客户端和全部逻辑只使用 Python 标准库。

## 安装

**Marketplace（原 HACS）**
1. Marketplace → ⋮ → *自定义存储库* → 添加 `https://github.com/copperowl-at-dusk/MAG-Ampere-Storage-Pro-Connect`，类型选择 *Integration*。
2. 安装 *MAG-Ampere-Storage-Pro-Connect*（如需测试版，下载时选择 beta 版本）。
3. 重启 Home Assistant。

**手动安装**：将 `custom_components/ampere_modbus` 复制到 `<config>/custom_components/ampere_modbus`，然后重启。

更新后请刷新一次浏览器，并在 Companion App 的设置中重置前端缓存，以便加载新卡片。

## 设置

设置 → 设备与服务 → *添加集成* → **MAG-Ampere-Storage-Pro-Connect**。之后可在 *配置* 中修改相同字段。

| 字段 | 含义 | 默认值 |
|---|---|---|
| 名称 | 设备名称，实体名称的前缀 | Ampere.StoragePro |
| IP 地址、Modbus TCP 端口、从站地址 | 与逆变器的连接 | –、502、2 |
| 轮询间隔 | 两次读取之间的秒数 | 15 |
| 电池容量、逆变器功率 | 逆变器未上报时使用（容量由电压 × Ah 计算，额定功率） | 16 kWh、6 kW |
| 光伏功率 | 光伏额定功率；光伏充电延后的馈网上限是它的百分比 | 8 kW |
| 读取全部寄存器 | 扩展寄存器表（分批读取，不影响 KiwiGrid） | 开 |
| **允许写入** | 允许写入运行寄存器 | **关** |
| 专家模式 | 另外允许写入专家寄存器 | 关 |
| Tibber 家庭 | Tibber 家庭的昵称（留空 = 第一个） | – |
| 光伏预测传感器 | 可选，单位 kWh（例如今日剩余） | – |
| 外出日历 | 其日程表示外出的日历 | – |

*光伏馈网上限*、*基础负荷*、*可用柔性负荷*、*储能最大充电功率* 和 *限发安全余量* 这些字段会被保存，但目前尚未使用（预留给以后的控制功能）。光伏充电延后使用自己的数值实体 *光伏充电延后馈网上限*（默认 60 %，30–100 %）。

## 功能

### 总览：何时、如何以及为何
卡片 `ampere-overview-card` 在一个页面上展示全部信息：
- **当前**：电池正在做什么（从电网充电、用光伏充电、放电、空闲），以及电网充电和光伏充电延后当前的理由。
- **图表（12 / 24 / 48 小时）**：光伏、家庭、电池（+ 充电 / − 放电）和电网（+ 取电 / − 馈网），单位 kW，下方为荷电状态。电网充电时段和光伏限功率阶段以底色标出，决策以标记显示。悬停或点按可查看该时刻的数值和当时的理由。
- **时段合计**：已充电（含估算的电网占比）、已放电、取电、馈网、光伏发电。
- **带理由的事件**：每项决策都记录在运行记录中（保留 7 天，重启后保留）：电网充电开始、调整或结束（电价、阈值、缺少的电量），光伏充电延后的每日决策，限功率与放开及其原因，学习步骤，其他系统接管，问题，重启和重新学习。

新实体：*运行记录*（最近事件的时间）以及四个带符号的能流传感器：*光伏功率（总览）*、*电池功率（+ 充电 / − 放电）*、*电网功率（+ 取电 / − 馈网）* 和 *家庭用电*。曲线从安装 2.1 版本后开始，因为能流传感器从那时起才被记录。

### 按电价从电网充电
在电价低时从电网为电池充电（电价来自 Tibber 动作 `tibber.get_prices`，按小时或 15 分钟）。

- **关闭** · **价格上限**——只使用不高于你设定上限的时段 · **自动**——只使用明显低于其后高价时段的时段：价格 ≤ 后续电价的 75% 分位数 × 效率 − 最小价差。
- 只计划达到目标荷电状态所缺的电量，并安排在最便宜的时段；光伏预测会降低目标。
- **默认只做计划。** 打开 *电网充电控制* 开关（并启用 *允许写入*）后，当前时段会写入**充电时段 7**，且只对今天的星期生效；时段 1–6 保持不变。每次更改前都会重新读取掩码（0x3604）、运行模式（0x3647）和时段外运行方式（0x365F），并在结束时以及 Home Assistant 停止时恢复。
- 如果其他系统覆盖了这些值，控制会自动关闭。逆变器时钟偏差超过 3 分钟时不会设置时段。

### 光伏充电延后
在光伏余电充足的日子，电池上午限功率慢充，吸收中午高峰——馈网峰值降低，电池仍能充满。无需逐小时预测。

- 仅当 7 天日类型为 *盈余* 且平均余电 ≥ 1.5 × 电池可充空间时才延后。
- 计划放开时间：学习得到的光伏时段中点 − 90 分钟 + 学习偏移，限制在光伏开始 + 1 小时 … min(最晚放开时间, 光伏结束 − 3 小时)。
- 当馈网功率达到馈网上限、电池充电进度落后或正在电网充电时，会提前放开。
- 学习：在光伏结束前 3 小时以上就充满 → 下次推迟 30 分钟；未充满 → 提前 60 分钟（上限 ±180 分钟）。
- 开启控制后，在限功率阶段把电池充电功率上限 0x364D 设为限制功率，之后恢复（每天最多写入两次）。
- 现场验证：SAJ 协议没有说明 0x364D 的百分比以哪个额定值为基准；限制功率按逆变器额定功率换算。请将设定的限制功率与实测电池功率比较一次。

### 日能量平衡与外出日历
集成每小时读取自身电量计数器的长期统计并生成日能量平衡——过去几周的数据立即可用。

- 白天 = 光伏 ≥ 0.05 kWh 的小时（无需日出表；季节、遮挡和夏令时都已考虑）。
- 夜间需求 = 从光伏结束到下次光伏开始的家庭用电；光伏余电 = 光伏时段内的馈网 + 电池充电（不含电网充电）。
- 日类型来自 7 天平均：盈余（≥ 1.5 × 夜间需求）、紧张、不足、无风无光（余电 < 夜间需求的 20 %）。
- 如果外出日历中的日程覆盖了某一天至少一半的夜间，这一天记为 *外出*；外出日单独学习。
- **重启后保留：** 已学习的天数会被保存，重启后立即显示；如果首次分析时统计数据尚未就绪，已保存的数据保持不变。

### 重新学习与自动修复
两个学习模块都可以重新开始：

- **手动：** 按钮 *重新学习日能量平衡*（放弃所有天数，重新分析统计数据）和 *重置光伏充电延后学习*（清除学习到的偏移、历史和今天的决定，并根据当前日能量平衡重新决定；如果正在限功率，会先解除，设置保持不变）。两张卡片底部都提供该按钮并需要确认，同时显示上次重新学习的时间和方式。
- **自动：** 启动时检查已保存的学习数据（只包含已结束的天、能量和时间合理、偏移在 ±180 分钟内、当天状态有效）。损坏或不合理的数据会被丢弃并重新分析，而不会导致设置失败；失败或为空的分析会在 5 分钟后重试。

### 备用电量与预测输入
- 传感器 *备用电量*（kWh）=（并网放电下限 0x3644 − 离网下限 0x3645）× 容量，实时记录。预览：当无风无光概率达到阈值（数值实体 *无风无光阈值*，默认 50 %）时，显示可覆盖 12 小时学习夜间负荷 × 1.2 的备用电量（仅预览，尚不写入）。
- 外部控制回路可以提供光伏预测和无风无光概率（15 分钟序列，最多两天，有效期 36 小时）：

```yaml
action: ampere_modbus.set_forecast
data:
  start: "2026-12-28T00:00:00+01:00"   # 第一个时段的开始，含时区
  step_minutes: 15
  pv_kw: [0, 0, 0.3, 1.2]              # 每个时段的平均光伏功率（kW）
  dunkelflaute: [0.2, 0.2, 0.4, 0.7]   # 每个时段的概率，0 … 1
  source: "我的模型"
```

有多台逆变器时，可用 `config_entry_id` 选择其中一台（默认：全部）。响应会列出已接受的数值以及开始和结束时间。从 Home Assistant 外部调用：使用长期访问令牌 `POST /api/services/ampere_modbus/set_forecast?return_response`。无效数据会被拒绝，并提示出错的字段。

传感器 *光伏预测 24 小时*（kWh）和 *无风无光概率*（当前时段的百分比；24/48 小时最大值和时间序列在属性中）。电网充电优先使用此光伏预测，其次才是可选的预测传感器。

### 逆变器时钟
逆变器只认识时刻，因此其时钟对充电时段很重要。时钟卡片显示实际时间、推算的逆变器时间和偏差（传感器，会记录），并提供 *同步时间*（需要 *允许写入*）和 *读取时间* 按钮。

### 电池健康
传感器 *电池健康*（根据 BMS 故障字和警告字得出 正常 / 警告 / 故障）以及电池卡片：电池簇信息、荷电状态和健康状态、电池堆数值、计算的完整循环次数、电流上限以及 SOH/温度趋势。

### 寄存器访问
SAJ H2 协议的全部寄存器都记录在 [`registers.py`](custom_components/ampere_modbus/registers.py) 中（地址、类型、比例、范围、级别）：

- **op**——运行寄存器（时段、限值、运行模式……）：启用 *允许写入* 后可写，名称已翻译。
- **expert**——仅在专家模式下可写。
- **locked**——从不写入（通信、保护、并网规范、固件、恢复出厂）。

每次写入都会检查范围，对共享寄存器使用读-改-写，并回读校验；如有不一致会报告。

## 安全以及与 KiwiGrid/EKD 并行运行

- **写入默认关闭。** 开启控制之前，请停用 KiwiGrid/EKD HEMS，否则两个系统会相互覆盖。集成会识别外部更改并主动退出控制。
- 经过验证的读取块与 1.6 版完全相同；扩展块按周期分批并限制时长，因此并行运行的 HEMS 仍能使用 Modbus。
- 在 Home Assistant 停止或集成卸载时，控制器会恢复自己更改过的值；期间被其他系统更改过的值保持不变。
- 荷电状态限值遵守两条保护规则：充电上限 > 并网放电下限 + 5，且并网放电下限 > 离网下限 + 5。

**网络安全**：Modbus TCP 没有身份验证——任何能访问 502 端口的人都可以读取，并视逆变器而定进行写入。请将逆变器放在单独的网段或 VLAN 中，切勿将 502 端口映射到互联网，`set_forecast` REST 调用的访问令牌只交给预测系统，不再需要时请撤销。

## 语言与无障碍

- 集成跟随 Home Assistant 的系统语言；卡片和错误信息跟随每位查看者的个人语言。支持：德语、英语、简体中文（也用于繁体中文）和日语；其他语言显示英语。
- 专家寄存器和锁定寄存器的技术名称及其选项值（例如运行模式 "Self-use"）保持英文，以便与 SAJ 协议对照；寄存器描述为德语。
- 卡片遵循 Apple 人机界面指南和 WCAG AA，并在开发过程中通过自动审查在浅色和深色主题下检查：对比度 ≥ 4.5:1、文字 ≥ 11 px、触控区域 ≥ 44 px、控件带标签、焦点可见、开启 *减弱动态效果* 时无动画。

## 升级

**从 1.9.0b3 或更早版本升级到 1.9.0b4+**：实体 ID、记录器历史、长期统计和已保存的设置保持不变（已用 [`tests/ha_migration_check.py`](tests/ha_migration_check.py) 验证）。只有显示名称会改变；你自己设置的名称优先。

**注意：** 电网充电和光伏充电延后的模式选择现在使用 `off`、`limit`、`auto`，不再使用 "Aus"、"Preisgrenze"、"Automatisch"。设置或比较旧文本的自动化、脚本和模板需要修改；修复提示（设置 → 修复）会列出仍包含旧文本的文件。备用电量的属性 `need_source` 现在为 `night`/`daily`。

更早的版本：见 [CHANGELOG.md](CHANGELOG.md)。

## 故障排除

| 提示 / 现象 | 原因与解决办法 |
|---|---|
| "Custom element doesn't exist" | 前端缓存过旧：刷新浏览器，在应用中重置前端缓存 |
| 卡片："未找到……传感器" | 集成版本过旧或实体已停用；更新并启用该传感器 |
| "未找到 Tibber 集成" | 安装 Tibber 集成；有多个家庭时设置 *Tibber 家庭* |
| "集成选项中已禁用写入" | 在 *配置* 中启用 *允许写入* |
| "逆变器时钟偏差……分钟" | 按 *同步时间* |
| "其他系统覆盖了设置" | 其他 HEMS 或应用修改了这些值——在那里停用按电价充电 |
| "……：写入……，回读……" | 逆变器未保留该值（其他系统或数值被拒绝） |
| "通信因错误暂停" | 网络或逆变器繁忙；下一次成功读取后恢复写入 |
| 修复提示"旧的模式文本" | 在列出的文件中把 "Aus"/"Preisgrenze"/"Automatisch" 替换为 `off`/`limit`/`auto` |
| 日能量平衡一直显示"学习中" | 需要记录器以及至少 3 个完整日的电量计数器数据；*重新学习日能量平衡* 会重新分析 |
| 更改后学习结果看起来不对 | 按 *重新学习日能量平衡* 或 *重置光伏充电延后学习* |
| 日志中出现暂时的读取错误 | 逆变器或网络短暂故障；缓存值会保留，其他读取块继续运行 |

如需详细日志，在 `configuration.yaml` 的 `logger:` 中加入 `custom_components.ampere_modbus: debug`。

## 开发

**结构**（`custom_components/ampere_modbus/`）

| 模块 | 作用 |
|---|---|
| `modbus_tcp.py` | 自研 Modbus TCP 客户端（功能码 0x03、0x06、0x10） |
| `registers.py` | 寄存器表、读取块、编码/解码、SOC 规则 |
| `hub.py` | DataUpdateCoordinator：轮询、分批扩展读取块、所有写入 |
| `gridcharge_plan.py` · `gridcharge.py` | 电网充电计划（纯逻辑）· HA 中的控制器 |
| `shift.py` · `shift_ha.py` | 光伏充电延后（纯逻辑）· HA 中的控制器 |
| `balance.py` · `balance_ha.py` | 日能量平衡模型（纯逻辑）· HA 中的统计与日历 |
| `reserve.py` · `reserve_ha.py` | 备用电量与预览 |
| `flows.py` · `activity.py` | 带符号的能流（纯逻辑）· 运行记录与总览传感器 |
| `forecast.py` · `forecast_ha.py` | 预测输入与 `set_forecast` 动作 |
| `i18n.py` | 四种语言的运行时文本、与语言无关的消息 |
| `legacy.py` | 升级检查旧模式文本（修复提示） |
| `www/*.js` | 五张卡片（无第三方代码） |

纯逻辑模块（`*_plan.py`、`shift.py`、`balance.py`、`reserve.py`、`forecast.py`、`registers.py`、`modbus_tcp.py`）不导入 Home Assistant，直接进行单元测试。`custom_components/` 中的代码注释为英文：每个函数都有文档字符串，每个逻辑步骤都有注释。

**测试**
- `python -m unittest discover -s tests`——90 个单元测试，使用模拟逆变器，无需 Home Assistant。
- `tests/ha_migration_check.py`——在同一配置和记录器上对比旧版与新版（需要 Home Assistant 环境）；出现意外变化时以非零状态退出。

**翻译**：编辑 [`tools/build_translations.py`](tools/build_translations.py)（实体名称、对话框、动作、修复提示）或 `i18n.py`（运行时文本），然后运行 `python3 tools/build_translations.py`——它会生成 `strings.json` 和 `translations/*.json`。

**参与贡献**：欢迎提交 issue 和 pull request；原则和路线图见 [dev_strategy.md](dev_strategy.md)。单元测试只需 Python 3.12+（无需安装包）；`tests/ha_migration_check.py` 需要 Home Assistant 环境；修改文本后请运行 `python3 tools/build_translations.py`。请遵守上述原则：不使用第三方库、写入默认关闭、读取方式兼容 KiwiGrid、纯逻辑配有测试、文本覆盖全部四种语言。

## 许可与致谢

[MIT 许可证](LICENSE)。基于 [dboeni/home-assistant-ampere-storage-pro-modbus](https://github.com/dboeni/home-assistant-ampere-storage-pro-modbus)；SOC 保护规则参考了 [stanus74/home-assistant-saj-h2-modbus](https://github.com/stanus74/home-assistant-saj-h2-modbus) 的社区文档。

这是一个社区集成，并非 Home Assistant、SAJ、Ampere 或 EKD 的官方产品。写入逆变器可能会改变电站的运行方式——请自行承担风险，在理解其影响之前请保持写入关闭。
