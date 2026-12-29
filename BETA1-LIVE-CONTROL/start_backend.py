"""Loopback WSGI entry point for the observation-only LIVE Control deployment."""
import json
import os
from pathlib import Path
import secrets
import sys
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "deploy_snapshot_20261116/hmi/web_hmi"))
from beta1 import create_app


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def create_control_app():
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

    app.view_functions["beta1.state"] = observe
    return app
