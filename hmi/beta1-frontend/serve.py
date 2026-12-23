#!/usr/bin/env python3
"""Local static server and same-origin proxy for UGV Web HMI Beta 1.0.

Serves this directory and proxies /api/beta1 to the existing Backend on
127.0.0.1:5051. The operator token may be injected for operator routes.
The engineer token stays in process environment and is injected only after
a separate local engineering login. Tokens are never written to JavaScript,
URLs, or logs.
"""
from __future__ import annotations

import argparse
import hmac
import http.client
import http.server
import json
import os
import secrets
import socketserver
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = 5051
TOKEN_FILE = Path(os.environ.get("LOCALAPPDATA", str(ROOT))) / "UGV-Beta1-Frontend" / "operator.token"
SESSION_COOKIE = "ugv_beta1_eng"
SESSIONS = set()


def operator_token():
    env = os.environ.get("BETA_OPERATOR") or os.environ.get("UGV_OPERATOR_TOKEN") or ""
    if env.strip():
        return env.strip()
    if TOKEN_FILE.is_file():
        return TOKEN_FILE.read_text(encoding="utf-8").strip()
    return ""


def engineer_token():
    return (os.environ.get("BETA_ENGINEER") or "").strip()


def cookie_value(header, name):
    if not header:
        return ""
    for part in header.split(";"):
        item = part.strip()
        if item.startswith(name + "="):
            return item[len(name) + 1:].strip()
    return ""


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _json(self, status, payload, extra_headers=None):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        if extra_headers:
            for key, value in extra_headers:
                self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length > 4096:
            return None
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        return data if isinstance(data, dict) else None

    def _loopback(self):
        host = (self.client_address[0] or "")
        return host in ("127.0.0.1", "::1", "localhost")

    def _session_ok(self):
        sid = cookie_value(self.headers.get("Cookie"), SESSION_COOKIE)
        return bool(sid) and sid in SESSIONS

    def _handle_hmi(self):
        path = urlsplit(self.path).path
        if path == "/hmi/engineering/session" and self.command == "GET":
            self._json(200, {
                "authorized": self._session_ok(),
                "engineer_login_available": bool(engineer_token()),
                "role": "engineer" if self._session_ok() else "operator"
            })
            return True
        if path == "/hmi/engineering/login" and self.command == "POST":
            if not self._loopback():
                self._json(403, {"error": {"code": "forbidden"}})
                return True
            body = self._read_json()
            secret = ""
            if body and isinstance(body.get("secret"), str):
                secret = body.get("secret").strip()
            expected = engineer_token()
            if not expected or not secret or len(secret) != len(expected) or not hmac.compare_digest(secret, expected):
                self._json(403, {"error": {"code": "forbidden"}})
                return True
            sid = secrets.token_hex(24)
            SESSIONS.add(sid)
            cookie = "%s=%s; HttpOnly; SameSite=Strict; Path=/" % (SESSION_COOKIE, sid)
            self._json(200, {"authorized": True, "role": "engineer"}, extra_headers=[("Set-Cookie", cookie)])
            return True
        if path == "/hmi/engineering/logout" and self.command == "POST":
            sid = cookie_value(self.headers.get("Cookie"), SESSION_COOKIE)
            if sid:
                SESSIONS.discard(sid)
            cookie = "%s=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0" % SESSION_COOKIE
            self._json(200, {"authorized": False, "role": "operator"}, extra_headers=[("Set-Cookie", cookie)])
            return True
        return False

    def do_GET(self):
        if urlsplit(self.path).path.startswith("/hmi/"):
            if not self._handle_hmi():
                self.send_error(404, "Not Found")
            return
        if self.path.startswith("/api/beta1"):
            if self.path.startswith("/api/beta1/owner"):
                self.send_error(403, "Forbidden")
                return
            self.proxy()
            return
        if self.path in ("/", "/index.html"):
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self):
        if urlsplit(self.path).path.startswith("/hmi/"):
            if not self._handle_hmi():
                self.send_error(404, "Not Found")
            return
        self.proxy_or_405()

    def do_PUT(self):
        self.proxy_or_405()

    def do_PATCH(self):
        self.proxy_or_405()

    def do_DELETE(self):
        self.proxy_or_405()

    def proxy_or_405(self):
        if self.path.startswith("/api/beta1"):
            if self.path.startswith("/api/beta1/owner"):
                self.send_error(403, "Forbidden")
                return
            self.proxy()
            return
        self.send_error(405, "Method Not Allowed")

    def proxy(self):
        parsed = urlsplit(self.path)
        length = int(self.headers.get("Content-Length", "0") or 0)
        body = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length", "cookie")}
        engineering = parsed.path.startswith("/api/beta1/engineering/")
        if engineering:
            headers.pop("Authorization", None)
            headers.pop("authorization", None)
            if self._session_ok() and engineer_token():
                headers["Authorization"] = "Bearer " + engineer_token()
        elif "Authorization" not in headers and "authorization" not in {k.lower() for k in headers}:
            token = operator_token()
            if token:
                headers["Authorization"] = "Bearer " + token
        try:
            conn = http.client.HTTPConnection(BACKEND_HOST, BACKEND_PORT, timeout=5)
            conn.request(self.command, parsed.path + (("?" + parsed.query) if parsed.query else ""), body=body, headers=headers)
            resp = conn.getresponse()
            payload = resp.read()
        except OSError:
            self.send_response(503)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b'{"error":{"code":"backend_unavailable"}}')
            return
        self.send_response(resp.status)
        for key, value in resp.getheaders():
            if key.lower() not in ("transfer-encoding", "connection"):
                self.send_header(key, value)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)
        conn.close()


class ReuseServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    parser = argparse.ArgumentParser(description="UGV HMI Beta 1.0 frontend")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    os.chdir(ROOT)
    with ReuseServer((args.host, args.port), Handler) as httpd:
        print("UGV HMI Beta 1.0: http://%s:%s/" % (args.host, args.port), flush=True)
        print("Proxy /api/beta1 -> http://%s:%s/api/beta1 (operator role; engineer after local login)" % (BACKEND_HOST, BACKEND_PORT), flush=True)
        httpd.serve_forever()


if __name__ == "__main__":
    main()
