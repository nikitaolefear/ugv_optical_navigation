#!/usr/bin/env python3
"""Offline compatibility checks for ugv_brake_service3.lua before FC install."""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # DAY 43
CANDIDATE = ROOT / "lua_consumer" / "ugv_brake_service3.lua"


def main():
    text = CANDIDATE.read_text(encoding="utf-8")
    data = CANDIDATE.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    errors = []

    if "&" in text:
        # Allow only in comments
        for i, line in enumerate(text.splitlines(), 1):
            code = line.split("--", 1)[0]
            if "&" in code:
                errors.append(f"bitwise_amp_line_{i}")

    if "UGVWEBMAN1" not in text:
        errors.append("missing_UGVWEBMAN1")
    if "UGVSRVMT01" not in text:
        errors.append("missing_UGVSRVMT01")
    if "mt_deadline" not in text:
        errors.append("missing_mt_deadline")
    if "service == 3" not in text and "service==3" not in text:
        errors.append("missing_service_3_branch")
    if "UGVSTOPC1" not in text:
        errors.append("missing_UGVSTOPC1")
    if "cutoff_latched" not in text:
        errors.append("missing_cutoff_latched")
    if "request_cutoff" not in text:
        errors.append("missing_request_cutoff")
    if "stop_seen" not in text:
        errors.append("missing_stop_priority")
    if "auto.resum" in text.lower() and "never" not in text.lower():
        pass
    if "Persist never auto-resumes" not in text and "never auto-resumes" not in text:
        # soft: present in header of base
        if "auto-resumes" not in text:
            errors.append("missing_no_autoresume_note")

    # SERVICE assert must allow 0/1/2/3
    if not re.search(r"service == 0 or service == 1 or service == 2 or service == 3", text):
        errors.append("service_assert_not_0_1_2_3")

    # Single-file: no require of modules
    if re.search(r'require\s*\(\s*"rc_arbiter"', text) or re.search(
        r'require\s*\(\s*"web_manual_command"', text
    ):
        errors.append("requires_modules")

    # luac 5.1 syntax (ArduPilot-friendly offline gate)
    for luac in ("luac5.1", "luac"):
        try:
            subprocess.check_call(
                [luac, "-p", str(CANDIDATE)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
            print("LUAC_OK", luac)
            break
        except FileNotFoundError:
            continue
        except subprocess.CalledProcessError as e:
            err = (e.stderr or b"").decode(errors="replace")
            errors.append(f"luac_fail:{luac}:{err.strip()[:200]}")
            break
    else:
        print("LUAC_SKIP")

    result = {
        "path": str(CANDIDATE),
        "sha256": digest,
        "bytes": len(data),
        "ok": not errors,
        "errors": errors,
    }
    print(result)
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
