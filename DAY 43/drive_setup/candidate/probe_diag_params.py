#!/usr/bin/env python3
import inspect
import sys

sys.path.insert(0, "/var/lib/ugv-day30-4e59f5a/payload/owner")
import stop_latch_test.diagnostics as m

src = inspect.getsource(m.Diagnostics)
# print relevant chunks
for key in ("UGVB", "params", "query", "brake_query", "ch8", "requested"):
    print("====", key, "====")
    for i, line in enumerate(src.splitlines(), 1):
        if key.lower() in line.lower():
            print(f"{i}:{line}")
