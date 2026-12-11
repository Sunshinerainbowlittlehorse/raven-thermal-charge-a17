"""Check Pixel Thermal HAL threshold/hysteresis invariants before packaging.

Mirrors ParseSensorInfo in Pixel thermal/utils/thermal_info.cpp: compare each
finite threshold with the next finite threshold's hysteresis release point.
This is NOT a full HAL parser or a substitute for a real boot smoke test.
"""
import argparse
import json
import math
from pathlib import Path
import struct
import sys


def float32(value):
    # JsonCpp converts thresholds to float. Preserve the HAL's comparison precision.
    return struct.unpack('f', struct.pack('f', float(value)))[0]


def validate_config(config, source='<config>'):
    errors = []
    sensors = config.get('Sensors')
    if not isinstance(sensors, list) or not sensors:
        return [f'{source}: Sensors must be a nonempty array']
    for sensor in sensors:
        name = sensor.get('Name', '<unnamed>')
        for direction in ('Hot', 'Cold'):
            thresholds = sensor.get(direction + 'Threshold', [])
            hysteresis = sensor.get(direction + 'Hysteresis', [])
            if not thresholds:
                thresholds = ['NAN'] * 7
            if not hysteresis:
                hysteresis = [0.0] * 7
            if len(thresholds) != 7 or len(hysteresis) != 7:
                errors.append(f'{source}: {name} {direction}: expected seven severity entries')
                continue
            try:
                ts = [float32(t) for t in thresholds]
                hs = [float32(h) for h in hysteresis]
            except (ValueError, TypeError, OverflowError, struct.error):
                errors.append(f'{source}: {name} {direction}: invalid numeric entry')
                continue
            if any(math.isinf(t) for t in ts) or any(not math.isfinite(h) or h < 0 for h in hs):
                errors.append(f'{source}: {name} {direction}: invalid threshold or hysteresis')
                continue
            finite = [(i, t) for i, t in enumerate(ts) if not math.isnan(t)]
            for (j, earlier), (k, later) in zip(finite, finite[1:]):
                release = float32(later - hs[k] if direction == 'Hot' else later + hs[k])
                overlap = earlier > release if direction == 'Hot' else earlier < release
                if overlap:
                    errors.append(
                        f'{source}: {name} {direction} threshold {j} overlaps {k}: '
                        f'{earlier:g} vs release {release:g} (threshold={later:g}, hysteresis={hs[k]:g})'
                    )
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paths', nargs='*', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1] / 'system/vendor/etc'
    paths = args.paths or [root / n for n in ('thermal_info_config.json', 'thermal_info_config_charge.json')]
    errors = []
    for path in paths:
        try:
            config = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError) as error:
            errors.append(f'{path}: {error}')
            continue
        errors.extend(validate_config(config, str(path)))
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    print(f'Pixel HAL threshold/hysteresis validation: PASS ({len(paths)} profiles)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
