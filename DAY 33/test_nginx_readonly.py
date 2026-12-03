"""Test the rendered nginx policy on loopback against a recording dummy upstream."""
import argparse
from functools import partial
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
import ipaddress
from pathlib import Path
import socket
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread


PACKAGE = Path(__file__).resolve().parents[1] / 'DAY 31/patches/hmi-nginx-bind'
READ = (
    '/', '/login', '/account', '/api/session', '/api/status', '/api/telemetry',
    '/api/pixhawk/brakes/status', '/static/style.css?v=offline', '/static/account.js',
    '/static/brakes.js', '/static/disarm.js', '/static/app.js',
)
CONTROL = (
    '/api/command', '/api/pixhawk/arm', '/api/pixhawk/disarm', '/api/pixhawk/brakes/apply',
    '/api/pixhawk/brakes/release', '/api/pixhawk/brakes/keep', '/api/drive',
    '/api/mission/start', '/api/externalnav/tx', '/api/admin/roles/operator',
)


def matrix():
    for route in READ:
        for method in ('GET', 'HEAD'):
            yield method, route, {}, 200
    for route in ('/login', '/logout'):
        yield 'POST', route, {}, 200
    for route in CONTROL:
        yield 'POST', route, {}, 404
    yield 'GET', '/api/pixhawk/disarm/00000000-0000-4000-8000-000000000001', {}, 404
    yield 'GET', '/unknown', {}, 404
    for method in ('POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS', 'TRACE'):
        yield method, '/api/telemetry', {}, 405
    yield 'GET', '/logout', {}, 405
    yield 'DELETE', '/login', {}, 405
    yield 'POST', '/api/pixhawk/brakes/release', {
        'Cookie': 'session=offline-admin-fixture', 'X-CSRF-Token': 'offline-test-token',
    }, 404
    yield 'GET', '/api/telemetry', {'X-HTTP-Method-Override': 'POST'}, 400
    yield 'GET', '/api/telemetry', {'X-HTTP-Method': 'POST'}, 400
    yield 'GET', '/api/telemetry', {'X-Method-Override': 'POST'}, 400
    yield 'GET', '/api/telemetry?_method=POST', {}, 400
    for route in ('//api/telemetry', '/api/%74elemetry', '/api/x/../telemetry',
                  '/api//telemetry', '/api/pixhawk/brakes/%72elease',
                  '//api/pixhawk/brakes/release', '/api/telemetry/'):
        yield 'GET', route, {}, 404
    yield 'POST', '/%6cogin', {}, 404


class Recorder(BaseHTTPRequestHandler):
    def __init__(self, *args, journal, **kwargs):
        self.journal = journal
        super().__init__(*args, **kwargs)

    def log_message(self, *_args):
        pass

    def receive(self):
        self.journal.append((self.command, self.path))
        self.send_response(200)
        self.send_header('Content-Length', '0')
        self.end_headers()

    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = do_TRACE = receive


def run(cases, source):
    sys.path.insert(0, str(source))
    from render_ugv_hmi_bind import render_nginx

    journal = []
    with TemporaryDirectory(prefix='ugv-nginx-offline-') as directory:
        root = Path(directory)
        with socket.socket() as reserved:
            reserved.bind(('127.0.0.1', 0))
            frontend = reserved.getsockname()[1]
        with HTTPServer(('127.0.0.1', 0), partial(Recorder, journal=journal)) as upstream:
            thread = Thread(target=upstream.serve_forever, daemon=True)
            thread.start()
            try:
                return exercise(root, frontend, upstream.server_port, journal, cases, render_nginx)
            finally:
                upstream.shutdown()
                thread.join()


def exercise(root, frontend, upstream, journal, cases, render_nginx):
    command = ['nginx', '-p', str(root) + '/', '-c', 'nginx.conf']
    subprocess.run([
        'openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-noenc', '-days', '1',
        '-subj', '/CN=offline-nginx', '-addext', 'subjectAltName=IP:127.0.0.1',
        '-keyout', str(root / 'server.key'), '-out', str(root / 'server.crt'),
    ], capture_output=True, check=True)
    config = render_nginx(ipaddress.IPv4Address('192.168.110.60'))
    for before, after in (
        ('192.168.110.60:443', f'127.0.0.1:{frontend}'),
        ('server_name 192.168.110.60;', 'server_name 127.0.0.1;'),
        ('http://127.0.0.1:8083', f'http://127.0.0.1:{upstream}'),
        ('/etc/ugv-hmi/tls/', str(root) + '/'),
        ('/var/log/nginx/', str(root) + '/'),
    ):
        config = config.replace(before, after)
    temp_paths = '\n'.join(f'{kind}_temp_path {root}/{kind};'
                           for kind in ('client_body', 'proxy', 'fastcgi', 'uwsgi', 'scgi'))
    (root / 'nginx.conf').write_text(
        f'pid {root}/nginx.pid;\nerror_log {root}/error.log;\nevents {{}}\n'
        f'http {{ access_log off;\n{temp_paths}\n{config}\n}}\n')
    subprocess.run(command + ['-t'], check=True)
    subprocess.run(command, check=True)
    try:
        context = ssl.create_default_context(cafile=str(root / 'server.crt'))
        print('| # | Method | Path | Fixture | Expected | nginx | Upstream | Result |')
        print('|---|---|---|---|---|---|---|---|')
        failed = 0
        for number, (method, path, headers, expected) in enumerate(cases, 1):
            previous = len(journal)
            client = http.client.HTTPSConnection('127.0.0.1', frontend, context=context, timeout=4)
            try:
                client.request(method, path, headers=headers)
                response = client.getresponse()
                status = response.status
                response.read()
            finally:
                client.close()
            received = journal[previous:]
            wanted = [(method, path)] if expected == 200 else []
            passed = status == expected and received == wanted
            failed += not passed
            forwarded = ', '.join(f'`{verb} {target}`' for verb, target in received) or '—'
            fixture = ', '.join(headers) or '—'
            print(f'| {number} | {method} | `{path}` | {fixture} | {expected} | {status} | '
                  f'{forwarded} | {"PASS" if passed else "FAIL"} |')
        print(f'\n{len(cases) - failed}/{len(cases)} PASS')
        return int(bool(failed))
    finally:
        subprocess.run(command + ['-s', 'quit'], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=PACKAGE, help='Renderer source directory')
    args = parser.parse_args()
    raise SystemExit(run(tuple(matrix()), args.source.resolve()))
