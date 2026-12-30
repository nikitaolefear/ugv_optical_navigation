import sys
import unittest
from unittest.mock import Mock, patch

from owner_status import gateway_status_from_env, readiness


class GatewayStatusTests(unittest.TestCase):
    def test_opt_in_and_identity(self):
        ipc = Mock()
        env = {
            "BETA1_GATEWAY_STATUS": "1",
            "BETA1_GATEWAY_UID": "1001",
            "BETA1_GATEWAY_INGRESS_GID": "1002",
            "BETA1_GATEWAY_STATUS_ACTOR_ID": "7",
        }
        with patch.dict(sys.modules, {"disarm_control.ipc": ipc}):
            self.assertIsNone(gateway_status_from_env({}))
            ipc.OwnerClient.assert_not_called()
            status = gateway_status_from_env(env)
        ipc.SocketPolicy.assert_called_once_with(1001, 1002, 0o710, 0o660)
        ipc.OwnerClient.assert_called_once_with(
            "/run/ugv-command/ingress.sock", policy=ipc.SocketPolicy.return_value, timeout=0.5
        )
        client = ipc.OwnerClient.return_value
        client.call.return_value = {"ok": True}
        result = status.snapshot()
        self.assertEqual(result["ipc"], "confirmed")
        self.assertEqual(client.call.call_args.args[:2], ("STATUS", {"id": 7, "username": "status"}))
        self.assertFalse(readiness({}, result)["motion_ready"])
        client.call.side_effect = PermissionError
        self.assertEqual(status.snapshot()["ipc"], "unavailable")
        self.assertEqual(client.call.call_count, 2)


if __name__ == "__main__":
    unittest.main()
