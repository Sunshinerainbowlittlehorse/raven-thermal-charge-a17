# Raven A17 Thermal + GBMS Balanced Assist

Experimental Magisk/KernelSU module for **Pixel 6 Pro (`raven`)** on the Android 17 DerpFest build used during development (`CP3A.261005.002.A1`). It overlays the two vendor thermal configuration files and runs a SOC-aware charging-current request service.

> **Not an official Google or DerpFest product.** v1.2.0 has not been validated through a complete real-device charge cycle. It requests current through GBMS; it cannot guarantee a charging rate or bypass the charger, cable, battery, kernel, or GBMS safety policy. Use at your own risk and keep a recovery route available.

## Profile

At battery temperatures below 45 °C, the service calculates a battery-current request from the tier below and the current battery voltage. The wattage is a **requested battery-side power ceiling**, not guaranteed USB input power.

| Battery capacity | Requested ceiling |
| ---: | ---: |
| 0–59% | 16.5 W |
| 60–74% | 16 W |
| 75–84% | 15 W |
| 85–89% | 12 W |
| 90–100% | 6 W |

Temperature behavior:

- Below 45 °C: use the SOC tier above.
- 45–50 °C: linearly reduce the request toward 1 A.
- 50–54.9 °C: request 1 A.
- At or above 55 °C: repeatedly request 0 A until the battery temperature is below 52 °C.
- If the battery temperature sensor cannot be read, treat it as the stop threshold (fail closed).

The service writes only `/sys/class/power_supply/battery/constant_charge_current_max`. It does not modify node permissions or write to guessed `gcpm`/`dc-mains` paths. GBMS may override the request; the service logs tier transitions, readback mismatches, and sensor/stop events to `/data/local/tmp/raven_thermal_charge_a17.log`.

## Thermal overlay

The module retains the A17 vendor JSON structure and the previous +8 °C virtual-skin threshold adjustment. The battery sensor's 60 °C threshold and USB, cellular, charger, and SoC/TjMax controls are retained. This is not a blanket thermal-disable module; the raised virtual-skin thresholds still reduce some thermal throttling and may increase device temperature under load.

## Install / update

1. Confirm the device is Pixel 6 Pro (`raven`) and is running the matching Android 17 vendor/ROM build. Other Android versions and builds are unverified.
2. Do not enable another module that replaces either `thermal_info_config*.json` file.
3. Do not run another service that writes `battery/constant_charge_current_max` at the same time, including the separate `Pixel_GBMS_20W_Charge_Control` script.
4. Install the ZIP through KernelSU or Magisk and reboot. Versions use the same module ID, `raven_thermal_charge_a17`; install a new version as an update, not as a second module.
5. Verify the installed `module.prop` says `version=1.2.0`, the module is enabled, and the log starts with `GBMS balanced assist 1.2.0 starting`.

## Test and rollback

- Test at a moderate state of charge (about 20–70%), with screen off, a known-good USB-PD charger/cable, and no heavy workload. Record battery temperature, SOC, and power for at least 5–10 minutes.
- To measure USB input power, use an inline USB power meter. `voltage_now × current_now` is a battery-side estimate and is not the USB input reading.
- Expect tapering at high SOC. The 85% and 90% tiers intentionally reduce the request; the phone's own GBMS/CV behavior can reduce power earlier. No target is guaranteed.
- Do not heat the phone to test the 55 °C stop. Hardware/ROM protections remain authoritative.
- If charging behavior is abnormal, disable the module in KSU/Magisk and reboot. If Android does not boot, use the manager's safe mode or remove `/data/adb/modules/raven_thermal_charge_a17` from recovery/ADB.
- Keep the previous known-good ZIPs outside this repository. Never install multiple versions of the same module simultaneously.

## Source layout

- `service.sh` — SOC/temperature-aware GBMS current request service.
- `system/vendor/etc/thermal_info_config.json` — A17 thermal config overlay.
- `system/vendor/etc/thermal_info_config_charge.json` — A17 charging thermal config overlay.
- `module.prop`, `customize.sh`, `META-INF/` — module metadata and installer entry points.
- `build-release.ps1` — reproducible ZIP builder.

## Build

Requires Windows PowerShell 5.1+ (or PowerShell 7+) and `Compress-Archive`:

```powershell
.\build-release.ps1
```

By default, the script writes a ZIP to `dist/`. To choose another output folder:

```powershell
.\build-release.ps1 -OutputDirectory 'D:\downloads\Thermal\output'
```

The package is named from `module.prop`, for example `raven_thermal_charge_a17-v1.2.0.zip`. The build does not download dependencies or use a C: drive cache.

## Verification

```powershell
sh -n .\service.sh
python -c "import json,pathlib; [json.loads(p.read_text(encoding='utf-8')) for p in pathlib.Path('system/vendor/etc').glob('*.json')]"
```

Inspect the resulting ZIP with `7z l` or Python `zipfile` and test its CRC before installing.

## Versioning and licensing

Releases use `vMAJOR.MINOR.PATCH` tags matching `module.prop`. Pushing a version tag builds the installable ZIP and publishes it with `SHA256SUMS.txt`. Current releases are marked **Pre-release** until real-device validation is sufficient; a successful build is not proof of charging performance or safety. Download the module ZIP from Releases, not GitHub's automatically generated source archive.

Source is provided for inspection. **No reuse, redistribution, or modification license is granted by this repository at this time.** The vendor configuration files originate from the ROM/vendor payload and remain subject to their respective rights and terms; check those terms before redistributing them.
