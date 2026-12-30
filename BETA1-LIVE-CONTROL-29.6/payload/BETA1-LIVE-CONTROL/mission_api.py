"""LIVE mission and motion bridge on the standard /api/beta1 Backend.

Maps existing HMI commands onto Gateway LIVE 29.4 operations. Does not
reimplement Owner mission logic, retry lost IPC replies, or treat ACK as
physical completion.
"""
from __future__ import annotations

from uuid import uuid4

from flask import g, jsonify, request

from live_admission import motion_ready as admission_motion_ready
from live_admission import permissions

HMI_TO_LIVE = {
    "ARM": "ARM",
    "DISARM": "DISARM",
    "START": "MOTION_START",
    "PAUSE": "MOTION_PAUSE",
    "RESUME": "MOTION_RESUME",
    "STOP": "MOTION_STOP",
    "CANCEL": "MOTION_STOP",
}
LIBRARY_PATHS = (
    "/api/beta1/missions",
    "/api/beta1/plan",
    "/api/beta1/defaults",
)


def _receipt(*, action, delivered, reply=None, error=None, status=200):
    body = {
        "action": action,
        "stage": "queued" if delivered else "refused",
        "delivered": bool(delivered),
        "ack": None,
        "physical_execution": None,
        "independent_stop_required": action in ("STOP", "DISARM", "CANCEL"),
        "ipc": reply if isinstance(reply, dict) else None,
    }
    if error:
        body["error"] = {"code": error}
    return body, status


def mission_payload(selected):
    selected = selected if isinstance(selected, dict) else {}
    if selected.get("profile") == "linear_home_2m_home":
        return {"profile": "linear_home_2m_home"}
    payload = {}
    for key in ("id", "name", "type", "marker_id", "m", "params", "from", "to"):
        if key in selected:
            payload[key] = selected[key]
    if "from" not in payload:
        payload["from"] = "HOME"
    if "to" not in payload:
        payload["to"] = selected.get("to") or selected.get("name") or "HOME"
    return payload


class LiveBridge:
    def __init__(self, gateway, admission, *, nav_reader=None):
        self.gateway = gateway
        self.admission = admission
        self.nav_reader = nav_reader
        self.selected = None
        self.last_status = None
        self.last_motion = None

    def refresh(self):
        if self.gateway is None:
            self.last_status = {"ok": False, "ipc": "not_configured"}
            self.last_motion = {"ok": False, "ipc": "not_configured"}
            return
        self.last_status = self.gateway.snapshot("STATUS")
        self.last_motion = self.gateway.snapshot("MOTION_STATUS")

    def nav(self):
        if self.nav_reader is None:
            return None
        try:
            return self.nav_reader()
        except (OSError, ValueError, TypeError):
            return None

    def contract(self, role):
        self.refresh()
        nav = self.nav()
        perms = permissions(
            self.admission, role=role, status=self.last_status,
            motion=self.last_motion, nav=nav,
        )
        owner = bool(self.last_status and (self.last_status.get("ok") is True
                                           or self.last_status.get("ipc") == "confirmed"))
        motion_ok = admission_motion_ready(
            self.admission, self.last_status, self.last_motion, nav,
        )
        protective_ok = perms["STOP"]["allowed"] or perms["DISARM"]["allowed"]
        motion = self.last_motion if isinstance(self.last_motion, dict) else {}
        command = motion.get("command") if isinstance(motion.get("command"), dict) else motion
        command = command if isinstance(command, dict) else {}
        phase = command.get("state") or motion.get("state") or "UNAVAILABLE"
        return {
            "motion_ready": motion_ok,
            "protective_command_available": protective_ok,
            "handshake": {"backend_ready": True, "owner_ready": owner},
            "command_permissions": perms,
            "phase": phase,
            "mission": command,
            "selected_mission": self.selected,
            "ack": None,
            "pending": None,
        }

    def command(self, action, actor, role):
        action = str(action or "").upper()
        contract = self.contract(role)
        permission = contract["command_permissions"].get(action)
        if role != "operator":
            return _receipt(action=action, delivered=False, error="forbidden", status=403)
        if permission is None:
            return _receipt(action=action, delivered=False, error="invalid", status=400)
        if permission["allowed"] is not True:
            return _receipt(action=action, delivered=False, error=permission["reason"], status=503)
        if self.gateway is None:
            return _receipt(action=action, delivered=False, error="transport_unavailable", status=503)
        request_id = str(uuid4())
        if action not in HMI_TO_LIVE:
            return _receipt(action=action, delivered=False, error="invalid", status=400)
        try:
            if action == "START":
                reply = self._start(actor, request_id)
            else:
                operation = HMI_TO_LIVE[action]
                payload = {} if operation.startswith("MOTION_") else None
                reply = self.gateway.call(operation, actor, request_id, payload)
        except (OSError, EOFError, ValueError, RuntimeError, PermissionError, TimeoutError):
            return _receipt(action=action, delivered=False, error="TRANSPORT_RESULT_UNKNOWN", status=503)
        delivered = isinstance(reply, dict) and reply.get("ok") is True
        # IPC acceptance is delivery to Owner, not physical completion.
        status = 202 if delivered else 409
        error = None if delivered else (reply.get("error") if isinstance(reply, dict) else "rejected")
        return _receipt(action=action, delivered=delivered, reply=reply, error=error, status=status)

    def _start(self, actor, request_id):
        motion = self.last_motion if isinstance(self.last_motion, dict) else {}
        command = motion.get("command") if isinstance(motion.get("command"), dict) else motion
        state = (command or {}).get("state")
        payload = mission_payload(self.selected)
        if state in ("COMPLETE", "COMPLETED"):
            preview = self.gateway.call("MISSION_PREVIEW", actor, str(uuid4()), payload)
            if not (isinstance(preview, dict) and preview.get("ok") is True):
                return preview
            request = self.gateway.call("MISSION_REQUEST", actor, str(uuid4()), payload)
            if not (isinstance(request, dict) and request.get("ok") is True):
                return request
        elif state not in ("VERIFIED", "READY", "IDLE", None) and self.selected:
            request = self.gateway.call("MISSION_REQUEST", actor, str(uuid4()), payload)
            if not (isinstance(request, dict) and request.get("ok") is True):
                return request
        return self.gateway.call("MOTION_START", actor, request_id, payload)

    def prepare_mission(self, actor, role, payload):
        if role != "operator":
            return _receipt(action="MISSION_REQUEST", delivered=False, error="forbidden", status=403)
        if not self.admission.get("commands"):
            self.selected = dict(payload or {})
            return {"saved": True, "delivered": False, "physical_execution": None,
                    "mission": self.selected}, 200
        if self.gateway is None:
            return _receipt(action="MISSION_REQUEST", delivered=False,
                            error="transport_unavailable", status=503)
        body = mission_payload(payload)
        try:
            preview = self.gateway.call("MISSION_PREVIEW", actor, str(uuid4()), body)
            request = self.gateway.call("MISSION_REQUEST", actor, str(uuid4()), body)
        except (OSError, EOFError, ValueError, RuntimeError, PermissionError, TimeoutError):
            return _receipt(action="MISSION_REQUEST", delivered=False,
                            error="TRANSPORT_RESULT_UNKNOWN", status=503)
        self.selected = dict(payload or {})
        delivered = isinstance(request, dict) and request.get("ok") is True
        return {
            "saved": True,
            "delivered": delivered,
            "physical_execution": None,
            "ack": None,
            "preview": preview,
            "request": request,
            "mission": self.selected,
        }, 202 if delivered else 409


def install_mission_api(app, *, bridge, authenticate):
    """Register the production mission bridge on the standard LIVE Backend."""

    @app.before_request
    def live_library_gate():
        if request.path.startswith("/api/beta1/missions") or request.path in (
                "/api/beta1/plan", "/api/beta1/defaults"):
            identity = authenticate(request)
            if identity is None:
                return jsonify(error={"code": "unauthorized"}), 401
            g.live_identity = identity
            if request.method not in ("GET", "HEAD") and identity.get("role") != "operator":
                return jsonify(error={"code": "forbidden"}), 403

    original_command = app.view_functions.get("beta1.command")
    original_state = app.view_functions.get("beta1.state")
    original_plan = app.view_functions.get("beta1.plan")
    original_library = app.view_functions.get("beta1.library_api")

    def command():
        identity = authenticate(request)
        if identity is None:
            return jsonify(error={"code": "unauthorized"}), 401
        action = (request.get_json(silent=True) or {}).get("action")
        actor = {"id": identity["id"], "username": identity["username"]}
        body, status = bridge.command(action, actor, identity.get("role"))
        return jsonify(body), status

    def state():
        result = original_state()
        if isinstance(result, tuple):
            payload, status = result[0], result[1]
        else:
            payload, status = result, 200
        if hasattr(payload, "get_json"):
            data = payload.get_json()
        else:
            data = payload
        identity = authenticate(request) or {}
        data = dict(data or {})
        readiness = data.get("readiness")
        telemetry_source = (data.get("deployment") or {}).get("telemetry_source")
        live_owner = (data.get("deployment") or {}).get("live_owner_connected")
        data.update(bridge.contract(identity.get("role")))
        data["authenticated_role"] = identity.get("role")
        data["transport"] = "LIVE_CONTROL"
        deployment = dict(data.get("deployment") or {})
        deployment["commands_blocked"] = data.get("motion_ready") is not True
        deployment["live_control_ready"] = data.get("handshake", {}).get("owner_ready") is True
        if telemetry_source:
            deployment["telemetry_source"] = telemetry_source
        if live_owner is not None:
            deployment["live_owner_connected"] = live_owner
        data["deployment"] = deployment
        if readiness is not None:
            data["readiness"] = readiness
        data["ack"] = None
        return jsonify(data), status

    def plan():
        identity = authenticate(request)
        if identity is None:
            return jsonify(error={"code": "unauthorized"}), 401
        actor = {"id": identity["id"], "username": identity["username"]}
        body, status = bridge.prepare_mission(actor, identity.get("role"), request.get_json(silent=True) or {})
        return jsonify(body), status

    def library_api(key=None):
        result = original_library(key)
        identity = authenticate(request) or {}
        if (request.method not in ("GET", "HEAD") and identity.get("role") == "operator"
                and isinstance(result, dict) and result.get("id")):
            bridge.selected = dict(result)
        return result

    if original_command is not None:
        app.view_functions["beta1.command"] = command
    if original_state is not None:
        app.view_functions["beta1.state"] = state
        if "beta1.telemetry" in app.view_functions:
            app.view_functions["beta1.telemetry"] = state
    if original_plan is not None:
        app.view_functions["beta1.plan"] = plan
    if original_library is not None:
        app.view_functions["beta1.library_api"] = library_api
    app.extensions["live_bridge"] = bridge
    return app
