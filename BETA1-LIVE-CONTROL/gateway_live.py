"""LIVE Control transport to the published Gateway LIVE ingress.

Does not open serial, talk to Owner directly, retry a lost reply, or treat
IPC ok:true as physical completion.
"""
from __future__ import annotations

from uuid import uuid4

LIVE_SOCKET = "/run/ugv-command/live.sock"
LIVE_OPERATIONS = (
    "STATUS",
    "ARM",
    "DISARM",
    "MISSION_PREVIEW",
    "MISSION_REQUEST",
    "MOTION_START",
    "MOTION_PAUSE",
    "MOTION_RESUME",
    "MOTION_STOP",
    "MOTION_STATUS",
)
PAYLOAD_OPERATIONS = frozenset((
    "MISSION_PREVIEW",
    "MISSION_REQUEST",
    "MOTION_START",
    "MOTION_PAUSE",
    "MOTION_RESUME",
    "MOTION_STOP",
    "MOTION_STATUS",
))


class GatewayLive:
    def __init__(self, client, actor):
        self._client = client
        self._actor = dict(actor)

    def call(self, operation, actor, request_id, payload=None):
        if operation not in LIVE_OPERATIONS:
            raise ValueError("UNKNOWN_OPERATION")
        body = payload if operation in PAYLOAD_OPERATIONS else None
        if operation in PAYLOAD_OPERATIONS and body is None:
            body = {}
        if operation in PAYLOAD_OPERATIONS and type(body) is not dict:
            raise ValueError("INVALID_REQUEST")
        kwargs = {"payload": body} if operation in PAYLOAD_OPERATIONS else {}
        return self._client.call(operation, actor or self._actor, request_id, **kwargs)

    def snapshot(self, operation="STATUS"):
        request_id = str(uuid4())
        try:
            reply = self.call(operation, self._actor, request_id, {} if operation in PAYLOAD_OPERATIONS else None)
        except (OSError, ValueError, EOFError, RuntimeError, PermissionError):
            return {"ok": False, "ipc": "unavailable", "physical_execution": None}
        if not isinstance(reply, dict):
            return {"ok": False, "ipc": "unavailable", "physical_execution": None}
        result = dict(reply)
        result["ipc"] = "confirmed" if reply.get("ok") is True else "unavailable"
        result["physical_execution"] = None
        return result


def gateway_live_from_env(env):
    if env.get("BETA1_LIVE_GATEWAY") != "1":
        return None
    socket_path = env.get("BETA1_LIVE_SOCKET") or LIVE_SOCKET
    gateway_uid = int(env["BETA1_GATEWAY_UID"])
    live_gid = int(env["BETA1_LIVE_GID"])
    actor_id = int(env.get("BETA1_LIVE_ACTOR_ID") or env.get("BETA1_GATEWAY_STATUS_ACTOR_ID") or "1")
    if min(gateway_uid, live_gid, actor_id) <= 0:
        raise ValueError("Invalid LIVE Gateway identity")
    from disarm_control.ipc import OwnerClient, SocketPolicy

    client = OwnerClient(
        socket_path,
        policy=SocketPolicy(gateway_uid, live_gid, 0o710, 0o660),
        timeout=0.7,
    )
    return GatewayLive(client, {"id": actor_id, "username": "live-backend"})
