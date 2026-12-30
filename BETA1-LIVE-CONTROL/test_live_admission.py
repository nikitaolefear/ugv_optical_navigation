import unittest

from live_admission import admission_from_env, motion_ready, permissions


class LiveAdmissionTests(unittest.TestCase):
    def test_motion_closed_without_env_flags(self):
        admission = admission_from_env({})
        status = {"ok": True, "ipc": "confirmed"}
        motion = {"command": {"owner_ready": True}}
        self.assertFalse(motion_ready(admission, status, motion))
        perms = permissions(admission, role="operator", status=status, motion=motion)
        self.assertFalse(perms["ARM"]["allowed"])
        self.assertFalse(perms["STOP"]["allowed"])

    def test_motion_opens_after_nav_ready_with_commands(self):
        env = {
            "BETA1_LIVE_COMMANDS": "1",
            "BETA1_LIVE_PROTECTIVE": "1",
            "BETA1_LIVE_GATEWAY": "1",
        }
        admission = admission_from_env(env)
        status = {"ok": True}
        motion = {}
        nav = {"owner_ready": True, "stage": "READY"}
        self.assertTrue(motion_ready(admission, status, motion, nav))
        perms = permissions(admission, role="operator", status=status, motion=motion, nav=nav)
        self.assertTrue(perms["ARM"]["allowed"])
        self.assertTrue(perms["STOP"]["allowed"])

    def test_observer_always_denied(self):
        env = {"BETA1_LIVE_COMMANDS": "1", "BETA1_LIVE_GATEWAY": "1", "BETA1_LIVE_PROTECTIVE": "1"}
        admission = admission_from_env(env)
        status = {"ok": True}
        nav = {"owner_ready": True}
        perms = permissions(admission, role="observer", status=status, motion={}, nav=nav)
        self.assertFalse(perms["ARM"]["allowed"])


if __name__ == "__main__":
    unittest.main()