#!/usr/bin/env python3
"""DAY44 live enable of existing first-motion package (UGVTRACTN1).

Package files already live at /var/lib/ugv-day42-first-motion.
This only enables --first-motion-traction on ugv-hmi after admissions.
Does NOT install dual-MT patch, change DUTY 0.02, or touch VESC.
HOLD-only + WEB MANUAL remain: milliduty stays 0 after enable.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

PORT = 8084
FM_ROOT = Path("/var/lib/ugv-day42-first-motion")
UNIT_DROPIN = Path(
    "/etc/systemd/system/ugv-hmi.service.d/zzzzzz-day44-first-motion.conf"
)
BASE_DROPIN = Path(
    "/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf"
)
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
JOURNAL = Path("/home/ugvs2/.local/state/ugv-hmi/day44-first-motion-install.json")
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
)

DROPIN_BODY = """# DAY44 first-motion traction attach (UGVTRACTN1). milliduty stays 0 under HOLD-only.
[Service]
Environment=UGV_FIRST_MOTION_ROOT=/var/lib/ugv-day42-first-motion
ExecStart=
ExecStart=/opt/ugv-disarm/venv-owner/bin/python -u -m stop_latch_test.hold_runner \\
  --journal /home/ugvs2/.local/state/ugv-hmi/hold-bench.jsonl \\
  --web-disarm-socket /run/ugv-pixhawk-control/backend.sock \\
  --web-disarm-db /var/lib/ugv-pixhawk/disarm.sqlite3 \\
  --web-disarm-client-uid ${UGV_GATEWAY_UID} \\
  --web-disarm-client-gid ${UGV_OWNER_RPC_GID} \\
  --inhibit-file /run/ugv-disarm-policy/inhibit \\
  --externalnav-tx \\
  --observe-brake-pwm \\
  --brake-hold-only \\
  --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL \\
  --functional-brake-boot-id 70186241-b128-4f9c-8ef1-1a6e9358c987 \\
  --first-motion-traction
"""


def http(path: str):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}")
    with urllib.request.urlopen(req, timeout=8) as resp:
        return json.load(resp)


def blocked(msg: str) -> None:
    raise SystemExit(f"FM_INSTALL_BLOCKED: {msg}")


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, text=True, capture_output=True)


def protected_ok(stop: dict) -> dict:
    svc = stop.get("service_mode") if isinstance(stop.get("service_mode"), dict) else {}
    return {
        "stop_latch": bool(stop.get("stop_latch")),
        "service_off": svc.get("service_mode") is False,
        "mt_inactive": svc.get("motor_test_active") is False,
        "inhibit": INHIBIT.is_file(),
    }


def prepare() -> dict:
    missing = [n for n in NEEDED if not (FM_ROOT / n).is_file()]
    lock = (FM_ROOT / "TRACTION.lock").is_file()
    base = BASE_DROPIN.read_text(encoding="utf-8", errors="replace") if BASE_DROPIN.exists() else ""
    already = UNIT_DROPIN.exists() and "--first-motion-traction" in UNIT_DROPIN.read_text(
        encoding="utf-8", errors="replace"
    )
    try:
        stop = http("/api/bench/stop-reset-status")
    except Exception as exc:  # noqa: BLE001
        stop = {"error": str(exc)}
    plan = {
        "package_root": str(FM_ROOT),
        "missing_modules": missing,
        "traction_lock": lock,
        "dual_mt_patch_install": False,
        "duty_limit": 0.02,
        "vesc_change": False,
        "lua_duty_change": False,
        "keeps": [
            "STOP latch",
            "inhibit",
            "brake-hold-only APPLY lock",
            "ExternalNav TX",
            "VESC_ISOLATED_WEB_MANUAL",
            "SERVICE MODE enter/exit",
            "auto_resume=false",
        ],
        "unit_already_enabled": already,
        "base_has_web_manual": "VESC_ISOLATED_WEB_MANUAL" in base,
        "protected": protected_ok(stop) if "error" not in stop else stop,
        "install_action": "write drop-in + daemon-reload + restart ugv-hmi",
        "post_install_expect_milliduty": 0,
    }
    return plan


def verify_after() -> dict:
    time.sleep(2.0)
    active = run(["systemctl", "is-active", "ugv-hmi.service"]).stdout.strip()
    show = run(["systemctl", "show", "ugv-hmi.service", "-p", "ExecStart", "--value"]).stdout
    stop = http("/api/bench/stop-reset-status")
    prot = protected_ok(stop)
    out = {
        "ugv_hmi": active,
        "exec_has_first_motion": "--first-motion-traction" in show,
        "exec_has_externalnav": "--externalnav-tx" in show,
        "exec_has_hold_only": "--brake-hold-only" in show,
        "protected": prot,
        "stop_reset": {
            "stop_latch": stop.get("stop_latch"),
            "reset_available": stop.get("reset_available"),
            "blocking_reasons": stop.get("blocking_reasons"),
        },
    }
    out["pass"] = (
        active == "active"
        and out["exec_has_first_motion"]
        and out["exec_has_externalnav"]
        and out["exec_has_hold_only"]
        and prot["stop_latch"]
        and prot["service_off"]
        and prot["mt_inactive"]
        and prot["inhibit"]
    )
    return out


def install(args) -> dict:
    plan = prepare()
    if plan["missing_modules"]:
        blocked("missing modules: " + ",".join(plan["missing_modules"]))
    if plan["traction_lock"]:
        blocked("TRACTION.lock present")
    prot = plan["protected"]
    if not isinstance(prot, dict) or not prot.get("inhibit"):
        blocked("inhibit missing")
    if not prot.get("stop_latch"):
        blocked("STOP not latched")
    if not prot.get("service_off"):
        blocked("SERVICE still active")
    if not prot.get("mt_inactive"):
        blocked("motor test active")
    if not args.physical_isolation_confirmed:
        blocked("need --physical-isolation-confirmed")
    if not args.operator_admit:
        blocked("need --operator-admit")
    if not args.install_admit:
        blocked("need --install-admit")

    # Prefer drop-in that overrides ExecStart; disable conflicting ExecStart from base
    # by writing a later-named drop-in (zzzzzz > zzzzz).
    tmp = Path("/tmp/zzzzzz-day44-first-motion.conf")
    tmp.write_text(DROPIN_BODY, encoding="utf-8")
    # Also need WorkingDirectory/Environment from base — copy Environment/WorkingDirectory
    # via a wrapper that only appends the flag if we instead patch by including full ExecStart
    # (DROPIN_BODY already has full ExecStart matching live base).
    cp = run(["sudo", "-n", "cp", str(tmp), str(UNIT_DROPIN)])
    if cp.returncode != 0:
        blocked(f"sudo cp drop-in failed: {cp.stderr.strip() or cp.stdout.strip()}")
    # Ensure base drop-in's ExecStart does not win: later drop-in name clears ExecStart.
    rl = run(["sudo", "-n", "systemctl", "daemon-reload"])
    if rl.returncode != 0:
        blocked(f"daemon-reload failed: {rl.stderr.strip()}")
    rs = run(["sudo", "-n", "systemctl", "restart", "ugv-hmi.service"])
    if rs.returncode != 0:
        blocked(f"restart failed: {rs.stderr.strip()}")

    verify = verify_after()
    journal = {
        "state": "INSTALLED" if verify.get("pass") else "VERIFY_FAIL",
        "base_commit_ref": "ac0664a",
        "dual_mt_patch": False,
        "duty_limit": 0.02,
        "admissions": {
            "physical_isolation_confirmed": True,
            "operator_admit": True,
            "install_admit": True,
            "actor": args.actor,
        },
        "plan": plan,
        "verify": verify,
        "auto_resume": False,
        "motion": "BLOCKED_HOLD_ONLY",
    }
    JOURNAL.write_text(json.dumps(journal, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(journal, indent=2, ensure_ascii=False))
    if not verify.get("pass"):
        raise SystemExit(2)
    return journal


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare-only", action="store_true")
    ap.add_argument("--physical-isolation-confirmed", action="store_true")
    ap.add_argument("--operator-admit", action="store_true")
    ap.add_argument("--install-admit", action="store_true")
    ap.add_argument("--actor", default="day44-operator")
    args = ap.parse_args()
    if args.prepare_only or not (
        args.physical_isolation_confirmed and args.operator_admit and args.install_admit
    ):
        plan = prepare()
        Path("/home/ugvs2/.local/state/ugv-hmi/day44-first-motion-prep.json").write_text(
            json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(json.dumps(plan, indent=2, ensure_ascii=False))
        if args.prepare_only:
            return
        blocked("admission flags required for install")
    install(args)


if __name__ == "__main__":
    main()
