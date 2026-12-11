# Raven A17 Thermal + Native Adaptive Charging

Pixel 6 Pro（`raven`）Android 17 温控模块，当前版本 **1.2.2（实验修复版）**。目标是在可接受温升下保留原生快充能力，**不额外限制充电瓦数、不强写充电电流、不修改 USB 供电角色**。

仅支持已检查的 vendor 指纹 `google/raven/raven:17/CP3A.261005.002.A1/*`。不是 Google/DerpFest 官方产品，不能承诺绝对安全、21–23W 或固定提速幅度。

## 1.2.1 已撤回：启动故障与修复范围

用户反馈安装 1.2.1 后卡开机，已删除其 GitHub Release 及本地安装包，源码标签仅保留用于追溯。源码检查找到六处 Pixel Thermal HAL 会拒绝的滞回重叠：三个性能虚拟传感器保留了 1.9/1.4°C 滞回，却将相邻阈值间距压到 1/0.5°C。HAL 不只检查阈值递增，还要求 `前一有限 HotThreshold <= 后一有限 HotThreshold - 后一档 HotHysteresis`；不满足会使传感器配置解析失败，上游 HAL 初始化路径会终止进程。

1.2.2 将这三组相应滞回改为 0.9/0.4°C，保留温度阈值、原生充电所有权、充电曲线和 USB 保护。新增与上游 HAL float32 比较一致的双向温度/滞回校验、旧版错误反例回归，并让打包脚本在校验失败时拒绝生成安装包。校验器只覆盖所述约束，不冒充完整目标 HAL 解析器。

这是确定的配置缺陷和卡开机的高度可疑原因；在获得故障设备启动日志之前，不能确认它是唯一故障原因。修复后的冷启动、目标 HAL 加载和桌面进入必须另行验证，测试及 CI 通过不等于实机启动通过。**仍在卡开机的设备应先用 KSU 安全模式禁用本模块，不要靠反复刷包、格式化 Data、切槽或刷错引导镜像救援。**


## 1.2.0 为什么没有起作用

实机日志证实旧服务在启动后立即退出：

```text
DISABLED: battery constant_charge_current_max node is absent
```

`battery` 提供只读的 `constant_charge_current`，但没有旧脚本要求的 `constant_charge_current_max`。因此此前约 14W 的读数和 21%→85%、69 分钟、+9.3Wh（约 8.1W 电池侧平均功率）不能归因于充电辅助脚本。

即便将路径替换成可写的 `gcpm/constant_charge_current_max` 也不安全：该入口位于原生 MSC 电流投票之后，外部反复强写会与原生 JEITA、健康策略和 CV 需求竞争；读回值是缓存需求，不是实测电流。旧服务还存在停止后变成 `Not charging` 就无法恢复、缺少独立投票释放、传感器故障被伪装成正常值、日志无运行期上限等问题。**1.2.1 删除了这套写入控制，而不是增加更多猜测节点。**

本次只读采样中 FCC/DC 冷却状态从开机起全部是 0，没有证据表明热控限制了该次充电。连接电脑时读到 5V/3A、PPS 未激活，不代表之前墙充时的协商状态；要定位 18W 适配器的瓶颈，应在墙充环境使用无线 ADB 和 USB 功率计采样。温度越充越低也不能证明可安全强推高 SOC 电流。

## 架构与兼容充电器

1. **GBMS/内核**：原生协商 PD/PPS，选择普通充电器或 charge pump，执行最小值投票、JEITA 温区、健康策略、恒流/恒压与终止控制。
2. **Thermal HAL**：加载两份 vendor JSON，按虚拟皮肤温度提出冷却状态投票。仅修改明确的温控阶梯，不抢 HAL 的 `cur_state` 所有权。
3. **service.sh**：只读诊断。缺失遥测显示 `unavailable`，温度异常显示 `sensor_fault`，不会因为某个电流节点缺失退出。无充电控制、无 sysfs 写入、无权限修改。

没有 16.5W、15W 等人工上限，也不设置电量阶梯上限。18W 与 30W/65W/100W PD/PPS 适配器均由原生协商处理；大功率铭牌不代表手机可吸收对应功率，所需协议、线材、电量、温度和电池状态仍必须满足。低温低电量时模块不额外限制可用功率。高电量由原生电压/电流/温度与 CV 算法连续收尾，不再套第二套 SOC 阶梯，也不保证所有时刻数学意义上的线性降流。

## 热控配置

两份 JSON 的 `VIRTUAL-SKIN-CHARGE` 保持相同策略：

```json
"HotThreshold": ["NAN", "43.0", "45.0", "47.0", "49.0", "52.0", "55.0"],
"PollingDelay": 5000,
"PassiveDelay": 2000
```

FCC 请求阶梯为 `[0,1,2,3,4,4,4]`，power-link floor 为 `[0,0,1,2,3,4,4]`。相比原始 A17 的 39°C 起点、直接 state 2，允许较温和的前段减速；相比旧模块 47°C 起点则更早温控。它不是“永远高功率”的去温控方案。

冷却状态不是瓦数。近似公开 GS101 BMS 源码及实机 DT（5A/4A/2.5A/1A，max_state=4）对应：state 0 释放热控投票，1/2/3 分别为 4A/2.5A/1A，4 为隐式 0A。**不能把 state 4 解释为 1A；公开源码未证明与当前 A17 内核逐字一致。** 保留 `dc_icl`、`wlc_fcc` 的绑定和状态表；它们涉及无线充电，不把 `dc_icl` 误当成通用有线 PPS 输入限流器。USB `usbc-port` 保护及所有 USB 传感器保持原样。

性能虚拟传感器恢复原始 critical/emergency/shutdown 档位（46.5/52/55°C，CPU/GPU 原始 140 哨兵保留），并使有限阈值有序。仍适度延后低等级性能温控，因此并非全原厂温控。

1.2.2 同时修正上述性能曲线的滞回，使严重档 0.9°C、危急档 0.4°C 与 1/0.5°C 的阈值间距兼容；不能只检查数值递增。充电曲线的原有 1.9°C 滞回未改变。

### 55°C 安全边界

- 实机 DT 的充电温区上边界为 `550`；近似公开 BMS 源码在 `temp >= 上边界` 时通过原生 JEITA 投票请求 0A。模块**不改动或绕过**该温区、投票、CV 电压、健康策略和温度读数。
- 原始 HAL 的 raw-battery `60°C` shutdown 阈值保留。它与 GBMS 的 `55°C` 停止充电是两种机制；本版不会偷偷新增“55°C 关机”。虚拟皮肤传感器末档 55°C 也不等同 raw-battery 温度。
- 诊断服务检测到 ≥55°C 只报告 `hot_native_protection_required`，**不是脚本已成功停止充电的证明**。传感器故障只报告故障，无法代替内核保护。未对实机加热测试，不能声称硬件安全认证。
- 5s/2s 是配置的轮询间隔，不是停止动作的最大延迟保证。

## 实机节点（只读诊断清单）

| 接口 | 探针结果 | 模块处理 |
| --- | --- | --- |
| `battery/constant_charge_current_max` | 不存在 | 不依赖、不回退强写 |
| `battery/constant_charge_current` | 只读 | 不修改 |
| `gcpm/constant_charge_current_max` | root 可写；缓存需求 | 仅读取作诊断，不把需求当实测 |
| `pca9468-mains/constant_charge_current_max` | root 可写；采样时未激活 | 不直接操作离线 charge pump |
| `gcpm/current_max`、`main-charger/current_max` | root 可写 | 不覆盖原生限流 |
| `usb/current_max`、`usb/input_current_limit` | 只读 | 不 chmod、不写入 |
| `tcpm-source-psy-*/{online,current_now,voltage_now}` | 某些字段可写，属于协议控制 | **禁止写入**，只读取能力/协议状态 |
| `/dev/thermal/cdev-by-name/{fcc,dc_icl,wlc_fcc,usbc-port}` | 存在，max 4/4/5/1 | 脚本只读；HAL 保持控制 |
| Type-C `power_role` | 实机 `source [sink]` | 只读记录，不请求角色交换 |

**整个 shell 服务只有日志文件写入**，无 `power_role`/`dual_role`/OTG/boost/TCPM/电源模式或硬件寄存器写入。安装器只给模块内 `service.sh` 设置执行权限。此边界排除了模块主动触发反向供电的路径，不承诺外部系统、硬件或其它模块不会改变角色。

## 安装、更新与回滚

1. 确认设备、系统和 vendor 指纹匹配；安装器会拒绝非 raven、非 API 37 或未知指纹。
2. 保留已知可启动的模块、原始引导镜像和 KSU 安全模式恢复方法。
3. 不与其它 `thermal_info_config*.json` 覆盖或强写 GBMS 的充电服务叠加。
4. 在 KSU/Magisk 安装 **Release 附件 ZIP**，同 ID `raven_thermal_charge_a17` 可覆盖更新，然后重启。不要刷 GitHub 自动生成的 Source code.zip。
5. 进入系统后按下节核查。异常时在管理器禁用后重启；无法进系统则用安全模式或 Recovery/ADB 禁用该模块，不必清除数据。

## 验证命令

以下在 `adb shell` 后执行（需 root），或将引号内命令传给 `adb shell su -c`：

```sh
su -c 'cat /data/adb/modules/raven_thermal_charge_a17/module.prop'
su -c 'sh /data/adb/modules/raven_thermal_charge_a17/service.sh --once'
su -c 'tail -n 10 /data/local/tmp/raven_thermal_charge_a17.log'
su -c 'dumpsys thermalservice'
su -c 'for n in fcc dc_icl wlc_fcc usbc-port; do echo "$n"; cat /dev/thermal/cdev-by-name/$n/cur_state /dev/thermal/cdev-by-name/$n/max_state; done'
```

`--once` 输出一次诊断并退出，**不写日志、不控制电源**。正常后台每 5s 检查状态、状态变化或约 60s 记录采样，日志滚动至 `.log.1`，约两个 64KiB 文件加单行余量。记录带符号电池电流、原始温度（0.1°C）、实际 USB 电压/电流、PD 合同能力、PPS 状态、CV 阶段及 cooling states。合同 `max`/缓存 `demand` 不是实测输入；`电池电压×净电池电流` 不是 USB 输入功率。

墙充对比建议：相同适配器/线材、相近起始温度、熄屏，分别记录 20→60%、60→85% 时间和温度。用无线 ADB 保持墙充连接，不要把电脑 USB 状态与墙充数据混为一谈。高瓦数 PPS 实测需要真实 PPS 充电头，不能用本机 5V 探针或沙箱代替。发现高温、供电角色异常、传感器故障时先停止测试；**不要人为加热电池测试 55°C**。

## 源码、构建与检查

- `service.sh`：只读遥测，已删除旧控制器大部分代码。
- `system/vendor/etc/thermal_info_config*.json`：两份 A17 热控覆盖。
- `customize.sh`：兼容性检查、模块执行权限。
- `tests/test_module.py`：服务边界、只读性、配置一致性与安装器回归。
- `build-release.ps1`：仅打包必要模块文件；测试、Git 和临时产物不入包。
- `tools/validate_thermal.py`：独立的 HAL 阈值／滞回窗口校验；打包前强制执行，工具本身不进入安装包。

```powershell
python -B -m unittest discover -s tests -v
python -B tools/validate_thermal.py
sh -n service.sh
sh -n customize.sh
.\build-release.ps1 -OutputDirectory 'D:\downloads\Thermal\output'
```

本次新增 `1.2.2` 修复提交与标签，保留源代码历史；1.2.1 安装包已撤回。以后每次修复增加 PATCH（1.2.3、1.2.4），不重写已发布版本标签。Release 标为实验版并附 SHA256SUMS.txt。本地语义校验、沙箱、打包成功不代表冷启动/HAL 加载已经验证，发布说明必须区分。

## 参考源码与局限

调研参考是公开 `android-gs-raviole-6.1-android16` 的固定提交，不是当前 A17 内核的逐字证明：

- [google_battery.c：JEITA、MSC、CV](https://android.googlesource.com/kernel/google-modules/bms/+/183509aff980610401869deca9f6ce8836980fe7/google_battery.c)
- [google_charger.c：最小值投票与冷却状态](https://android.googlesource.com/kernel/google-modules/bms/+/183509aff980610401869deca9f6ce8836980fe7/google_charger.c)
- [google_cpm.c：下游电流需求与 PPS 选择](https://android.googlesource.com/kernel/google-modules/bms/+/183509aff980610401869deca9f6ce8836980fe7/google_cpm.c)
- [Pixel Thermal HAL](https://android.googlesource.com/platform/hardware/google/pixel/+/refs/heads/main/thermal/thermal-helper.cpp)

源码供审阅，目前未授予统一的再分发许可；vendor 配置及原安装入口保留各自权利与条款，不将第三方代码重新冠以自有许可。
