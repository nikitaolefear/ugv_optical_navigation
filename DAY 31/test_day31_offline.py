"""Offline DAY 31 checks. No Pixhawk, GPIO, ARM, or traction."""
import importlib.util
import os
import sys
import types
import unittest
from pathlib import Path
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock

REPO = Path(__file__).resolve().parents[1]
DAY30 = REPO / 'DAY 30'
PAYLOAD = REPO / 'DAY 31' / 'patches' / 'web-manual-service' / 'payload'
SRC = DAY30 / 'src'
# Full package (state, disarm_control). DAY 30/src has no state module.
# Brake modules under test are overlaid from DAY 30/src afterwards.
PACKAGE = Path(os.environ.get('DAY31_OWNER_FIXTURE', REPO.parent / 'web-ready' / 'payload'))

# disarm_control.engine imports fcntl at load. The tests only need Rejected/finite.
sys.modules.setdefault('fcntl', types.ModuleType('fcntl'))
sys.path.insert(0, str(PACKAGE))

from pymavlink.dialects.v20 import ardupilotmega as mav  # noqa: E402

import production_stop  # noqa: E402


def _overlay(modname, path):
    spec = importlib.util.spec_from_file_location(modname, path)
    module = importlib.util.module_from_spec(spec)
    module.__package__ = 'production_stop'
    sys.modules[modname] = module
    spec.loader.exec_module(module)
    return module


_overlay('production_stop.brake_link', SRC / 'production_stop' / 'brake_link.py')
_overlay('production_stop.bench_brake_link', SRC / 'production_stop' / 'bench_brake_link.py')
BenchBrakeLink = sys.modules['production_stop.bench_brake_link'].BenchBrakeLink


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


authority = _load('control_authority', PAYLOAD / 'production_stop' / 'control_authority.py')
manual = _load('web_manual_link', PAYLOAD / 'production_stop' / 'web_manual_link.py')
phase = _load('brake_test_phase', DAY30 / 'brake_test_phase.py')
WebManualBrakeLink = manual.WebManualBrakeLink


def _params(service=3):
    return {
        'UGVB_SERVICE': {'value': service},
        'UGVB_APPLY_ONLY': {'value': 0},
        'UGVB_CH_APPLY': {'value': 999},
        'UGVB_CH_RELEASE': {'value': 2000},
        'RC_OPTIONS': {'value': 34},
    }


def _stop():
    stop = Mock(storage_fault=False, committed_latch=True)
    stop.core.snapshot.return_value = SimpleNamespace(stop_latch=True)
    stop.bench.disarm_pending.return_value = False
    return stop


def _link(*, service=3, armed=False, rc=None, health=None):
    clock = {'now': 10.0}
    reader = SimpleNamespace(lock=RLock(), clock=lambda: clock['now'], heartbeat_safety_serial=7)
    disarm = Mock()
    base_mode = 128 if armed else 0
    disarm._heartbeat.side_effect = lambda t: (
        t, SimpleNamespace(base_mode=base_mode, custom_mode=4), (1, 1), 1, 0)

    def rc_snapshot():
        if rc is None:
            raise AssertionError('ELRS snapshot consulted')
        return rc()

    def rc_health():
        if health is None:
            raise AssertionError('ELRS health consulted')
        return health()

    link = WebManualBrakeLink(
        reader, disarm, _stop(), mav.MAVLink(None, 255, 190),
        parameters=lambda: _params(service),
        inhibited=lambda: True,
        write=lambda fd, raw: len(raw),
        rc_snapshot=rc_snapshot,
        rc_health=rc_health,
        diagnostic_armed=lambda: False,
    )
    link._clock = clock
    return link


def _ready(link):
    now = link._clock['now']
    link.observe_front('RELEASED', now)
    link.tick(None)
    link._clock['now'] = now + 0.05
    link.observe_front('RELEASED', link._clock['now'])
    link.tick(None)


class DiagnosticPreserved(unittest.TestCase):
    def test_day30_windows_and_go_gate_unchanged(self):
        self.assertEqual(BenchBrakeLink._release_s_web, 15.0)
        self.assertEqual(BenchBrakeLink._release_s_ch8, 3.0)
        original = (DAY30 / 'pixhawk' / 'ugv_brake.lua').read_text(encoding='utf-8')
        self.assertIn('assert(service == 0 or service == 1 or service == 2, "Invalid UGVB_SERVICE")',
                      original)
        self.assertNotIn('UGVWEBMAN1', original)
        self.assertNotIn('WEB_MANUAL', (DAY30 / 'src' / 'production_stop' / 'owner_bridge.py').read_text(encoding='utf-8'))
        self.assertIsNone(phase.go_release_blocker(
            1000.0, phase_path=DAY30 / 'missing-phase.json', armed_path=DAY30 / 'missing-armed.json'))

    def test_diagnostic_link_rejects_manual_profile(self):
        clock = {'now': 10.0}
        reader = SimpleNamespace(lock=RLock(), clock=lambda: clock['now'], heartbeat_safety_serial=1)
        disarm = Mock()
        disarm._heartbeat.side_effect = lambda t: (
            t, SimpleNamespace(base_mode=0, custom_mode=4), (1, 1), 1, 0)
        link = BenchBrakeLink(
            reader, disarm, _stop(), mav.MAVLink(None, 255, 190), lambda: None,
            parameters=lambda: _params(3), inhibited=lambda: True,
            write=lambda fd, raw: len(raw), web_direct=True,
            rc_interval_blocker=lambda: None, rc_health=lambda: None)
        link.observe_front('RELEASED', clock['now'])
        link.tick(None)
        self.assertEqual(link.phase, 'BENCH_WAIT_APPLY')
        self.assertEqual(link.wait_reason, 'BRAKE_UGVB_SERVICE_MISMATCH')

    def test_go_closed_still_blocks_diagnostic_release_gate(self):
        blocker = authority.manual_release_gate(
            manual=False, diagnostic_armed=True, go_blocker='BRAKE_TEST_GO_CLOSED', link_blocker=None)
        self.assertEqual(blocker, 'BRAKE_TEST_GO_CLOSED')


class WebManualPermit(unittest.TestCase):
    def test_owner_restart_and_mode_change_revoke_permit(self):
        link = _link()
        _ready(link)
        self.assertTrue(link.accept_web_release('req-1', 7))
        link.tick(None)
        link.owner_lost()
        self.assertIsNone(link.permit_id)
        self.assertFalse(link.keep_web_release('req-1', 7, link._clock['now']))
        restarted = _link()
        _ready(restarted)
        self.assertFalse(restarted.keep_web_release('req-1', 7, restarted._clock['now']))
        self.assertTrue(restarted.accept_web_release('req-2', 7))
        restarted.disarm._heartbeat.side_effect = lambda t: (
            t, SimpleNamespace(base_mode=0, custom_mode=0), (1, 1), 1, 0)
        restarted.tick(None)
        self.assertIsNone(restarted.permit_id)
        self.assertEqual(restarted.last_state, restarted.HOLD)

    def test_ready_without_elrs_and_without_fifteen_second_window(self):
        link = _link()
        _ready(link)
        self.assertEqual(link.phase, 'BENCH_READY')
        self.assertIsNone(link.web_release_blocker(link._clock['now']))
        self.assertTrue(link.accept_web_release('req-1', 7))
        self.assertIsNone(link.release_deadline)
        for _ in range(100):
            link._clock['now'] += 0.2
            self.assertTrue(link.keep_web_release('req-1', 7, link._clock['now']))
            link.observe_front('RELEASED', link._clock['now'])
            link.tick(None)
        self.assertEqual(link.phase, 'BENCH_RELEASE')
        self.assertIn(link.last_state, (link.RELEASE, link.KEEP))
        self.assertFalse(link.traction_ready())
        self.assertEqual(link.wire_name, b'UGVWEBMAN1')

    def test_ch8_and_elrs_loss_do_not_command_or_stop(self):
        seen = {'rc': False}

        def rc():
            seen['rc'] = True
            return {'at': 10.0, 'channels': {'3': 1500, '8': 2000}}

        link = _link(rc=rc, health=lambda: {'at': 10.0, 'present': 0, 'enabled': 0, 'health': 0})
        _ready(link)
        self.assertFalse(seen['rc'])
        link.accept_web_release('req-1', 7)
        link.tick(None)
        self.assertEqual(link.last_state, link.RELEASE)
        link._clock['now'] += 0.2
        link.keep_web_release('req-1', 7, link._clock['now'])
        link.observe_front('RELEASED', link._clock['now'])
        link.tick(None)
        self.assertEqual(link.phase, 'BENCH_RELEASE')
        self.assertFalse(seen['rc'])

    def test_keep_loss_applies_and_restore_does_not_release(self):
        link = _link()
        _ready(link)
        link.accept_web_release('req-1', 7)
        link.tick(None)
        link._clock['now'] += 0.4
        link.observe_front('RELEASED', link._clock['now'])
        link.tick(None)
        self.assertEqual(link.last_state, link.HOLD)
        self.assertIsNone(link.permit_id)
        self.assertFalse(link.keep_web_release('req-1', 7, link._clock['now']))
        link.tick(None)
        self.assertEqual(link.last_state, link.HOLD)
        link._clock['now'] += 0.05
        link.observe_front('RELEASED', link._clock['now'])
        link.tick(None)
        self.assertIsNone(link.fault_reason or link.web_release_blocker(link._clock['now']))
        self.assertTrue(link.accept_web_release('req-2', 7))
        link.tick(None)
        self.assertEqual(link.last_state, link.RELEASE)

    def test_apply_and_stop_beat_release(self):
        link = _link()
        _ready(link)
        link.accept_web_release('req-1', 7)
        link.tick(None)
        link.cancel_service('BENCH_STOP')
        link._clock['now'] += 0.05
        link.observe_front('RELEASED', link._clock['now'])
        link.tick(None)
        self.assertEqual(link.last_state, link.HOLD)
        link.accept_web_release('req-2', 7)
        link.tick(None)
        link.observe_front('PRESSED', link._clock['now'])
        link._clock['now'] += 0.05
        link.tick(None)
        self.assertEqual(link.last_state, link.HOLD)
        self.assertIsNone(link.permit_id)

    def test_wrong_profile_and_armed_and_diagnostic_stay_applied(self):
        mismatch = _link(service=2)
        _ready(mismatch)
        self.assertEqual(mismatch.phase, 'BENCH_WAIT_APPLY')
        self.assertEqual(mismatch.wait_reason, 'BRAKE_UGVB_SERVICE_MISMATCH')
        armed = _link(armed=True)
        _ready(armed)
        self.assertEqual(armed.phase, 'BENCH_WAIT_APPLY')
        self.assertEqual(armed.wait_reason, 'BENCH_PRECONDITION_LOST')
        link = _link()
        link.diagnostic_armed = lambda: True
        _ready(link)
        self.assertEqual(link.web_release_blocker(link._clock['now']), 'BRAKE_DIAGNOSTIC_ARMED')
        self.assertFalse(link.accept_web_release('req-1', 7))
        self.assertEqual(link.last_state, link.HOLD)


class AuthorityContract(unittest.TestCase):
    def _safe(self, **extra):
        gates = dict(explicit=True, disarmed=True, brakes_applied=True,
                     release_active=False, motion=False)
        gates.update(extra)
        return gates

    def test_one_source_and_no_failover_on_restore(self):
        latch = authority.AuthorityLatch()
        ok, reason = latch.engage('WEB_MANUAL', **self._safe())
        self.assertTrue(ok, reason)
        self.assertFalse(latch.release_permitted)
        self.assertTrue(latch.note_explicit_release('WEB_MANUAL'))
        self.assertFalse(latch.note_explicit_release('RC'))
        latch.on_source_lost()
        self.assertFalse(latch.release_permitted)
        current, permitted = latch.on_link_restored()
        self.assertEqual((current, permitted), ('WEB_MANUAL', False))
        ok, reason = latch.engage('RC', **self._safe(explicit=False))
        self.assertFalse(ok)
        self.assertEqual(reason, 'AUTHORITY_SWITCH_NOT_EXPLICIT')
        self.assertEqual(latch.current, 'WEB_MANUAL')
        ok, reason = latch.engage('AUTO', **self._safe(release_active=True))
        self.assertEqual(reason, 'AUTHORITY_SWITCH_NOT_APPLIED')
        self.assertFalse(latch.accepts_motion('WEB_MANUAL'))
        self.assertFalse(latch.accepts_motion('RC'))
        self.assertFalse(latch.accepts_motion('AUTO'))

    def test_elrs_loss_is_ignored_outside_rc(self):
        self.assertEqual(authority.elrs_loss_effect('WEB_MANUAL'), 'IGNORE')
        self.assertEqual(authority.elrs_loss_effect('AUTO'), 'IGNORE')
        self.assertEqual(authority.elrs_loss_effect('DIAGNOSTIC_WEB'), 'IGNORE')
        self.assertEqual(authority.elrs_loss_effect('RC'), 'SAFE_STOP')
        for name in authority.AUTHORITIES:
            self.assertEqual(authority.source_loss_effect(name), 'SAFE_STOP')
        self.assertNotIn('ELRS_LOST', authority.auto_failsafe_causes())

    def test_manual_skips_go_unless_diagnostic_is_armed(self):
        self.assertIsNone(authority.manual_release_gate(
            manual=True, diagnostic_armed=False, go_blocker=None, link_blocker=None))
        self.assertEqual(authority.manual_release_gate(
            manual=True, diagnostic_armed=True, go_blocker=None, link_blocker=None),
            'BRAKE_DIAGNOSTIC_ARMED')
        self.assertEqual(authority.manual_release_gate(
            manual=True, diagnostic_armed=True, go_blocker='BRAKE_TEST_GO_CLOSED', link_blocker=None),
            'BRAKE_DIAGNOSTIC_ARMED')

    def test_pi_independence_starts_unverified(self):
        status, missing = authority.pi_independence_status(None)
        self.assertEqual(status, 'UNVERIFIED')
        self.assertIn('EVIDENCE_ABSENT', missing)
        status, missing = authority.pi_independence_status({})
        self.assertEqual(status, 'UNVERIFIED')
        self.assertIn('raspberry_pi_not_in_command_path', missing)
        evidence = {name: True for name in authority.PI_INDEPENDENCE_FLAGS}
        evidence['reviewed_by'] = 'reviewed-procedure'
        status, missing = authority.pi_independence_status(evidence)
        self.assertEqual((status, missing), ('VERIFIED', []))
        self.assertFalse((REPO / 'DAY 31' / 'pi-independence-evidence.json').exists())

    def test_elrs_return_is_possible_only_on_the_manual_wire(self):
        ok, reasons = authority.web_elrs_coexistence(
            service=3, servo5_function=94, servo6_function=95, rc_options=34, wire_name='UGVWEBMAN1')
        self.assertTrue(ok, reasons)
        ok, reasons = authority.web_elrs_coexistence(
            service=2, servo5_function=94, servo6_function=95, rc_options=34, wire_name='UGVWEBBR01')
        self.assertFalse(ok)
        self.assertIn('UGVB_SERVICE_NOT_WEB_MANUAL', reasons)
        ok, reasons = authority.web_elrs_coexistence(
            service=3, servo5_function=94, servo6_function=95, rc_options=0, wire_name='UGVWEBMAN1')
        self.assertIn('MAVLINK_RC_OVERRIDE_NOT_BANNED', reasons)

    def test_owner_patch_keeps_apply_ahead_of_go_and_does_not_drop_diagnostic_gate(self):
        text = (PAYLOAD / 'production_stop' / 'owner_bridge.py').read_text(encoding='utf-8')
        compile(text, 'owner_bridge.py', 'exec')
        apply_at = text.index("operation == 'BRAKE_APPLY'")
        go_at = text.index('go_release_blocker(self.reader.clock())')
        self.assertLess(apply_at, go_at)
        self.assertIn('elif go_block:', text)
        self.assertIn('manual_release_gate(', text)
        self.assertIn("mode = 'WEB_MANUAL'", text)
        lua = (PAYLOAD / 'pixhawk' / 'ugv_brake.lua').read_text(encoding='utf-8')
        self.assertIn('local web_window = 15000', lua)
        self.assertIn('if direct and authorized then web_started = received end', lua)
        self.assertIn('or service == 3', lua)


if __name__ == '__main__':
    unittest.main(verbosity=2)
