import unittest

from owner_readonly.power_readback import PARAMETERS, PowerReadback


class PowerReadbackTest(unittest.TestCase):
    def test_allowlist_timeout_and_source_validation(self):
        run = PowerReadback((1, 1), 7)
        sent = []

        def tick(now, **overrides):
            context = dict(source=(1, 1), epoch=7, fresh_disarmed=True,
                           command_pending=False)
            context.update(overrides)
            run.tick(now, **context, request_parameter=lambda _, name: sent.append(name),
                     request_version=lambda _: sent.append("AUTOPILOT_VERSION"))

        tick(0, command_pending=True)
        self.assertEqual(sent, [])
        tick(0)
        self.assertFalse(run.observe(0.1, source=(2, 1), epoch=7, kind="PARAM_VALUE",
                                     name=PARAMETERS[0], value=1))
        self.assertTrue(run.observe(0.2, source=(1, 1), epoch=7, kind="PARAM_VALUE",
                                    name=PARAMETERS[0], value=1))
        tick(0.9)
        self.assertEqual(sent, [PARAMETERS[0]])
        for now in range(1, 22, 2):
            tick(now)
        self.assertEqual(sent, [*PARAMETERS, "AUTOPILOT_VERSION"])
        self.assertIsNone(run.results[PARAMETERS[1]])
        self.assertTrue(run.done)

    def test_aborts_on_epoch_change(self):
        run = PowerReadback((1, 1), 7)
        run.tick(0, source=(1, 1), epoch=8, fresh_disarmed=True, command_pending=False,
                 request_parameter=self.fail, request_version=self.fail)
        self.assertTrue(run.done)
