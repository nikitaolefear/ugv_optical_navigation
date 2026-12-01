#!/usr/bin/env python3
"""Decide and apply HMI bind updates from NetworkManager events.

Called by the NM dispatcher under flock. Never binds wg0/0.0.0.0.
If the wlan0 address is unchanged, services are not restarted.
"""
from __future__ import annotations

import argparse
import ipaddress
import subprocess
import sys
from pathlib import Path

import render_ugv_hmi_bind as bind

WLAN = 'wlan0'
APPLY_ACTIONS = frozenset({'up', 'dhcp4-change', 'reapply'})
NOOP_ACTIONS = frozenset({'down', 'pre-down', 'post-down'})


def previous_origin(path: Path) -> str | None:
    if not path.is_file():
        return None
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.startswith('UGV_HMI_PUBLIC_ORIGIN='):
            return line.split('=', 1)[1].strip()
    return None


def decide(iface: str, action: str, *, ip_output: str | None = None) -> dict:
    if iface != WLAN:
        return {'result': 'ignore', 'restart': False, 'reason': f'non-wlan0:{iface}'}
    if action in NOOP_ACTIONS:
        return {'result': 'noop', 'restart': False, 'reason': 'wlan0-down-no-rebind'}
    if action not in APPLY_ACTIONS:
        return {'result': 'ignore', 'restart': False, 'reason': f'action:{action}'}
    try:
        address = bind.wlan_ipv4(WLAN, ip_output)
    except RuntimeError as exc:
        return {'result': 'fail-closed', 'restart': False, 'reason': str(exc)}
    origin = bind.origin_for(address)
    return {
        'result': 'apply',
        'restart': True,
        'address': str(address),
        'origin': origin,
        'reason': 'wlan0-address-ready',
    }


def apply_decision(decision: dict, *, nginx_conf: Path, origin_env: Path,
                   cert_text: str | None = None, skip_cert_check: bool = False,
                   skip_nginx_test: bool = False, reload_cmd=None) -> dict:
    if decision['result'] != 'apply':
        return {**decision, 'wrote': False, 'services': 'skipped'}
    old = previous_origin(origin_env)
    address = ipaddress.IPv4Address(decision['address'])
    if not skip_cert_check:
        text = cert_text if cert_text is not None else bind.read_certificate_text(bind.TLS_CERT)
        if not bind.certificate_covers(address, text):
            return {
                'result': 'fail-closed',
                'restart': False,
                'wrote': False,
                'services': 'skipped',
                'reason': f'TLS SAN does not cover {address}',
            }
    nginx = bind.render_nginx(address)
    origin = bind.render_origin_env(address)
    unchanged = (
        old == decision['origin']
        and nginx_conf.is_file()
        and nginx_conf.read_text(encoding='utf-8') == nginx
        and origin_env.is_file()
        and origin_env.read_text(encoding='utf-8') == origin
    )
    if unchanged:
        return {**decision, 'result': 'unchanged', 'restart': False, 'wrote': False,
                'services': 'skipped', 'reason': 'address-unchanged'}
    bind.atomic_write(nginx_conf, nginx, 0o644)
    bind.atomic_write(origin_env, origin, 0o644)
    if not skip_nginx_test:
        bind.nginx_test()
    if reload_cmd is None:
        reload_services()
    else:
        reload_cmd()
    return {**decision, 'wrote': True, 'services': 'reloaded', 'previous_origin': old}


def reload_services() -> None:
    reload = subprocess.run(['systemctl', 'reload', 'nginx.service'], capture_output=True, text=True)
    if reload.returncode != 0:
        restarted = subprocess.run(['systemctl', 'try-restart', 'nginx.service'],
                                   capture_output=True, text=True)
        if restarted.returncode != 0:
            raise RuntimeError('nginx reload/restart failed')
    auth = subprocess.run(['systemctl', 'try-restart', 'ugv-hmi-auth.service'],
                          capture_output=True, text=True)
    if auth.returncode != 0:
        raise RuntimeError('ugv-hmi-auth restart failed')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iface')
    parser.add_argument('action')
    parser.add_argument('--ip-output')
    parser.add_argument('--cert-text')
    parser.add_argument('--nginx-conf', type=Path, default=bind.NGINX_CONF)
    parser.add_argument('--origin-env', type=Path, default=bind.ORIGIN_ENV)
    parser.add_argument('--skip-cert-check', action='store_true')
    parser.add_argument('--skip-nginx-test', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    decision = decide(args.iface, args.action, ip_output=args.ip_output)
    if args.dry_run or decision['result'] != 'apply':
        print(decision)
        return 0 if decision['result'] != 'fail-closed' else 1
    try:
        outcome = apply_decision(
            decision, nginx_conf=args.nginx_conf, origin_env=args.origin_env,
            cert_text=args.cert_text, skip_cert_check=args.skip_cert_check,
            skip_nginx_test=args.skip_nginx_test,
        )
    except Exception as exc:  # noqa: BLE001
        print(f'nm-bind-event: {exc}', file=sys.stderr)
        return 1
    print(outcome)
    return 0 if outcome['result'] in ('apply', 'unchanged') else 1


if __name__ == '__main__':
    raise SystemExit(main())
