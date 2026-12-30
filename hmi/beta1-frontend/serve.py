#!/usr/bin/env python3
"""Local static server and same-origin proxy for UGV Web HMI Beta 1.0.

Serves this directory and proxies /api/beta1 to the existing Backend on
127.0.0.1:5051. The operator token may be injected for operator routes.
The engineer token stays in process environment and is injected only after
a separate local engineering login. Tokens are never written to JavaScript,
URLs, or logs.

LIVE_READONLY by default reads the real Backend. Local fixtures are used
only when --fixtures is set. Operator writes, including STOP, are forwarded
to Backend and rejected there as 409 readonly. Owner routes stay hidden.

LIVE_CONTROL is a separate operator profile. Motion writes require
motion_ready and command_permissions. STOP and DISARM require the authorized
protective channel, not motion_ready. Fixtures never grant physical readiness.
DEMO frames are rejected in LIVE_CONTROL.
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
BACKEND_PORT = int(os.environ.get("BETA1_BACKEND_PORT") or "5051")
TOKEN_FILE = Path(os.environ.get("LOCALAPPDATA", str(ROOT))) / "UGV-Beta1-Frontend" / "operator.token"
SESSION_COOKIE = "ugv_beta1_eng"
OPERATOR_COOKIE = "ugv_beta1_operator"
SESSIONS = set()
OPERATOR_SESSIONS = set()
HMI_PROFILE = "DEMO"
HMI_FIXTURE = "nominal"
HMI_FIXTURES = False
BACKEND_LIVE = False
FIXTURE_NAMES = ("nominal", "unknown", "stale", "fault", "unavailable")
LIVE_CONTROL_FIXTURES = ("blocked", "unavailable", "stale")
WRITE_METHODS = ("POST", "PUT", "PATCH", "DELETE")


def operator_token():
    env = os.environ.get("BETA_OPERATOR") or os.environ.get("UGV_OPERATOR_TOKEN") or ""
    if env.strip():
        return env.strip()
    if TOKEN_FILE.is_file():
        return TOKEN_FILE.read_text(encoding="utf-8").strip()
    return ""


def engineer_token():
    return (os.environ.get("BETA_ENGINEER") or "").strip()


def live_readonly():
    return HMI_PROFILE == "LIVE_READONLY" or (BACKEND_LIVE and HMI_PROFILE != "LIVE_CONTROL")


def live_control():
    return HMI_PROFILE == "LIVE_CONTROL"


def probe_backend_live():
    """If the Frontend was started without --profile, follow Backend transport."""
    global BACKEND_LIVE
    if HMI_FIXTURES:
        BACKEND_LIVE = False
        return
    headers = {}
    token = operator_token()
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        conn = http.client.HTTPConnection(BACKEND_HOST, BACKEND_PORT, timeout=2)
        conn.request("GET", "/api/beta1/state", headers=headers)
        resp = conn.getresponse()
        payload = resp.read()
        conn.close()
        data = json.loads(payload.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError):
        return
    if HMI_PROFILE == "LIVE_CONTROL":
        BACKEND_LIVE = False
        return
    if isinstance(data, dict) and data.get("transport") == "LIVE_READONLY":
        BACKEND_LIVE = True
    elif isinstance(data, dict) and data.get("transport") == "DEMO":
        BACKEND_LIVE = False


def use_fixtures():
    return (live_readonly() or live_control()) and HMI_FIXTURES


def fixture_path(name=None):
    if live_control():
        chosen = name if name in LIVE_CONTROL_FIXTURES else HMI_FIXTURE
        if chosen not in LIVE_CONTROL_FIXTURES:
            chosen = "blocked"
        return ROOT / "fixtures" / ("live-control-%s.json" % chosen)
    chosen = name if name in FIXTURE_NAMES else HMI_FIXTURE
    if chosen not in FIXTURE_NAMES:
        chosen = "nominal"
    return ROOT / "fixtures" / ("live-readonly-%s.json" % chosen)


def looks_like_demo(data):
    if not isinstance(data, dict):
        return False
    if data.get("transport") == "DEMO" or data.get("demo") is True:
        return True
    sources = {}
    telemetry = data.get("telemetry")
    if isinstance(telemetry, dict) and isinstance(telemetry.get("data"), dict):
        sources = telemetry.get("data")
    elif isinstance(data.get("data"), dict):
        sources = data.get("data")
    return any(isinstance(item, dict) and (item.get("demo") is True or item.get("source") == "DEMO")
               for item in sources.values())


PROTECTIVE_ACTIONS = {"STOP", "DISARM"}


def command_permission(data, action):
    perms = data.get("command_permissions") if isinstance(data, dict) else None
    if not isinstance(perms, dict):
        return None
    item = perms.get(action)
    return item if isinstance(item, dict) else None


def protective_action_allowed(data, action):
    perm = command_permission(data, action)
    return (perm is not None and perm.get("allowed") is True
            and data.get("protective_command_available") is True)


def live_control_protective_available(data):
    if not isinstance(data, dict) or looks_like_demo(data) or HMI_FIXTURES:
        return False
    if data.get("transport") != "LIVE_CONTROL":
        return False
    return protective_action_allowed(data, "STOP") or protective_action_allowed(data, "DISARM")


def live_control_command_allowed(data, action):
    name = str(action or "").upper()
    if not isinstance(data, dict) or looks_like_demo(data) or HMI_FIXTURES:
        return False
    if data.get("transport") != "LIVE_CONTROL":
        return False
    perm = command_permission(data, name)
    if name in PROTECTIVE_ACTIONS:
        return protective_action_allowed(data, name)
    return (perm is not None and perm.get("allowed") is True
            and (name not in {"ARM", "START", "RESUME", "RELEASE"}
                 or data.get("motion_ready") is True))


def live_control_handshake_ready(data):
    if not isinstance(data, dict) or looks_like_demo(data):
        return False
    if HMI_FIXTURES:
        return False
    if data.get("transport") != "LIVE_CONTROL":
        return False
    hs = data.get("handshake") if isinstance(data.get("handshake"), dict) else {}
    return bool(data.get("motion_ready") is True and hs.get("backend_ready") is True and hs.get("owner_ready") is True)


OBSERVER_HEADERS = ("X-UGV-Observer-Proof", "X-UGV-Observer-User")


def observer_headers(headers):
    pairs = [headers.get_all(name, []) for name in OBSERVER_HEADERS]
    if not all(len(values) == 1 and values[0] for values in pairs):
        return {}
    return {name: values[0] for name, values in zip(OBSERVER_HEADERS, pairs)}


def probe_live_control_state(observer=None, operator=False):
    if not live_control() or HMI_FIXTURES:
        return None
    headers = dict(observer or {})
    token = operator_token()
    if operator and token:
        headers["Authorization"] = "Bearer " + token
        headers.pop("X-UGV-Observer-Proof", None)
        headers.pop("X-UGV-Observer-User", None)
    try:
        conn = http.client.HTTPConnection(BACKEND_HOST, BACKEND_PORT, timeout=2)
        conn.request("GET", "/api/beta1/state", headers=headers)
        resp = conn.getresponse()
        payload = resp.read()
        conn.close()
        data = json.loads(payload.decode("utf-8"))
    except (OSError, http.client.HTTPException, ValueError):
        return None
    return data if isinstance(data, dict) else None


def probe_live_control_handshake():
    return live_control_handshake_ready(probe_live_control_state())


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

    def _operator_ok(self):
        sid = cookie_value(self.headers.get("Cookie"), OPERATOR_COOKIE)
        return bool(sid) and sid in OPERATOR_SESSIONS

    def _handle_hmi(self):
        path = urlsplit(self.path).path
        if path == "/hmi/profile" and self.command == "GET":
            probe_backend_live()
            fixtures = use_fixtures()
            observer = observer_headers(self.headers)
            live_state = probe_live_control_state(observer, operator=self._operator_ok()) if live_control() and not fixtures else None
            handshake = live_control_handshake_ready(live_state) if live_control() and not fixtures else False
            protective = live_control_protective_available(live_state) if live_control() and not fixtures else False
            operator = live_control() and self._operator_ok()
            commands_allowed = (not live_readonly()) and (not live_control() or ((handshake or protective) and operator))
            role = None
            if live_control():
                if operator:
                    role = "operator"
                elif (live_state or {}).get("authenticated_role") == "observer" or observer:
                    role = "observer"
            elif live_readonly():
                role = "observer"
            else:
                role = "operator"
            self._json(200, {
                "profile": HMI_PROFILE,
                "fixture": HMI_FIXTURE if fixtures else None,
                "role": role,
                "commands_allowed": commands_allowed,
                "data_source": (
                    "LOCAL_FIXTURE" if fixtures
                    else "BACKEND_LIVE_CONTROL" if live_control()
                    else "BACKEND_LIVE_READONLY" if live_readonly()
                    else "LOCAL_DEMO_BACKEND"
                ),
                "cursor2_adapter": (
                    "LOCAL_FIXTURE" if fixtures
                    else "HANDSHAKE_REQUIRED" if live_control()
                    else "READY" if live_readonly()
                    else "DEMO"
                ),
                "temporary_assumption": fixtures,
                "backend": "127.0.0.1:%s" % BACKEND_PORT if not fixtures else None,
                "handshake_ready": handshake if live_control() else None,
                "protective_command_available": protective if live_control() else None,
            })
            return True
        if path == "/hmi/operator/session" and self.command == "GET":
            self._json(200, {
                "authorized": self._operator_ok(),
                "operator_login_available": bool(operator_token()) and live_control(),
                "role": "operator" if self._operator_ok() else (
                    "observer" if live_control() or live_readonly() else "operator"
                ),
            })
            return True
        if path == "/hmi/operator/login" and self.command == "POST":
            if not live_control():
                self._json(403, {"error": {"code": "forbidden"}})
                return True
            body = self._read_json()
            secret = ""
            if body and isinstance(body.get("secret"), str):
                secret = body.get("secret").strip()
            expected = operator_token()
            if not expected or not secret or len(secret) != len(expected) or not hmac.compare_digest(secret, expected):
                self._json(403, {"error": {"code": "forbidden"}})
                return True
            sid = secrets.token_hex(24)
            OPERATOR_SESSIONS.add(sid)
            cookie = "%s=%s; HttpOnly; SameSite=Strict; Path=/" % (OPERATOR_COOKIE, sid)
            self._json(200, {"authorized": True, "role": "operator"}, extra_headers=[("Set-Cookie", cookie)])
            return True
        if path == "/hmi/operator/logout" and self.command == "POST":
            sid = cookie_value(self.headers.get("Cookie"), OPERATOR_COOKIE)
            if sid:
                OPERATOR_SESSIONS.discard(sid)
            cookie = "%s=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0" % OPERATOR_COOKIE
            self._json(200, {"authorized": False, "role": "observer"}, extra_headers=[("Set-Cookie", cookie)])
            return True
        if path == "/hmi/engineering/session" and self.command == "GET":
            self._json(200, {
                "authorized": self._session_ok(),
                "engineer_login_available": bool(engineer_token()) and not live_readonly() and not live_control(),
                "role": None if live_control() else "engineer" if self._session_ok() else "operator"
            })
            return True
        if path == "/hmi/engineering/login" and self.command == "POST":
            if live_readonly() or live_control() or not self._loopback():
                blocked = live_readonly() or live_control()
                self._json(503 if blocked else 403, {
                    "error": {"code": "readonly" if live_readonly() else (
                        "live_control_blocked" if live_control() else "forbidden"
                    )}
                })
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
            if use_fixtures():
                self.serve_readonly()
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
            if use_fixtures():
                if urlsplit(self.path).path.startswith("/api/beta1/engineering"):
                    self._json(503, {"error": {"code": "readonly" if live_readonly() else "live_control_blocked"}})
                    return
                action = ""
                if live_control() and urlsplit(self.path).path == "/api/beta1/commands":
                    body = self._read_json() or {}
                    action = str(body.get("action") or "").upper()
                protective = action in PROTECTIVE_ACTIONS
                self._json(503 if protective else 409, {
                    "error": {"code": "readonly" if live_readonly() else (
                        "protective_channel_unavailable" if protective else "live_control_blocked"
                    )},
                    "ack": None,
                    "delivered": False,
                    "physical_execution": None,
                    "independent_stop_required": bool(protective and live_control()),
                })
                return
            if live_control():
                parsed = urlsplit(self.path)
                body = None
                action = ""
                if not self._operator_ok() and parsed.path not in ("/api/beta1/state", "/api/beta1/telemetry"):
                    length = int(self.headers.get("Content-Length", "0") or 0)
                    if length:
                        self.rfile.read(length)
                    self._json(403, {
                        "error": {"code": "forbidden"},
                        "ack": None,
                        "delivered": False,
                        "physical_execution": None,
                    })
                    return
                if parsed.path == "/api/beta1/commands" and self.command == "POST":
                    length = int(self.headers.get("Content-Length", "0") or 0)
                    body = self.rfile.read(length) if length else b"{}"
                    try:
                        payload = json.loads(body.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
                        payload = {}
                    action = str((payload or {}).get("action") or "").upper()
                    if not live_control_command_allowed(probe_live_control_state(operator=True), action):
                        protective = action in PROTECTIVE_ACTIONS
                        self._json(503, {
                            "error": {"code": "protective_channel_unavailable" if protective else "physical_admission_unavailable"},
                            "ack": None,
                            "delivered": False,
                            "physical_execution": None,
                            "independent_stop_required": protective,
                        })
                        return
                    self.proxy(body)
                    return
                if (parsed.path.startswith("/api/beta1/missions")
                        or parsed.path in ("/api/beta1/plan", "/api/beta1/defaults")):
                    self.proxy()
                    return
                self._json(503, {
                    "error": {"code": "physical_admission_unavailable"},
                    "ack": None,
                    "delivered": False,
                    "independent_stop_required": False,
                })
                return
            self.proxy()
            return
        self.send_error(405, "Method Not Allowed")

    def serve_readonly(self):
        parsed = urlsplit(self.path)
        if self.command in WRITE_METHODS:
            self._json(409, {"error": {"code": "readonly" if live_readonly() else "live_control_blocked"}})
            return
        if parsed.path.startswith("/api/beta1/engineering"):
            self._json(503, {"error": {"code": "readonly" if live_readonly() else "live_control_blocked"}})
            return
        if parsed.path in ("/api/beta1/state", "/api/beta1/telemetry"):
            path = fixture_path()
            if not path.is_file():
                self._json(503, {"error": {"code": "fixture_unavailable"}})
                return
            payload = json.loads(path.read_text(encoding="utf-8"))
            if payload.get("transport") == "DEMO" or payload.get("demo") is True:
                self._json(503, {"error": {"code": "demo_substitution_forbidden"}})
                return
            self._json(200, payload)
            return
        if parsed.path.startswith("/api/beta1/missions") or parsed.path.startswith("/api/beta1/logs/"):
            self._json(200, [])
            return
        self._json(409, {"error": {"code": "readonly" if live_readonly() else "live_control_blocked"}})

    def proxy(self, body=None):
        parsed = urlsplit(self.path)
        if body is None:
            length = int(self.headers.get("Content-Length", "0") or 0)
            body = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length", "cookie")}
        observer = observer_headers(self.headers) if live_control() else {}
        if live_control():
            headers = {k: v for k, v in headers.items()
                       if k.lower() not in {name.lower() for name in OBSERVER_HEADERS}}
        engineering = parsed.path.startswith("/api/beta1/engineering/")
        if engineering:
            headers.pop("Authorization", None)
            headers.pop("authorization", None)
            if self._session_ok() and engineer_token():
                headers["Authorization"] = "Bearer " + engineer_token()
        elif live_control() and self._operator_ok():
            token = operator_token()
            if token:
                headers["Authorization"] = "Bearer " + token
        elif live_control():
            headers.pop("Authorization", None)
            headers.pop("authorization", None)
            headers.update(observer)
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
        if (live_readonly() or live_control()) and payload:
            try:
                data = json.loads(payload.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                data = None
            if isinstance(data, dict) and looks_like_demo(data):
                self._json(503, {"error": {"code": "demo_substitution_forbidden"}})
                conn.close()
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
    parser.add_argument("--profile", default=os.environ.get("UGV_HMI_PROFILE", "DEMO"),
                        choices=["DEMO", "LIVE_READONLY", "live-readonly", "demo",
                                 "LIVE_CONTROL", "live-control"])
    parser.add_argument("--fixture", default=os.environ.get("UGV_HMI_FIXTURE", ""),
                        choices=[""] + list(FIXTURE_NAMES) + list(LIVE_CONTROL_FIXTURES))
    parser.add_argument("--fixtures", action="store_true",
                        default=os.environ.get("UGV_HMI_FIXTURES", "").strip() in {"1", "true", "TRUE", "yes"},
                        help="Serve local LIVE_READONLY or LIVE_CONTROL fixtures instead of Backend")
    parser.add_argument("--backend-port", type=int, default=None)
    args = parser.parse_args()
    global HMI_PROFILE, HMI_FIXTURE, HMI_FIXTURES, BACKEND_PORT
    profile_key = str(args.profile).upper().replace("-", "_")
    if profile_key == "LIVE_CONTROL":
        HMI_PROFILE = "LIVE_CONTROL"
    elif profile_key == "LIVE_READONLY":
        HMI_PROFILE = "LIVE_READONLY"
    else:
        HMI_PROFILE = "DEMO"
    if args.fixture:
        HMI_FIXTURE = args.fixture
    else:
        HMI_FIXTURE = "blocked" if HMI_PROFILE == "LIVE_CONTROL" else "nominal"
    HMI_FIXTURES = bool(args.fixtures)
    if args.backend_port:
        BACKEND_PORT = args.backend_port
    elif os.environ.get("BETA1_BACKEND_PORT"):
        BACKEND_PORT = int(os.environ["BETA1_BACKEND_PORT"])
    os.chdir(ROOT)
    with ReuseServer((args.host, args.port), Handler) as httpd:
        print("UGV HMI Beta 1.0: http://%s:%s/" % (args.host, args.port), flush=True)
        if use_fixtures() and live_control():
            print("Profile LIVE_CONTROL: local fixtures only, commands blocked, Pi not used", flush=True)
        elif use_fixtures():
            print("Profile LIVE_READONLY: local fixtures only, commands blocked, Pi not used", flush=True)
        elif live_control():
            print("Profile LIVE_CONTROL: proxy /api/beta1 -> http://%s:%s/api/beta1, motion waits for motion_ready; STOP/DISARM wait for protective channel" % (
                BACKEND_HOST, BACKEND_PORT), flush=True)
        elif live_readonly():
            print("Profile LIVE_READONLY: proxy /api/beta1 -> http://%s:%s/api/beta1, commands blocked" % (
                BACKEND_HOST, BACKEND_PORT), flush=True)
        else:
            print("Proxy /api/beta1 -> http://%s:%s/api/beta1 (operator role; engineer after local login)" % (BACKEND_HOST, BACKEND_PORT), flush=True)
        httpd.serve_forever()


if __name__ == "__main__":
    main()
