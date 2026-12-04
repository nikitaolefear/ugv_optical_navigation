"""WEB MANUAL against Codex arbiter 1f96254. No install and no servo writes."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from test_day31_offline import _link, _ready
COMMAND = ROOT / 'patches' / 'web-manual-service' / 'payload' / 'pixhawk' / 'web_manual_command.lua'
BRAKE = ROOT / 'patches' / 'web-manual-service' / 'payload' / 'pixhawk' / 'ugv_brake.lua'
CODEX = '1f9625434dfaaee988e982a6208693503df951a8'
LUA = Path(tempfile.gettempdir()) / 'lua54-bin' / 'lua.exe'


def _git_show(spec):
    return subprocess.check_output(['git', 'show', spec], cwd=ROOT.parent)


class OwnerCommand(unittest.TestCase):
    def test_ready_release_and_loss_keep_traction_at_zero(self):
        link = _link()
        _ready(link)
        held = link.arbiter_state(link._clock['now'])
        self.assertEqual(held, dict(stop=False, fresh=True, brake='APPLY', reset=True, traction=0))
        link.accept_web_release('req-1', 7)
        link.tick(None)
        released = link.arbiter_state(link._clock['now'])
        self.assertEqual(released['brake'], 'RELEASE')
        self.assertEqual(released['traction'], 0)
        self.assertFalse(released['reset'])
        link._clock['now'] += 0.4
        lost = link.arbiter_state(link._clock['now'])
        self.assertEqual(lost['brake'], 'APPLY')
        self.assertFalse(lost['fresh'])
        self.assertEqual(link.arbiter_state(link._clock['now'], boundary=True)['stop'], True)
        link.diagnostic_armed = lambda: True
        self.assertTrue(link.arbiter_state(link._clock['now'])['stop'])


class CodexArbiter(unittest.TestCase):
    def test_pinned_arbiter_releases_brakes_without_traction_or_elrs(self):
        if not LUA.is_file():
            self.skipTest('Lua 5.4 binary is not in the temp tools directory')
        arbiter = _git_show(f'{CODEX}:DAY 31/rc_arbiter.lua')
        rc_input = _git_show(f'{CODEX}:DAY 31/rc_input.lua')
        rc_test = _git_show(f'{CODEX}:DAY 31/test_rc_arbiter.lua')
        input_test = _git_show(f'{CODEX}:DAY 31/test_rc_input.lua')
        self.assertNotIn(b'set_output_pwm(', arbiter)
        self.assertNotIn(b'set_output_pwm(', COMMAND.read_bytes())
        brake = BRAKE.read_text(encoding='utf-8')
        self.assertEqual(re.findall(r'set_output_pwm\((\d+)', brake),
                         ['94', '95', '94', '95', '94', '95'])
        with tempfile.TemporaryDirectory() as tmp:
            day = Path(tmp) / 'DAY 31'
            day.mkdir()
            (day / 'rc_arbiter.lua').write_bytes(arbiter)
            (day / 'rc_input.lua').write_bytes(rc_input)
            (day / 'test_rc_arbiter.lua').write_bytes(rc_test)
            (day / 'test_rc_input.lua').write_bytes(input_test)
            (day / 'web_manual_command.lua').write_bytes(COMMAND.read_bytes())
            driver = r'''
local build = dofile("DAY 31/web_manual_command.lua")
local Arbiter = dofile("DAY 31/rc_arbiter.lua")
local arbiter = Arbiter.new()
local function tick(state)
    return arbiter:update(build(state))
end
local function expect(actual, apply, traction, permit)
    assert(actual.apply == apply and actual.traction == traction and actual.permit == permit,
           tostring(actual.apply) .. "/" .. tostring(actual.traction) .. "/" .. tostring(actual.permit))
end
expect(tick({stop = false, fresh = true, brake = "APPLY", reset = true, traction = 1}), true, 0, false)
expect(tick({stop = false, fresh = true, brake = "APPLY", reset = true}), true, 0, false)
expect(tick({stop = false, fresh = true, brake = "RELEASE", reset = false}), false, 0, false)
expect(tick({stop = false, fresh = true, brake = "RELEASE", rc_valid = true}), false, 0, false)
expect(tick({stop = false, fresh = false, brake = "RELEASE"}), true, 0, false)
expect(tick({stop = false, fresh = true, brake = "RELEASE", reset = false}), true, 0, false)
expect(tick({stop = false, fresh = true, brake = "APPLY", reset = true}), true, 0, false)
expect(tick({stop = false, fresh = true, brake = "RELEASE"}), false, 0, false)
expect(tick({stop = true, fresh = true, brake = "RELEASE"}), true, 0, false)
expect(tick({stop = false, fresh = true, brake = "RELEASE"}), true, 0, false)
local switched = arbiter:update({source = "RC", stop = false, rc_valid = true,
    rc = {fresh = true, brake = "RELEASE", traction = 0.5}})
expect(switched, true, 0, false)
print("WEB manual arbiter: OK")
'''
            (day / 'test_web_manual_arbiter.lua').write_text(driver, encoding='utf-8')
            expected = {
                'test_rc_input.lua': '8 decoder checks passed',
                'test_rc_arbiter.lua': 'arbiter checks passed',
                'test_web_manual_arbiter.lua': 'WEB manual arbiter: OK',
            }
            for name, text in expected.items():
                run = subprocess.run([str(LUA), f'DAY 31/{name}'], cwd=tmp,
                                     capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                self.assertIn(text, run.stdout)


if __name__ == '__main__':
    unittest.main(verbosity=2)
