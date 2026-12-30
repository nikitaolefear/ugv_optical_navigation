"""Read-only boundary for the existing Owner IPC client."""
from uuid import uuid4

SOCKET = "/run/ugv-pixhawk-control/backend.sock"


class OwnerStatus:
    def __init__(self, client, actor):
        self._client = client
        self._actor = dict(actor)

    def snapshot(self):
        """Do not retry or translate a successful status into command admission."""
        try:
            response = self._client.call("STATUS", self._actor, str(uuid4()))
        except (OSError, ValueError, EOFError):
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
