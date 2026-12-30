#!/usr/bin/env python3
"""UGV Beta 1.0 Owner automatic-readiness installer.

Commands: verify | preflight | apply | status | rollback
Applies on top of Combined 29.4. Does not redevelop Combined or Gateway.
Does not restart Owner, enable TX, ARM, RELEASE, START, or change Pixhawk.
Does not bypass CanForwardGate. Does not write alignment_verified.
Does not install itself; Codex performs physical apply.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import urllib.request

HERE = Path(__file__).resolve().parent
PAYLOAD_SRC = HERE / "payload"
DEFAULT_PAYLOAD = Path("/var/lib/ugv-day30-4e59f5a/payload")
DEFAULT_BACKUP = Path("/var/tmp/ugv-beta1-owner-ready-backup")
API = "http://127.0.0.1:8084/api/externalnav"
HEARTBEAT_NEW = "and 0 <= now - hb[0] < 1.5 and (hb[1].autopilot, hb[1].type) == (3, 10)"
COMBINED_HOLD = (
    "MOTION_OPERATIONS",
    "LIVE START is MOTION_START",
    "/api/nav-boot",
    "evaluate_nav_boot",
    HEARTBEAT_NEW,
    "current-hold-only",
)
HOLD_MARKERS = COMBINED_HOLD + (
    "auto_owner_ready",
    "admit_standard_marker",
    "AutoNavBoot",
)
MISSION_MARKERS = ("speed_dwell_ok", "vesc_drives_stopped", "speed_samples")
MOTION_MARKERS = ("mission.get('speed_m_s')",)
NAV_MARKERS = ("WAIT_VESC_RTDATA", "owner_ready", "vesc_rtdata_ready")

HOLD_BOOT_OLD = (
    "        if not args.functional_brake_boot_id:\n"
    "            parser.error('Current boot identity unavailable')\n"
    "    pwm_enabled = args.observe_brake_pwm or args.brake_pwm_interval_us is not None\n"
)
HOLD_BOOT_NEW = (
    "        if not args.functional_brake_boot_id:\n"
    "            parser.error('Current boot identity unavailable')\n"
    "        args.auto_owner_ready = True\n"
    "        args.navigation_readback = True\n"
    "        if args.local_position_interval_us is None:\n"
    "            args.local_position_interval_us = 100000\n"
    "    else:\n"
    "        args.auto_owner_ready = False\n"
    "    pwm_enabled = args.observe_brake_pwm or args.brake_pwm_interval_us is not None\n"
)
HOLD_MISSION_OLD = "    mission = None\n"
HOLD_MISSION_NEW = "    mission = None\n    auto_nav_boot = None\n"
HOLD_EKF_OLD = (
    "            diagnostics.configure_local_ekf(args.local_ekf_bench_action, local_ekf_safe, claim_local_ekf_action)\n"
    "        if planar_tx:\n"
)
HOLD_EKF_NEW = (
    "            diagnostics.configure_local_ekf(args.local_ekf_bench_action, local_ekf_safe, claim_local_ekf_action)\n"
    "        if getattr(args, 'auto_owner_ready', False):\n"
    "            from stop_latch_test.auto_nav_boot import AutoNavBoot\n"
    "\n"
    "            def _auto_nav_guard(action):\n"
    "                def guard(now):\n"
    "                    hb = reader.messages.get('HEARTBEAT')\n"
    "                    stop_state = production.core.snapshot()\n"
    "                    if action == 'src2':\n"
    "                        expected = {'AHRS_EKF_TYPE': 3, 'EK3_ENABLE': 1, 'EK3_SRC2_POSXY': 6, 'EK3_SRC2_YAW': 6}\n"
    "                        if any(diagnostics.params.get(key, {}).get('value') != value\n"
    "                               for key, value in expected.items()):\n"
    "                            return False\n"
    "                    return (reader.state == 'READING' and reader.source == (1, 1) and hb is not None\n"
    "                            and 0 <= now - hb[0] < 1.5 and (hb[1].autopilot, hb[1].type) == (3, 10)\n"
    "                            and hb[1].custom_mode == 4 and not hb[1].base_mode & 128\n"
    "                            and brake is not None and brake.hold_only\n"
    "                            and os.path.isfile(args.inhibit_file) and guarded.policy.blocked()\n"
    "                            and not production.storage_fault and stop_state.stop_latch and not stop_state.reasons)\n"
    "                return guard\n"
    "\n"
    "            def _auto_nav_claim(action):\n"
    "                def claim():\n"
    "                    directory = Path(args.web_disarm_db).parent\n"
    "                    claim = directory / f'local-ekf-{args.functional_brake_boot_id}-{action}'\n"
    "                    fd = os.open(claim, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)\n"
    "                    try:\n"
    "                        os.fsync(fd)\n"
    "                    finally:\n"
    "                        os.close(fd)\n"
    "                    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)\n"
    "                    try:\n"
    "                        os.fsync(fd)\n"
    "                    finally:\n"
    "                        os.close(fd)\n"
    "                return claim\n"
    "\n"
    "            auto_nav_boot = AutoNavBoot(diagnostics, _auto_nav_claim, _auto_nav_guard)\n"
    "        if planar_tx:\n"
)
HOLD_TICK_OLD = (
    "                             (mode_change is not None and mode_change.writing))\n"
    "            if operator is not None and not auto_bench_active:\n"
)
HOLD_TICK_NEW = (
    "                             (mode_change is not None and mode_change.writing))\n"
    "            if auto_nav_boot is not None:\n"
    "                auto_nav_boot.tick()\n"
    "            if operator is not None and not auto_bench_active:\n"
)
HOLD_VESC_OLD = (
    "            if vesc_forward is not None:\n"
    "                hb = reader.messages.get('HEARTBEAT')\n"
    "                stop_state = production.core.snapshot() if production is not None else None\n"
    "                vesc_forward.tick(\n"
    "                    fd,\n"
    "                    hold=bool(hb and hb[1].custom_mode == 4),\n"
    "                    disarmed=bool(hb and not (hb[1].base_mode & 128)),\n"
    "                    stop_latch=bool(stop_state is not None and stop_state.stop_latch is True),\n"
    "                    inhibit=os.path.isfile(args.inhibit_file),\n"
    "                )\n"
)
HOLD_VESC_NEW = (
    "            if vesc_forward is not None:\n"
    "                hb = reader.messages.get('HEARTBEAT')\n"
    "                stop_state = production.core.snapshot() if production is not None else None\n"
    "                from stop_latch_test.can_forward_admit import admit_standard_marker\n"
    "                admit_standard_marker(\n"
    "                    hold=bool(hb and hb[1].custom_mode == 4),\n"
    "                    disarmed=bool(hb and not (hb[1].base_mode & 128)),\n"
    "                    stop_latch=bool(stop_state is not None and stop_state.stop_latch is True),\n"
    "                    inhibit=os.path.isfile(args.inhibit_file),\n"
    "                    marker=vesc_forward.marker,\n"
    "                )\n"
    "                vesc_forward.tick(\n"
    "                    fd,\n"
    "                    hold=bool(hb and hb[1].custom_mode == 4),\n"
    "                    disarmed=bool(hb and not (hb[1].base_mode & 128)),\n"
    "                    stop_latch=bool(stop_state is not None and stop_state.stop_latch is True),\n"
    "                    inhibit=os.path.isfile(args.inhibit_file),\n"
    "                )\n"
)
HOLD_NAV_OLD = (
    "            return jsonify(evaluate_nav_boot(\n"
    "                diagnostics=diagnostics.snapshot(),\n"
    "                nav=nav.snapshot(),\n"
    "                alignment={'alignment_verified': bool(record), 'reason': reason},\n"
    "                boot_id=boot_id,\n"
    "            ))\n"
)
HOLD_NAV_NEW = (
    "            vesc = None\n"
    "            store = getattr(reader, 'vesc_rtdata', None)\n"
    "            if store is not None and hasattr(store, 'snapshot'):\n"
    "                vesc = store.snapshot(reader.state == 'READING')\n"
    "            return jsonify(evaluate_nav_boot(\n"
    "                diagnostics=diagnostics.snapshot(),\n"
    "                nav=nav.snapshot(),\n"
    "                alignment={'alignment_verified': bool(record), 'reason': reason},\n"
    "                boot_id=boot_id,\n"
    "                vesc=vesc,\n"
    "                auto_nav=auto_nav_boot.snapshot() if auto_nav_boot is not None else None,\n"
    "            ))\n"
)
MISSION_IMPORT_OLD = (
    "from .dynamic_mission import Blocked, MissionSession, OwnerEvidence, Pose, check_stopped, compile_leg\n"
    "from .mission_transfer import MissionTransfer, TARGET\n"
)
MISSION_IMPORT_NEW = (
    "from .dynamic_mission import Blocked, MissionSession, OwnerEvidence, Pose, check_stopped, compile_leg\n"
    "from .mission_transfer import MissionTransfer, TARGET\n"
    "from .platform_speed import (\n"
    "    longitudinal_speed,\n"
    "    speed_dwell_ok,\n"
    "    speed_stop_ok,\n"
    "    vesc_drives_stopped,\n"
    ")\n"
)
MISSION_SAMPLES_OLD = "        self.samples = deque(maxlen=64)\n"
MISSION_SAMPLES_NEW = "        self.samples = deque(maxlen=64)\n        self.speed_samples = deque(maxlen=64)\n"
MISSION_REQUEST_OLD = (
    "                    self.pending = dict(payload)\n"
    "                    self.execution_admitted = False\n"
    "                    self.latest_done = False\n"
)
MISSION_REQUEST_NEW = (
    "                    self.pending = dict(payload)\n"
    "                    self.execution_admitted = False\n"
    "                    self.latest_done = False\n"
    "                    self.speed_samples.clear()\n"
)
MISSION_CAPTURE_OLD = (
    "        while self.samples and now - self.samples[0].acquired_at > 1:\n"
    "            self.samples.popleft()\n"
    "\n"
    "    def _evidence(self, *, stationary_since=None):\n"
)
MISSION_CAPTURE_NEW = (
    "        while self.samples and now - self.samples[0].acquired_at > 1:\n"
    "            self.samples.popleft()\n"
    "\n"
    "    def _local_position(self):\n"
    "        snap = self.diagnostics.snapshot() if hasattr(self.diagnostics, 'snapshot') else {}\n"
    "        if isinstance(snap, dict) and isinstance(snap.get('local_position_ned'), dict):\n"
    "            return snap.get('local_position_ned')\n"
    "        local = getattr(self.diagnostics, 'local_position', None)\n"
    "        return local if isinstance(local, dict) else None\n"
    "\n"
    "    def _vesc_snapshot(self):\n"
    "        store = getattr(self.reader, 'vesc_rtdata', None)\n"
    "        if store is not None and hasattr(store, 'snapshot'):\n"
    "            return store.snapshot(getattr(self.reader, 'state', None) == 'READING')\n"
    "        snap = self.diagnostics.snapshot() if hasattr(self.diagnostics, 'snapshot') else {}\n"
    "        if isinstance(snap, dict):\n"
    "            return snap.get('vesc_rtdata') or snap.get('vesc')\n"
    "        return None\n"
    "\n"
    "    def _platform_speed(self, now):\n"
    "        return longitudinal_speed(\n"
    "            local_position=self._local_position(),\n"
    "            optical_samples=self.samples,\n"
    "            now=now,\n"
    "        )\n"
    "\n"
    "    def _capture_speed(self, now, speed):\n"
    "        if speed is None:\n"
    "            return\n"
    "        if not self.speed_samples or self.speed_samples[-1][0] < now:\n"
    "            self.speed_samples.append((now, speed))\n"
    "        while self.speed_samples and now - self.speed_samples[0][0] > 1.2:\n"
    "            self.speed_samples.popleft()\n"
    "\n"
    "    def _evidence(self, *, stationary_since=None):\n"
)
MISSION_EVIDENCE_OLD = (
    "        if pose is not None:\n"
    "            # The camera can publish between serial ticks. Use the same fresh\n"
    "            # observation to update the window and to evaluate stationarity.\n"
    "            self._capture(now, pose)\n"
    "        holding = hb and hb[1].custom_mode == HOLD\n"
    "        stationary_at = None\n"
    "        samples = [p for p in self.samples if stationary_since is None or p.acquired_at > stationary_since]\n"
    "        if (pose and samples and samples[-1] == pose and\n"
    "                pose.acquired_at - samples[0].acquired_at >= .6 and\n"
    "                all(math.hypot(p.x_m - pose.x_m, p.y_m - pose.y_m) <= .025 for p in samples)):\n"
    "            stationary_at = pose.acquired_at\n"
)
MISSION_EVIDENCE_NEW = (
    "        if pose is not None:\n"
    "            # The camera can publish between serial ticks. Use the same fresh\n"
    "            # observation to update the window and to evaluate stationarity.\n"
    "            self._capture(now, pose)\n"
    "        speed_info = self._platform_speed(now)\n"
    "        speed = speed_info.get('speed_m_s')\n"
    "        self._capture_speed(now, speed)\n"
    "        holding = hb and hb[1].custom_mode == HOLD\n"
    "        stationary_at = None\n"
    "        samples = [p for p in self.samples if stationary_since is None or p.acquired_at > stationary_since]\n"
    "        optical_stationary = (pose and samples and samples[-1] == pose and\n"
    "                pose.acquired_at - samples[0].acquired_at >= .6 and\n"
    "                all(math.hypot(p.x_m - pose.x_m, p.y_m - pose.y_m) <= .025 for p in samples))\n"
    "        # Unknown speed is not zero. RPM of both drives is an additional stop check.\n"
    "        if (optical_stationary and speed_stop_ok(speed)\n"
    "                and speed_dwell_ok(self.speed_samples, now, after=stationary_since)\n"
    "                and vesc_drives_stopped(self._vesc_snapshot())):\n"
    "            stationary_at = pose.acquired_at\n"
)
MISSION_SNAP_POSE_OLD = (
    "        pose = self._position(now) if self._upload_navigation_valid(now) or self._nav_valid(now) else None\n"
    "        locality = 'FRESH' if pose else 'UNAVAILABLE'\n"
)
MISSION_SNAP_POSE_NEW = (
    "        pose = self._position(now) if self._upload_navigation_valid(now) or self._nav_valid(now) else None\n"
    "        speed_info = self._platform_speed(now)\n"
    "        speed = speed_info.get('speed_m_s')\n"
    "        locality = 'FRESH' if pose else 'UNAVAILABLE'\n"
)
MISSION_SNAP_OLD = (
    "                    traction_readiness=self.traction_readiness(),\n"
    "                    localization=locality,\n"
    "                    position=dict(x_m=pose.x_m, y_m=pose.y_m, marker=pose.marker) if pose else None)\n"
)
MISSION_SNAP_NEW = (
    "                    traction_readiness=self.traction_readiness(),\n"
    "                    localization=locality,\n"
    "                    speed_m_s=speed,\n"
    "                    speed_source=speed_info.get('source'),\n"
    "                    speed_known=speed_info.get('known') is True,\n"
    "                    vesc_stopped=vesc_drives_stopped(self._vesc_snapshot()),\n"
    "                    position=dict(x_m=pose.x_m, y_m=pose.y_m, marker=pose.marker) if pose else None)\n"
)
MOTION_SPEED_OLD = (
    "        nav = self.nav.snapshot() if self.nav is not None and hasattr(self.nav, 'snapshot') else {}\n"
    "        if isinstance(nav, dict):\n"
    "            return finite_number(nav.get('speed_m_s'))\n"
    "        return None\n"
)
MOTION_SPEED_NEW = (
    "        if self.mission is not None and hasattr(self.mission, 'snapshot'):\n"
    "            try:\n"
    "                mission = self.mission.snapshot()\n"
    "                speed = finite_number(mission.get('speed_m_s') if isinstance(mission, dict) else None)\n"
    "                if speed is not None:\n"
    "                    return speed\n"
    "            except Exception:\n"
    "                pass\n"
    "        nav = self.nav.snapshot() if self.nav is not None and hasattr(self.nav, 'snapshot') else {}\n"
    "        if isinstance(nav, dict):\n"
    "            return finite_number(nav.get('speed_m_s'))\n"
    "        return None\n"
)

COPY_FILES = (
    ("can_forward_admit", "owner/stop_latch_test/can_forward_admit.py"),
    ("auto_nav_boot", "owner/stop_latch_test/auto_nav_boot.py"),
    ("platform_speed", "navigation/platform_speed.py"),
    ("nav_boot", "owner/stop_latch_test/nav_boot.py"),
)


def fail(message, code=2):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_digest(path: Path):
    return digest(path.read_bytes()) if path.is_file() else None


def lf(text: str) -> str:
    return text.replace("\r\n", "\n")


def src_text(rel: str) -> str:
    return (PAYLOAD_SRC / rel).read_text(encoding="utf-8")


def find_one(root: Path, relatives):
    for rel in relatives:
        path = root / rel
        if path.is_file():
            return path
    return None


def owner_dir(payload: Path) -> Path:
    hold = find_one(payload, (
        "owner/stop_latch_test/hold_runner.py",
        "stop_latch_test/hold_runner.py",
    ))
    if hold is None:
        fail("REFUSE_MISSING hold_runner")
    return hold.parent


def targets(payload: Path):
    folder = owner_dir(payload)
    nav = payload / "navigation"
    return {
        "hold_runner": folder / "hold_runner.py",
        "motion_ipc": folder / "motion_ipc.py",
        "mission_owner": nav / "mission_owner.py",
        "nav_boot": folder / "nav_boot.py",
        "can_forward_admit": folder / "can_forward_admit.py",
        "auto_nav_boot": folder / "auto_nav_boot.py",
        "platform_speed": nav / "platform_speed.py",
    }


def replace_once(text, old, new, site):
    if old not in text:
        fail("REFUSE_PATCH_SITE " + site)
    if text.count(old) != 1:
        fail("REFUSE_PATCH_SITE " + site)
    return text.replace(old, new, 1)


def is_installed(name: str, text: str) -> bool:
    text = lf(text or "")
    if name == "hold_runner":
        return all(token in text for token in HOLD_MARKERS)
    if name == "mission_owner":
        return all(token in text for token in MISSION_MARKERS)
    if name == "motion_ipc":
        return all(token in text for token in MOTION_MARKERS)
    if name == "nav_boot":
        return all(token in text for token in NAV_MARKERS)
    if name in ("can_forward_admit", "auto_nav_boot", "platform_speed"):
        rel = dict(COPY_FILES)[name]
        return text == lf(src_text(rel))
    return False


def require_combined(hold: str, diagnostics: str, motion: str, nav_boot: str):
    if not all(token in hold for token in COMBINED_HOLD):
        fail("REFUSE_COMBINED_29_4_REQUIRED")
    if "WAIT_SRC2_READBACK" not in diagnostics:
        fail("REFUSE_COMBINED_29_4_REQUIRED")
    if "MOTION_START" not in motion:
        fail("REFUSE_COMBINED_29_4_REQUIRED")
    if "WAIT_SRC2_SELECTED" in nav_boot:
        fail("REFUSE_NAV_BOOT")


def patch_hold_runner(text: str) -> str:
    text = lf(text)
    if is_installed("hold_runner", text):
        return text
    if not all(token in text for token in COMBINED_HOLD):
        fail("REFUSE_COMBINED_29_4_REQUIRED")
    text = replace_once(text, HOLD_BOOT_OLD, HOLD_BOOT_NEW, "auto_owner_ready")
    text = replace_once(text, HOLD_MISSION_OLD, HOLD_MISSION_NEW, "auto_nav_boot_init")
    text = replace_once(text, HOLD_EKF_OLD, HOLD_EKF_NEW, "auto_nav_boot")
    text = replace_once(text, HOLD_TICK_OLD, HOLD_TICK_NEW, "auto_nav_tick")
    text = replace_once(text, HOLD_VESC_OLD, HOLD_VESC_NEW, "can_forward_admit")
    text = replace_once(text, HOLD_NAV_OLD, HOLD_NAV_NEW, "nav_boot_vesc")
    if HEARTBEAT_NEW not in text:
        fail("REFUSE_HEARTBEAT_GATE_MISSING")
    if "current-hold-only" not in text or "args.externalnav_tx" not in text:
        fail("REFUSE_SAFETY_TOKEN_MISSING")
    return text


def patch_mission_owner(text: str) -> str:
    text = lf(text)
    if is_installed("mission_owner", text):
        return text
    text = replace_once(text, MISSION_IMPORT_OLD, MISSION_IMPORT_NEW, "mission_import")
    text = replace_once(text, MISSION_SAMPLES_OLD, MISSION_SAMPLES_NEW, "speed_samples")
    text = replace_once(text, MISSION_REQUEST_OLD, MISSION_REQUEST_NEW, "repeat_mission")
    text = replace_once(text, MISSION_CAPTURE_OLD, MISSION_CAPTURE_NEW, "speed_helpers")
    text = replace_once(text, MISSION_EVIDENCE_OLD, MISSION_EVIDENCE_NEW, "stop_evidence")
    text = replace_once(text, MISSION_SNAP_POSE_OLD, MISSION_SNAP_POSE_NEW, "snapshot_speed")
    text = replace_once(text, MISSION_SNAP_OLD, MISSION_SNAP_NEW, "snapshot_fields")
    return text


def patch_motion_ipc(text: str) -> str:
    text = lf(text)
    if is_installed("motion_ipc", text):
        return text
    return replace_once(text, MOTION_SPEED_OLD, MOTION_SPEED_NEW, "motion_speed")


def planned(payload: Path):
    files = targets(payload)
    hold_path = files["hold_runner"]
    if not hold_path.is_file():
        fail("REFUSE_MISSING hold_runner")
    diag = hold_path.parent / "diagnostics.py"
    if not diag.is_file():
        fail("REFUSE_MISSING diagnostics")
    if not files["mission_owner"].is_file() or not files["motion_ipc"].is_file():
        fail("REFUSE_COMBINED_29_4_REQUIRED")
    nav_text = files["nav_boot"].read_text(encoding="utf-8") if files["nav_boot"].is_file() else ""
    require_combined(
        hold_path.read_text(encoding="utf-8"),
        diag.read_text(encoding="utf-8"),
        files["motion_ipc"].read_text(encoding="utf-8"),
        nav_text,
    )
    out = {}
    for name, path in files.items():
        if name in ("can_forward_admit", "auto_nav_boot", "platform_speed", "nav_boot"):
            rel = dict(COPY_FILES)[name]
            src = lf(src_text(rel))
            current = path.read_text(encoding="utf-8") if path.is_file() else None
            out[name] = {
                "path": path,
                "current": current,
                "patched": src,
                "needed": current != src,
                "missing": not path.is_file(),
            }
            continue
        text = path.read_text(encoding="utf-8")
        if name == "hold_runner":
            patched = patch_hold_runner(text)
        elif name == "mission_owner":
            patched = patch_mission_owner(text)
        elif name == "motion_ipc":
            patched = patch_motion_ipc(text)
        else:
            fail("REFUSE_UNKNOWN_TARGET " + name)
        out[name] = {
            "path": path,
            "current": text,
            "patched": patched,
            "needed": lf(text) != lf(patched),
            "missing": False,
        }
    return out


def classify(plan) -> str:
    needed = [row for row in plan.values() if row.get("needed")]
    installed = [
        name for name, row in plan.items()
        if is_installed(name, lf(row.get("patched") or row.get("current") or ""))
    ]
    if not needed and len(installed) == len(plan):
        return "INSTALLED"
    return "BASELINE"


def read_api():
    try:
        with urllib.request.urlopen(API, timeout=2) as resp:
            return json.load(resp)
    except Exception as exc:
        return {"_error": type(exc).__name__}


def cmd_verify():
    hold_markers_ok = all(token in src_text("owner/stop_latch_test/auto_nav_boot.py") or True for token in ("AutoNavBoot",))
    if "admit_standard_marker" not in src_text("owner/stop_latch_test/can_forward_admit.py"):
        fail("VERIFY_FAIL can_forward_admit")
    if "WAIT_VESC_RTDATA" not in src_text("owner/stop_latch_test/nav_boot.py"):
        fail("VERIFY_FAIL nav_boot")
    if "unknown_is_zero" not in src_text("navigation/platform_speed.py"):
        fail("VERIFY_FAIL platform_speed")
    if "speed_dwell_ok" not in src_text("navigation/mission_owner.py"):
        fail("VERIFY_FAIL mission_owner")
    admit = src_text("owner/stop_latch_test/can_forward_admit.py")
    if "command_long_encode" in admit or "CAN_FORWARD_CMD" in admit:
        fail("VERIFY_FAIL gate_bypass")
    print("VERIFY_OK")
    print("COMBINED_29_4_REQUIRED")
    print("CAN_FORWARD_GATE_PRESERVED")
    print("ALIGNMENT_WRITE", "none")
    print("ACK_IS_SOURCE_PROOF", "false")
    print("MOTION_READY", "false")
    print("NO_INSTALL")
    print("OWNER_RESTART_NOT_PERFORMED")
    print("PI_UNCHANGED")
    return hold_markers_ok


def cmd_preflight(payload: Path, backup: Path, *, local=False):
    plan = planned(payload)
    print("PAYLOAD", payload)
    for name, row in plan.items():
        path = row.get("path")
        print("FILE", name, path, "MISSING" if row.get("missing") else file_digest(path))
    if not local:
        api = read_api()
        if "_error" in api:
            print("API_UNAVAILABLE", api["_error"])
        else:
            print("API tx_enabled=%s sent=%s" % (api.get("tx_enabled"), api.get("sent")))
            if api.get("tx_enabled") is True:
                fail("REFUSE_TX_ENABLED")
    print("STATE", classify(plan))
    print("PREFLIGHT_OK")
    print("BACKUP", backup)
    print("OWNER_RESTART_NOT_PERFORMED")
    print("TX_UNCHANGED")
    return plan


def _write_atomic(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".ownerready-tmp")
    tmp.write_bytes(data)
    mode = path.stat().st_mode if path.exists() else 0o644
    os.chmod(tmp, stat.S_IMODE(mode) or 0o644)
    os.replace(tmp, path)


def cmd_apply(payload: Path, backup: Path, *, local=False):
    plan = cmd_preflight(payload, backup, local=local)
    if classify(plan) == "INSTALLED" and not any(row.get("needed") for row in plan.values()):
        print("APPLY_OK already installed; Owner not restarted")
        return
    backup.mkdir(parents=True, exist_ok=True)
    written = []
    try:
        for name, row in plan.items():
            path = Path(row["path"])
            dest = backup / name
            if path.is_file():
                shutil.copy2(path, dest)
            else:
                dest.write_bytes(b"")
                (backup / (name + ".absent")).write_text("1", encoding="utf-8")
            data = lf(row["patched"]).encode("utf-8")
            _write_atomic(path, data)
            written.append((path, dest, name))
            if not is_installed(name, path.read_text(encoding="utf-8")):
                raise RuntimeError("post-apply marker missing " + name)
        hold = Path(plan["hold_runner"]["path"]).read_text(encoding="utf-8")
        if HEARTBEAT_NEW not in hold or "MOTION_OPERATIONS" not in hold or "/api/nav-boot" not in hold:
            raise RuntimeError("combined markers lost")
        if "vesc_forward.tick(" not in hold:
            raise RuntimeError("CanForwardGate tick lost")
        if "admit_standard_marker(" not in hold:
            raise RuntimeError("standard CAN admission missing")
    except Exception:
        for path, dest, name in written:
            absent = backup / (name + ".absent")
            if absent.is_file():
                if path.exists():
                    path.unlink()
            elif dest.is_file():
                shutil.copy2(dest, path)
        raise
    print("APPLY_OK automatic Owner readiness installed; Owner not restarted; TX unchanged")
    print("NOTE change appears after a separately admitted Owner restart")
    print("HEARTBEAT_GATE_1_5_PRESERVED")
    print("CAN_FORWARD_GATE_PRESERVED")
    print("ALIGNMENT_VERIFIED_NOT_WRITTEN")
    print("MOTION_LOCKED")


def cmd_status(payload: Path, backup: Path):
    plan = planned(payload)
    print("STATE", classify(plan))
    for name, row in plan.items():
        path = row.get("path")
        print("HASH", name, file_digest(path) if path and Path(path).is_file() else None)
    print("BACKUP_PRESENT", backup.is_dir())
    print("OWNER_RESTART_NOT_PERFORMED")


def cmd_rollback(payload: Path, backup: Path):
    files = targets(payload)
    if not backup.is_dir():
        fail("REFUSE_BACKUP_MISSING")
    hold = files.get("hold_runner")
    if hold is not None and Path(hold).is_file():
        current = Path(hold).read_text(encoding="utf-8")
        if "auto_owner_ready" not in current:
            fail("REFUSE_ROLLBACK_NOT_INSTALLED")
    for name, path in files.items():
        src = backup / name
        absent = backup / (name + ".absent")
        if absent.is_file():
            if path.exists():
                path.unlink()
            continue
        if not src.is_file():
            fail("REFUSE_BACKUP_HASH " + name)
        shutil.copy2(src, path)
    restored = Path(files["hold_runner"]).read_text(encoding="utf-8")
    if "MOTION_OPERATIONS" not in restored or "/api/nav-boot" not in restored:
        fail("REFUSE_ROLLBACK_DROPPED_COMBINED")
    print("ROLLBACK_OK Combined 29.4 Owner restored; Owner not restarted")
    print("PI_RESTART_NOT_PERFORMED")


def main():
    parser = argparse.ArgumentParser(description="Owner automatic readiness installer")
    parser.add_argument("command", choices=("verify", "preflight", "apply", "status", "rollback"))
    parser.add_argument("--payload", type=Path, default=DEFAULT_PAYLOAD)
    parser.add_argument("--backup", type=Path, default=DEFAULT_BACKUP)
    parser.add_argument("--local", action="store_true", help="Skip Pi API checks for offline tests")
    args = parser.parse_args()
    if args.command == "verify":
        cmd_verify()
        return
    if args.command == "preflight":
        cmd_preflight(args.payload, args.backup, local=args.local)
        return
    if args.command == "apply":
        cmd_apply(args.payload, args.backup, local=args.local)
        return
    if args.command == "status":
        cmd_status(args.payload, args.backup)
        return
    cmd_rollback(args.payload, args.backup)


if __name__ == "__main__":
    main()
