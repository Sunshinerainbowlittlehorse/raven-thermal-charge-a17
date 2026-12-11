"""Consumer-visible regression tests. All hardware paths are isolated fixtures."""
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest
import sys

ROOT = Path(__file__).resolve().parents[1]
SHELL = shutil.which('sh')
sys.path.insert(0, str(ROOT / 'tools'))
from validate_thermal import validate_config


@unittest.skipUnless(SHELL, 'POSIX sh is required (Git for Windows or Linux)')
class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='raven-test-', dir=ROOT.parent)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ps = self.root / 'power_supply'
        self.cdev = self.root / 'cooling'
        self.log = self.root / 'monitor.log'
        self.role = self.root / 'power_role'
        self.role.write_text('source [sink]\n', newline='\n')
        self.values = {
            'battery/status': 'Charging', 'battery/temp': '390',
            'battery/capacity': '21', 'battery/voltage_now': '4000000',
            'battery/current_now': '-3200000', 'usb/online': '1',
            'usb/voltage_now': '9000000', 'usb/current_now': '1800000',
            'gcpm/charge_type': 'Fast', 'gcpm/constant_charge_current_max': '5000000',
            'gcpm_pps/online': '0',
            'tcpm-source-psy-i2c-max77759tcpc/voltage_max': '9000000',
            'tcpm-source-psy-i2c-max77759tcpc/current_max': '2000000',
            'tcpm-source-psy-i2c-max77759tcpc/usb_type': 'C [PD] PD_PPS',
        }
        for name, value in self.values.items():
            self.put(name, value)
        for name in ('fcc', 'dc_icl', 'wlc_fcc', 'usbc-port'):
            f = self.cdev / name / 'cur_state'
            f.parent.mkdir(parents=True)
            f.write_text('0\n', newline='\n')
        self.source = (ROOT / 'service.sh').read_text(encoding='utf-8')
        for old, new in {
            '/data/local/tmp/raven_thermal_charge_a17.log': self.log.as_posix(),
            '/sys/class/power_supply': self.ps.as_posix(),
            '/dev/thermal/cdev-by-name': self.cdev.as_posix(),
            '/sys/class/typec/port0/power_role': self.role.as_posix(),
        }.items():
            self.source = self.source.replace(old, new)

    def put(self, name, value):
        p = self.ps / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(value + '\n', newline='\n')

    def run_service(self, prefix='', once=True):
        return subprocess.run(
            [SHELL, '-s', '--', *(['--once'] if once else [])],
            input=prefix + '\n' + self.source + '\n', text=True,
            capture_output=True, timeout=10, check=True,
        )

    def snapshots(self):
        return {str(p): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.root.rglob('*') if p.is_file() and p != self.log}

    def test_adapter_and_soc_do_not_impose_caps_or_write_actuators(self):
        for volts, amps, pps in ((5000000, 3000000, 0), (9000000, 2000000, 0),
                                 (11000000, 3000000, 1), (20000000, 5000000, 1)):
            for soc in (0, 21, 59, 60, 74, 75, 84, 85, 89, 90, 100):
                with self.subTest(volts=volts, soc=soc):
                    self.put('battery/capacity', str(soc))
                    self.put('gcpm_pps/online', str(pps))
                    self.put('tcpm-source-psy-i2c-max77759tcpc/voltage_max', str(volts))
                    self.put('tcpm-source-psy-i2c-max77759tcpc/current_max', str(amps))
                    before = self.snapshots()
                    out = self.run_service().stdout
                    self.assertIn(f'contract_uV={volts} contract_uA={amps}', out)
                    self.assertIn(f'pps_online={pps}', out)
                    self.assertIn('battery_uA_signed=-3200000', out)
                    self.assertIn('monitor_only', out)
                    self.assertEqual(before, self.snapshots())
                    self.assertFalse(self.log.exists())

    def test_temperature_status_and_faults_are_reported_without_fabrication(self):
        for temp, health in (('549', 'native'), ('550', 'hot_native_protection_required'),
                             ('520', 'native'), ('519', 'native'),
                             ('-5', 'cold_native_protection_required'),
                             ('', 'sensor_fault'), ('bad', 'sensor_fault'),
                             ('--5', 'sensor_fault'), ('999999999999', 'sensor_fault')):
            for status in ('Charging', 'Not charging', 'Full', 'Discharging', ''):
                with self.subTest(temp=temp, status=status):
                    self.put('battery/status', status)
                    self.put('battery/temp', temp)
                    out = self.run_service().stdout
                    self.assertIn(f'health={health}', out)
                    self.assertIn(f'temp_dC={temp or "unavailable"} ', out)
                    self.assertIn(f'status={status or "unavailable"} ', out)

    def test_missing_readonly_and_lower_native_demand_are_nonfatal(self):
        # Old battery/constant_charge_current_max intentionally never exists.
        for name in ('gcpm/constant_charge_current_max', 'gcpm_pps/online', 'battery/temp'):
            (self.ps / name).unlink()
        out = self.run_service().stdout
        self.assertIn('demand_uA=unavailable', out)
        self.assertIn('health=sensor_fault', out)
        self.assertIn('pps_online=unavailable', out)
        self.put('gcpm/constant_charge_current_max', '900000')
        (self.ps / 'gcpm/constant_charge_current_max').chmod(0o444)
        self.put('gcpm/charge_type', 'Taper')
        out = self.run_service().stdout
        self.assertIn('demand_uA=900000', out)
        self.assertIn('phase=Taper', out)
        self.assertEqual((self.ps / 'gcpm/constant_charge_current_max').read_text(), '900000\n')

    def test_continuous_unplug_hot_hold_recovery_and_periodic_logging(self):
        status = shlex.quote((self.ps / 'battery/status').as_posix())
        temp = shlex.quote((self.ps / 'battery/temp').as_posix())
        usb = shlex.quote((self.ps / 'usb/online').as_posix())
        prefix = f'''n=0
sleep() {{
 n=$((n+1))
 case "$n" in
  1) printf '550\\n' > {temp} ;;
  2) printf 'Not charging\\n' > {status} ;;
  3) printf '520\\n' > {temp} ;;
  4) printf '519\\n' > {temp}; printf 'Charging\\n' > {status} ;;
  5) printf 'Discharging\\n' > {status}; printf '0\\n' > {usb} ;;
  6) printf 'Charging\\n' > {status}; printf '1\\n' > {usb} ;;
  20) exit 0 ;;
 esac
}}
'''
        self.run_service(prefix, once=False)
        lines = self.log.read_text().splitlines()
        self.assertTrue(any('health=hot_native_protection_required' in s for s in lines))
        self.assertTrue(any('status=Not charging' in s for s in lines))
        self.assertTrue(any('status=Discharging usb_online=0' in s for s in lines))
        # A sample must recur even if the charging state stays unchanged for 60s.
        normal = [s for s in lines if 'status=Charging' in s and 'health=native' in s]
        self.assertGreaterEqual(len(normal), 3)

    def test_log_rotation_unwritable_log_and_duplicate_once_leave_no_control_state(self):
        self.log.write_text('old\n' * 17000, newline='\n')
        self.run_service('sleep() { exit 0; }', once=False)
        self.assertEqual(self.log.with_suffix('.log.1').read_text(), 'old\n' * 17000)
        self.assertLess(self.log.stat().st_size, 2048)
        self.log.unlink()
        self.log.mkdir()  # Logging fails but the monitor must not stop running.
        self.run_service('n=0; sleep() { n=$((n+1)); [ "$n" -lt 3 ] || exit 0; }', once=False)
        before = self.snapshots()
        self.run_service()
        self.run_service()
        self.assertEqual(before, self.snapshots())


class ThermalTests(unittest.TestCase):
    def test_matching_charge_curves_and_protection_boundaries(self):
        configs = [json.loads((ROOT / 'system/vendor/etc' / n).read_text()) for n in
                   ('thermal_info_config.json', 'thermal_info_config_charge.json')]
        curves = []
        for cfg in configs:
            self.assertEqual(validate_config(cfg), [], 'Pixel HAL must accept every hysteresis window')
            by_name = {s['Name']: s for s in cfg['Sensors']}
            self.assertEqual(by_name['battery']['HotThreshold'][-1], '60.0')
            charge = by_name['VIRTUAL-SKIN-CHARGE']
            self.assertTrue(charge['Hidden'])
            self.assertFalse(charge.get('Monitor', False))
            self.assertEqual(charge['HotThreshold'], ['NAN', '43.0', '45.0', '47.0', '49.0', '52.0', '55.0'])
            self.assertEqual((charge['PollingDelay'], charge['PassiveDelay']), (5000, 2000))
            fcc = next(c for c in charge['BindedCdevInfo'] if c['CdevRequest'] == 'fcc')
            self.assertEqual(fcc['LimitInfo'], [0, 1, 2, 3, 4, 4, 4])
            self.assertEqual(fcc['CdevFloorWithPowerLink'], [0, 0, 1, 2, 3, 4, 4])
            for c in charge['BindedCdevInfo']:
                self.assertTrue(all(a <= b for a, b in zip(c['CdevFloorWithPowerLink'], c['LimitInfo'])))
            for sensor in cfg['Sensors']:
                finite = [float(t) for t in sensor.get('HotThreshold', []) if str(t) != 'NAN']
                self.assertEqual(finite, sorted(finite), sensor['Name'])
            curves.append((charge['HotThreshold'], charge['HotHysteresis'], charge['BindedCdevInfo'][0]['LimitInfo']))
            # Model inclusive HAL thresholds without heating a device.
            self.assertEqual(sum(t <= 54.9 for t in map(float, charge['HotThreshold'][1:])), 5)
            self.assertEqual(sum(t <= 55.0 for t in map(float, charge['HotThreshold'][1:])), 6)
            usb = by_name['VIRTUAL-USB-THROTTLING']
            self.assertEqual(usb['Coefficient'], ['40000', '4500', '9000'])
            self.assertEqual(usb['BindedCdevInfo'][0]['LimitInfo'], [0, 0, 0, 0, 1, 1, 1])
        self.assertEqual(curves[0], curves[1])

    def test_rejects_withdrawn_performance_hysteresis_windows(self):
        # v1.2.1 had sorted thresholds but six invalid release windows.
        sensors = []
        for name, thresholds in (
            ('VIRTUAL-SKIN', ['NAN', 43, 45, 46, 46.5, 52, 55]),
            ('VIRTUAL-SKIN-HINT', ['NAN', 41, 45, 46, 46.5, 52, 55]),
            ('VIRTUAL-SKIN-CPU-GPU', ['NAN', 41, 45, 46, 46.5, 52, 140]),
        ):
            sensors.append({'Name': name, 'HotThreshold': thresholds,
                            'HotHysteresis': [0, 1.9, 1.9, 1.9, 1.4, 1.9, 1.9]})
        errors = validate_config({'Sensors': sensors})
        self.assertEqual(len(errors), 6)
        for name in ('VIRTUAL-SKIN', 'VIRTUAL-SKIN-HINT', 'VIRTUAL-SKIN-CPU-GPU'):
            self.assertEqual(sum(name + ' Hot' in error for error in errors), 2)

    def test_hal_next_finite_boundary_equality_and_invalid_entries(self):
        for direction, thresholds in (
            ('Hot', ['NAN', 43, 'NAN', 45, 'NAN', 'NAN', 'NAN']),
            ('Cold', ['NAN', 45, 'NAN', 43, 'NAN', 'NAN', 'NAN']),
        ):
            sensor = {'Name': 'fixture', direction + 'Threshold': thresholds,
                      direction + 'Hysteresis': [0, 0, 0, 2, 0, 0, 0]}
            self.assertEqual(validate_config({'Sensors': [sensor]}), [])
            sensor[direction + 'Hysteresis'][3] = 2.1
            self.assertEqual(len(validate_config({'Sensors': [sensor]})), 1)
            sensor[direction + 'Hysteresis'][3] = 'NAN'
            self.assertEqual(len(validate_config({'Sensors': [sensor]})), 1)
            sensor[direction + 'Hysteresis'] = [0]
            self.assertEqual(len(validate_config({'Sensors': [sensor]})), 1)



@unittest.skipUnless(SHELL, 'POSIX sh is required')
class InstallerTests(unittest.TestCase):
    def test_supported_build_installs_and_wrong_builds_are_rejected(self):
        with tempfile.TemporaryDirectory(prefix='raven-install-test-', dir=ROOT.parent) as tmp:
            root = Path(tmp)
            (root / 'service.sh').write_text('#!/system/bin/sh\n', newline='\n')
            for name in ('thermal_info_config.json', 'thermal_info_config_charge.json'):
                (root / name).write_text('{}')
            source = (ROOT / 'customize.sh').read_text().replace('/vendor/etc/', root.as_posix() + '/')
            for device, sdk, fingerprint, success in (
                ('raven', '37', 'google/raven/raven:17/CP3A.261005.002.A1/1:user/release-keys', True),
                ('oriole', '37', 'google/raven/raven:17/CP3A.261005.002.A1/1:user/release-keys', False),
                ('raven', '36', 'google/raven/raven:17/CP3A.261005.002.A1/1:user/release-keys', False),
                ('raven', '37', 'google/raven/raven:17/OTHER/1:user/release-keys', False),
            ):
                with self.subTest(device=device, sdk=sdk, fp=fingerprint):
                    prefix = f'''MODPATH={shlex.quote(root.as_posix())}
getprop() {{
 case "$1" in
  ro.product.vendor.device) echo {shlex.quote(device)} ;;
  ro.build.version.sdk) echo {shlex.quote(sdk)} ;;
  ro.vendor.build.fingerprint) echo {shlex.quote(fingerprint)} ;;
 esac
}}
abort() {{ echo "$1" >&2; exit 64; }}
ui_print() {{ printf '%s\\n' "$1"; }}
'''
                    result = subprocess.run([SHELL], input=prefix+source+'\n', text=True, capture_output=True, timeout=5)
                    self.assertEqual(result.returncode == 0, success, result.stderr)
            (root / 'thermal_info_config_charge.json').unlink()
            good = prefix.replace('OTHER', 'CP3A.261005.002.A1')
            result = subprocess.run([SHELL], input=good+source+'\n', text=True, capture_output=True, timeout=5)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Vendor charging config missing', result.stderr)


if __name__ == '__main__':
    unittest.main()
