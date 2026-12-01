"""Offline HMI contract for WEB MANUAL. No browser and no Pi."""
import importlib.util
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JS = ROOT / 'patches' / 'web-manual-service' / 'payload' / 'frontend' / 'brakes.js'
SPEC = ROOT / 'patches' / 'web-manual-service' / 'hmi_web_manual.py'


def _load():
    spec = importlib.util.spec_from_file_location('hmi_web_manual', SPEC)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hmi = _load()


class TabletDecisions(unittest.TestCase):
    def test_manual_release_ignores_go_until_a_diagnostic_phase_is_present(self):
        self.assertIsNone(hmi.release_blocker(
            {'service_mode': 'WEB_MANUAL', 'release_blocker': None, 'test_phase': None}))
        self.assertEqual(hmi.release_blocker(
            {'service_mode': 'WEB_MANUAL', 'release_blocker': None, 'test_phase': 'GO_OPEN'}),
            'BRAKE_DIAGNOSTIC_ARMED')
        self.assertEqual(hmi.release_blocker(
            {'service_mode': 'WEB_MANUAL', 'release_blocker': 'BRAKE_TEST_GO_CLOSED',
             'test_phase': 'WAIT_START'}),
            'BRAKE_TEST_GO_CLOSED')

    def test_diagnostic_web_keeps_the_server_blocker(self):
        self.assertIsNone(hmi.release_blocker(
            {'service_mode': 'WEB', 'release_blocker': None, 'test_phase': 'GO_OPEN'}))
        self.assertEqual(hmi.release_blocker(
            {'service_mode': 'WEB', 'release_blocker': 'BRAKE_TEST_GO_CLOSED',
             'test_phase': 'WAIT_START'}),
            'BRAKE_TEST_GO_CLOSED')

    def test_apply_stays_available_while_release_is_blocked(self):
        data = {'service_mode': 'WEB_MANUAL', 'apply_available': True,
                'release_blocker': 'BRAKE_DIAGNOSTIC_ARMED', 'test_phase': 'WAIT_START'}
        self.assertIsNotNone(hmi.release_blocker(data))
        self.assertFalse(hmi.apply_blocked(data))
        self.assertTrue(hmi.apply_blocked({'apply_available': False}))
        self.assertTrue(hmi.apply_blocked(None))

    def test_keep_follows_an_explicit_release_and_reload_does_not(self):
        self.assertTrue(hmi.start_keep(
            action='release', mode='WEB_MANUAL', state='REQUESTED', hidden=False))
        self.assertTrue(hmi.start_keep(
            action='release', mode='WEB', state='REQUESTED', hidden=False))
        self.assertFalse(hmi.start_keep(
            action='release', mode='WEB_MANUAL', state='REQUESTED', hidden=True))
        self.assertFalse(hmi.start_keep(
            action='release', mode='CH8', state='REQUESTED', hidden=False))
        self.assertFalse(hmi.start_keep(
            action='apply', mode='WEB_MANUAL', state='REQUESTED', hidden=False))
        self.assertFalse(hmi.start_keep(
            action='release', mode='WEB_MANUAL', state='BLOCKED', hidden=False))
        self.assertFalse(hmi.reload_sends_release())
        self.assertFalse(hmi.reconnect_sends_release())
        self.assertTrue(hmi.session_loss_clears_keep())
        self.assertEqual(hmi.BUTTON_LABELS['apply'], 'ЗАТИСНУТИ · APPLY')
        self.assertEqual(hmi.link_label(http_ok=False, data=None), 'Зв’язок: немає')
        self.assertEqual(hmi.link_label(http_ok=True, data={'service_mode': 'WEB_MANUAL'}), 'Зв’язок: є')
        self.assertEqual(hmi.command_label('APPLY'), 'ЗАТИСНУТО')
        self.assertEqual(hmi.command_label('RELEASE'), 'ВІДПУЩЕНО')
        self.assertEqual(hmi.command_label('UNKNOWN'), 'НЕВІДОМО')
        self.assertIn((1280, 800), hmi.TABLET_VIEWPORTS)
        self.assertGreaterEqual(hmi.MIN_BUTTON_PX, 48)
        self.assertFalse(hmi.needs_ch8_confirm('WEB_MANUAL'))
        self.assertFalse(hmi.needs_ch8_confirm('WEB'))
        self.assertTrue(hmi.needs_ch8_confirm('CH8'))
        self.assertTrue(hmi.needs_ch8_confirm('WEB_CH8'))


class BrakesScript(unittest.TestCase):
    def test_script_keeps_diagnostic_banner_and_adds_manual_service(self):
        js = JS.read_text(encoding='utf-8')
        self.assertTrue(js.lstrip().startswith("'use strict';"))
        self.assertIn('day31-hmi-a1035', js)
        self.assertIn('ЗАТИСНУТИ · APPLY', js)
        self.assertIn('ВІДПУСТИТИ · RELEASE', js)
        self.assertIn("Зв’язок: є", js)
        self.assertIn("Зв’язок: немає", js)
        self.assertIn('Команда гальм:', js)
        self.assertIn("addEventListener('pagehide'", js)
        self.assertIn("addEventListener('offline'", js)
        self.assertNotIn('localStorage', js)
        self.assertNotIn('sessionStorage', js)
        self.assertIn("WEB_MANUAL: 'WEB ручне переміщення'", js)
        self.assertIn('BRAKE_DIAGNOSTIC_ARMED', js)
        self.assertIn('BRAKE_TEST_GO_CLOSED', js)
        self.assertIn('ОЧІКУЙТЕ СТАРТУ', js)
        self.assertIn('До 15 с для WEB APPLY', js)
        self.assertIn('APPLY затискає одразу', js)
        self.assertNotIn('write_phase', js)
        self.assertNotIn("method: 'PUT'", js)
        self.assertIn("grant = null", js)
        self.assertIn('grantEpoch += 1;', js)
        self.assertIn('const epoch = grantEpoch;', js)
        self.assertIn('epoch === grantEpoch', js)
        self.assertIn("if (document.hidden) dropGrant();", js)
        online = js.split("addEventListener('online'", 1)[1].split('async function send', 1)[0]
        pageshow = js.split("addEventListener('pageshow'", 1)[1].split("addEventListener('online'", 1)[0]
        self.assertNotIn('send(', online)
        self.assertNotIn('/api/pixhawk/brakes/release', online)
        self.assertNotIn('send(', pageshow)
        self.assertIn("current.service_mode !== 'WEB' && current.service_mode !== 'WEB_MANUAL'", js)
        refresh = js.split('async function refresh()', 1)[1].split('async function keep', 1)[0]
        self.assertNotIn('/api/pixhawk/brakes/release', refresh)
        self.assertNotIn('/api/pixhawk/brakes/apply', refresh)
        node = shutil.which('node')
        self.assertIsNotNone(node)
        check = subprocess.run([node, '--check', str(JS)], capture_output=True, text=True)
        self.assertEqual(check.returncode, 0, check.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
