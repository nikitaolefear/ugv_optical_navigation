"""DAY 32 offline HMI failure scenarios. Mock payloads only — no Pi POSTs."""
from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PKG = Path(__file__).resolve().parent
HMI_SPEC = ROOT / 'DAY 31' / 'patches' / 'web-manual-service' / 'hmi_web_manual.py'
JS = ROOT / 'DAY 31' / 'patches' / 'web-manual-service' / 'payload' / 'frontend' / 'brakes.js'
HTML = ROOT / 'DAY 31' / 'patches' / 'web-manual-service' / 'payload' / 'frontend' / 'tablet-a1035.html'
# Package copies must stay in sync with DAY 31 sources for Codex handoff.
PKG_JS = PKG / 'payload' / 'frontend' / 'brakes.js'


def _load():
    spec = importlib.util.spec_from_file_location('hmi_web_manual', HMI_SPEC)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hmi = _load()

READY = {
    'service_mode': 'WEB_MANUAL',
    'command': 'APPLY',
    'permit': 'BENCH_READY',
    'pwm': [999, 999],
    'apply_available': True,
    'release_blocker': None,
    'owner_available': True,
    'pixhawk_available': True,
    'telemetry_fresh': True,
    'heartbeat_fresh': True,
    'flight_mode': 'HOLD',
    'armed': {'state': 'FRESH', 'value': 'DISARMED'},
    'stop_latch': False,
    'inhibit_active': True,
    'movement_allowed': False,
    'physical_drive_interlocked': True,
    'control_session': 7,
}


class FailureScenarios(unittest.TestCase):
    def test_01_pi_up_pixhawk_down(self):
        data = dict(READY, pixhawk_available=False,
                    release_blocker='BRAKE_OWNER_LINK_UNAVAILABLE', heartbeat_fresh=False)
        self.assertEqual(hmi.pixhawk_state_label(http_reached=True, data=data),
                         'Pixhawk: DISCONNECTED')
        self.assertIsNotNone(hmi.release_blocker(data))
        self.assertFalse(hmi.apply_blocked(data))
        self.assertEqual(hmi.physical_brake_label(data), 'Фізичний стан гальм: UNKNOWN')

    def test_02_pixhawk_rebooting(self):
        data = dict(READY, pixhawk_available=False, telemetry_fresh=False,
                    heartbeat_fresh=False, pwm=None,
                    release_blocker='BENCH_HEARTBEAT_LOST', control_session=8)
        self.assertTrue(hmi.should_drop_grant(data, http_reached=True) or
                        hmi.release_blocker(data) is not None)
        self.assertEqual(hmi.heartbeat_label(http_reached=True, data=data), 'Heartbeat: STALE')
        self.assertEqual(hmi.session_serial(data), 8)
        self.assertNotEqual(hmi.session_serial(data), READY['control_session'])

    def test_03_pixhawk_manual_after_reboot(self):
        data = dict(READY, flight_mode='MANUAL', custom_mode_name='MANUAL')
        self.assertEqual(hmi.flight_mode_label(data), 'FC mode: MANUAL')
        # Mode MANUAL does not invent physical RELEASE.
        self.assertEqual(hmi.command_label(data['command']), 'APPLY (команда)')
        self.assertEqual(hmi.physical_brake_label(data), 'Фізичний стан гальм: UNKNOWN')

    def test_04_owner_restart(self):
        data = dict(READY, service_mode='UNKNOWN', owner_available=False,
                    release_blocker='BRAKE_CONTROL_UNAVAILABLE', control_session=99)
        self.assertEqual(hmi.owner_state_label(http_reached=True, data=data), 'Owner: INACTIVE')
        self.assertTrue(hmi.should_drop_grant(data, http_reached=True))
        # Owner restart clears KEEP; a later KEEP requires a new explicit RELEASE 202.
        self.assertTrue(hmi.session_loss_clears_keep())
        self.assertFalse(hmi.reconnect_sends_release())

    def test_05_heartbeat_stale(self):
        data = dict(READY, heartbeat_fresh=False, telemetry_fresh=False, pwm=None)
        self.assertEqual(hmi.release_blocker(data), 'TELEMETRY_STALE')
        self.assertEqual(hmi.heartbeat_label(http_reached=True, data=data), 'Heartbeat: STALE')

    def test_06_usb_disconnect_reconnect(self):
        down = dict(READY, pixhawk_available=False,
                    release_blocker='BENCH_HEARTBEAT_LOST', pwm=None, telemetry_fresh=False)
        up = dict(READY, control_session=READY['control_session'] + 1)
        self.assertEqual(hmi.pixhawk_state_label(http_reached=True, data=down),
                         'Pixhawk: DISCONNECTED')
        self.assertNotEqual(hmi.session_serial(down), hmi.session_serial(up))
        # Reconnect must not auto-start KEEP/RELEASE.
        self.assertFalse(hmi.reconnect_sends_release())

    def test_07_stop_latched(self):
        data = dict(READY, stop_latch=True, release_blocker='STOP_LATCH', apply_available=True)
        self.assertEqual(hmi.stop_latch_label(data), 'STOP latch: ACTIVE')
        self.assertEqual(hmi.release_blocker(data), 'STOP_LATCH')
        self.assertFalse(hmi.apply_blocked(data))

    def test_08_browser_wifi_lost(self):
        self.assertEqual(hmi.gateway_label(http_reached=False), 'WEB gateway: OFFLINE')
        self.assertEqual(hmi.pi_label(http_reached=False, data=None), 'Raspberry Pi: UNKNOWN')
        self.assertEqual(hmi.owner_state_label(http_reached=False, data=READY), 'Owner: UNKNOWN')
        self.assertTrue(hmi.should_drop_grant(READY, http_reached=False))
        self.assertEqual(hmi.release_blocker(None), 'BRAKE_STATUS_UNAVAILABLE')

    def test_09_browser_wifi_restored(self):
        self.assertFalse(hmi.reconnect_sends_release())
        self.assertFalse(hmi.reload_sends_release())
        # Fresh poll required; old grant must not resume without new RELEASE tap.
        self.assertTrue(hmi.session_loss_clears_keep())

    def test_10_tablet_sleep_wake(self):
        self.assertTrue(hmi.session_loss_clears_keep())
        self.assertFalse(hmi.reload_sends_release())
        js = JS.read_text(encoding='utf-8')
        pageshow = js.split("addEventListener('pageshow'", 1)[1].split("addEventListener('online'", 1)[0]
        self.assertNotIn('send(', pageshow)
        self.assertNotIn('/api/pixhawk/brakes/release', pageshow)

    def test_11_api_delayed(self):
        self.assertFalse(hmi.accept_poll(poll_id=1, latest_id=2))
        self.assertTrue(hmi.accept_poll(poll_id=5, latest_id=5))
        js = JS.read_text(encoding='utf-8')
        self.assertIn('pollSeq', js)
        self.assertIn('order !== pollSeq', js)

    def test_12_stale_control_session_reply(self):
        old = dict(READY, control_session=1)
        new = dict(READY, control_session=2)
        self.assertNotEqual(hmi.session_serial(old), hmi.session_serial(new))
        js = JS.read_text(encoding='utf-8')
        self.assertIn('heartbeat_safety_serial', js)
        self.assertIn('Застаріла відповідь попередньої сесії відхилена', js)

    def test_13_page_reload(self):
        self.assertFalse(hmi.reload_sends_release())
        js = JS.read_text(encoding='utf-8')
        refresh = js.split('async function refresh()', 1)[1].split('async function keep', 1)[0]
        self.assertNotIn('/api/pixhawk/brakes/release', refresh)
        self.assertNotIn('/api/pixhawk/brakes/apply', refresh)

    def test_14_nginx_down_owner_alive(self):
        # HMI only sees gateway; Pi/Owner may still be alive — must show UNKNOWN/OFFLINE honestly.
        self.assertEqual(hmi.gateway_label(http_reached=False), 'WEB gateway: OFFLINE')
        self.assertEqual(hmi.pi_label(http_reached=False, data=None), 'Raspberry Pi: UNKNOWN')
        self.assertEqual(hmi.owner_state_label(http_reached=False, data=None), 'Owner: UNKNOWN')
        self.assertTrue(hmi.should_drop_grant(None, http_reached=False))

    def test_diagnostics_distinguishable(self):
        data = dict(READY)
        labels = [
            hmi.gateway_label(http_reached=True),
            hmi.pi_label(http_reached=True, data=data),
            hmi.owner_state_label(http_reached=True, data=data),
            hmi.pixhawk_state_label(http_reached=True, data=data),
            hmi.heartbeat_label(http_reached=True, data=data),
            hmi.flight_mode_label(data),
            hmi.arm_label(data),
            hmi.stop_latch_label(data),
            hmi.inhibit_label(data),
            hmi.command_label(data['command']),
            hmi.physical_brake_label(data),
            hmi.release_blocked_detail(data),
        ]
        joined = '\n'.join(labels)
        self.assertIn('WEB gateway: ONLINE', joined)
        self.assertIn('Owner: ACTIVE', joined)
        self.assertIn('Pixhawk: CONNECTED', joined)
        self.assertIn('Heartbeat: FRESH', joined)
        self.assertIn('FC mode: HOLD', joined)
        self.assertIn('ARM: DISARM', joined)
        self.assertIn('STOP latch: CLEAR', joined)
        self.assertIn('Inhibit: ACTIVE', joined)
        self.assertIn('APPLY (команда)', joined)
        self.assertIn('Фізичний стан гальм: UNKNOWN', joined)

    def test_no_pwm_as_physical(self):
        data = dict(READY, command='RELEASE', pwm=[2000, 2000])
        self.assertEqual(hmi.physical_brake_label(data), 'Фізичний стан гальм: UNKNOWN')
        self.assertIn('команда', hmi.command_label('RELEASE'))
        self.assertNotEqual(hmi.command_label('RELEASE'), 'ВІДПУЩЕНО')


class OfflineAssets(unittest.TestCase):
    def test_no_cdn_or_external_deps(self):
        js = JS.read_text(encoding='utf-8')
        html = HTML.read_text(encoding='utf-8')
        blob = js + '\n' + html
        for pattern in (
            r'https?://',
            r'cdn\.',
            r'fonts\.googleapis',
            r'fonts\.gstatic',
            r'unpkg\.com',
            r'jsdelivr',
            r'cloudflare',
            r'googleapis\.com',
        ):
            self.assertIsNone(re.search(pattern, blob, re.I), pattern)
        self.assertNotIn('localStorage', js)
        self.assertNotIn('sessionStorage', js)
        # No offline queue of motion/RELEASE commands.
        self.assertNotIn('commandQueue', js)
        self.assertNotIn('offlineQueue', js)
        self.assertEqual(js, PKG_JS.read_text(encoding='utf-8'))

    def test_viewports_cover_sigma_and_desktop(self):
        self.assertEqual(hmi.TABLET_VIEWPORTS, ((1280, 800), (800, 1280), (1920, 1200)))
        self.assertGreaterEqual(hmi.MIN_BUTTON_PX, 48)


if __name__ == '__main__':
    unittest.main(verbosity=2)
