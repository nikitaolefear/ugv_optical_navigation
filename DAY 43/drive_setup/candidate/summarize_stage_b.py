#!/usr/bin/env python3
import json
from pathlib import Path

d = json.loads(Path("/tmp/day43-stage-b-motor-cd.json").read_text(encoding="utf-8"))
print("ok", d.get("ok"))
print("c_no_spin", d.get("c_no_spin_at_5pct"), d.get("c_note"))
print("d_no_spin", d.get("d_no_spin_at_5pct"))
for r in d.get("runs", []):
    last = r.get("last") or {}
    print(
        "RUN",
        r["motor"],
        r["throttle_pct"],
        "spin",
        r["physical_spin_observed"],
        "peak_rpm",
        r["peak_rpm_abs"],
        "peak_duty",
        r["peak_duty_abs"],
        "dir",
        r["direction"],
        "stop_s",
        r["stop_time_s"],
        "last_ok",
        last.get("ok"),
        "reason",
        last.get("reason"),
    )
    side = ((r.get("sample_peak") or {}) or {}).get("side") or {}
    print(
        "  telem",
        {
            "rpm": side.get("rpm"),
            "duty": side.get("duty"),
            "current_motor": side.get("current_motor"),
            "current_in": side.get("current_in"),
            "v_in": side.get("v_in"),
            "fault": side.get("fault"),
            "keys": side.get("raw_keys"),
        },
    )
final = d.get("final") or {}
print("final_pwm", final.get("pwm"), "service_mode", final.get("service_mode"))
print("summary", json.dumps(d.get("summary"), ensure_ascii=False))
