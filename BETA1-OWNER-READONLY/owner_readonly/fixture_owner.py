"""Local Owner fixture with DAY30–44 telemetry shapes. GET only. No hardware."""
from __future__ import annotations

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FIXTURE = ROOT / "fixtures" / "day44_hold_only.json"


def load_fixture(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class FixtureState:
    def __init__(self, payload, telemetry_auth=False):
        self.payload = payload
        self.writes = []
        self.telemetry_auth = telemetry_auth


def make_handler(state, routes):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            return

        def _reject_write(self):
            state.writes.append(self.command + " " + self.path)
            self.send_response(405)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"error":"readonly"}')

        def do_POST(self):
            self._reject_write()

        def do_PUT(self):
            self._reject_write()

        def do_PATCH(self):
            self._reject_write()

        def do_DELETE(self):
            self._reject_write()

        def do_GET(self):
            key = routes.get(self.path)
            if key is None:
                self.send_response(404)
                self.end_headers()
                return
            if state.telemetry_auth and key == "telemetry" and not self.headers.get("Cookie"):
                self.send_response(401)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"error":"unauthorized"}')
                return
            body = json.dumps(state.payload[key]).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

    return Handler


def serve(host, port, routes, state):
    server = ThreadingHTTPServer((host, port), make_handler(state, routes))
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", default=str(DEFAULT_FIXTURE))
    parser.add_argument("--telemetry-port", type=int, default=18082)
    parser.add_argument("--owner-port", type=int, default=18084)
    parser.add_argument("--telemetry-auth", action="store_true",
                        default=os.environ.get("UGV_BETA1_FIXTURE_TELEMETRY_AUTH", "").strip() in {"1", "true", "TRUE"})
    args = parser.parse_args()
    state = FixtureState(load_fixture(args.fixture), telemetry_auth=args.telemetry_auth)
    telemetry = serve("127.0.0.1", args.telemetry_port, {"/api/telemetry": "telemetry"}, state)
    owner = serve("127.0.0.1", args.owner_port, {
        "/api/production-stop": "production_stop",
        "/api/owner-diagnostics": "owner_diagnostics",
        "/api/externalnav": "externalnav",
    }, state)
    print(f"FIXTURE_OWNER telemetry=127.0.0.1:{args.telemetry_port} owner=127.0.0.1:{args.owner_port}", flush=True)
    try:
        import threading
        threading.Thread(target=owner.serve_forever, daemon=True).start()
        telemetry.serve_forever()
    finally:
        telemetry.server_close()
        owner.shutdown()
        owner.server_close()


if __name__ == "__main__":
    main()
