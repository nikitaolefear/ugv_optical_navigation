#!/usr/bin/env python3
import sys
sys.path.insert(0, "/var/lib/ugv-day30-4e59f5a/payload/owner")
import stop_latch_test.diagnostics as m
for name in ("BRAKE_SERVICE_FIRST", "CH8_READBACK", "BRAKE_PARAMS", "MANUAL_READBACK"):
    print(name, getattr(m, name, None))
