"""Targeted existing-hardware commissioning tests.

Does not re-run 43/43 traction or 13/13 first-motion tests. Does not SSH,
ARM, RELEASE, or install on the Pi.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from zlib import crc32

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / 'commissioning'))

from commissioning import lua_known_identity as identity  # noqa: E402
from commissioning import operating_modes  # noqa: E402
from commissioning import supervised_brake as brakes  # noqa: E402
from commissioning.install_existing_hardware import (  # noqa: E402
    enable_traction,
    install,
    main as install_main,
    rollback,
)
from commissioning.traction_lock import TractionLocked, commissioning_allows_traction  # noqa: E402
from install_first_motion import STAGE_B_HOLD_RUNNER_SHA256, sha256  # noqa: E402


SCRIPTS = [('F', 'ugv_brake.lua', 4096)]
MODULES = [
    ('F', 'rc_arbiter.lua', 2048),
    ('F', 'web_manual_command.lua', 2048),
]
ORIGINAL_RUNNER = HERE / 'package' / 'original' / 'hold_runner.py'
CANDIDATE_RUNNER = HERE / 'package' / 'candidate' / 'hold_runner.py'


def _bytes_for(path: str) -> bytes:
    wanted = identity.KNOWN_FILES[path]
    payload = path.encode('ascii') + b'\n'
    while hashlib.sha256(payload).hexdigest() != wanted:
        payload += b'x'
        if len(payload) > 64:
            break
    return payload


def matching_files():
    files = {}
    for path, digest in identity.KNOWN_FILES.items():
        data = digest.encode('ascii')
        files[path] = {
            'sha256': digest,
            'expected': digest,
            'matches_candidate': True,
            'size': len(data),
        }
    return files


class KnownLuaIdentity(unittest.TestCase):
    def test_known_three_pass_is_not_executable_inventory(self):
        result = identity.evaluate(
            scripts=SCRIPTS, modules=MODULES, files=matching_files(),
            scr_ld_checksum=0x1234, profile_confirmed=True)
        identity.refuse_inventory_promotion(result)
        self.assertEqual(result['listed_known_identity'], 'LISTED_KNOWN_IDENTITY_PASS')
        self.assertEqual(result['known_three_identity']['status'], 'PASS')
        self.assertEqual(result['listed_directory']['status'], 'PASS')
        self.assertEqual(result['executable_inventory']['status'], 'UNPROVABLE')
        self.assertFalse(result['complete_executable_inventory_pass'])
        self.assertTrue(result['merge_forbidden'])
        self.assertEqual(result['scr_ld_checksum']['status'], 'NOT_INVENTORY')
        self.assertTrue(result['sd_removal_required_for_inventory'])
        self.assertFalse(result['sd_reader_present'])

    def test_listed_extra_lua_fails_known_identity(self):
        scripts = SCRIPTS + [('F', 'hidden_autoload.lua', 10)]
        result = identity.evaluate(scripts=scripts, modules=MODULES, files=matching_files())
        self.assertEqual(result['listed_known_identity'], 'LISTED_KNOWN_IDENTITY_FAIL')
        self.assertFalse(result['complete_executable_inventory_pass'])

    def test_crc_mismatch_rejects_known_file(self):
        data = b'ugv_brake.lua contents'
        item = identity.file_identity(
            '/APM/scripts/ugv_brake.lua', data,
            expected=hashlib.sha256(data).hexdigest(),
            remote_crc32=1)
        self.assertFalse(item['matches_candidate'])
        self.assertIs(item['crc32_ok'], False)

    def test_crc_match_with_hash(self):
        data = b'rc_arbiter.lua contents'
        remote = crc32(data, 0xFFFFFFFF) ^ 0xFFFFFFFF
        item = identity.file_identity(
            '/APM/scripts/modules/rc_arbiter.lua', data,
            expected=hashlib.sha256(data).hexdigest(),
            remote_crc32=remote)
        self.assertTrue(item['matches_candidate'])
        self.assertTrue(item['crc32_ok'])

    def test_refuse_inventory_promotion(self):
        with self.assertRaises(RuntimeError):
            identity.refuse_inventory_promotion({
                'complete_executable_inventory_pass': True,
                'executable_inventory': {'status': 'UNPROVABLE'},
            })


class SupervisedBrakes(unittest.TestCase):
    def test_hold_apply_available_when_l_r_applied_and_traction_isolated(self):
        obs = {
            'brake_observation': 'OPERATOR_PHYSICAL',
            'left': 'APPLIED',
            'right': 'APPLIED',
            'confirmed_at': 1.0,
        }
        status = brakes.evaluate(obs, now=1.2, traction_isolated=True)
        self.assertTrue(status['hold_apply_ok'])
        self.assertFalse(status['motion_ok'])
        self.assertFalse(status['release_ok'])
        self.assertEqual(status['available_mode'], 'HOLD_APPLY_TRACTION_ISOLATED')
        self.assertIn('SUPERVISED_MOTION', status['blocked_modes'])

    def test_pwm_is_not_physical_proof(self):
        obs = {
            'brake_observation': 'OPERATOR_PHYSICAL',
            'left': 'APPLIED',
            'right': 'APPLIED',
            'confirmed_at': 1.0,
            'pwm_is_proof': True,
        }
        status = brakes.evaluate(obs, now=1.1, traction_isolated=True)
        self.assertEqual(status['reason'], 'PWM_OR_ACK_NOT_PROOF')
        self.assertFalse(status['hold_apply_ok'])
        self.assertFalse(status['motion_ok'])

    def test_timer_is_not_physical_proof(self):
        obs = {
            'brake_observation': 'OPERATOR_PHYSICAL',
            'left': 'APPLIED',
            'right': 'APPLIED',
            'confirmed_at': 1.0,
            'timer_is_proof': True,
        }
        status = brakes.evaluate(obs, now=1.1, traction_isolated=True)
        self.assertEqual(status['reason'], 'TIMER_NOT_PROOF')
        self.assertFalse(status['motion_ok'])

    def test_one_shot_observation_expires(self):
        obs = {
            'brake_observation': 'OPERATOR_PHYSICAL',
            'left': 'APPLIED',
            'right': 'APPLIED',
            'confirmed_at': 1.0,
        }
        status = brakes.evaluate(obs, now=1.0 + brakes.OBSERVATION_LEASE_S + 0.01,
                                 traction_isolated=True)
        self.assertEqual(status['reason'], 'STALE_OPERATOR_OBSERVATION')
        self.assertFalse(status['hold_apply_ok'])
        self.assertFalse(status['motion_ok'])

    def test_released_sighting_does_not_unlock_motion(self):
        obs = {
            'brake_observation': 'OPERATOR_PHYSICAL',
            'left': 'RELEASED',
            'right': 'RELEASED',
            'confirmed_at': 1.0,
            'continuous': True,
        }
        status = brakes.evaluate(obs, now=1.1, traction_isolated=True)
        self.assertFalse(status['motion_ok'])
        self.assertFalse(status['release_ok'])
        self.assertFalse(status['hold_apply_ok'])


class OperatingModes(unittest.TestCase):
    def test_available_and_unsupported_split(self):
        obs = {
            'brake_observation': 'OPERATOR_PHYSICAL',
            'left': 'APPLIED',
            'right': 'APPLIED',
            'confirmed_at': 0.0,
        }
        lua = identity.evaluate(scripts=SCRIPTS, modules=MODULES, files=matching_files())
        modes = operating_modes.evaluate(
            brake=obs, lua=lua, now=0.1, traction_isolated=True,
            web_manual_unpowered=True)
        self.assertIn('HOLD_APPLY_TRACTION_ISOLATED', modes['available'])
        self.assertIn('WEB_MANUAL_UNPOWERED_REPOSITION', modes['available'])
        self.assertIn('DAY42_PACKAGE_TRACTION_OFF_INSTALL', modes['available'])
        self.assertIn('LISTED_KNOWN_LUA_IDENTITY_CHECK', modes['available'])
        self.assertIn('SUPERVISED_MOTION', modes['unsupported'])
        self.assertIn('TRACTION_ENABLED', modes['unsupported'])
        self.assertIn('COMPLETE_EXECUTABLE_LUA_INVENTORY', modes['unsupported'])
        self.assertFalse(modes['traction_allowed'])
        self.assertEqual(modes['live_motion'], 'BLOCKED')
        self.assertFalse(commissioning_allows_traction())


class TractionLockedInstall(unittest.TestCase):
    def test_offline_install_writes_lock_and_refuses_enable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hold = root / 'hold_runner.py'
            shutil.copy2(ORIGINAL_RUNNER, hold)
            journal = install(root, hold_runner=hold)
            self.assertFalse(journal['traction_flag'])
            self.assertTrue(journal['traction_locked'])
            self.assertEqual(journal['live_motion'], 'BLOCKED')
            self.assertTrue((root / 'TRACTION.lock').is_file())
            self.assertTrue((root / 'payload' / 'supervised_brake.py').is_file())
            self.assertTrue((root / 'payload' / 'lua_known_identity.py').is_file())
            with self.assertRaises(TractionLocked):
                enable_traction(root)
            self.assertEqual(install_main([
                'install', '--target-root', str(root), '--enable-traction',
            ]), 2)
            rolled = rollback(root, hold_runner=hold)
            self.assertEqual(sha256(hold), STAGE_B_HOLD_RUNNER_SHA256)
            self.assertTrue(rolled['lock_removed'])
            self.assertFalse((root / 'TRACTION.lock').exists())

    def test_candidate_refuses_traction_flag_when_lock_present(self):
        text = CANDIDATE_RUNNER.read_text(encoding='utf-8')
        self.assertIn('TRACTION_LOCKED_EXISTING_HARDWARE', text)
        self.assertIn("os.path.join(root, 'TRACTION.lock')", text)
        self.assertIn('if args.first_motion_traction:', text)


if __name__ == '__main__':
    unittest.main()
