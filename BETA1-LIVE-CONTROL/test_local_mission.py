import unittest

from run_local_mission import LinearMotionController, run, step


class LocalMission(unittest.TestCase):
    def test_round_trip(self):
        state = run()
        self.assertTrue(state["completed"])
        self.assertIsNone(state["physical_execution"])
        self.assertEqual([x["direction"] for x in state["events"]],
                         ["FORWARD", "REVERSE", "HOLD"])
        reverse = state["events"][1]
        self.assertAlmostEqual(reverse["at_m"], 2, delta=.05)
        self.assertEqual(reverse["measured_speed_mps"], 0)
        self.assertAlmostEqual(state["final_m"], 0, delta=.05)

    def test_moving_or_unknown_does_not_reverse(self):
        ctl = LinearMotionController()
        ctl.set_waypoints([2, 0])
        ctl.start()
        step(ctl, 0, 0)
        self.assertIsNone(step(ctl, 2, .01))
        self.assertEqual(ctl.index, 0)
        self.assertIsNone(step(ctl, 2, None))
        self.assertTrue(ctl.stop_latched)
