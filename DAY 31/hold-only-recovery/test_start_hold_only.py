"""Offline launcher and installed HOLD-only regression tests."""
from pathlib import Path
import stat
import sys
import tempfile
from threading import RLock
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import start_hold_only as launcher

PAYLOAD = Path('/var/lib/ugv-day30-4e59f5a/payload')
sys.path[:0] = [str(PAYLOAD / 'owner'), str(PAYLOAD)]
from disarm_control.engine import Rejected
from production_stop.brake_link import BrakeLink
from pymavlink.dialects.v20 import ardupilotmega as mav
from stop_latch_test.hold_runner import parse_args

OLD = 'cef49ed0-a4cc-41fe-9d6e-c7026f7a2376'
NEW = '1ac72003-e75a-413b-8dfe-065d6ddb1abd'


def info(mode, uid=0):
    return SimpleNamespace(st_mode=mode, st_uid=uid)


class Launcher(unittest.TestCase):
    def test_reboot_and_restart_read_only_the_current_kernel_id(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'boot_id'
            with patch.object(launcher, 'BOOT_ID', path), patch.object(launcher, 'check_inhibit'):
                path.write_text(OLD + '\n')
                old = launcher.owner_command(1001, 1002)
                path.write_text(NEW + '\n')
                current = launcher.owner_command(1001, 1002)
                self.assertEqual(current, launcher.owner_command(1001, 1002))
                self.assertEqual(old[:-1], current[:-1])
                self.assertEqual(current[-1], NEW)
                self.assertNotIn(OLD, current)
                args = parse_args(current[4:])
                self.assertTrue(args.brake_hold_only)
                self.assertTrue(args.externalnav_observe_only)
                self.assertFalse(args.isolated_brake_cycle)
                self.assertFalse(args.web_arm_boot_id)
                self.assertFalse(args.externalnav_tx)
                self.assertEqual(args.functional_brake_boot_id, NEW)

    def test_noncanonical_or_missing_boot_id_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'boot_id'
            with patch.object(launcher, 'BOOT_ID', path), patch.object(launcher, 'check_inhibit'):
                with self.assertRaises(FileNotFoundError):
                    launcher.owner_command(1001, 1002)
                for text in ('stale', NEW.replace('-', ''), '00000000-0000-0000-0000-000000000000'):
                    path.write_text(text)
                    with self.assertRaises(ValueError):
                        launcher.owner_command(1001, 1002)

    def test_missing_inhibit_blocks_before_exec(self):
        with patch.object(launcher, 'check_inhibit', side_effect=FileNotFoundError('inhibit')),                 patch.object(launcher.os, 'execv') as execute,                 patch.object(sys, 'argv', ['launcher', '1001', '1002']):
            with self.assertRaises(SystemExit) as result:
                launcher.main()
            self.assertEqual(result.exception.code, 1)
            execute.assert_not_called()

    def test_inhibit_requires_regular_root_owned_nonwritable_marker(self):
        directory = info(stat.S_IFDIR | 0o755)
        path = Mock()
        path.parent.lstat.return_value = directory
        path.lstat.return_value = info(stat.S_IFREG | 0o444)
        launcher.check_inhibit(path)
        for marker in (info(stat.S_IFLNK | 0o777), info(stat.S_IFREG | 0o664),
                       info(stat.S_IFREG | 0o444, uid=1000)):
            path.lstat.return_value = marker
            with self.assertRaises(ValueError):
                launcher.check_inhibit(path)
        path.parent.lstat.return_value = info(stat.S_IFDIR | 0o775)
        path.lstat.return_value = info(stat.S_IFREG | 0o444)
        with self.assertRaises(ValueError):
            launcher.check_inhibit(path)
        path.lstat.side_effect = FileNotFoundError
        with self.assertRaises(FileNotFoundError):
            launcher.check_inhibit(path)

    def test_extra_service_flags_are_rejected(self):
        with patch.object(launcher, 'owner_command') as command,                 patch.object(sys, 'argv', ['launcher', '1001', '1002', '--web-arm-boot-id', NEW]):
            with self.assertRaises(SystemExit) as result:
                launcher.main()
            self.assertEqual(result.exception.code, 2)
            command.assert_not_called()


class InstalledHoldOnly(unittest.TestCase):
    def test_unavailable_then_reconnected_pixhawk_only_gets_hold(self):
        reader = SimpleNamespace(clock=lambda: 50.0, lock=RLock())
        disarm = Mock()
        disarm._heartbeat.side_effect = Rejected('heartbeat unavailable')
        sent = []
        link = BrakeLink(reader, disarm, Mock(), mav.MAVLink(None, 255, 190),
                         lambda: None, hold_only=True,
                         write=lambda _fd, packet: sent.append(packet) or len(packet))
        link.tick(None)
        self.assertEqual(sent, [])
        self.assertIsNone(link.last_sent)
        self.assertEqual(link.web_release_blocker(50.0), 'BRAKE_HOLD_ONLY')
        disarm._heartbeat.side_effect = None
        disarm._heartbeat.return_value = (0, object(), (1, 1), 1, 0)
        link.tick(None)
        packet = mav.MAVLink(None).parse_buffer(sent[0])[0]
        self.assertEqual(packet.name, 'UGVBRAKE03')
        self.assertEqual(packet.value, BrakeLink.HOLD)


if __name__ == '__main__':
    unittest.main()
