"""Loopback WSGI entry point for the standard LIVE Control Backend."""
import json
import os
from pathlib import Path
import re
import secrets
import sys
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from gateway_live import gateway_live_from_env
from live_admission import admission_from_env
from mission_api import LiveBridge, install_mission_api
from owner_status import gateway_status_from_env, readiness

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[0]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "deploy_snapshot_20261116/hmi/web_hmi"))
sys.path.insert(0, str(ROOT / "BETA1-GATEWAY-LIVE-29.4/payload"))
if Path("/opt/ugv-disarm/package").is_dir():
    sys.path.insert(0, "/opt/ugv-disarm/package")
from beta1 import create_app
from flask import request as incoming


def observer_role(proof, username):
    """The authenticated 8445 site's explicit grant is observation only."""
    if not username or not re.fullmatch(r"[0-9a-f]{64}", proof):
        return None
    try:
        config = (ROOT / ".observer-proxy.conf").read_text(encoding="ascii")
    except (OSError, UnicodeError):
        return None
    expected = re.fullmatch(r'proxy_set_header X-UGV-Observer-Proof "([0-9a-f]{64})";\n', config)
    if expected and secrets.compare_digest(expected[1], proof):
        return "observer"
    return None


def operator_identity(header, token):
    if not token or not header:
        return None
    expected = "Bearer " + token
    if len(header) != len(expected):
        return None
    if secrets.compare_digest(header, expected):
        return {"id": 1, "username": "operator", "role": "operator"}
    return None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def authenticate_request(req, token):
    identity = operator_identity(req.headers.get("Authorization", ""), token)
    if identity is not None:
        return identity
    role = observer_role(
        req.headers.get("X-UGV-Observer-Proof", ""),
        req.headers.get("X-UGV-Observer-User", ""),
    )
    if role == "observer":
        username = req.headers.get("X-UGV-Observer-User") or "observer"
        return {"id": 2, "username": username[:64], "role": "observer"}
    return None


def create_control_app(*, owner_status=None, gateway=None, admission=None):
    if owner_status is None:
        owner_status = gateway_status_from_env(os.environ)
    if gateway is None:
        gateway = gateway_live_from_env(os.environ)
    if admission is None:
        admission = admission_from_env(os.environ)
    token = os.environ["BETA_OPERATOR"]
    profile = json.loads((ROOT / "BETA1-OWNER-READONLY/config/profile_physical_markers.json"
                          ).read_text(encoding="utf-8-sig"))
    app = create_app(profile, dict(operator=token, engineer=secrets.token_hex(24),
                                   simulator=secrets.token_hex(24)),
                     os.environ["BETA1_CONTROL_DATA"], transport="LIVE_CONTROL")
    state = app.view_functions["beta1.state"]
    opener = build_opener(ProxyHandler({}), NoRedirect())

    def observe():
        result = state()
        result["authenticated_role"] = observer_role(
            incoming.headers.get("X-UGV-Observer-Proof", ""),
            incoming.headers.get("X-UGV-Observer-User", ""),
        )
        operator = operator_identity(incoming.headers.get("Authorization", ""), token)
        if operator is not None:
            result["authenticated_role"] = "operator"
        result["deployment"]["telemetry_source"] = None
        try:
            request = Request("http://127.0.0.1:5052/api/beta1/state",
                              headers={"Authorization": "Bearer " + token}, method="GET")
            with opener.open(request, timeout=.6) as response:
                body = response.read(256 * 1024 + 1)
            if len(body) > 256 * 1024:
                return result
            observed = json.loads(body)
            deployment = observed.get("deployment", {})
            if (observed.get("transport") != "LIVE_READONLY"
                    or deployment.get("readonly") is not True
                    or deployment.get("commands_blocked") is not True):
                return result
            result["deployment"]["telemetry_source"] = "LIVE_READONLY"
            for key in ("fresh", "age_ms", "armed", "stop", "stop_source", "telemetry",
                        "power", "pwm_us", "confirmed_brake", "stop_diagnostic", "last_stop_diagnostic"):
                if key in observed:
                    result[key] = observed[key]
            result["deployment"]["live_owner_connected"] = deployment.get("live_owner_connected") is True
        except (OSError, ValueError, AttributeError):
            pass
        return result

    def observe_with_readiness():
        result = observe()
        ipc = None
        if gateway is not None:
            snap = gateway.snapshot("STATUS")
            ipc = {"ipc": snap.get("ipc", "unavailable"), "commands_enabled": False}
        elif owner_status is not None:
            ipc = owner_status.snapshot()
        result["readiness"] = readiness(result, ipc)
        return result

    def nav_boot_reader():
        try:
            request = Request("http://127.0.0.1:8084/api/nav-boot", method="GET")
            with opener.open(request, timeout=0.5) as response:
                return json.loads(response.read(65536).decode("utf-8"))
        except (OSError, ValueError, json.JSONDecodeError):
            return None

    bridge = LiveBridge(gateway, admission, nav_reader=nav_boot_reader)
    install_mission_api(
        app,
        bridge=bridge,
        authenticate=lambda req: authenticate_request(req, token),
    )
    from flask import jsonify

    base_state = app.view_functions["beta1.state"]

    def observe_state():
        data = base_state()
        if isinstance(data, tuple):
            body, status = data[0], data[1]
            if hasattr(body, "get_json"):
                body = body.get_json()
        else:
            body, status = data, 200
        merged = observe_with_readiness()
        if isinstance(body, dict) and isinstance(merged, dict):
            readonly = (merged.get("deployment") or {}).get("telemetry_source") == "LIVE_READONLY"
            for key in ("fresh", "age_ms", "armed", "stop", "stop_source", "telemetry",
                        "power", "pwm_us", "confirmed_brake", "stop_diagnostic", "last_stop_diagnostic"):
                if key in merged and (readonly or key not in body):
                    body[key] = merged[key]
            dep = dict(body.get("deployment") or {})
            mdep = merged.get("deployment") or {}
            if mdep.get("telemetry_source"):
                dep["telemetry_source"] = mdep["telemetry_source"]
            if "live_owner_connected" in mdep:
                dep["live_owner_connected"] = mdep["live_owner_connected"]
            body["deployment"] = dep
            if merged.get("readiness") is not None:
                body["readiness"] = merged["readiness"]
            if "authenticated_role" not in body or body.get("authenticated_role") is None:
                body["authenticated_role"] = merged.get("authenticated_role")
        return jsonify(body), status

    app.view_functions["beta1.state"] = observe_state
    if "beta1.telemetry" in app.view_functions:
        app.view_functions["beta1.telemetry"] = observe_state
    return app
