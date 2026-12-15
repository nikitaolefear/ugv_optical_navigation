#!/usr/bin/env python3
"""Align-check live first-motion root vs DAY44 needs (no install, no motion)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path("/var/lib/ugv-day42-first-motion")
UNIT = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")
OUT = Path("/home/ugvs2/.local/state/ugv-hmi/day44-fm-live-align.json")
NEEDED = (
    "owner_wiring.py",
    "owner_loop.py",
    "owner_traction_transport.py",
    "profile_alignment.py",
    "brake_traction.py",
    "controlled_mission_state.py",
    "linear_traction_mission.py",
    "linear_controller.py",
    "mission_package.json",
    "ugv_auto_traction.lua",
)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    files = {}
    for name in NEEDED:
        p = ROOT / name
        files[name] = {
            "present": p.is_file(),
            "sha256": sha(p) if p.is_file() else None,
            "size": p.stat().st_size if p.is_file() else None,
        }
    unit = UNIT.read_text(encoding="utf-8", errors="replace") if UNIT.exists() else ""
    pa = (ROOT / "profile_alignment.py").read_text(encoding="utf-8", errors="replace")
    ot = (ROOT / "owner_traction_transport.py").read_text(encoding="utf-8", errors="replace")
    ol = (ROOT / "owner_loop.py").read_text(encoding="utf-8", errors="replace")
    out = {
        "root": str(ROOT),
        "traction_lock": (ROOT / "TRACTION.lock").is_file(),
        "files": files,
        "all_needed_present": all(v["present"] for v in files.values()),
        "unit": {
            "first_motion_traction": "--first-motion-traction" in unit,
            "brake_hold_only": "--brake-hold-only" in unit,
            "externalnav_tx": "--externalnav-tx" in unit,
            "web_manual_isolated": "VESC_ISOLATED_WEB_MANUAL" in unit,
        },
        "invariants": {
            "duty_limit_0_02": "DUTY_LIMIT = 0.02" in pa and "MAX_MILLI = 200" in ot,
            "wire_ugvtractn1": "UGVTRACTN1" in ot,
            "auto_resume_false": "auto_resume': False" in pa or "auto_resume\": False" in pa,
            "stop_cutoff_halts": "STOP_CUTOFF" in ol,
            "no_reset_api": "STOP_RESET_FORBIDDEN" in ol,
        },
        "install_remaining": {
            "enable_unit_flag": "--first-motion-traction" not in unit,
            "owner_restart_required": "--first-motion-traction" not in unit,
            "dual_mt_patch": False,
            "lua_duty_change": False,
            "vesc_change": False,
        },
        "post_install_expect": {
            "milliduty": 0,
            "hold_only_blocks_traction": True,
            "web_manual_traction": 0,
            "auto_resume": False,
        },
    }
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
