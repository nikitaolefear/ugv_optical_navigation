#!/usr/bin/env python3
"""Local static server and same-origin proxy for UGV Web HMI Beta 1.0.

Serves this directory and proxies /api/beta1 to the existing Backend on
127.0.0.1:5051. Only the operator token may be injected. Engineer and
simulator tokens are never read or forwarded by this process.
"""
from __future__ import annotations

import argparse
import http.client
import http.server
import os
import socketserver
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = 5051
TOKEN_FILE = Path(os.environ.get("LOCALAPPDATA", str(ROOT))) / "UGV-Beta1-Frontend" / "operator.token"


def operator_token():
    env = os.environ.get("BETA_OPERATOR") or os.environ.get("UGV_OPERATOR_TOKEN") or ""
    if env.strip():
        return env.strip()
    if TOKEN_FILE.is_file():
        return TOKEN_FILE.read_text(encoding="utf-8").strip()
    return ""


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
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
        headers = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length")}
        if "Authorization" not in headers and "authorization" not in {k.lower() for k in headers}:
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
        print("Proxy /api/beta1 -> http://%s:%s/api/beta1 (operator role only)" % (BACKEND_HOST, BACKEND_PORT), flush=True)
        httpd.serve_forever()


if __name__ == "__main__":
    main()
