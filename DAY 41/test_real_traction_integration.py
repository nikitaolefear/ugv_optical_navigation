"""Targeted tests for DAY41 traction Owner-loop, ARM state, and brake coordination.

Does not re-run Stage B, MAVFTP, SD inventory, or WEB MANUAL audits.
Does not open a Pixhawk serial, ARM, RELEASE, or move hardware."""
from __future__ import annotations

import io
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'DAY 41' / 'real-traction'))
sys.path.insert(0, str(ROOT / 'DAY 34' / 'patches' / 'linear-motion'))

from brake_traction import HARDWARE_BLOCKER, BrakeTractionCoordinator  # noqa: E402
from controlled_mission_state import ControlledMissionState, MissionPhase  # noqa: E402
from owner_loop import (  # noqa: E402
    ProductionTractionLoop,
    attach_production_traction,
    bind_serial_tick,
)
from owner_traction_transport import (  # noqa: E402
    TractionRefused,
    decode_named_value_int,
    pack_milliduty,
)


def _admitted(**extra):
    snap = {
        'stop': False,
        'fault': False,
        'hold_only': False,
        'heartbeat_fresh': True,
        'armed': True,
        'operator_admission': True,
        'deployment_accepted': True,
        'mission_admission': True,
        'movement_permission': True,
        'brake_physical': 'RELEASED',
        'brake_observation': 'OPERATOR_PHYSICAL',
        'hardware_repair_confirmed': True,
        'pose_fresh': True,
        's_m': 0.0,
        'speed_m_s': 0.0,
        'yaw_rad': 0.0,
        'telemetry_fresh': True,
        'inhibit': False,
        'tx_enabled': False,
        'release_active': False,
        'steering': 0,
        'pwm_is_proof': False,
        'ack_is_proof': False,
    }
    snap.update(extra)
    return snap


class FakeBrake:
    def __init__(self, hold_only=False):
        self.hold_only = hold_only
        self.applies = []

    def traction_ready(self):
        return False

    def arbiter_state(self, now=0, **_kwargs):
        return dict(stop=False, fresh=True, brake='APPLY', traction=0)

    def apply(self):
        self.applies.append('APPLY')
        return 'REQUESTED'


class FakeOwner:
    def __init__(self, extra=None):
        self.stop_latch = False
        self.inhibit_blocked = False
        self._extra = extra or {}

    def traction_snapshot(self):
        return dict(self._extra)


class FakeNav:
    def __init__(self, pose_fresh=True):
        self._fresh = pose_fresh

    def snapshot(self):
        return {'pose_fresh': self._fresh, 'tx_enabled': False, 'sent': 0}


class FakeReader:
    def __init__(self, now=10.0, armed=False):
        self.now = now
        self.set_armed(armed)

    def clock(self):
        return self.now

    def set_armed(self, armed):
        hb = SimpleNamespace(base_mode=128 if armed else 0, custom_mode=0, autopilot=3, type=10)
        self.messages = {'HEARTBEAT': (self.now, hb)}


class FakeEncoder:
    def __init__(self, seq=0):
        self.seq = seq
        self.srcSystem = 255
        self.srcComponent = 190


class MissionState(unittest.TestCase):
    def test_hold_only_keeps_disarmed_gate(self):
        state = ControlledMissionState()
        view = state.observe(_admitted(hold_only=True, armed=True))
        self.assertEqual(view['phase'], MissionPhase.HOLD_DISARMED.value)
        self.assertFalse(view['allow_nonzero'])
        self.assertFalse(view['arm_commanded'])

    def test_disarmed_zeros_even_with_admissions(self):
        state = ControlledMissionState()
        view = state.observe(_admitted(armed=False, hold_only=False))
        self.assertEqual(view['phase'], MissionPhase.DISARMED_GATE.value)
        self.assertFalse(view['allow_nonzero'])

    def test_arm_without_admissions_is_not_traction(self):
        state = ControlledMissionState()
        view = state.observe(_admitted(hold_only=False, operator_admission=False))
        self.assertEqual(view['phase'], MissionPhase.ARMED_UNADMITTED.value)
        self.assertFalse(view['allow_nonzero'])
        self.assertIn('ARM_WITHOUT_ADMISSION', view['reason'])

    def test_ready_then_enabled_then_stop_no_resume(self):
        state = ControlledMissionState()
        ready = state.observe(_admitted(hold_only=False))
        self.assertEqual(ready['phase'], MissionPhase.MISSION_READY.value)
        state.start()
        enabled = state.observe(_admitted(hold_only=False))
        self.assertEqual(enabled['phase'], MissionPhase.TRACTION_ENABLED.value)
        self.assertTrue(enabled['allow_nonzero'])
        state.observe(_admitted(hold_only=False, stop=True))
        self.assertEqual(state.phase, MissionPhase.STOPPED)
        with self.assertRaises(RuntimeError):
            state.start()


class BrakeCoordination(unittest.TestCase):
    def test_pwm_and_ack_are_not_release(self):
        coord = BrakeTractionCoordinator(FakeBrake(hold_only=False), SimpleNamespace(
            servo_pwm={'servo5_raw_us': 2000, 'servo6_raw_us': 2000}))
        pwm = coord.physical({'brake_physical': 'RELEASED', 'pwm_is_proof': True})
        self.assertEqual(pwm['physical'], 'UNKNOWN')
        self.assertEqual(pwm['reason'], 'PWM_OR_ACK_NOT_PROOF')
        self.assertFalse(pwm['motion_ok'])
        ack = coord.physical({'brake_physical': 'RELEASED', 'ack_is_proof': True})
        self.assertEqual(ack['reason'], 'PWM_OR_ACK_NOT_PROOF')

    def test_mock_is_not_release(self):
        coord = BrakeTractionCoordinator(FakeBrake(hold_only=False))
        proof = coord.physical({'brake_physical': 'RELEASED', 'source': 'MOCK'})
        self.assertEqual(proof['reason'], 'MOCK_NOT_PROOF')
        self.assertFalse(proof['motion_ok'])

    def test_missing_sensor_is_hardware_blocker(self):
        coord = BrakeTractionCoordinator(FakeBrake(hold_only=False))
        proof = coord.physical({})
        self.assertEqual(proof['reason'], HARDWARE_BLOCKER)
        self.assertEqual(proof['hardware_blocker'], HARDWARE_BLOCKER)
        self.assertFalse(proof['motion_ok'])

    def test_operator_physical_release_allows_motion_flag_only(self):
        coord = BrakeTractionCoordinator(FakeBrake(hold_only=False))
        proof = coord.physical({
            'brake_physical': 'RELEASED',
            'brake_observation': 'OPERATOR_PHYSICAL',
        })
        self.assertEqual(proof['physical'], 'RELEASED')
        self.assertTrue(proof['motion_ok'])
        self.assertFalse(proof['pwm_is_proof'])

    def test_stop_requests_apply_not_release(self):
        brake = FakeBrake(hold_only=False)
        coord = BrakeTractionCoordinator(brake)
        self.assertEqual(coord.request_apply('STOP'), 'APPLY_REQUESTED')
        self.assertEqual(brake.applies, ['APPLY'])

    def test_hold_only_blocks_motion(self):
        coord = BrakeTractionCoordinator(FakeBrake(hold_only=True))
        blocks = coord.motion_blocks({
            'brake_physical': 'RELEASED',
            'brake_observation': 'OPERATOR_PHYSICAL',
        })
        self.assertIn('HOLD_ONLY', blocks)


class OwnerLoop(unittest.TestCase):
    def setUp(self):
        self.owner = FakeOwner()
        self.reader = FakeReader(now=20.0, armed=False)
        self.encoder = FakeEncoder(seq=7)
        self.brake = FakeBrake(hold_only=True)
        self.nav = FakeNav()
        self.fd = io.BytesIO()

    def _loop(self, hold_only=True, extra=None):
        self.brake.hold_only = hold_only
        self.owner._extra = extra or {}
        return attach_production_traction(
            self.owner, encoder=self.encoder, reader=self.reader,
            brake=self.brake, nav=self.nav,
        )

    def test_hold_only_writes_zero_on_existing_fd(self):
        loop = self._loop(hold_only=True)
        view = loop.tick(self.fd)
        self.assertEqual(view['milliduty'], 0)
        self.assertEqual(view['phase'], 'HOLD_DISARMED')
        self.assertTrue(view['written'])
        self.assertGreater(view['bytes'], 0)
        self.assertFalse(view['mock'])
        self.assertEqual(decode_named_value_int(view['packet'])['value'], 0)

    def test_shares_encoder_seq_with_brake_stream(self):
        loop = self._loop(hold_only=True)
        before = self.encoder.seq
        loop.tick(self.fd)
        self.assertEqual(self.encoder.seq, (before + 1) % 256)

    def test_integer_owner_fd_uses_os_write(self):
        loop = self._loop(hold_only=True)
        recv, send = os.pipe()
        try:
            view = loop.tick(send)
            self.assertTrue(view['written'])
            raw = os.read(recv, 64)
            decoded = decode_named_value_int(raw)
            self.assertEqual(decoded['sys'], 255)
            self.assertEqual(decoded['comp'], 190)
            self.assertEqual(decoded['value'], 0)
        finally:
            os.close(recv)
            os.close(send)

    def test_bind_serial_tick_reuses_same_fd(self):
        seen = []

        def owner_tick(fd):
            seen.append(('owner', fd))

        loop = self._loop(hold_only=True)
        wrapped = bind_serial_tick(owner_tick, loop)
        wrapped(self.fd)
        self.assertEqual(seen, [('owner', self.fd)])
        self.assertIs(loop.last_fd, self.fd)

    def test_does_not_open_a_second_port(self):
        source = Path(__file__).resolve().parents[1] / 'DAY 41' / 'real-traction' / 'owner_loop.py'
        text = source.read_text(encoding='utf-8')
        self.assertNotIn('serial.Serial', text)
        self.assertNotIn('os.open(', text)
        self.assertIn('Does not open a second serial port', text)

    def test_arm_without_admission_stays_zero(self):
        extra = _admitted(hold_only=False, operator_admission=False)
        extra.pop('hold_only')
        loop = self._loop(hold_only=False, extra=extra)
        self.reader.set_armed(True)
        view = loop.tick(self.fd)
        self.assertEqual(view['milliduty'], 0)
        self.assertEqual(view['phase'], 'ARMED_UNADMITTED')

    def test_admitted_armed_mission_writes_forward_milliduty(self):
        extra = _admitted(hold_only=False)
        extra.pop('hold_only')
        loop = self._loop(hold_only=False, extra=extra)
        self.reader.set_armed(True)
        ready = loop.tick(self.fd)
        self.assertEqual(ready['phase'], 'MISSION_READY')
        self.assertEqual(ready['milliduty'], 0)
        loop.start()
        view = loop.tick(self.fd)
        self.assertEqual(view['phase'], 'TRACTION_ENABLED')
        self.assertEqual(view['milliduty'], 200)
        self.assertFalse(view['auto_resume'])

    def test_stop_has_priority_and_requests_apply(self):
        extra = _admitted(hold_only=False)
        extra.pop('hold_only')
        loop = self._loop(hold_only=False, extra=extra)
        self.reader.set_armed(True)
        loop.tick(self.fd)
        loop.start()
        loop.tick(self.fd)
        self.owner.stop_latch = True
        view = loop.tick(self.fd)
        self.assertEqual(view['milliduty'], 0)
        self.assertIn(view.get('reason'), ('STOP', 'STOP'))
        self.assertEqual(self.brake.applies[-1], 'APPLY')
        with self.assertRaises((TractionRefused, RuntimeError)):
            loop.start()

    def test_pwm_proof_does_not_enable_traction(self):
        extra = _admitted(hold_only=False, pwm_is_proof=True)
        extra.pop('hold_only')
        loop = self._loop(hold_only=False, extra=extra)
        self.reader.set_armed(True)
        loop.tick(self.fd)
        loop.start()
        view = loop.tick(self.fd)
        self.assertEqual(view['milliduty'], 0)

    def test_close_writes_zero_and_does_not_resume(self):
        extra = _admitted(hold_only=False)
        extra.pop('hold_only')
        loop = self._loop(hold_only=False, extra=extra)
        self.reader.set_armed(True)
        loop.tick(self.fd)
        loop.start()
        loop.tick(self.fd)
        loop.close()
        self.assertTrue(loop.closed)
        later = loop.tick(self.fd)
        self.assertEqual(later['milliduty'], 0)
        self.assertEqual(getattr(self.owner, 'traction_loop', None), None)

    def test_second_attach_refused(self):
        self._loop(hold_only=True)
        with self.assertRaises(TractionRefused):
            attach_production_traction(
                self.owner, encoder=self.encoder, reader=self.reader,
                brake=self.brake, nav=self.nav,
            )

    def test_shared_seq_after_external_brake_write(self):
        loop = self._loop(hold_only=True)
        pack_milliduty(0, now_s=1.0, encoder=self.encoder)
        before = self.encoder.seq
        loop.tick(self.fd)
        self.assertEqual(self.encoder.seq, (before + 1) % 256)


if __name__ == '__main__':
    unittest.main()
