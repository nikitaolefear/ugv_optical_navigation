"""Loopback WSGI entry point for the observation-only LIVE Control deployment."""
import json
import os
from pathlib import Path
import re
import secrets
import sys
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from owner_status import gateway_status_from_env, readiness

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "deploy_snapshot_20261116/hmi/web_hmi"))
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


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def create_control_app(*, owner_status=None):
    if owner_status is None:
        owner_status = gateway_status_from_env(os.environ)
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
        result["readiness"] = readiness(result, owner_status.snapshot() if owner_status else None)
        return result

    app.view_functions["beta1.state"] = observe_with_readiness
    return app
