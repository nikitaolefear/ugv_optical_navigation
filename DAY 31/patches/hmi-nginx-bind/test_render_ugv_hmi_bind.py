"""Offline tests for wlan0-only HMI bind rendering."""
import ipaddress
import tempfile
import unittest
from pathlib import Path

import render_ugv_hmi_bind as bind


class WlanBind(unittest.TestCase):
    def test_accepts_current_lan_address(self):
        address = bind.wlan_ipv4('wlan0', '2: wlan0    inet 192.168.110.60/24\n')
        self.assertEqual(address, ipaddress.IPv4Address('192.168.110.60'))

    def test_rejects_wireguard_and_foreign_prefixes(self):
        with self.assertRaisesRegex(RuntimeError, 'outside allowed LAN'):
            bind.wlan_ipv4('wlan0', '2: wlan0    inet 10.0.0.3/24\n')
        with self.assertRaisesRegex(RuntimeError, 'outside allowed LAN'):
            bind.wlan_ipv4('wlan0', '2: wlan0    inet 192.168.1.10/24\n')

    def test_rejects_missing_or_multiple_addresses(self):
        with self.assertRaisesRegex(RuntimeError, 'No IPv4'):
            bind.wlan_ipv4('wlan0', '')
        with self.assertRaisesRegex(RuntimeError, 'Expected one IPv4'):
            bind.wlan_ipv4(
                'wlan0',
                '2: wlan0 inet 192.168.110.60/24\n2: wlan0 inet 192.168.110.61/24\n',
            )

    def test_render_keeps_loopback_backend_and_single_lan_listen(self):
        text = bind.render_nginx(ipaddress.IPv4Address('192.168.110.60'))
        self.assertIn('listen 192.168.110.60:443 ssl;', text)
        self.assertIn('server_name 192.168.110.60;', text)
        self.assertIn('proxy_pass http://127.0.0.1:8083/api/telemetry;', text)
        self.assertIn('location / { return 404; }', text)
        self.assertNotIn('proxy_pass http://127.0.0.1:8083;', text)
        self.assertNotIn('0.0.0.0', text)
        self.assertNotIn('10.0.0.', text)
        self.assertNotIn('192.168.110.59', text)
        self.assertEqual(
            bind.render_origin_env(ipaddress.IPv4Address('192.168.110.60')),
            'UGV_HMI_PUBLIC_ORIGIN=https://192.168.110.60\n',
        )

    def test_certificate_san_gate(self):
        address = ipaddress.IPv4Address('192.168.110.60')
        self.assertTrue(bind.certificate_covers(
            address, 'X509v3 Subject Alternative Name:\n    IP Address:192.168.110.60\n'))
        self.assertFalse(bind.certificate_covers(
            address, 'X509v3 Subject Alternative Name:\n    IP Address:192.168.110.59\n'))

    def test_dhcp_address_change_rewrites_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            nginx = root / 'ugv-hmi.conf'
            origin = root / 'public-origin.env'
            old = '2: wlan0    inet 192.168.110.59/24\n'
            new = '2: wlan0    inet 192.168.110.60/24\n'
            cert = 'IP Address:192.168.110.59\nIP Address:192.168.110.60\n'
            self.assertEqual(bind.main([
                '--ip-output', old, '--cert-text', cert,
                '--nginx-conf', str(nginx), '--origin-env', str(origin),
                '--skip-nginx-test',
            ]), 0)
            self.assertIn('listen 192.168.110.59:443 ssl;', nginx.read_text(encoding='utf-8'))
            self.assertEqual(origin.read_text(encoding='utf-8'),
                             'UGV_HMI_PUBLIC_ORIGIN=https://192.168.110.59\n')
            self.assertEqual(bind.main([
                '--ip-output', new, '--cert-text', cert,
                '--nginx-conf', str(nginx), '--origin-env', str(origin),
                '--skip-nginx-test',
            ]), 0)
            self.assertIn('listen 192.168.110.60:443 ssl;', nginx.read_text(encoding='utf-8'))
            self.assertNotIn('192.168.110.59', nginx.read_text(encoding='utf-8'))
            self.assertEqual(origin.read_text(encoding='utf-8'),
                             'UGV_HMI_PUBLIC_ORIGIN=https://192.168.110.60\n')

    def test_dry_run_and_missing_san_fail_closed(self):
        self.assertEqual(bind.main([
            '--dry-run',
            '--ip-output', '2: wlan0 inet 192.168.110.60/24\n',
            '--cert-text', 'IP Address:192.168.110.60\n',
            '--skip-nginx-test',
        ]), 0)
        with self.assertRaisesRegex(RuntimeError, 'SAN does not cover'):
            bind.main([
                '--ip-output', '2: wlan0 inet 192.168.110.60/24\n',
                '--cert-text', 'IP Address:192.168.110.59\n',
                '--nginx-conf', str(Path(tempfile.mkdtemp()) / 'x.conf'),
                '--origin-env', str(Path(tempfile.mkdtemp()) / 'x.env'),
                '--skip-nginx-test',
            ])


class LifecycleUnits(unittest.TestCase):
    ROOT = Path(__file__).resolve().parent

    def test_nginx_and_auth_require_bind_unit(self):
        nginx = (self.ROOT / 'nginx-ugv-hmi-bind.conf').read_text(encoding='utf-8')
        auth = (self.ROOT / 'auth-after-bind.conf').read_text(encoding='utf-8')
        unit = (self.ROOT / 'ugv-hmi-nginx-bind.service').read_text(encoding='utf-8')
        self.assertIn('Requires=ugv-hmi-nginx-bind.service', nginx)
        self.assertIn('After=ugv-hmi-nginx-bind.service', nginx)
        self.assertIn('Requires=ugv-hmi-nginx-bind.service', auth)
        self.assertIn('WantedBy=multi-user.target nginx.service', unit)
        hook = (self.ROOT / 'ugv-hmi-bind-dhcpcd.sh').read_text(encoding='utf-8')
        self.assertIn('render_ugv_hmi_bind.py', hook)
        self.assertIn('wlan0', hook)
        nm = (self.ROOT / 'ugv-hmi-bind-nm-dispatcher.sh').read_text(encoding='utf-8')
        self.assertIn('nm_bind_event.py', nm)
        self.assertIn('flock', nm)
        self.assertIn('wlan0', nm)
        event = (self.ROOT / 'nm_bind_event.py').read_text(encoding='utf-8')
        self.assertIn('dhcp4-change', event)
        self.assertIn('wg0', event)


if __name__ == '__main__':
    unittest.main(verbosity=2)
