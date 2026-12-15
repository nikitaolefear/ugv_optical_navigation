#!/usr/bin/env python3
"""DO NOT INSTALL on live.

Rover-4.7.2 keeps a single motor_test_instance; a second DO_MOTOR_TEST replaces
the first. Enabling Owner C<->D overlap would cancel the first drive on FC.

Use UGVTRACTN1 / set_steering_and_throttle(0, duty<=0.02) for simultaneous
skid motion instead. See DAY44-FC-MOTOR-TEST-SIMULTANEOUS.md.
"""
from pathlib import Path
import sys

print(
    "REFUSED: patch_service_dual_mt.py must not be installed "
    "(Rover-4.7.2 second DO_MOTOR_TEST replaces first)",
    file=sys.stderr,
)
raise SystemExit(2)

# --- historical patch body retained below for audit only; unreachable ---
P = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/service_mode.py")
text = P.read_text(encoding="utf-8")
if "DUAL_MT_OTHER_MOTOR" in text:
    print("already_patched")
    raise SystemExit(0)

old = """            if not self.active:
                return dict(ok=False, reason="SERVICE_MODE_INACTIVE")
            if self.mt_until and self.mt_until > time.time():
                return dict(ok=False, reason="MOTOR_TEST_ALREADY_ACTIVE")
            if not (isinstance(duration_s, (int, float)) and math.isfinite(duration_s)):
                return dict(ok=False, reason="DURATION_INVALID")
            duration_s = float(duration_s)
            if not (0 < duration_s <= MT_MAX_S):
                return dict(ok=False, reason="DURATION_LIMIT")
            reply = self.bench_mt.request_motor_test(
                motor, throttle_pct, duration_s, use_pwm=bool(use_pwm)
            )
            if not reply.get("ok"):
                return reply
            now = time.time()
            self.mt_until = now + duration_s
            self.mt_motor = str(motor).upper()
"""

new = """            if not self.active:
                return dict(ok=False, reason="SERVICE_MODE_INACTIVE")
            # DUAL_MT_OTHER_MOTOR: allow C<->D overlap; same motor still blocked.
            if self.mt_until and self.mt_until > time.time():
                m = str(motor).upper().strip()
                cur = str(self.mt_motor or "").upper().strip()
                other_ok = m in ("C", "D") and cur in ("C", "D") and m != cur
                if not other_ok:
                    return dict(ok=False, reason="MOTOR_TEST_ALREADY_ACTIVE")
            if not (isinstance(duration_s, (int, float)) and math.isfinite(duration_s)):
                return dict(ok=False, reason="DURATION_INVALID")
            duration_s = float(duration_s)
            if not (0 < duration_s <= MT_MAX_S):
                return dict(ok=False, reason="DURATION_LIMIT")
            reply = self.bench_mt.request_motor_test(
                motor, throttle_pct, duration_s, use_pwm=bool(use_pwm)
            )
            if not reply.get("ok"):
                return reply
            now = time.time()
            end = now + duration_s
            if self.mt_until and self.mt_until > now:
                self.mt_until = max(self.mt_until, end)
            else:
                self.mt_until = end
            self.mt_motor = str(motor).upper()
"""

if old not in text:
    raise SystemExit("block not found")
P.write_text(text.replace(old, new, 1), encoding="utf-8")
print("patched_dual_mt_ok")
