#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path

root = Path("/var/lib/ugv-day30-4e59f5a/payload")
hr = root / "owner/stop_latch_test/hold_runner.py"
text = hr.read_text(encoding="utf-8", errors="replace") if hr.exists() else ""
hits = []
for p in root.rglob("*"):
    name = p.name
    if name in (
        "owner_wiring.py",
        "owner_traction_transport.py",
        "owner_loop.py",
        "ugv_auto_traction.lua",
        "linear_controller.py",
    ):
        hits.append(str(p))

probe = json.loads(
    Path("/home/ugvs2/.local/state/ugv-hmi/day44-fc-mt-simultaneous-probe.json").read_text(
        encoding="utf-8"
    )
)
out = {
    "hold_runner_has_first_motion_flag": "--first-motion-traction" in text
    or "first_motion_traction" in text,
    "hold_runner_attach_owner_traction": "attach_owner_traction" in text,
    "traction_files": hits,
    "api_http": {
        k: (v.get("http") if isinstance(v, dict) else None)
        for k, v in probe.get("apis", {}).items()
    },
    "decision": probe.get("decision_ref"),
    "dual_patch_live": probe.get("service_mode_has_dual_patch"),
    "first_motion_in_unit": probe.get("owner_exec_has_first_motion_traction"),
}
Path("/home/ugvs2/.local/state/ugv-hmi/day44-traction-presence.json").write_text(
    json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print(json.dumps(out, indent=2, ensure_ascii=False))
