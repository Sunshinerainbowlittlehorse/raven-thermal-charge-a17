# Raven A17 Performance Release + Native Charging

**1.2.3：激进性能释放实验版，仅 Pixel 6 Pro（`raven`）Android 17。** 取消日常虚拟皮肤温度造成的 CPU/GPU PID 限频及有线充电降流；保留紧急保护，不强写电流、不更改 USB 供电角色。

> **这不是安全认证或日常使用推荐。** 取消提前降频／降流会增加表面温度、耗电、电池老化和高温关机风险。52°C 是虚拟模型的紧急边界，不是建议工作温度，也不是保证外壳温度安全的上限。感到烫手、温度快速升高或充电异常时立即停止负载／断开充电，禁用本模块并重启。保留已知可启动的 1.2.2 和 KSU 安全模式恢复路径。不要用高负载充电或人为加热来测试紧急阈值。

仅支持已检查的 vendor 指纹 `google/raven/raven:17/CP3A.261005.002.A1/*`。不是 Google／DerpFest 官方产品，不能保证绝对安全、不卡开机、18W／23W 或固定提速幅度。

## 1.2.3 取消了什么

1.2.2 实测中，虚拟皮肤约 45–47°C 已触发 CPU PID 和 FCC state 2/3；即使电池约 39–40°C、SOC 只有 19%–29%，原生需求也曾被热控压至 1A。新的配置不是再把日常阈值加几度，而是移除这段控制路径：

- `VIRTUAL-SKIN-CPU`、`VIRTUAL-SKIN-CPU-GPU`：删除 PID、功率预算、PID 权重、步进和 ceiling 配置，改为仅在紧急档生效的硬限制。日常档不再提交 CPU/GPU 限频请求。
- `VIRTUAL-SKIN`：取消普通档的热状态通知和 TPU 限频，保留传感器、统计、52°C 紧急档及 55°C shutdown 档。
- `VIRTUAL-SKIN-HINT`：普通档不发送热降频提示；52/55°C 紧急提示继续保留。
- 两份配置的有线 `fcc`：`LimitInfo` 改为 `[0,0,0,0,0,4,4]`，删除 FCC 的 power-link／floor 机制，不再因为屏幕、Qi 温度模型和系统负载在 43–49°C 档压到 4A/2.5A/1A。
- **无线 `dc_icl`／`wlc_fcc` 保护不解除**，不能把有线性能释放等同于无线线圈也可无限发热。

## 仍然保留的边界

| 机制 | 1.2.3 行为 |
| --- | --- |
| 主虚拟皮肤、性能提示 | 普通阈值为 NAN，52°C 紧急档／55°C shutdown 档保留 |
| CPU/GPU/TPU | 低于虚拟皮肤 52°C，无该皮肤控制器的限频请求；达到 52°C 恢复原紧急冷却状态 |
| 有线 FCC | 低于虚拟充电皮肤 52°C 不由该控制器降流；52°C 请求 state 4（停止），55°C 继续保持 |
| 紧急档释放 | 沿用 1.9°C 滞回；降至约 50.1°C 以下再释放，并非 52°C 附近反复开关 |
| 原生 GBMS | PD/PPS、JEITA、CV、高 SOC 收尾、健康策略、终止控制保持原生所有权 |
| 电池 JEITA | 实机 DT 上边界 `550`（55.0°C）不修改；不伪造温度、不禁用原生投票 |
| Raw-battery HAL | 原 60°C shutdown 配置不变；不是把它当作正常工作温度 |
| USB／无线／蜂窝 | 全部保持 1.2.2 的传感器、绑定、状态表与保护 |
| 芯片硬件／内核 | 不修改 TjMax、寄存器、原生冷却策略或 CPU/GPU 超频接口 |

性能传感器的原始 140°C 末档哨兵保留，但其 52°C 紧急限频已生效，主皮肤 55°C shutdown 仍在；不能将 140°C 误解为允许外壳或电池到 140°C。配置的 5s／2s 轮询间隔也不是紧急动作延迟保证。

这仅移除**指定 HAL 虚拟皮肤控制器**的日常限制，不会解除原生 JEITA、芯片自保护、其它内核热控、系统／应用调度或 USB 保护。不能承诺始终满频或 FCC 绝不非零。达到紧急阈值时降频／停止充电是预期行为。

## 充电器兼容：不设人工瓦数上限

没有 16.5W／15W／12W／6W 人工上限，也没有自定义 SOC 封顶。18W、30W、65W、100W PD/PPS 适配器均交由原生 GBMS 协商；手机不会因为充电头铭牌 100W 就吸收 100W。原生 CV／健康控制可以在高电量或不合适的温度降低电流，这部分不绕过。

保留下来的 1.2.2 日志中是 5V 合同、PPS 未激活。**解除 FCC 热控不能将 5V 自动变成 9V/PPS**，也不能保证获得 18W／21–23W。需在墙充连接下分别核查适配器协议、线材和真实合同；电脑 USB 供电状态不能代替墙充实测。

## 诊断服务和供电角色安全

`service.sh` **只读遥测，只有日志文件写入**。没有 sysfs、电流、电压、冷却设备、TCPM、`power_role`、`dual_role`、OTG、boost、驱动模式或硬件寄存器写入。安装器只给模块自身脚本设置执行权限。此边界排除了模块主动请求反向供电的写入路径，不承诺其它模块、系统或硬件不会改变角色。

- 不依赖不存在的 `battery/constant_charge_current_max`，缺失节点记录 `unavailable` 而不退出。
- 不强写可写的 `gcpm/constant_charge_current_max`：它位于原生投票下游，读回是缓存需求，不是实测电流。
- `--once` 输出一行后退出，**不写日志**；后台约每 60s 和状态变化时采样，日志轮换到 `.log.1`，约两个 64KiB 文件加单行余量。
- 新增 `disp_mC`、`qi_mC`、`quiet_mC`、`usb1_mC`、`usb2_mC`（毫摄氏度）与 `cpu0_state`／`cpu1_state`／`cpu2_state`／`gpu_state`。CPU/GPU 状态变化会触发记录。
- 这些是实际温区输入及 cooling 状态，不伪称直接测得完整虚拟皮肤模型。精确虚拟温度及投票来源看 Thermal HAL dump。
- `temp_dC` 为电池 0.1°C 温度。`health=native` 仅表示脚本未发现其定义的电池温度故障，**不表示整机凉、不降频或安全**。
- `battery_uA_signed` 保留符号；`battery_uV × 净电池电流 / 10^12` 是电池侧净功率，不是 USB 输入功率。`contract_*` 是协商能力、`demand_uA` 是缓存需求，都不能当作实测功率。

## 安装与回滚

1. 确认 raven／Android 17 API 37／vendor 指纹匹配，安装器会拒绝未知组合。
2. 不与其它热控覆盖、强写电流或停用 thermal HAL 的模块叠加。
3. 保留已知可启动版本、原始引导备份及 KSU 安全模式恢复方式。
4. 在 KSU/Magisk 安装 **Release 附件 ZIP**，同 ID `raven_thermal_charge_a17` 可覆盖更新，再重启。不要刷 GitHub 自动生成的 Source code.zip。
5. 本版本未替用户安装或重启；构建／CI 通过不等于 1.2.3 实机冷启动或完整充电测试通过。
6. 异常时禁用模块并重启。卡开机优先用 KSU 安全模式禁用；不要通过格式化 Data、切槽位、重新上锁来解决模块配置问题。

## 实机验收

在 `adb shell` 中执行：

```sh
su -c 'cat /data/adb/modules/raven_thermal_charge_a17/module.prop'
su -c 'sh /data/adb/modules/raven_thermal_charge_a17/service.sh --once'
su -c 'tail -n 10 /data/local/tmp/raven_thermal_charge_a17.log'
su -c 'dumpsys thermalservice'
su -c 'dumpsys android.hardware.thermal.IThermal/default'
```

冷启动后检查版本、`HAL Ready` 和配置加载情况；普通温度下确认 HAL 中 CPU/GPU 没有 PID 请求、FCC 没有 power-link 请求。**本地边界模型不是这些实机观察的替代品。** 不要对在线设备热重载配置、清零 cdev 或重启 HAL 来伪造解除效果。

充电对比在相近 SOC（约20%起）、相近起始温度、相同线材／适配器下熄屏记录 20→60%、60→85% 时间，保留 Scene 整段曲线和 `.log`／`.log.1`。使用无线 ADB 或充完后导出，避免连接电脑改变供电源。分别测试18W和高瓦数PPS，关注温度与实际功率，不只看峰值。出现烫手、温升过快或电源角色异常立即停止。

## 历史缺陷与验证

- 1.1.0／1.2.0 因错误依赖不存在的 battery 节点启动后退出，此前14W不能归功于辅助服务。
- 1.2.1 已撤回：六处阈值／滞回窗口重叠，用户报告卡开机。1.2.2 修正窗口，用户已确认可以开机。
- 1.2.3 保留 HAL float32／next-finite hot/cold 滞回校验，打包前失败即阻断。使用 NAN 取消普通阈值而不是堆高温度或关闭 HAL；移除 PID 后只保留紧急硬限制。
- 回归覆盖普通温度无皮肤限频／FCC请求、52/55°C 紧急边界、无线／USB保护、只读诊断和缺失节点、PD/PPS能力与SOC不封顶、日志轮换、旧版滞回错误及安装兼容性。

## 构建与版本管理

需要 Python 3、POSIX `sh`（Windows 可用 Git Bash）及 PowerShell；无大型下载或 C: 解压缓存。

```powershell
python -B -m unittest discover -s tests -v
python -B tools/validate_thermal.py
sh -n service.sh
sh -n customize.sh
.\build-release.ps1 -OutputDirectory 'D:\downloads\Thermal\output'
```

安装 ZIP 仅包含模块必要文件，测试／构建工具不入包。标签按 PATCH 递增（本版1.2.3，后续1.2.4），不改写历史标签；实验版 Release 附 SHA256SUMS.txt。语义校验并非完整目标 HAL 解析器，也不是实机热安全认证。

## 参考源码与局限

调研参考是公开近似版本，不是当前 A17 内核的逐字证明：

- [Google battery：原生 JEITA／MSC／CV](https://android.googlesource.com/kernel/google-modules/bms/+/183509aff980610401869deca9f6ce8836980fe7/google_battery.c)
- [Google charger：投票与 cooling state](https://android.googlesource.com/kernel/google-modules/bms/+/183509aff980610401869deca9f6ce8836980fe7/google_charger.c)
- [Google CPM：下游电流需求与 PPS](https://android.googlesource.com/kernel/google-modules/bms/+/183509aff980610401869deca9f6ce8836980fe7/google_cpm.c)
- [Pixel HAL：配置解析、缺省 PID 和硬限制](https://android.googlesource.com/platform/hardware/google/pixel/+/refs/heads/main/thermal/utils/thermal_info.cpp)

源码供审阅，目前未授予统一再分发许可；vendor 配置和原安装入口保留各自权利与条款。
