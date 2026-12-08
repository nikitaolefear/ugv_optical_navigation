"""Local tablet demo. Loopback only. MockMotionSink and MockBrakeSink only."""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from mission_service import MissionDesk
from mission_backend import MissionRejected

HERE = Path(__file__).resolve().parent
PAGE = (HERE / 'tablet_mission.html').read_text(encoding='utf-8')
PANEL = (HERE / 'mission_panel.js').read_text(encoding='utf-8')
PASSWORD = 'isolated'


def pose(x, speed=0.0, **extra):
    sample = {'x': x, 'y': 0.0, 'yaw_deg': 0.0, 'speed_m_s': speed, 'fresh': True}
    sample.update(extra)
    return sample


class Demo:
    def __init__(self) -> None:
        self.now = 100.0
        self.desk = MissionDesk(lambda: self.now)
        self.sessions: dict[str, str] = {}

    def login(self, password: str, csrf: str, pending: str) -> str | None:
        if password != PASSWORD or not pending or self.sessions.get(pending) != csrf:
            return None
        token, issued = self.desk.open_session()
        self.sessions[token] = issued
        return token

    def scene(self, name: str) -> None:
        self.now += 1.0
        self.desk.reset_isolated()
        self.desk.mark_poll()
        if name in ('idle', 'link', 'stop'):
            if name == 'link':
                self.desk.set_link(False)
            if name == 'stop':
                token, csrf = self.desk.open_session()
                self.desk.prepare(token, csrf)
                self.desk.stop(token, csrf)
            return
        token, csrf = self.desk.open_session()
        self.desk.prepare(token, csrf)
        if name == 'ready':
            return
        self.desk.confirm(token, csrf)
        if name == 'confirm':
            return
        view = self.desk.view()
        self.desk.start(token, csrf, view['confirm_token'])
        if name == 'target':
            self.desk.tick(pose(0.0, 0.0))
            self.desk.tick(pose(0.6, 0.2))
        elif name == 'wait':
            self.desk.tick(pose(0.0, 0.0))
            self.desk.tick(pose(1.96, 0.1))
        elif name == 'reverse':
            self.desk.tick(pose(0.0, 0.0))
            self.desk.tick(pose(1.96, 0.1))
            self.desk.tick(pose(1.96, 0.0))
        elif name == 'unknown':
            self.desk.tick({'x': 0.4, 'y': 0.0, 'yaw_deg': 0.0, 'fresh': True})
        elif name == 'brakes':
            self.desk.tick(pose(0.0, 0.0))
            self.desk.tick(pose(1.96, 0.1))
            self.desk.tick(pose(1.96, 0.0))
        elif name == 'fault':
            self.desk.tick({'fresh': False})


DEMO = Demo()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _cookie(self) -> dict[str, str]:
        raw = self.headers.get('Cookie', '')
        found = {}
        for part in raw.split(';'):
            if '=' in part:
                key, value = part.strip().split('=', 1)
                found[key] = value
        return found

    def _send(self, code: int, body: bytes, content: str, cookies: list[str] | None = None) -> None:
        self.send_response(code)
        self.send_header('Content-Type', content)
        self.send_header('Cache-Control', 'no-store')
        for cookie in cookies or []:
            self.send_header('Set-Cookie', cookie)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, payload: dict) -> None:
        self._send(code, json.dumps(payload, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')

    def _session(self):
        cookies = self._cookie()
        token = cookies.get('session', '')
        csrf = DEMO.sessions.get(token, '')
        if not token or not csrf:
            return None, None
        return token, csrf

    def do_GET(self) -> None:
        if self.client_address[0] not in ('127.0.0.1', '::1'):
            self._send(403, b'loopback only', 'text/plain')
            return
        path = urlparse(self.path).path
        if path == '/mission_panel.js':
            self._send(200, PANEL.encode('utf-8'), 'text/javascript; charset=utf-8')
            return
        if path == '/login':
            pending, csrf = DEMO.desk.open_session()
            DEMO.sessions[pending] = csrf
            page = (
                '<!DOCTYPE html><html lang="uk"><body><form method="post" action="/login">'
                f'<input type="hidden" name="pending" value="{pending}">'
                f'<input type="hidden" name="csrf" value="{csrf}">'
                '<label>Пароль локальної демонстрації <input name="password" type="password"></label>'
                '<button type="submit">Увійти</button></form></body></html>'
            )
            self._send(200, page.encode('utf-8'), 'text/html; charset=utf-8')
            return
        token, csrf = self._session()
        if not token:
            self.send_response(303)
            self.send_header('Location', '/login')
            self.end_headers()
            return
        if path == '/api/mission/status':
            self._json(200, DEMO.desk.view())
            return
        if path != '/':
            self._send(404, b'', 'text/plain')
            return
        page = PAGE.replace('__CSRF__', csrf)
        self._send(200, page.encode('utf-8'), 'text/html; charset=utf-8')

    def do_POST(self) -> None:
        if self.client_address[0] not in ('127.0.0.1', '::1'):
            self._send(403, b'loopback only', 'text/plain')
            return
        length = int(self.headers.get('Content-Length', '0') or 0)
        raw = self.rfile.read(length) if length else b''
        path = urlparse(self.path).path
        if path == '/login':
            fields = {}
            for item in raw.decode('utf-8').split('&'):
                if '=' in item:
                    key, value = item.split('=', 1)
                    fields[key] = value
            token = DEMO.login(fields.get('password', ''), fields.get('csrf', ''), fields.get('pending', ''))
            if not token:
                self._send(403, 'Відхилено'.encode('utf-8'), 'text/plain; charset=utf-8')
                return
            self.send_response(303)
            self.send_header('Location', '/')
            self.send_header('Set-Cookie', f'session={token}; HttpOnly; Path=/')
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        token, csrf = self._session()
        if not token or self.headers.get('X-CSRF') != csrf:
            self._json(401, {'error': 'Потрібна авторизація'})
            return
        if path == '/demo/scene':
            name = json.loads(raw.decode('utf-8') or '{}').get('name', 'idle')
            DEMO.scene(name)
            self._json(200, DEMO.desk.view())
            return
        try:
            body = json.loads(raw.decode('utf-8') or '{}')
            if path == '/api/mission/prepare':
                payload = DEMO.desk.prepare(token, csrf)
            elif path == '/api/mission/confirm':
                payload = DEMO.desk.confirm(token, csrf)
            elif path == '/api/mission/start':
                payload = DEMO.desk.start(token, csrf, body.get('confirm_token', ''))
            elif path == '/api/mission/cancel':
                payload = DEMO.desk.cancel(token, csrf)
            elif path == '/api/mission/stop':
                payload = DEMO.desk.stop(token, csrf)
            else:
                self._json(404, {'error': 'Немає'})
                return
        except MissionRejected as error:
            DEMO._uncertain = True
            self._json(409, {'error': str(error), **DEMO.desk.view()})
            return
        self._json(200, payload)


def main() -> None:
    server = ThreadingHTTPServer(('127.0.0.1', 8765), Handler)
    server.serve_forever()


if __name__ == '__main__':
    main()
