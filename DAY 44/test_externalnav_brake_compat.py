"""Offline DAY44: ExternalNav TX + accepted SERVICE MODE hold_runner.

Keeps SERVICE enter guard and automatic current-hold-only. Allows TX with
HOLD-only or VESC_ISOLATED_WEB_MANUAL only. Other isolated cycles stay TX-off.
"""
from __future__ import annotations

import importlib.util
import os
import sys
import types
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock


ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = (
    ROOT / 'DAY 43' / 'drive_setup' / 'candidate' / 'live_hold_runner.py',
    ROOT / 'DAY 43' / 'drive_setup' / 'candidate' / 'owner' / 'stop_latch_test' / 'hold_runner.py',
)

HOLD_BASE = [
    '--journal', 'unused',
    '--web-disarm-socket', 'unused',
    '--web-disarm-db', 'unused',
    '--web-disarm-client-uid', '999',
    '--web-disarm-client-gid', '983',
    '--functional-brake-boot-id', 'boot',
    '--brake-hold-only',
    '--observe-brake-pwm',
]

# Payload-only imports are unavailable offline; stub them for parse_args only.
_STUB_MODULES = (
    'werkzeug',
    'werkzeug.serving',
    'web_hmi',
    'web_hmi.app',
    'web_hmi.pixhawk_telemetry',
    'web_hmi.pixhawk_owner_client',
    'vesc_rtdata',
    'vesc_conf',
    'stop_latch_test',
    'stop_latch_test.hold_bench',
    'stop_latch_test.bench_motor_test',
    'stop_latch_test.motor_test_journal',
    'stop_latch_test.stop_latch',
    'stop_latch_test.server',
    'motor_test_journal',
)


def _ensure_stubs():
    for name in _STUB_MODULES:
        if name in sys.modules:
            continue
        if '.' in name:
            parent_name, child = name.rsplit('.', 1)
            parent = sys.modules.get(parent_name)
            if parent is None:
                parent = types.ModuleType(parent_name)
                sys.modules[parent_name] = parent
            mod = types.ModuleType(name)
            sys.modules[name] = mod
            setattr(parent, child, mod)
        else:
            sys.modules[name] = types.ModuleType(name)
    # Symbols imported by name from stubs.
    sys.modules['werkzeug.serving'].make_server = MagicMock()
    sys.modules['web_hmi.app'].create_app = MagicMock()
    sys.modules['web_hmi.pixhawk_telemetry'].PixhawkTelemetry = MagicMock()
    sys.modules['web_hmi.pixhawk_owner_client'].open_with_owner_helper = MagicMock()
    sys.modules['vesc_rtdata'].CanForwardGate = MagicMock()
    sys.modules['vesc_conf'].ConfReader = MagicMock()
    sys.modules['stop_latch_test.hold_bench'].HoldBench = MagicMock()
    sys.modules['stop_latch_test.hold_bench'].hold_sender = MagicMock()
    sys.modules['stop_latch_test.bench_motor_test'].BenchMotorTest = MagicMock()
    sys.modules['stop_latch_test.motor_test_journal'].MotorTestJournal = MagicMock()
    sys.modules['motor_test_journal'].MotorTestJournal = MagicMock()
    sys.modules['stop_latch_test.stop_latch'].monitor = MagicMock()
    sys.modules['stop_latch_test.server'].create_app = MagicMock()


def load_parse_args(path: Path):
    _ensure_stubs()
    mod_name = f'day44_{path.stem}_{abs(hash(str(path))) % 10**8}'
    spec = importlib.util.spec_from_file_location(mod_name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module.parse_args


class ExternalNavBrakeCompatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Owner parse_args compares gateway UID to os.getuid(); stub on Windows.
        if not hasattr(os, 'getuid'):
            os.getuid = lambda: 0  # type: ignore[attr-defined]
        cls.parsers = []
        for path in CANDIDATES:
            if not path.is_file():
                raise FileNotFoundError(path)
            cls.parsers.append((path.name, load_parse_args(path)))

    def test_hold_only_observe_baseline_still_ok(self):
        argv = HOLD_BASE + ['--externalnav-observe-only']
        for name, parse_args in self.parsers:
            with self.subTest(owner=name):
                args = parse_args(argv)
                self.assertTrue(args.brake_hold_only)
                self.assertTrue(args.externalnav_observe_only)
                self.assertFalse(args.externalnav_tx)

    def test_hold_only_externalnav_tx_compat(self):
        argv = HOLD_BASE + ['--externalnav-tx']
        for name, parse_args in self.parsers:
            with self.subTest(owner=name):
                args = parse_args(argv)
                self.assertTrue(args.brake_hold_only)
                self.assertTrue(args.externalnav_tx)
                self.assertFalse(args.externalnav_observe_only)
                self.assertIsNone(args.isolated_brake_cycle)

    def test_functional_brake_still_excludes_web_arm(self):
        argv = HOLD_BASE + ['--externalnav-tx', '--web-arm-boot-id', 'boot']
        for name, parse_args in self.parsers:
            with self.subTest(owner=name):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    parse_args(argv)

    def test_web_manual_isolated_allows_externalnav_tx(self):
        argv = HOLD_BASE + [
            '--externalnav-tx',
            '--isolated-brake-cycle', 'VESC_ISOLATED_WEB_MANUAL',
        ]
        for name, parse_args in self.parsers:
            with self.subTest(owner=name):
                args = parse_args(argv)
                self.assertEqual(args.isolated_brake_cycle, 'VESC_ISOLATED_WEB_MANUAL')
                self.assertTrue(args.externalnav_tx)
                self.assertTrue(args.brake_hold_only)

    def test_other_isolated_cycles_still_exclude_externalnav_tx(self):
        for cycle in (
                'VESC_ISOLATED_OPERATOR_PRESENT',
                'VESC_ISOLATED_WEB_CONFIRM',
                'VESC_ISOLATED_WEB_ONLY',
        ):
            argv = HOLD_BASE + [
                '--externalnav-tx',
                '--isolated-brake-cycle', cycle,
            ]
            for name, parse_args in self.parsers:
                with self.subTest(owner=name, cycle=cycle):
                    with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                        parse_args(argv)

    def test_web_manual_observe_baseline_still_ok(self):
        argv = HOLD_BASE + [
            '--externalnav-observe-only',
            '--isolated-brake-cycle', 'VESC_ISOLATED_WEB_MANUAL',
        ]
        for name, parse_args in self.parsers:
            with self.subTest(owner=name):
                args = parse_args(argv)
                self.assertEqual(args.isolated_brake_cycle, 'VESC_ISOLATED_WEB_MANUAL')
                self.assertTrue(args.externalnav_observe_only)
                self.assertFalse(args.externalnav_tx)

    def test_externalnav_tx_without_hold_only_still_rejected(self):
        argv = [
            '--journal', 'unused',
            '--web-disarm-socket', 'unused',
            '--web-disarm-db', 'unused',
            '--web-disarm-client-uid', '999',
            '--web-disarm-client-gid', '983',
            '--functional-brake-boot-id', 'boot',
            '--observe-brake-pwm',
            '--externalnav-tx',
        ]
        for name, parse_args in self.parsers:
            with self.subTest(owner=name):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    parse_args(argv)

    def test_automatic_hold_only_still_rejects_externalnav_tx(self):
        argv = [
            '--journal', 'unused',
            '--web-disarm-socket', 'unused',
            '--web-disarm-db', 'unused',
            '--web-disarm-client-uid', '999',
            '--web-disarm-client-gid', '983',
            '--functional-brake-boot-id', 'current-hold-only',
            '--brake-hold-only',
            '--observe-brake-pwm',
            '--externalnav-tx',
            '--inhibit-file', str(ROOT / 'DAY 44' / 'test_externalnav_brake_compat.py'),
        ]
        for name, parse_args in self.parsers:
            with self.subTest(owner=name):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    parse_args(argv)

    def test_accepted_service_enter_guard_preserved(self):
        for path in CANDIDATES:
            text = path.read_text(encoding='utf-8')
            with self.subTest(owner=path.name):
                self.assertIn(
                    "if args.isolated_brake_cycle != 'VESC_ISOLATED_WEB_MANUAL':",
                    text,
                )
                self.assertIn('SEPARATE_WEB_MANUAL_ADMISSION_REQUIRED', text)
                self.assertIn("functional_brake_boot_id == 'current-hold-only'", text)

    def test_candidate_twins_identical(self):
        a, b = (path.read_bytes() for path in CANDIDATES)
        self.assertEqual(a, b)


if __name__ == '__main__':
    unittest.main(verbosity=2)
