#!/usr/bin/env python3
import json
from pathlib import Path

log = json.loads(Path(__file__).with_name("breakaway-mt-cd.json").read_text(encoding="utf-8"))
out = {"motors": [], "dual_path_note": None}
for r in log.get("results") or []:
    side = "left" if r.get("motor") == "C" else "right"
    rpms = []
    duties = []
    for s in r.get("samples") or []:
        w = s.get(side) or {}
        if isinstance(w.get("rpm"), (int, float)):
            rpms.append(float(w["rpm"]))
        if isinstance(w.get("duty"), (int, float)):
            duties.append(float(w["duty"]))
    pk = r.get("peaks") or {}
    row = {
        "motor": r.get("motor"),
        "side": side,
        "throttle_pct": r.get("throttle_pct"),
        "rpm_abs_max": pk.get("rpm_abs_max"),
        "duty_abs_max": pk.get("duty_abs_max"),
        "motor_current_abs_max": pk.get("motor_current_abs_max"),
        "battery_current_abs_max": pk.get("battery_current_abs_max"),
        "rpm_signed_min": min(rpms) if rpms else None,
        "rpm_signed_max": max(rpms) if rpms else None,
        "duty_signed_at_peak_rpm": None,
    }
    if rpms:
        # duty at sample with max |rpm|
        best = max(r.get("samples") or [], key=lambda s: abs(float((s.get(side) or {}).get("rpm") or 0)))
        row["duty_signed_at_peak_rpm"] = (best.get(side) or {}).get("duty")
        row["rpm_at_peak_sample"] = (best.get(side) or {}).get("rpm")
    out["motors"].append(row)

if len(out["motors"]) >= 2:
    c, d = out["motors"][0], out["motors"][1]
    rc, rd = float(c["rpm_abs_max"] or 0), float(d["rpm_abs_max"] or 0)
    out["mismatch"] = {
        "rpm_C": rc,
        "rpm_D": rd,
        "delta_D_minus_C": round(rd - rc, 3),
        "ratio_D_over_C": round(rd / rc, 4) if rc else None,
        "same_command_pct": c.get("throttle_pct") == d.get("throttle_pct"),
        "implication": "Same throttle %% does not yield matched RPM; dual hung/straight must measure signed RPM and plan trim or accept pull.",
    }
    # direction: both positive peak samples?
    sc = c.get("rpm_at_peak_sample")
    sd = d.get("rpm_at_peak_sample")
    out["direction_hint_from_solo_tests"] = {
        "C_peak_signed_rpm": sc,
        "D_peak_signed_rpm": sd,
        "note": "Solo tests; simultaneous direction must be re-confirmed on dual hung run.",
    }

out["simultaneous_path"] = {
    "primary": "SERVICE MODE + RELEASE + two DO_MOTOR_TEST TX (instances 3=C, 4=D) with overlapping duration after Owner pending clears (TX-only queue)",
    "mapping": {
        "C": {"instance": 3, "servo": 2, "vesc_id": 2, "function": "ThrottleLeft"},
        "D": {"instance": 4, "servo": 3, "vesc_id": 1, "function": "ThrottleRight"},
    },
    "chain": "DO_MOTOR_TEST → soft_armed → UAVCAN RawCommand → VESC",
    "not_used_for_first_dual": "Lua UGVTRACTN1 milli traction (WEB MANUAL blocks traction; autonomous DUTY_LIMIT 0.02 unchanged)",
    "limits_remain_service_only": {"duty_abort": 0.08, "throttle_pct_max": 27, "duration_s_max": 5},
    "autonomous_unchanged": {"lua_DUTY_LIMIT": 0.02},
}

Path(__file__).with_name("straight-prep-rpm-mismatch.json").write_text(
    json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print(json.dumps(out, indent=2, ensure_ascii=False))
