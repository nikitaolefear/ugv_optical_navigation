"""Targeted offline tests for NetworkManager HMI bind events."""
import ipaddress
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import nm_bind_event as nm
import render_ugv_hmi_bind as bind


class NmDecide(unittest.TestCase):
    def test_reboot_and_wifi_up_apply_wlan0(self):
        for action in ('up', 'dhcp4-change', 'reapply'):
            decision = nm.decide('wlan0', action,
                                 ip_output='2: wlan0 inet 192.168.110.60/24\n')
            self.assertEqual(decision['result'], 'apply')
            self.assertTrue(decision['restart'])
            self.assertEqual(decision['origin'], 'https://192.168.110.60')

    def test_dhcp_address_change_targets_new_origin(self):
        decision = nm.decide('wlan0', 'dhcp4-change',
                             ip_output='2: wlan0 inet 192.168.110.61/24\n')
        self.assertEqual(decision['address'], '192.168.110.61')

    def test_wlan0_down_is_noop_without_restart(self):
        for action in ('down', 'pre-down', 'post-down'):
            decision = nm.decide('wlan0', action)
            self.assertEqual(decision['result'], 'noop')
            self.assertFalse(decision['restart'])

    def test_wg0_and_foreign_ifaces_never_widen_hmi(self):
        for iface in ('wg0', 'eth0', 'lo'):
            decision = nm.decide(iface, 'up', ip_output='2: wg0 inet 10.0.0.3/24\n')
            self.assertEqual(decision['result'], 'ignore')
            self.assertFalse(decision['restart'])

    def test_missing_ip_fail_closed_without_service_restart(self):
        decision = nm.decide('wlan0', 'up', ip_output='')
        self.assertEqual(decision['result'], 'fail-closed')
        self.assertFalse(decision['restart'])


class NmApply(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.nginx = self.root / 'ugv-hmi.conf'
        self.origin = self.root / 'public-origin.env'
        self.reloads = []

    def tearDown(self):
        self.tmp.cleanup()

    def _apply(self, ip, cert='IP Address:192.168.110.60\nIP Address:192.168.110.61\n',
               action='dhcp4-change'):
        decision = nm.decide('wlan0', action, ip_output=f'2: wlan0 inet {ip}/24\n')
        return nm.apply_decision(
            decision, nginx_conf=self.nginx, origin_env=self.origin,
            cert_text=cert, skip_cert_check=False, skip_nginx_test=True,
            reload_cmd=lambda: self.reloads.append('reload'),
        )

    def test_tls_san_missing_fail_closed(self):
        outcome = self._apply('192.168.110.60', cert='IP Address:192.168.110.59\n')
        self.assertEqual(outcome['result'], 'fail-closed')
        self.assertFalse(outcome['restart'])
        self.assertEqual(self.reloads, [])
        self.assertFalse(self.nginx.exists())

    def test_origin_and_nginx_stay_synchronized(self):
        outcome = self._apply('192.168.110.60')
        self.assertEqual(outcome['result'], 'apply')
        self.assertTrue(outcome['wrote'])
        self.assertEqual(self.reloads, ['reload'])
        self.assertIn('listen 192.168.110.60:443 ssl;', self.nginx.read_text(encoding='utf-8'))
        self.assertEqual(self.origin.read_text(encoding='utf-8'),
                         'UGV_HMI_PUBLIC_ORIGIN=https://192.168.110.60\n')
        self.assertNotIn('0.0.0.0', self.nginx.read_text(encoding='utf-8'))
        self.assertNotIn('10.0.0.', self.nginx.read_text(encoding='utf-8'))

    def test_repeated_events_skip_infinite_restarts(self):
        first = self._apply('192.168.110.60')
        second = self._apply('192.168.110.60')
        self.assertEqual(first['result'], 'apply')
        self.assertEqual(second['result'], 'unchanged')
        self.assertFalse(second['restart'])
        self.assertEqual(self.reloads, ['reload'])  # only once

    def test_renderer_error_is_safe_refusal(self):
        decision = {'result': 'apply', 'restart': True, 'address': '192.168.110.60',
                    'origin': 'https://192.168.110.60'}
        with mock.patch.object(bind, 'render_nginx', side_effect=RuntimeError('boom')):
            with self.assertRaises(RuntimeError):
                nm.apply_decision(
                    decision, nginx_conf=self.nginx, origin_env=self.origin,
                    cert_text='IP Address:192.168.110.60\n', skip_nginx_test=True,
                    reload_cmd=lambda: self.reloads.append('reload'),
                )
        self.assertEqual(self.reloads, [])

    def test_dispatcher_script_uses_flock_and_event_helper(self):
        script = Path(__file__).with_name('ugv-hmi-bind-nm-dispatcher.sh').read_text(encoding='utf-8')
        self.assertIn('flock', script)
        self.assertIn('nm_bind_event.py', script)
        self.assertIn('wg0', script)
        self.assertIn('/run/ugv-hmi-bind.lock', script)

    def test_wlan0_down_keeps_isolation_no_wg0_widen(self):
        """Residual: down/noop must not expand HMI beyond last wlan0 listen."""
        applied = self._apply('192.168.110.60')
        self.assertEqual(applied['result'], 'apply')
        conf_before = self.nginx.read_text(encoding='utf-8')
        origin_before = self.origin.read_text(encoding='utf-8')

        down = nm.decide('wlan0', 'down')
        down_out = nm.apply_decision(
            down, nginx_conf=self.nginx, origin_env=self.origin,
            cert_text='IP Address:192.168.110.60\n', skip_nginx_test=True,
            reload_cmd=lambda: self.reloads.append('reload'),
        )
        self.assertEqual(down['result'], 'noop')
        self.assertEqual(down_out['wrote'], False)
        self.assertEqual(down_out['services'], 'skipped')
        self.assertEqual(self.nginx.read_text(encoding='utf-8'), conf_before)
        self.assertEqual(self.origin.read_text(encoding='utf-8'), origin_before)
        self.assertIn('listen 192.168.110.60:443 ssl;', conf_before)
        self.assertNotIn('0.0.0.0', conf_before)
        self.assertNotIn('10.0.0.', conf_before)
        self.assertNotIn('listen 10.', conf_before)
        self.assertEqual(self.reloads, ['reload'])  # only the initial apply

        wg = nm.decide('wg0', 'up', ip_output='3: wg0 inet 10.0.0.3/24\n')
        wg_out = nm.apply_decision(
            wg, nginx_conf=self.nginx, origin_env=self.origin,
            cert_text='IP Address:10.0.0.3\n', skip_nginx_test=True,
            reload_cmd=lambda: self.reloads.append('reload'),
        )
        self.assertEqual(wg['result'], 'ignore')
        self.assertEqual(wg_out['wrote'], False)
        self.assertEqual(self.nginx.read_text(encoding='utf-8'), conf_before)
        self.assertEqual(self.reloads, ['reload'])

        # Fail-closed SAN still blocks apply when the target IP is not covered.
        decision = nm.decide('wlan0', 'dhcp4-change',
                             ip_output='2: wlan0 inet 192.168.110.62/24\n')
        refused = nm.apply_decision(
            decision, nginx_conf=self.nginx, origin_env=self.origin,
            cert_text='IP Address:192.168.110.60\n', skip_nginx_test=True,
            reload_cmd=lambda: self.reloads.append('reload'),
        )
        self.assertEqual(refused['result'], 'fail-closed')
        self.assertFalse(refused['restart'])
        self.assertEqual(self.nginx.read_text(encoding='utf-8'), conf_before)
        self.assertEqual(self.origin.read_text(encoding='utf-8'), origin_before)
        self.assertEqual(self.reloads, ['reload'])


class RollbackDocs(unittest.TestCase):
    def test_install_rollback_mentions_nm_dispatcher_and_lock(self):
        text = Path(__file__).with_name('INSTALL-ROLLBACK.md').read_text(encoding='utf-8')
        self.assertIn('NetworkManager', text)
        self.assertIn('ugv-hmi-bind-nm-dispatcher.sh', text)
        self.assertIn('nm_bind_event.py', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
