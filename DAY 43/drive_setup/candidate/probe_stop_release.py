#!/usr/bin/env python3
"""Read-only probe: STOP RESET availability, PWM, Lua/params hints."""
from __future__ import annotations

import json
import re
import urllib.request
from collections import Counter
from pathlib import Path


def get(url):
    with urllib.request.urlopen(url, timeout=5) as r:
        return json.loads(r.read().decode() or "{}")


def main():
    out = {}
    prod = get("http://127.0.0.1:8084/api/production-stop")
    out["production"] = {
        "stop_latch": prod.get("stop_latch"),
        "reset_available": prod.get("reset_available"),
        "blocking_reasons": prod.get("blocking_reasons"),
        "brake_release": prod.get("brake_release"),
        "web_brake": prod.get("web_brake"),
        "native_elrs_interlock": prod.get("native_elrs_interlock"),
        "physical_drive_interlocked": prod.get("physical_drive_interlocked"),
        "contacts": prod.get("contacts"),
        "movement_allowed": prod.get("movement_allowed"),
    }
    try:
        diag = get("http://127.0.0.1:8084/api/owner-diagnostics")
        out["diagnostics_keys"] = sorted(diag.keys())
        out["brake_pwm"] = diag.get("brake_pwm")
        out["params_ugvb"] = {
            k: diag.get("params", {}).get(k) if isinstance(diag.get("params"), dict) else None
            for k in (
                "UGVB_SERVICE",
                "UGVB_APPLY_ONLY",
                "UGVB_CH_APPLY",
                "UGVB_CH_RELEASE",
                "UGVB_LINK",
                "RC_OPTIONS",
            )
        }
        # some builds nest differently
        for k, v in (diag.items() if isinstance(diag, dict) else []):
            if "pwm" in k.lower() or "servo" in k.lower() or "param" in k.lower():
                if not isinstance(v, (dict, list)) or (isinstance(v, dict) and len(v) < 20):
                    out[f"diag_{k}"] = v
    except Exception as e:
        out["diagnostics_error"] = str(e)

    tel = get("http://127.0.0.1:8082/api/telemetry")
    vr = tel.get("vesc_rtdata") or {}
    out["telemetry"] = {
        "armed": tel.get("armed"),
        "flight_mode": tel.get("flight_mode"),
        "sole": vr.get("sole_serial_owner"),
        "left_rpm": (vr.get("left") or {}).get("rpm"),
        "right_rpm": (vr.get("right") or {}).get("rpm"),
    }

    # Owner cmdline / cutoff markers
    import subprocess

    try:
        cmd = subprocess.check_output(["pgrep", "-af", "stop_latch_test.hold_runner"], text=True)
        out["owner_cmd"] = cmd.strip().splitlines()
    except Exception as e:
        out["owner_cmd_error"] = str(e)

    persist = Path("/var/lib/ugv-stop-cutoff")
    out["cutoff_persist"] = {
        "exists": persist.exists(),
        "files": sorted(p.name for p in persist.glob("*")) if persist.exists() else [],
    }
    for marker in (
        Path("/var/lib/ugv-stop-cutoff/STOP_CUTOFF_INSTALLED"),
        Path("/var/lib/ugv-stop-cutoff/LIVE_TX_ADMITTED"),
        Path("/run/ugv-disarm-policy/inhibit"),
    ):
        out[str(marker)] = marker.exists()

    # journal hints
    j = Path("/home/ugvs2/.local/state/ugv-hmi/hold-bench.jsonl")
    cnt = Counter()
    if j.exists():
        data = j.read_bytes()[-400000:].decode("utf-8", "ignore")
        for m in re.findall(r"UGVB_HOLD_RX[^\n\"]{0,40}", data):
            cnt[m] += 1
        for m in re.findall(r"UGVB_SERVICE[^\n\"]{0,40}", data):
            cnt[m] += 1
        for m in re.findall(r"Lua:[^\n\"]{0,60}", data):
            cnt[m] += 1
    out["journal_hints"] = cnt.most_common(20)

    # web_manual vs brake_link reset behavior
    wm = Path("/var/lib/ugv-day30-4e59f5a/payload/production_stop/web_manual_link.py").read_text(
        errors="ignore"
    )
    out["web_manual"] = {
        "has_reset_blocker": "def reset_blocker" in wm,
        "requires_stop_latch": "stop_latch" in wm,
        "SERVICE": "SERVICE = 3" in wm,
    }
    hr = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py").read_text(
        errors="ignore"
    )
    out["stop_reset_gated"] = "if not args.brake_hold_only:" in hr and "STOP_RESET" in hr
    out["bench_status"] = get("http://127.0.0.1:8084/api/bench/motor-test/status")

    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
