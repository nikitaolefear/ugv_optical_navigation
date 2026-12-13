"""Targeted STOP traction-cutoff tests. No SSH, ARM, RELEASE, or live TX."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / 'stop_traction_cutoff'))

from cutoff import DUTY_LIMIT, evaluate_cutoff, native_manual_conflict  # noqa: E402
from isolated_check import evaluate_isolated_check  # noqa: E402
from live_install_plan import evaluate_install_plan  # noqa: E402
from owner_cutoff import OwnerStopCutoff  # noqa: E402
from owner_hook import (  # noqa: E402
    OwnerCutoffHook,
    live_tx_allowed,
    maybe_enable_live_tx,
    persist_cutoff_install,
)
from persist import (  # noqa: E402
    persist_status,
    persistent_cutoff_installed,
    persistent_motion_admitted,
    run_markers_are_persistent_proof,
    write_persistent_install,
)
from wire import CUTOFF, WIRE_NAME, CutoffRefused, decode_cutoff, pack_cutoff  # noqa: E402

LUA = HERE / 'stop_traction_cutoff' / 'ugv_stop_cutoff.lua'
BRAKE_LUA = HERE / 'stop_traction_cutoff' / 'ugv_brake.lua'
HOLD_RUNNER = HERE / 'owner_candidate' / 'hold_runner.py'
START_HOLD = HERE / 'owner_candidate' / 'start_hold_only.py'
CANDIDATE_STOP = HERE / 'owner_candidate' / 'production_stop'
CUTOFF_SOURCES = (
    HERE / 'stop_traction_cutoff' / 'cutoff.py',
    CANDIDATE_STOP / 'cutoff.py',
)


def safe_ctx(**overrides):
    ctx = {
        'stop_latch': False,
        'gpio17_fresh': True,
        'gpio17_released': True,
        'inhibit': False,
        'disarmed': True,
        'hold': True,
        'mode': 4,
        'owner_fresh': True,
        'rc_fresh': True,
        'telemetry_fresh': True,
        'movement_permission': True,
        'heartbeat_fresh': True,
        'lease_fresh': True,
        'fault': False,
        'brake_apply_command': True,
        'physical_cd_isolated': True,
        'steering': 0,
        'direction': 'HOLD',
        'duty': 0.0,
        'previous_cutoff': False,
        'explicit_reset': False,
        'auto_resume': False,
    }
    ctx.update(overrides)
    return ctx


class CutoffTests(unittest.TestCase):
    def test_duty_limit_constant(self):
        self.assertEqual(DUTY_LIMIT, 0.02)

    def test_stop_zeros_both_vesc(self):
        decision = evaluate_cutoff(safe_ctx(stop_latch=True, duty=0.02, direction='FORWARD'))
        self.assertTrue(decision['cutoff'])
        self.assertEqual(decision['left_vesc_duty'], 0.0)
        self.assertEqual(decision['right_vesc_duty'], 0.0)
        self.assertIn('STOP', decision['reasons'])
        self.assertFalse(decision['auto_resume'])

    def test_unknown_is_cutoff(self):
        decision = evaluate_cutoff({})
        self.assertTrue(decision['cutoff'])
        self.assertEqual(decision['duty'], 0.0)

    def test_native_manual_forces_hold_and_disarm(self):
        decision = evaluate_cutoff(safe_ctx(mode=0, hold=False, duty=0.02))
        self.assertTrue(decision['cutoff'])
        self.assertTrue(decision['request_hold'])
        self.assertTrue(decision['request_disarm'])
        self.assertIn('NATIVE_MANUAL_THROTTLE_PATH', decision['reasons'])
        self.assertFalse(decision['lua_manual_throttle_override'])

    def test_over_limit_duty_refused(self):
        decision = evaluate_cutoff(safe_ctx(duty=0.03, direction='FORWARD'))
        self.assertTrue(decision['cutoff'])
        self.assertEqual(decision['duty'], 0.0)
        self.assertIn('DUTY_LIMIT', decision['reasons'])

    def test_turn_forbidden(self):
        decision = evaluate_cutoff(safe_ctx(steering=0.2, direction='LEFT'))
        self.assertTrue(decision['cutoff'])
        self.assertIn('TURN_FORBIDDEN', decision['reasons'])

    def test_no_automatic_resume(self):
        decision = evaluate_cutoff(safe_ctx(previous_cutoff=True, explicit_reset=False))
        self.assertTrue(decision['cutoff'])
        self.assertIn('NO_AUTOMATIC_RESUME', decision['reasons'])

    def test_conflict_record(self):
        conflict = native_manual_conflict()
        self.assertFalse(conflict['brake_lua_intercepts_throttle'])
        self.assertFalse(conflict['lua_set_steering_and_throttle_overrides_manual'])
        self.assertFalse(conflict['gpio17_cuts_vesc_commands'])
        self.assertFalse(conflict['mot_thr_max_is_vesc_duty_limit'])

    def test_wire_round_trip(self):
        packet = pack_cutoff(CUTOFF, now_s=1.25)
        decoded = decode_cutoff(packet)
        self.assertEqual(decoded['name'], WIRE_NAME)
        self.assertEqual(decoded['value'], CUTOFF)
        self.assertEqual(decoded['sys'], 255)
        self.assertEqual(decoded['comp'], 190)

    def test_owner_default_does_not_live_tx(self):
        owner = OwnerStopCutoff(live_tx=False)
        result = owner.tick(None, safe_ctx(stop_latch=True))
        self.assertTrue(result['cutoff'])
        self.assertEqual(result['written'], 0)
        self.assertFalse(result['live_tx'])
        self.assertFalse(result['live_set_mode_sent'])
        self.assertFalse(result['live_disarm_sent'])
        with self.assertRaises(Exception):
            owner.reset()

    def test_lua_contract(self):
        text = LUA.read_text(encoding='utf-8')
        self.assertIn('vehicle:set_mode(HOLD)', text)
        self.assertIn('arming:disarm()', text)
        self.assertIn('UGVSTOPC1', text)
        self.assertNotIn('vehicle:set_steering_and_throttle(', text)
        self.assertNotIn('arming:arm', text)

    def test_merged_brake_lua_is_single_autoload_candidate(self):
        text = BRAKE_LUA.read_text(encoding='utf-8')
        self.assertIn('UGVBRAKE03', text)
        self.assertIn('UGVSTOPC1', text)
        self.assertIn('vehicle:set_mode(STOP_HOLD_MODE)', text)
        self.assertIn('arming:disarm()', text)
        self.assertIn('set_output_pwm(94', text)
        self.assertIn('set_output_pwm(95', text)
        self.assertNotIn('vehicle:set_steering_and_throttle(', text)
        self.assertNotIn('arming:arm', text)
        self.assertIn('single autoload /APM/scripts/ugv_brake.lua', text)

    def test_cutoff_sources_do_not_import_linear_controller(self):
        for path in CUTOFF_SOURCES:
            text = path.read_text(encoding='utf-8')
            self.assertNotIn('from linear_controller', text)
            self.assertNotIn('import linear_controller', text)
            self.assertNotIn('VESC_DUTY_LIMIT', text)
            self.assertIn('DUTY_LIMIT = 0.02', text)

    def test_owner_hook_imports_without_linear_controller(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / 'production_stop'
            pkg.mkdir()
            (pkg / '__init__.py').write_text('', encoding='utf-8')
            for name in ('cutoff.py', 'wire.py', 'owner_cutoff.py', 'owner_hook.py', 'persist.py'):
                shutil.copyfile(CANDIDATE_STOP / name, pkg / name)
            script = (
                'import sys\n'
                'sys.modules["linear_controller"] = None\n'
                f'sys.path.insert(0, {str(root)!r})\n'
                'from production_stop.owner_hook import OwnerCutoffHook\n'
                'hook = OwnerCutoffHook(live_tx=False)\n'
                'assert hook.cutoff.live_tx is False\n'
                'print("IMPORT_OK")\n'
            )
            completed = subprocess.run(
                [sys.executable, '-c', script],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertIn('IMPORT_OK', completed.stdout)

    def test_owner_hook_default_live_tx_false(self):
        hook = OwnerCutoffHook(live_tx=False)
        result = hook.tick(None)
        self.assertFalse(result['live_tx'])
        self.assertEqual(result['written'], 0)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(live_tx_allowed(persist_dir=tmp))
        with self.assertRaises(CutoffRefused):
            OwnerCutoffHook(live_tx=True)
        with self.assertRaises(CutoffRefused):
            hook.enable_live_tx()

    def test_owner_candidate_calls_hook_after_brake_tick(self):
        text = HOLD_RUNNER.read_text(encoding='utf-8')
        self.assertIn('from production_stop.owner_hook import OwnerCutoffHook', text)
        self.assertIn('live_tx=False', text)
        brake_at = text.index('brake.tick(fd)')
        hook_at = text.index('stop_cutoff.tick(fd)')
        production_at = text.index('production.tick()')
        self.assertLess(brake_at, hook_at)
        self.assertLess(hook_at, production_at)
        start = START_HOLD.read_text(encoding='utf-8')
        self.assertNotIn('live_tx', start)
        self.assertNotIn('stop-cutoff-live-tx', start)
        self.assertIn('maybe_enable_live_tx', text)
        self.assertIn('enable_stop_cutoff_tx(stop_cutoff)', text)
        construct_at = text.index('stop_cutoff = OwnerCutoffHook(')
        startup_enable_at = text.index('enable_stop_cutoff_tx(stop_cutoff)')
        tick_enable_at = text.index('enable_stop_cutoff_tx(stop_cutoff)', startup_enable_at + 1)
        self.assertLess(construct_at, startup_enable_at)
        self.assertLess(tick_enable_at, hook_at)

    def test_no_markers_keeps_live_tx_false_and_no_ugvstopc1(self):
        hook = OwnerCutoffHook(live_tx=False)
        packets = []
        hook.cutoff.write = lambda fd, packet: packets.append(packet) or len(packet)
        with tempfile.TemporaryDirectory() as tmp:
            install = Path(tmp) / 'install-admitted'
            live = Path(tmp) / 'live-tx-admitted'
            self.assertFalse(maybe_enable_live_tx(
                hook, install_marker=install, live_tx_marker=live, persist_dir=tmp))
            result = hook.tick(1)
        self.assertFalse(result['live_tx'])
        self.assertEqual(result['written'], 0)
        self.assertEqual(packets, [])
        self.assertTrue(result['cutoff'])

    def test_markers_call_enable_live_tx_and_set_live_tx_true(self):
        hook = OwnerCutoffHook(live_tx=False)
        called = []
        original = hook.enable_live_tx

        def wrapped(**kwargs):
            called.append(kwargs)
            return original(**kwargs)

        hook.enable_live_tx = wrapped
        packets = []
        hook.cutoff.write = lambda fd, packet: packets.append(packet) or len(packet)
        with tempfile.TemporaryDirectory() as tmp:
            install = Path(tmp) / 'install-admitted'
            live = Path(tmp) / 'live-tx-admitted'
            install.write_text('admitted\n', encoding='utf-8')
            live.write_text('admitted\n', encoding='utf-8')
            self.assertTrue(maybe_enable_live_tx(
                hook, install_marker=install, live_tx_marker=live, persist_dir=tmp))
            result = hook.tick(1)
        self.assertEqual(len(called), 1)
        self.assertTrue(called[0]['install_admitted'])
        self.assertTrue(called[0]['live_tx_admitted'])
        self.assertTrue(result['live_tx'])
        self.assertGreater(result['written'], 0)
        decoded = decode_cutoff(packets[0])
        self.assertEqual(decoded['name'], WIRE_NAME)
        self.assertEqual(decoded['value'], CUTOFF)

    def test_missing_or_stale_evidence_remains_cutoff_with_live_tx(self):
        hook = OwnerCutoffHook(live_tx=False)
        packets = []
        hook.cutoff.write = lambda fd, packet: packets.append(packet) or len(packet)
        with tempfile.TemporaryDirectory() as tmp:
            install = Path(tmp) / 'install-admitted'
            live = Path(tmp) / 'live-tx-admitted'
            install.write_text('admitted\n', encoding='utf-8')
            live.write_text('admitted\n', encoding='utf-8')
            self.assertTrue(maybe_enable_live_tx(
                hook, install_marker=install, live_tx_marker=live, persist_dir=tmp))
            result = hook.tick(1)
        self.assertTrue(result['live_tx'])
        self.assertTrue(result['cutoff'])
        self.assertEqual(result['duty'], 0.0)
        self.assertTrue(result['decision']['cutoff'])
        self.assertIn('GPIO17_STALE', result['decision']['reasons'])
        stale = evaluate_cutoff(safe_ctx(lease_fresh=False, gpio17_fresh=False, duty=0.02))
        self.assertTrue(stale['cutoff'])
        self.assertEqual(stale['duty'], 0.0)

    def test_install_plan_blocked_without_remaining_admissions(self):
        result = evaluate_install_plan({}, {'hold': True, 'disarmed': True, 'stop_latch': True})
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertEqual(result['live_install'], 'NOT_RUN')
        self.assertFalse(result['live_tx_default'])
        self.assertEqual(result['autoload_lua'], '/APM/scripts/ugv_brake.lua')
        self.assertEqual(result['forbidden_second_autoload'], '/APM/scripts/ugv_stop_cutoff.lua')
        self.assertFalse(result['param_set']['web_direct_lua_install'])
        self.assertTrue(result['param_set']['install_web_release_15s_force_apply_only'])
        self.assertIn('LIVE_TX_SEPARATE_ADMISSION_REQUIRED', result['reasons'])
        self.assertEqual(result['live_motion'], 'BLOCKED')

    def test_isolated_check_blocked_without_admission(self):
        result = evaluate_isolated_check({}, {'disarmed': True, 'hold': True, 'stop_latch': True, 'inhibit': True, 'cd_isolated': True})
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertEqual(result['live_check'], 'NOT_RUN')
        self.assertEqual(result['live_motion'], 'BLOCKED')
        self.assertIn('SEPARATE_CUTOFF_CHECK_ADMISSION_REQUIRED', result['reasons'])

    def test_run_markers_are_not_persistent_proof(self):
        self.assertFalse(run_markers_are_persistent_proof())
        with tempfile.TemporaryDirectory() as tmp:
            persist = Path(tmp) / 'persist'
            run_dir = Path(tmp) / 'run'
            run_dir.mkdir()
            (run_dir / 'install-admitted').write_text('admitted\n', encoding='utf-8')
            (run_dir / 'live-tx-admitted').write_text('admitted\n', encoding='utf-8')
            self.assertFalse(persistent_cutoff_installed(persist))
            status = persist_status(
                persist,
                run_install_marker=run_dir / 'install-admitted',
                run_live_tx_marker=run_dir / 'live-tx-admitted',
            )
            self.assertFalse(status['run_markers_persistent_proof'])
            self.assertTrue(status['run_install_marker_present'])
            self.assertFalse(status['cutoff_installed'])
            self.assertTrue(status['traction_blocked'])
            self.assertFalse(status['motion_admitted'])

    def test_persistent_install_survives_simulated_reboot_without_motion(self):
        hook = OwnerCutoffHook(live_tx=False)
        packets = []
        hook.cutoff.write = lambda fd, packet: packets.append(packet) or len(packet)
        with tempfile.TemporaryDirectory() as tmp:
            persist = Path(tmp) / 'persist'
            run_dir = Path(tmp) / 'run'
            run_dir.mkdir()
            install = run_dir / 'install-admitted'
            live = run_dir / 'live-tx-admitted'
            install.write_text('admitted\n', encoding='utf-8')
            live.write_text('admitted\n', encoding='utf-8')
            persist_cutoff_install(
                hook, persist_dir=persist, install_admitted=True, live_tx_admitted=True)
            self.assertTrue(persistent_cutoff_installed(persist))
            self.assertFalse(persistent_motion_admitted(persist))
            install.unlink()
            live.unlink()
            hook_after = OwnerCutoffHook(live_tx=False)
            hook_after.cutoff.write = lambda fd, packet: packets.append(packet) or len(packet)
            self.assertTrue(maybe_enable_live_tx(
                hook_after,
                install_marker=install,
                live_tx_marker=live,
                persist_dir=persist,
            ))
            result = hook_after.tick(1)
        self.assertTrue(result['live_tx'])
        self.assertTrue(result['cutoff'])
        self.assertEqual(result['duty'], 0.0)
        self.assertTrue(result['traction_blocked'])
        self.assertFalse(result['motion_admitted'])
        self.assertFalse(result['auto_resume'])
        decoded = decode_cutoff(packets[-1])
        self.assertEqual(decoded['name'], WIRE_NAME)
        self.assertEqual(decoded['value'], CUTOFF)

    def test_missing_persist_after_reboot_stays_fail_closed(self):
        hook = OwnerCutoffHook(live_tx=False)
        packets = []
        hook.cutoff.write = lambda fd, packet: packets.append(packet) or len(packet)
        with tempfile.TemporaryDirectory() as tmp:
            persist = Path(tmp) / 'persist'
            persist.mkdir()
            (persist / 'install-record').write_text('corrupt\n', encoding='utf-8')
            self.assertFalse(maybe_enable_live_tx(
                hook,
                install_marker=Path(tmp) / 'missing-install',
                live_tx_marker=Path(tmp) / 'missing-live',
                persist_dir=persist,
            ))
            result = hook.tick(1)
        self.assertFalse(result['live_tx'])
        self.assertEqual(result['written'], 0)
        self.assertEqual(packets, [])
        self.assertTrue(result['cutoff'])
        self.assertTrue(result['traction_blocked'])

    def test_persist_write_requires_admission_and_never_admits_motion(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(CutoffRefused):
                write_persistent_install(tmp, install_admitted=True, live_tx_admitted=False)
            status = write_persistent_install(
                tmp, install_admitted=True, live_tx_admitted=True)
        self.assertTrue(status['cutoff_installed'])
        self.assertFalse(status['motion_admitted'])
        self.assertTrue(status['traction_blocked'])
        self.assertEqual(status['live_motion'], 'BLOCKED')

    def test_owner_rc_telemetry_permission_loss_is_cutoff(self):
        for field, reason in (
            ('owner_fresh', 'OWNER_STALE'),
            ('rc_fresh', 'RC_LOST'),
            ('telemetry_fresh', 'TELEMETRY_LOST'),
            ('movement_permission', 'MOVEMENT_PERMISSION'),
        ):
            decision = evaluate_cutoff(safe_ctx(**{field: False}))
            self.assertTrue(decision['cutoff'], field)
            self.assertEqual(decision['duty'], 0.0)
            self.assertIn(reason, decision['reasons'])

    def test_production_traction_cannot_bypass_cutoff(self):
        first_motion = HERE / 'first-motion'
        sys.path.insert(0, str(first_motion))
        from owner_traction_transport import OwnerTractionTransport, TractionRefused
        packets = []

        def make_transport():
            return OwnerTractionTransport(write=lambda fd, packet: packets.append(packet) or len(packet))

        admitted = {
            'stop': False,
            'cutoff_active': False,
            'owner_fresh': True,
            'rc_fresh': True,
            'heartbeat_fresh': True,
            'pose_fresh': True,
            'movement_permission': True,
            'inhibit': False,
            'fault': False,
            'telemetry_fresh': True,
            'brake_physical': 'RELEASED',
            'brake_observation': 'OPERATOR_PHYSICAL',
            'steering': 0,
            'direction': 'FORWARD',
            'now_s': 1.0,
            'mode': 4,
        }
        blocked = make_transport().publish(1, 0.02, dict(admitted, cutoff_active=True))
        self.assertEqual(blocked['milliduty'], 0)
        self.assertEqual(blocked['duty'], 0.0)
        self.assertIn('STOP_CUTOFF', blocked['blocks'])
        self.assertFalse(blocked['auto_resume'])
        owner_lost = make_transport().publish(1, 0.02, dict(admitted, owner_fresh=False))
        self.assertEqual(owner_lost['milliduty'], 0)
        self.assertIn('OWNER_LOST', owner_lost['blocks'])
        rc_lost = make_transport().publish(1, 0.02, dict(admitted, rc_fresh=False))
        self.assertEqual(rc_lost['milliduty'], 0)
        self.assertIn('RC_LOST', rc_lost['blocks'])
        tel_lost = make_transport().publish(1, 0.02, dict(admitted, telemetry_fresh=False))
        self.assertEqual(tel_lost['milliduty'], 0)
        self.assertIn('TELEMETRY_LOST', tel_lost['blocks'])
        no_perm = make_transport().publish(1, 0.02, dict(admitted, movement_permission=False))
        self.assertEqual(no_perm['milliduty'], 0)
        self.assertIn('MOVEMENT_PERMISSION', no_perm['blocks'])
        manual = make_transport().publish(1, 0.02, dict(admitted, mode=0, cutoff_active=True))
        self.assertEqual(manual['milliduty'], 0)
        self.assertIn('NATIVE_MANUAL_THROTTLE_PATH', manual['blocks'])
        transport = make_transport()
        with self.assertRaises(TractionRefused):
            transport.reset()
        over = make_transport().publish(1, 0.03, admitted)
        self.assertEqual(over['milliduty'], 0)

    def test_hold_runner_traction_attach_requires_cutoff_and_stays_default_off(self):
        text = HOLD_RUNNER.read_text(encoding='utf-8')
        start = START_HOLD.read_text(encoding='utf-8')
        self.assertIn('--first-motion-traction', text)
        self.assertIn('STOP_CUTOFF_REQUIRED', text)
        self.assertIn('stop_cutoff=stop_cutoff', text)
        self.assertNotIn('--first-motion-traction', start)
        lua = (HERE / 'first-motion' / 'ugv_auto_traction.lua').read_text(encoding='utf-8')
        self.assertIn('UGVSTOPC1', lua)
        self.assertIn('cutoff_latched', lua)
        self.assertIn('vehicle:set_mode(HOLD)', lua)
        self.assertIn('arming:disarm()', lua)
        self.assertNotIn('arming:arm', lua)


if __name__ == '__main__':
    unittest.main()
