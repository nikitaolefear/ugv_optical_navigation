"""Exercise the staged HMI bridge without an Owner, network, or device."""
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


def load(path):
    spec = importlib.util.spec_from_file_location('staged_bridge', path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {'pixhawk_telemetry': SimpleNamespace(PixhawkTelemetry=object)}):
        spec.loader.exec_module(module)
    return module


class StatusContract(unittest.TestCase):
    def result(self, production=None, state=None, pwm=None):
        routes = {'production-stop': production, 'state': state, 'owner-diagnostics': pwm}

        def open_url(url, timeout):
            payload = routes[url.rsplit('/', 1)[-1]]
            if payload is None:
                raise OSError('unavailable')
            return BytesIO(json.dumps(payload).encode())

        with patch.object(bridge, 'build_opener', return_value=SimpleNamespace(open=open_url)), \
                patch.object(bridge, 'enrich_web_brake', None):
            return bridge.TelemetryBridge.brakes(None)

    def production(self, isolated=None, mode='WEB_MANUAL'):
        return {'web_brake': {'mode': mode, 'release_blocker': None, 'apply_available': True},
                'movement_allowed': False, 'traction_readiness': {'ready': False},
                'physical_drive_interlocked': isolated}

    def pwm(self, age=0.1):
        return {'brake_pwm': {'servo_age_s': age, 'servo_state': 'FRESH',
                              'servo5_raw_us': 999, 'servo6_raw_us': 999}}

    def test_owner_down_is_explicit_without_claiming_pixhawk_or_isolation(self):
        result = self.result()
        self.assertFalse(result['owner_available'])
        self.assertIsNone(result['pixhawk_available'])
        self.assertIsNone(result['physical_drive_interlocked'])
        self.assertFalse(result['apply_available'])

    def test_hold_owner_up_pixhawk_down_with_telemetry_retained(self):
        result = self.result(self.production(mode='INACTIVE'),
                             {'heartbeat_reason': 'HEARTBEAT_STALE'}, self.pwm())
        self.assertTrue(result['owner_available'])
        self.assertFalse(result['pixhawk_available'])
        self.assertTrue(result['telemetry_fresh'])

    def test_fresh_heartbeat_and_stale_pwm_keep_apply_available(self):
        result = self.result(self.production(), {'heartbeat_age_s': 0.1}, self.pwm(age=4))
        self.assertTrue(result['pixhawk_available'])
        self.assertFalse(result['telemetry_fresh'])
        self.assertTrue(result['apply_available'])
        self.assertEqual(result['release_blocker'], 'BRAKE_PWM_UNCONFIRMED')

    def test_software_block_does_not_imply_physical_isolation(self):
        for isolation in (None, False, True, 'true', 1):
            result = self.result(self.production(isolation), {'heartbeat_age_s': 0.1}, self.pwm())
            self.assertFalse(result['movement_allowed'])
            self.assertFalse(result['traction_readiness']['ready'])
            self.assertIs(result['physical_drive_interlocked'],
                          isolation if type(isolation) is bool else None)


if __name__ == '__main__':
    bridge = load(Path(sys.argv.pop(1)))
    unittest.main()
