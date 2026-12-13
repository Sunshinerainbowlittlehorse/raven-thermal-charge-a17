# Changelog
## v1.2.3 — Experimental performance release with emergency protection

- Remove routine skin CPU/GPU PID and hard-limit requests, ordinary thermal power hints and TPU throttling; keep the 52°C skin emergency and 55°C shutdown boundary, original emergency cooling states and cellular protection.
- Release wired FCC at ordinary skin severities with `[0,0,0,0,0,4,4]` in both profiles. Remove only FCC power-link/floor logic; retain wireless `dc_icl`/`wlc_fcc`, USB, native JEITA/CV, charger negotiation and hardware protection.
- Keep service telemetry read-only with no artificial watt/SOC caps or USB-role writes. Add real display/Qi/quiet/USB thermal-zone inputs and CPU/GPU cooling states; log performance-state transitions.
- Regress the observed 45–47°C limiting range, 52/55°C emergency behavior, optional telemetry, read-only actuator fixtures and the withdrawn hysteresis failures. Keep semantic validation mandatory before packaging.
- Higher heat, battery aging and thermal-shutdown risk: this is not a routine-use recommendation, an unconditional unlock, an 18W/23W guarantee or a claim of completed real-device boot/charge validation. The logged 5V contract is a separate limitation.


## v1.2.2 — Fix HAL hysteresis overlap after reported boot failure

- Correct six overlapping hot-threshold release windows in VIRTUAL-SKIN, VIRTUAL-SKIN-HINT and VIRTUAL-SKIN-CPU-GPU: use 0.9/0.4°C hysteresis for the narrowed 1/0.5°C gaps.
- Keep the existing temperature thresholds, charging policy, native GBMS ownership and USB protections; do not raise safety limits to hide the parser error.
- Validate both HAL profiles' next-finite hot/cold threshold and hysteresis comparisons with float32 precision. Refuse packaging on semantic errors and add regression cases reproducing all six withdrawn-version failures.
- Withdraw v1.2.1's Release and installable assets after the boot-hang report. Parsing failure is confirmed in the source configuration; attribution of the complete device failure awaits startup logs.
- Experimental fix: build/CI checks do not prove an actual device boot, HAL readiness or charge-cycle safety. Recover by disabling the module first; no data wipe or slot switch is required by this fix.

## v1.2.1 — WITHDRAWN: reported boot failure

- Remove the inactive direct-current writer and every artificial wattage/SOC cap; native GBMS owns PD/PPS negotiation, JEITA, CV, health and termination.
- Replace the service with read-only, bounded telemetry and a non-mutating `--once` diagnostic. Missing optional nodes are reported as unavailable, not fatal; no guessed fallback or fake current readback.
- Use matching 43/45/47/49/52/55°C charging thresholds and gradual FCC states in both HAL profiles; retain USB/wireless protections and native raw-battery JEITA upper endpoint 550.
- Restore critical/emergency/shutdown performance thresholds without breaking threshold ordering or the original 140°C sentinel.
- Reject unsupported devices, API levels and vendor fingerprints at install time; add deterministic boundary/packaging regression tests.
- Correct earlier claims: supplied real-device logs prove 1.1.0/1.2.0 services exited at startup because the battery current-limit node is absent. Their observed charging rates cannot be credited to the service; downstream `gcpm` demand writes are not a safe fix.
- Experimental: no claimed speed gain, PPS power or complete real-device charge-cycle validation. No USB role, OTG, charger-mode, current or voltage writes.

## v1.2.0 — Balanced SOC-aware charging profile

- Request 16.5 W below 60% SOC, 16 W at 60–74%, 15 W at 75–84%, 12 W at 85–89%, and 6 W from 90%.
- Keep temperature tapering from 45 °C, 1 A at 50 °C, stop request at 55 °C, and resume below 52 °C.
- Fail closed if the battery temperature sensor cannot be read.
- Reassert the zero-current request while the high-temperature stop remains active.
- Keep the A17 thermal overlay and the battery/USB/SoC safety thresholds.
- **Experimental:** this version has not completed a real-device charge-cycle validation.

## v1.1.0 — GBMS 15 W assist

- Added a single-node battery current request with readback logging.
- Kept the +8 °C virtual-skin thermal overlay and battery protection thresholds.

## v1.0.0 — Initial A17 thermal overlay

- Added the A17 vendor thermal JSON overlay with a conservative virtual-skin threshold adjustment.
