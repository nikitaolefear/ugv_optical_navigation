"""Read-only boundary for the existing Owner IPC client."""
from uuid import uuid4

GATEWAY_SOCKET = "/run/ugv-command/ingress.sock"


def gateway_status_from_env(env):
    """Opt in to the existing gateway ingress, never the Owner endpoint."""
    if env.get("BETA1_GATEWAY_STATUS") != "1":
        return None
    gateway_uid = int(env["BETA1_GATEWAY_UID"])
    ingress_gid = int(env["BETA1_GATEWAY_INGRESS_GID"])
    actor_id = int(env["BETA1_GATEWAY_STATUS_ACTOR_ID"])
    if min(gateway_uid, ingress_gid, actor_id) <= 0:
        raise ValueError("Invalid gateway STATUS identity")
    from disarm_control.ipc import OwnerClient, SocketPolicy

    client = OwnerClient(GATEWAY_SOCKET,
                         policy=SocketPolicy(gateway_uid, ingress_gid, 0o710, 0o660),
                         timeout=0.5)
    return OwnerStatus(client, {"id": actor_id, "username": "status"})


class OwnerStatus:
    def __init__(self, client, actor):
        self._client = client
        self._actor = dict(actor)

    def snapshot(self):
        """Do not retry or translate a successful status into command admission."""
        try:
            response = self._client.call("STATUS", self._actor, str(uuid4()))
        except (OSError, ValueError, EOFError, RuntimeError):
            return {"ipc": "unavailable", "commands_enabled": False}
        return {
            "ipc": "confirmed" if isinstance(response, dict) and response.get("ok") is True
            else "unavailable",
            "commands_enabled": False,
        }


def readiness(state, ipc=None):
    deployment = state.get("deployment") or {}
    source = deployment.get("telemetry_source")
    confirmed = source == "LIVE_READONLY" and state.get("fresh") is True
    return {
        "telemetry": "fresh" if confirmed else "unconfirmed",
        "owner_ipc": (ipc or {}).get("ipc", "not_configured"),
        "motion_ready": False,
        "protective_command_available": False,
        "reason": "physical_command_channel_not_admitted",
    }
