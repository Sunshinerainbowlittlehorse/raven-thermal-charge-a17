# Changelog

## v1.2.1 — Native charger-adaptive policy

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
