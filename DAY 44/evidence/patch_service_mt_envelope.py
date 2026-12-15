#!/usr/bin/env python3
"""SERVICE-MODE-ONLY Motor Test envelope (autonomous Lua DUTY_LIMIT untouched).

Interim measured duty abort 0.08 (not 0.27). Ceiling throttle 27% / duty wish 0.27
available but not to be commanded in the first ladder. Duration max 5 s.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test")
SM = ROOT / "service_mode.py"
BM = ROOT / "bench_motor_test.py"

# Agreed SERVICE envelope (see DAY44-SERVICE-MT-PARAM-ENVELOPE.md)
SERVICE_DUTY_ABORT = "0.08"
SERVICE_THROTTLE_MAX = "27.0"
# MT_MAX_S already 5.0


def patch_service_mode(text: str) -> str:
    old = "DUTY_ABORT = 0.02"
    new = (
        "DUTY_ABORT = 0.08  # SERVICE interim measured abort; ceiling wish 0.27 not active"
    )
    if "DUTY_ABORT = 0.08" in text:
        return text
    if old not in text:
        raise SystemExit("service_mode DUTY_ABORT marker missing")
    return text.replace(old, new, 1)


def patch_bench(text: str) -> str:
    if "MAX_THROTTLE_PCT = 27.0" in text and "MAX_ABS_DUTY = 0.08" in text:
        return text
    text2 = text
    if "MAX_THROTTLE_PCT = 15.0" in text2:
        text2 = text2.replace(
            "MAX_THROTTLE_PCT = 15.0",
            "MAX_THROTTLE_PCT = 27.0  # SERVICE ceiling (=duty wish 0.27); ladder starts lower",
            1,
        )
    else:
        raise SystemExit("bench MAX_THROTTLE_PCT marker missing")
    if "MAX_ABS_DUTY = 0.02" in text2:
        text2 = text2.replace(
            "MAX_ABS_DUTY = 0.02",
            "MAX_ABS_DUTY = 0.08  # SERVICE interim; do not jump to 0.27",
            1,
        )
    else:
        raise SystemExit("bench MAX_ABS_DUTY marker missing")
    return text2


def main() -> int:
    sm = SM.read_text(encoding="utf-8")
    bm = BM.read_text(encoding="utf-8")
    SM.write_text(patch_service_mode(sm), encoding="utf-8")
    BM.write_text(patch_bench(bm), encoding="utf-8")
    print("patched", SM, BM)
    print("SERVICE_DUTY_ABORT", SERVICE_DUTY_ABORT)
    print("SERVICE_THROTTLE_MAX", SERVICE_THROTTLE_MAX)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
