# Changelog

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
