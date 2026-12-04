"""Offline tests for the FIRST-RUN motion candidate (first-auto.patch applied to the DAY 30 owner)."""
import json
import math
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pymavlink.dialects.v20 import ardupilotmega as mav

from disarm_control.engine import Rejected
from production_stop.first_run_motion import FirstRunAdmission, MissionBrakeLink, load_grant
from stop_latch_test.diagnostics import Diagnostics
from stop_latch_test.externalnav import static_planar_message
from stop_latch_test.hold_runner import parse_args

HOLD, KEEP, RELEASE = 0, 1, 2


class MissionBrakeTests(unittest.TestCase):
    def setUp(self):
        self.now, self.wall = 100.0, 1_000_000.0
        self.armed, self.mode, self.pwm, self.throttle, self.rc_ok = False, 4, 999, 1500, True
        self.servo_pair, self.gate, self.still, self.latched = (999, 999), 'ADMITTED', True, False
        self.stop_reasons, self.inhibited, self.packets = (), False, []
        hb = lambda: SimpleNamespace(base_mode=128 if self.armed else 0, custom_mode=self.mode)
        self.reader = SimpleNamespace(lock=RLock(), clock=lambda: self.now, heartbeat_safety_serial=0,
                                      state='READING', source=(1, 1))
        self.reader.messages = _Messages(lambda: (self.now, hb()))
        self.disarm = Mock()
        self.disarm._heartbeat.side_effect = lambda now: (now, hb(), (1, 1), 1, 0)
        self.stop = Mock(storage_fault=False)
        self.stop.core.snapshot.side_effect = lambda: SimpleNamespace(
            stop_latch=self.latched, reasons=self.stop_reasons)
        type(self.stop).committed_latch = property(lambda _: self.latched)
        self.stop.bench.disarm_pending.return_value = False
        admission = FirstRunAdmission(
            self.reader, self.stop, {'expires_at_unix': self.wall + 600}, wall_clock=lambda: self.wall,
            local_position=lambda: dict(at=self.now, vn_mps=0., ve_mps=0. if self.still else .3),
            pose_samples=self.samples)
        self.link = MissionBrakeLink(
            self.reader, self.disarm, self.stop, mav.MAVLink(None, 255, 190),
            lambda: {'at': self.now, 'channels': {'3': self.throttle, '8': self.pwm}},
            write=self.write, admission=admission, mission_gate=lambda now: self.gate,
            servo=lambda: dict(at=self.now, servo5_raw_us=self.servo_pair[0], servo6_raw_us=self.servo_pair[1]),
            release_inhibited=lambda: self.inhibited,
            parameters=lambda: {key: {'value': value} for key, value in {
                'UGVB_APPLY_ONLY': 0, 'RCMAP_THROTTLE': 3, 'UGVB_CH_APPLY': 999, 'UGVB_CH_RELEASE': 2000,
                'RC8_OPTION': 0, 'RC3_TRIM': 1500, 'RC3_DZ': 30, 'RC_OPTIONS': 2, 'MODE_CH': 0}.items()},
            rc_health=lambda: dict(at=self.now, present=65536, enabled=65536,
                                   health=65536 if self.rc_ok else 0))
        self.stop.brake = self.link

    def samples(self):
        return [SimpleNamespace(acquired_at=self.now - .7 + .1 * i, x_m=0. if self.still else .05 * i, y_m=0.)
                for i in range(8)]

    def write(self, fd, raw):
        packet, = mav.MAVLink(None).parse_buffer(raw)
        self.assertEqual(packet.name, 'UGVBRAKE03')
        self.packets.append(packet.value)
        return len(raw)

    def tick(self, elapsed=.11):
        self.now += elapsed
        self.link.tick(None)

    def ready_armed(self):
        self.tick()
        self.assertEqual(self.link.phase, 'MISSION_READY')
        self.assertIsNone(self.link.reset_blocker(self.now))
        self.assertIsNone(self.link.arm_blocker(self.now))
        self.assertTrue(self.link.readiness(self.now)['ready'])
        self.armed = True
        self.tick()
        self.assertEqual(self.packets[-1], HOLD)

    def released(self):
        self.ready_armed()
        self.pwm = 2000
        self.tick()
        self.assertEqual((self.packets[-1], self.link.phase), (RELEASE, 'MISSION_AUTHORIZED'))
        self.servo_pair = (2000, 2000)
        self.tick()
        self.assertEqual((self.packets[-1], self.link.phase), (KEEP, 'MISSION_RELEASED'))
        self.assertFalse(self.link.traction_ready())
        for _ in range(10):
            self.tick()
        self.assertTrue(self.link.traction_ready())

    def assert_applied(self, reason):
        self.tick()
        self.assertEqual((self.packets[-1], self.link.phase, self.link.fault_reason),
                         (HOLD, 'MISSION_FINISHED', reason))
        self.assertFalse(self.link.traction_ready())
        self.assertFalse(self.link.readiness(self.now)['ready'])
        released = self.packets.count(RELEASE)
        self.latched, self.pwm, self.armed, self.mode = False, 999, True, 4
        self.tick()
        self.pwm = 2000
        for _ in range(3):
            self.tick()
        self.assertEqual(self.packets.count(RELEASE), released, 'no second release in one Owner run')

    def test_full_run_auto_then_mission_end_applies(self):
        self.released()
        self.mode, self.gate = 10, 'RUNNING'
        self.tick()
        self.assertEqual(self.packets[-1], KEEP)
        self.assertTrue(self.link.readiness(self.now)['ready'])
        self.mode = 4
        self.assert_applied('MISSION_END_HOLD')

    def test_disarmed_ch8_release_never_releases(self):
        self.tick()
        self.pwm = 2000
        for _ in range(5):
            self.tick()
        self.assertNotIn(RELEASE, self.packets)
        self.assertEqual(self.link.arm_blocker(self.now), 'BRAKE_CH8_APPLY_REQUIRED')

    def test_arm_requires_ch8_apply_first(self):
        self.pwm = 2000
        self.tick()
        self.assertEqual(self.link.phase, 'MISSION_WAIT_APPLY')
        self.assertEqual(self.link.arm_blocker(self.now), 'MISSION_BRAKE_NOT_READY')
        self.assertEqual(self.link.readiness(self.now)['reason'], 'BRAKE_CH8_APPLY_REQUIRED')

    def test_stop_latch_applies(self):
        self.released()
        self.mode, self.gate = 10, 'RUNNING'
        self.tick()
        self.latched = True
        self.assert_applied('STOP_LATCH')

    def test_gpio_stop_input_applies(self):
        self.released()
        self.stop_reasons = ('FRONT_PRESSED',)
        self.assert_applied('STOP_INPUT_FRONT_PRESSED')

    def test_rc_loss_applies(self):
        self.released()
        self.rc_ok = False
        self.assert_applied('BRAKE_RC_LINK_UNAVAILABLE')

    def test_throttle_off_neutral_applies(self):
        self.released()
        self.throttle = 1600
        self.assert_applied('BRAKE_THROTTLE_NOT_NEUTRAL')

    def test_ch8_apply_applies(self):
        self.released()
        self.pwm = 999
        self.assert_applied('CH8_LEFT_RELEASE')

    def test_navigation_fault_stops_mission_and_applies(self):
        self.released()
        self.mode, self.gate = 10, 'RUNNING'
        self.tick()
        self.gate = 'STOP'
        self.assert_applied('MISSION_STOPPED')

    def test_disarm_applies(self):
        self.released()
        self.armed = False
        self.assert_applied('DISARMED')

    def test_mode_change_applies(self):
        self.released()
        self.mode = 0
        self.assert_applied('MODE_NOT_HOLD_OR_AUTO')

    def test_owner_lease_gap_applies(self):
        self.released()
        self.tick(.36)
        self.assertEqual(self.link.fault_reason, 'BRAKE_OWNER_LEASE_LOST')
        self.assertEqual(self.packets[-1], HOLD)

    def test_heartbeat_loss_ends_cycle_without_recovery(self):
        self.released()
        heartbeat = self.disarm._heartbeat.side_effect
        self.disarm._heartbeat.side_effect = Rejected('link lost')
        self.tick()
        self.assertEqual(self.link.fault_reason, 'OWNER_LINK_LOST')
        self.assertIsNone(self.link.last_sent)
        self.disarm._heartbeat.side_effect = heartbeat
        self.tick()
        self.assertEqual(self.packets[-1], HOLD)

    def test_grant_expiry_and_inhibit_apply(self):
        self.released()
        self.wall += 601
        self.assert_applied('MOTION_GRANT_EXPIRED')
        self.setUp()
        self.released()
        self.inhibited = True
        self.assert_applied('BRAKE_RELEASE_INHIBITED')

    def test_auto_before_release_is_refused(self):
        self.ready_armed()
        self.mode = 10
        self.assertEqual(self.link.readiness(self.now)['reason'], 'BRAKE_RELEASE_NOT_COMMANDED')
        self.assert_applied('MODE_NOT_HOLD_BEFORE_RELEASE')

    def test_release_window_expires_without_ch8(self):
        self.ready_armed()
        for _ in range(int(self.link.PREMOTION_S / .11) + 1):
            self.tick()
        self.assertEqual(self.link.fault_reason, 'RELEASE_WINDOW_EXPIRED')

    def test_auto_must_start_within_window(self):
        self.released()
        while self.link.phase == 'MISSION_RELEASED':
            self.tick()
        self.assertEqual(self.link.fault_reason, 'AUTO_NOT_STARTED')

    def test_missing_pwm_readback_applies(self):
        self.ready_armed()
        self.pwm = 2000
        self.tick()
        for _ in range(14):
            self.tick()
        self.assertEqual(self.link.fault_reason, 'RELEASE_NOT_COMMANDED')
        self.assertFalse(self.link.traction_ready())

    def test_release_requires_stationary_and_admitted_mission(self):
        self.ready_armed()
        self.still = False
        self.pwm = 2000
        self.tick()
        self.assertEqual(self.packets[-1], HOLD)
        self.still, self.gate = True, 'STOP'
        self.tick()
        self.assertEqual(self.packets[-1], HOLD)
        self.assertNotIn(RELEASE, self.packets)

    def test_arm_blockers(self):
        self.tick()
        self.gate = 'STOP'
        self.assertEqual(self.link.arm_blocker(self.now), 'MISSION_NOT_ADMITTED')
        self.gate, self.servo_pair = 'ADMITTED', (2000, 2000)
        self.assertEqual(self.link.arm_blocker(self.now), 'BRAKE_APPLY_NOT_COMMANDED')
        self.servo_pair, self.still = (999, 999), False
        self.assertEqual(self.link.arm_blocker(self.now), 'NOT_STATIONARY')

    def test_reset_conditions_from_observed_vehicle(self):
        self.tick()
        conditions = self.link.admission.reset_conditions()
        self.assertEqual((conditions.disarmed, conditions.stationary, conditions.hold_confirmed,
                          conditions.stop_transaction_idle), (True, True, True, True))
        self.mode = 10
        self.assertFalse(self.link.admission.reset_conditions().hold_confirmed)

    def test_web_release_and_reset_release_are_refused(self):
        self.tick()
        self.assertEqual(self.link.web_release_blocker(self.now), 'MISSION_RELEASE_IS_CH8_ONLY')
        self.link.begin_release('reset')
        self.pwm = 2000
        self.tick()
        self.assertNotIn(RELEASE, self.packets)


class _Messages(dict):
    def __init__(self, heartbeat):
        super().__init__()
        self.heartbeat = heartbeat

    def get(self, key, default=None):
        return self.heartbeat() if key == 'HEARTBEAT' else super().get(key, default)


class GrantTests(unittest.TestCase):
    def grant(self, **changes):
        base = dict(profile='FIRST_RUN_MOTION_2M', boot_id='boot', issued_at_unix=1000., expires_at_unix=2000.,
                    operator_confirmed={k: True for k in ('estop_in_hand', 'helper_at_estop', 'area_clear',
                                                          'no_payload', 'ch8_deadman_operator')})
        base.update(changes)
        return base

    def load(self, grant, mode=0o100644, uid=0, now=1500.):
        with TemporaryDirectory() as root:
            path = Path(root) / 'grant.json'
            path.write_text(json.dumps(grant))
            with patch.object(Path, 'lstat', return_value=SimpleNamespace(st_mode=mode, st_uid=uid)):
                return load_grant(path, 'boot', now)

    def test_valid_grant(self):
        self.assertEqual(self.load(self.grant())['profile'], 'FIRST_RUN_MOTION_2M')

    def test_rejected_grants(self):
        confirmed = self.grant()['operator_confirmed']
        for grant, now in ((self.grant(boot_id='other'), 1500.), (self.grant(), 2000.),
                           (self.grant(expires_at_unix=3000.), 1500.),
                           (self.grant(operator_confirmed=dict(confirmed, no_payload=False)), 1500.),
                           (self.grant(profile='FIRST_RUN'), 1500.)):
            with self.assertRaises(ValueError):
                self.load(grant, now=now)
        for mode, uid in ((0o100666, 0), (0o100644, 1000), (0o120777, 0)):
            with self.assertRaises(PermissionError):
                self.load(self.grant(), mode=mode, uid=uid)


class MotionWriterTests(unittest.TestCase):
    def test_nav_motion_grant_is_separate_from_isolated_grants(self):
        now, origin = 50., dict(latitude_deg=45.1, longitude_deg=15.1, altitude_msl_m=100.)
        params = {k: {'value': v} for k, v in {
            'AHRS_EKF_TYPE': 3, 'EK3_ENABLE': 1, 'EK3_SRC_OPTIONS': 0, 'EK3_SRC2_POSXY': 6, 'EK3_SRC2_YAW': 6,
            'EK3_SRC2_POSZ': 1, 'EK3_SRC2_VELXY': 0, 'VISO_TYPE': 1, 'VISO_QUAL_MIN': 0,
            'VISO_POS_X': 0, 'VISO_POS_Y': 0, 'VISO_POS_Z': 0, 'EK3_SRC1_POSZ': 1, 'EK3_SRC1_VELZ': 0,
            'EK3_SRC1_VELXY': 0, 'EK3_SRC2_VELZ': 0, 'EK3_SRC3_POSZ': 1, 'EK3_SRC3_VELZ': 0,
            'EK3_SRC3_VELXY': 0}.items()}
        grant = dict(expires_monotonic=now + 600, ekf_origin_wgs84_msl=[45.1, 15.1, 100.],
                     datum_to_ekf_ned=[1., 2., 0.])
        record = {'sha256': {'marker_map.json':
                             'b1a0707d53614c83869e4adffd5ab0d82a9a593969cc1fd606c4b0fabe49039d'},
                  'nav_mission': dict(grant, vesc_physically_isolated=True),
                  'nav_motion': dict(grant, profile='FIRST_RUN_MOTION_2M')}
        pose = dict(acquired_at=now - .05, x=.5, y=0., q=[1., 0., 0., 0.])
        message = static_planar_message(pose, now, origin, params, record, mission_session=True, motion=True)
        self.assertTrue(math.isclose(message.x, 1.5) and math.isclose(message.y, 2.))
        self.assertIsNotNone(static_planar_message(pose, now, origin, params, record, mission_session=True))
        for motion_grant in (None, dict(grant, vesc_physically_isolated=True),
                             dict(grant, profile='FIRST_RUN_MOTION_2M', expires_monotonic=now + 1801)):
            changed = dict(record, nav_motion=motion_grant) if motion_grant else {
                k: v for k, v in record.items() if k != 'nav_motion'}
            self.assertIsNone(static_planar_message(pose, now, origin, params, changed,
                                                    mission_session=True, motion=True))


class ReadbackEpochTests(unittest.TestCase):
    def diagnostics(self, keep):
        reader = SimpleNamespace(lock=RLock(), clock=lambda: 1., heartbeat_safety_serial=0, link_serial=0)
        diagnostics = Diagnostics(reader, mav.MAVLink(None, 255, 190), ch8_readback=True,
                                  keep_readback_while_armed=keep)
        diagnostics.rc, diagnostics.params['UGVB_CH_APPLY'] = {'at': 1.}, {'value': 999}
        return reader, diagnostics

    def test_armed_heartbeats_keep_readback_only_in_motion_profile(self):
        reader, diagnostics = self.diagnostics(True)
        reader.heartbeat_safety_serial = 7
        diagnostics._refresh_readback_epoch()
        self.assertEqual((diagnostics.readback_epoch, diagnostics.rc), (7, {'at': 1.}))
        self.assertIn('UGVB_CH_APPLY', diagnostics.params)
        reader.heartbeat_safety_serial, reader.link_serial = 8, 1
        diagnostics._refresh_readback_epoch()
        self.assertIsNone(diagnostics.rc)
        self.assertEqual(diagnostics.params, {})
        reader, diagnostics = self.diagnostics(False)
        reader.heartbeat_safety_serial = 1
        diagnostics._refresh_readback_epoch()
        self.assertIsNone(diagnostics.rc)


class ProfileTests(unittest.TestCase):
    ARGS = ['--journal', 'unused', '--web-disarm-socket', 'unused', '--web-disarm-db', 'unused',
            '--web-disarm-client-uid', '999', '--web-disarm-client-gid', '983',
            '--functional-brake-boot-id', 'boot', '--web-arm-boot-id', 'boot', '--externalnav-tx',
            '--observe-brake-pwm', '--navigation-readback', '--dynamic-mission-profile', 'profile.json',
            '--local-position-interval-us', '100000', '--mission-admission-marker', '/run/ugv-first-run/admission',
            '--first-run-motion-grant', '/run/ugv-first-run/motion-grant.json']

    def test_complete_profile_parses(self):
        self.assertTrue(parse_args(self.ARGS).first_run_motion_grant)

    def test_incomplete_or_mixed_profiles_are_rejected(self):
        drop = lambda flag, n=1: [a for i, a in enumerate(self.ARGS)
                                  if not any(self.ARGS[j] == flag for j in range(max(0, i - n + 1), i + 1))]
        invalid = [drop('--web-arm-boot-id', 2), drop('--observe-brake-pwm'), drop('--externalnav-tx'),
                   drop('--mission-admission-marker', 2), drop('--navigation-readback'),
                   self.ARGS + ['--brake-hold-only'], self.ARGS + ['--nav-mission-tx'],
                   self.ARGS + ['--isolated-brake-cycle', 'VESC_ISOLATED_OPERATOR_PRESENT'],
                   self.ARGS + ['--first-run-auto-bench'], self.ARGS + ['--navigation-hold-watchdog'],
                   [a if a != '100000' else '0' for a in self.ARGS],
                   [a for a in self.ARGS if a not in ('--first-run-motion-grant',
                                                      '/run/ugv-first-run/motion-grant.json')]]
        for args in invalid:
            with self.subTest(args=args), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                parse_args(args)


if __name__ == '__main__':
    unittest.main(verbosity=2)
