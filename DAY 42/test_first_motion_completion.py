"""Targeted DAY42 tests for Owner wiring, profile alignment, and installer.

Does not re-run Stage B, MAVFTP, SD inventory, WEB MANUAL, USB, or HOLD audits.
Does not SSH, ARM, RELEASE, or install on the Pi.
"""
from __future__ import annotations

import io
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / 'first-motion'))
sys.path.insert(0, str(ROOT / 'DAY 34' / 'patches' / 'linear-motion'))

from install_first_motion import (  # noqa: E402
    STAGE_B_HOLD_RUNNER_SHA256,
    InstallRefused,
    install,
    rollback,
    sha256,
)
from owner_loop import ProductionTractionLoop  # noqa: E402
from owner_wiring import attach_owner_traction, build_traction_snapshot  # noqa: E402
from profile_alignment import HOLD_ONLY, MISSION, WEB_MANUAL, evaluate  # noqa: E402


LUA = HERE / 'first-motion' / 'ugv_auto_traction.lua'
CANDIDATE_RUNNER = HERE / 'package' / 'candidate' / 'hold_runner.py'
ORIGINAL_RUNNER = HERE / 'package' / 'original' / 'hold_runner.py'


class FakeBrake:
    def __init__(self, hold_only=True):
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
    def __init__(self):
        self.stop_latch = False
        self.inhibit_blocked = False
        self.traction_loop = None

    def traction_snapshot(self):
        return {}


class FakeProduction:
    def __init__(self, status=None):
        self._status = status or {}
        self.stop_latch = False
        self.storage_fault = False

    def status(self, *_args):
        return dict(self._status)


class FakeNav:
    def snapshot(self):
        return {'pose_fresh': True, 'tx_enabled': False, 's_m': 0.0, 'speed_m_s': 0.0, 'yaw_rad': 0.0}


class FakeReader:
    def __init__(self, now=20.0, armed=True):
        self.now = now
        hb = SimpleNamespace(base_mode=128 if armed else 0)
        self.messages = {'HEARTBEAT': (now, hb)}

    def clock(self):
        return self.now


class FakeEncoder:
    def __init__(self):
        self.seq = 3
        self.srcSystem = 255
        self.srcComponent = 190


class FailClosedLoop(unittest.TestCase):
    def test_missing_telemetry_stays_zero(self):
        owner = FakeOwner()
        loop = ProductionTractionLoop(
            owner, encoder=FakeEncoder(), reader=FakeReader(), brake=FakeBrake(False), nav=FakeNav())
        owner.traction_snapshot = lambda: {
            'operator_admission': True,
            'deployment_accepted': True,
            'mission_admission': True,
            'movement_permission': True,
            'inhibit': False,
            'brake_physical': 'RELEASED',
            'brake_observation': 'OPERATOR_PHYSICAL',
            'hardware_repair_confirmed': True,
            'pose_fresh': True,
            's_m': 0.0,
        }
        fd = io.BytesIO()
        loop.tick(fd)
        loop.start()
        view = loop.tick(fd)
        self.assertEqual(view['milliduty'], 0)

    def test_missing_inhibit_proof_stays_zero(self):
        owner = FakeOwner()
        loop = ProductionTractionLoop(
            owner, encoder=FakeEncoder(), reader=FakeReader(), brake=FakeBrake(False), nav=FakeNav())
        owner.traction_snapshot = lambda: {
            'telemetry_fresh': True,
            'operator_admission': True,
            'deployment_accepted': True,
            'mission_admission': True,
            'movement_permission': True,
            'brake_physical': 'RELEASED',
            'brake_observation': 'OPERATOR_PHYSICAL',
            'hardware_repair_confirmed': True,
            'pose_fresh': True,
            's_m': 0.0,
        }
        fd = io.BytesIO()
        loop.tick(fd)
        loop.start()
        view = loop.tick(fd)
        self.assertEqual(view['milliduty'], 0)


class ProfileAlignment(unittest.TestCase):
    def test_web_manual_keeps_traction_zero(self):
        view = evaluate({
            'service': 3, 'apply_only': 0, 'mode': 4, 'armed': False,
            'stop': False, 'hold_only': False, 'duty_limit': 0.02, 'steering': 0,
        })
        self.assertEqual(view['profile'], WEB_MANUAL)
        self.assertFalse(view['traction_allowed'])
        self.assertEqual(view['web_manual_traction'], 0)
        self.assertIn('WEB_MANUAL_TRACTION_ZERO', view['blocks'])

    def test_hold_only_blocks_mission(self):
        view = evaluate({
            'hold_only': True, 'apply_only': 1, 'mode': 4, 'stop': False,
            'duty_limit': 0.02, 'steering': 0,
        })
        self.assertEqual(view['profile'], HOLD_ONLY)
        self.assertFalse(view['traction_allowed'])

    def test_mission_requires_manual_and_does_not_auto_transition(self):
        blocked = evaluate({
            'service': 0, 'apply_only': 0, 'mode': 4, 'armed': True,
            'mission_lua': True, 'stop': False, 'duty_limit': 0.02, 'steering': 0,
            'auto_transition': True,
        })
        self.assertFalse(blocked['traction_allowed'])
        self.assertIn('PROFILE_TRANSITION_NOT_AUTOMATIC', blocked['blocks'])
        ready = evaluate({
            'service': 0, 'apply_only': 0, 'mode': 0, 'armed': True,
            'mission_lua': True, 'stop': False, 'duty_limit': 0.02, 'steering': 0,
            'movement_permission': True, 'inhibit': False,
            'brake_physical': 'RELEASED', 'brake_observation': 'OPERATOR_PHYSICAL',
        })
        self.assertEqual(ready['profile'], MISSION)
        self.assertTrue(ready['traction_allowed'])
        self.assertFalse(ready['auto_resume'])

    def test_web_manual_lua_protections_unchanged(self):
        text = (ROOT / 'DAY 41' / 'candidate' / 'ugv_brake.lua').read_text(encoding='utf-8')
        self.assertIn('vehicle:get_mode() ~= 4', text)
        self.assertIn('arming:is_armed()', text)
        self.assertIn('UGVB_SERVICE") ~= 3', text)


class OwnerWiring(unittest.TestCase):
    def test_unadmitted_attach_leaves_tick_unchanged(self):
        seen = []

        def owner_tick(fd):
            seen.append(fd)

        wrapped = attach_owner_traction(
            owner_tick, owner=FakeOwner(), reader=FakeReader(), encoder=FakeEncoder(),
            admitted=False)
        self.assertIs(wrapped, owner_tick)

    def test_hold_only_wiring_writes_zero_on_same_fd(self):
        owner = FakeOwner()
        production = FakeProduction({
            'stop_latch': False, 'movement_allowed': False, 'inhibit': True,
            'heartbeat_fresh': True, 'mode': 4,
        })
        seen = []

        def owner_tick(fd):
            seen.append(('owner', fd))

        fd = io.BytesIO()
        wrapped = attach_owner_traction(
            owner_tick, owner=owner, reader=FakeReader(armed=False), encoder=FakeEncoder(),
            brake=FakeBrake(True), nav=FakeNav(), production=production,
            inhibit_file=None, hold_only=True, admitted=True)
        wrapped(fd)
        self.assertEqual(seen, [('owner', fd)])
        self.assertEqual(owner.traction_loop.last_view['milliduty'], 0)
        self.assertGreater(len(fd.getvalue()), 0)

    def test_snapshot_fail_closed_without_permission_or_inhibit_clear(self):
        snap = build_traction_snapshot(
            production=FakeProduction({'movement_allowed': False, 'stop_latch': False}),
            brake=FakeBrake(True), nav=FakeNav(), hold_only=True)
        self.assertFalse(snap['movement_permission'])
        self.assertTrue(snap['inhibit'])
        self.assertIsNone(snap['brake_physical'])

    def test_candidate_runner_hooks_after_owner_tick_and_keeps_flag_off_by_default(self):
        original = ORIGINAL_RUNNER.read_text(encoding='utf-8')
        candidate = CANDIDATE_RUNNER.read_text(encoding='utf-8')
        self.assertEqual(sha256(ORIGINAL_RUNNER), STAGE_B_HOLD_RUNNER_SHA256)
        self.assertNotIn('--first-motion-traction', original)
        self.assertIn('--first-motion-traction', candidate)
        self.assertIn('attach_owner_traction', candidate)
        self.assertIn('if args.first_motion_traction:', candidate)
        self.assertIn('brake.tick(fd)', candidate)
        self.assertNotIn('serial.Serial', candidate)
        hook = candidate.split('reader.bench_tick = owner_tick', 1)[1]
        self.assertIn('attach_owner_traction', hook.split('stop_operations', 1)[0])


class LuaMissionGuards(unittest.TestCase):
    def test_mission_lua_requires_armed_manual_and_released_brake_command(self):
        text = LUA.read_text(encoding='utf-8')
        self.assertIn('arming:is_armed()', text)
        self.assertIn('UGVB_SERVICE") == 3', text)
        self.assertIn('UGVB_APPLY_ONLY") == 1', text)
        self.assertIn('brake_command_applied', text)
        self.assertIn('DUTY_LIMIT = 0.02', text)
        self.assertIn('vehicle:set_steering_and_throttle(0, duty)', text)
        self.assertNotIn('arming:arm', text)


class InstallerRollback(unittest.TestCase):
    def test_offline_install_and_rollback_restore_stage_b_sha(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hold = root / 'hold_runner.py'
            shutil.copy2(ORIGINAL_RUNNER, hold)
            installed = install(root, hold_runner=hold)
            self.assertEqual(installed['state'], 'INSTALLED_OFFLINE')
            self.assertFalse(installed['live_install'])
            self.assertFalse(installed['traction_flag'])
            self.assertNotEqual(sha256(hold), STAGE_B_HOLD_RUNNER_SHA256)
            self.assertTrue((root / 'payload' / 'owner_wiring.py').is_file())
            rolled = rollback(root, hold_runner=hold)
            self.assertEqual(rolled['state'], 'ROLLED_BACK_OFFLINE')
            self.assertEqual(sha256(hold), STAGE_B_HOLD_RUNNER_SHA256)
            self.assertFalse((root / 'payload').exists())

    def test_install_refuses_wrong_hold_runner_sha(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hold = root / 'hold_runner.py'
            hold.write_text('not-stage-b\n', encoding='utf-8')
            with self.assertRaises(InstallRefused):
                install(root, hold_runner=hold)


if __name__ == '__main__':
    unittest.main()
