#!/usr/bin/env python3
"""Targeted 29.5 checks. No Pi, no serial, no ARM, no TX."""
from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
PKG = Path(__file__).resolve().parents[1]
PAYLOAD = PKG / "payload"
sys.path.insert(0, str(ROOT / "DAY 43" / "drive_setup"))
sys.path.insert(0, str(PAYLOAD / "owner"))
sys.path.insert(0, str(PAYLOAD))

from navigation.platform_speed import (  # noqa: E402
    longitudinal_speed,
    speed_dwell_ok,
    speed_stop_ok,
    vesc_drives_stopped,
)
from stop_latch_test.auto_nav_boot import AutoNavBoot  # noqa: E402
from stop_latch_test.can_forward_admit import admit_standard_marker  # noqa: E402
from stop_latch_test.nav_boot import evaluate_nav_boot  # noqa: E402
from vesc_rtdata import CanForwardGate  # noqa: E402

INSTALLER = PKG / "ugv-beta1-owner-ready-installer.py"
INSTALL_29_2 = ROOT / "BETA1-OWNER-MISSION-IPC-29.2" / "ugv-beta1-owner-mission-ipc-installer.py"
INSTALL_29_3 = ROOT / "BETA1-NAV-BOOT-29.3" / "ugv-beta1-nav-boot-installer.py"
HOLD_HB = ROOT / "BETA1-EXTERNALNAV-EKF-26.1" / "payload" / "owner" / "stop_latch_test" / "hold_runner.py"
DIAG = ROOT / "BETA1-NAV-BOOT-29.3" / "baseline" / "diagnostics.py"
IPC = ROOT / "BETA1-OWNER-MISSION-IPC-29.2" / "baseline" / "owner_ipc.py"
MISSION = ROOT / "BETA1-OWNER-MISSION-IPC-29.2" / "baseline" / "mission_owner.py"
DYNAMIC = ROOT / "BETA1-OWNER-MISSION-IPC-29.2" / "baseline" / "dynamic_mission.py"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_installer(command, payload, backup):
    return subprocess.run(
        [sys.executable, str(INSTALLER), command, "--payload", str(payload),
         "--backup", str(backup), "--local"],
        capture_output=True, text=True,
    )


def seed_combined(tmp: Path):
    payload = tmp / "payload"
    (payload / "owner" / "stop_latch_test").mkdir(parents=True)
    (payload / "disarm_control").mkdir(parents=True)
    (payload / "navigation").mkdir(parents=True)
    shutil.copy2(HOLD_HB, payload / "owner" / "stop_latch_test" / "hold_runner.py")
    shutil.copy2(DIAG, payload / "owner" / "stop_latch_test" / "diagnostics.py")
    shutil.copy2(IPC, payload / "disarm_control" / "ipc.py")
    shutil.copy2(MISSION, payload / "navigation" / "mission_owner.py")
    shutil.copy2(DYNAMIC, payload / "navigation" / "dynamic_mission.py")
    first = tmp / "first-motion"
    first.mkdir()
    vendor = ROOT / "DAY 42" / "first-motion"
    for name in ("owner_loop.py", "owner_wiring.py", "linear_traction_mission.py",
                 "controlled_mission_state.py"):
        shutil.copy2(vendor / name, first / name)
    apply_29_2 = subprocess.run(
        [sys.executable, str(INSTALL_29_2), "apply", "--payload", str(payload),
         "--first-motion", str(first), "--backup", str(tmp / "b29_2"), "--local"],
        capture_output=True, text=True,
    )
    if apply_29_2.returncode != 0:
        raise AssertionError(apply_29_2.stderr + apply_29_2.stdout)
    apply_29_3 = subprocess.run(
        [sys.executable, str(INSTALL_29_3), "apply", "--payload", str(payload),
         "--backup", str(tmp / "b29_3"), "--local"],
        capture_output=True, text=True,
    )
    if apply_29_3.returncode != 0:
        raise AssertionError(apply_29_3.stderr + apply_29_3.stdout)
    return payload, first


def origin():
    return {"latitude_deg": 45.0, "longitude_deg": 15.0, "altitude_msl_m": 0.0}


def params():
    return {
        "AHRS_EKF_TYPE": {"value": 3},
        "EK3_ENABLE": {"value": 1},
        "EK3_SRC2_POSXY": {"value": 6},
        "EK3_SRC2_YAW": {"value": 6},
    }


def ready_vesc():
    drive = dict(state="FRESH", rpm=0.0, fault_code=0)
    return {"left": dict(drive, vesc_id=2), "right": dict(drive, vesc_id=1)}


class SpeedTests(unittest.TestCase):
    def test_unknown_speed_is_not_zero(self):
        info = longitudinal_speed(local_position=None, optical_samples=None, now=10.0)
        self.assertIsNone(info["speed_m_s"])
        self.assertFalse(info["known"])
        self.assertFalse(info["unknown_is_zero"])
        self.assertFalse(speed_stop_ok(None))
        self.assertFalse(speed_stop_ok(info["speed_m_s"]))

    def test_fresh_local_position_is_platform_speed(self):
        info = longitudinal_speed(
            local_position={"vn_mps": 0.0, "ve_mps": 0.0, "age_s": 0.1},
            now=10.0,
        )
        self.assertEqual(info["source"], "LOCAL_POSITION_NED")
        self.assertEqual(info["speed_m_s"], 0.0)
        self.assertTrue(speed_stop_ok(info["speed_m_s"]))

    def test_stale_local_position_is_unknown(self):
        info = longitudinal_speed(
            local_position={"vn_mps": 0.0, "ve_mps": 0.0, "age_s": 2.0},
            now=10.0,
        )
        self.assertIsNone(info["speed_m_s"])

    def test_optical_delta_used_when_ekf_speed_missing(self):
        samples = [
            SimpleNamespace(acquired_at=10.0, x_m=0.0, y_m=0.0),
            SimpleNamespace(acquired_at=10.1, x_m=0.001, y_m=0.0),
        ]
        info = longitudinal_speed(optical_samples=samples, now=10.1)
        self.assertEqual(info["source"], "OPTICAL_DELTA")
        self.assertAlmostEqual(info["speed_m_s"], 0.01)

    def test_speed_dwell_requires_known_samples(self):
        self.assertFalse(speed_dwell_ok([(1.0, None), (1.7, None)], 1.7))
        self.assertTrue(speed_dwell_ok([(1.0, 0.0), (1.3, 0.01), (1.7, 0.0)], 1.7))
        self.assertFalse(speed_dwell_ok([(1.0, 0.0), (1.7, 0.05)], 1.7))

    def test_both_vesc_rpm_required(self):
        self.assertTrue(vesc_drives_stopped(ready_vesc()))
        moving = ready_vesc()
        moving["right"]["rpm"] = 40.0
        self.assertFalse(vesc_drives_stopped(moving))
        missing = ready_vesc()
        missing["left"]["rpm"] = "НЕДОСТУПНО"
        missing["left"]["state"] = "НЕДОСТУПНО"
        self.assertFalse(vesc_drives_stopped(missing))


class CanForwardAdmitTests(unittest.TestCase):
    def test_gate_still_closed_without_marker(self):
        writes = []

        class Enc:
            def command_long_encode(self, *args):
                writes.append(args)
                return self

            def pack(self, _encoder):
                return b"x"

        with tempfile.TemporaryDirectory() as tmp:
            marker = str(Path(tmp) / "missing" / "can-forward-admitted")
            gate = CanForwardGate(Enc(), marker=marker)
            gate.tick(1, hold=True, disarmed=True, stop_latch=True, inhibit=True)
            self.assertEqual(writes, [])
            self.assertFalse(gate.admitted())

    def test_admit_creates_marker_only_when_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = str(Path(tmp) / "ugv-day43-vesc-rtdata" / "can-forward-admitted")
            self.assertFalse(admit_standard_marker(
                hold=True, disarmed=False, stop_latch=True, inhibit=True, marker=marker,
            ))
            self.assertFalse(os.path.isfile(marker))
            self.assertTrue(admit_standard_marker(
                hold=True, disarmed=True, stop_latch=True, inhibit=True, marker=marker,
            ))
            self.assertTrue(os.path.isfile(marker))

    def test_gate_opens_only_after_marker_and_safe_gates(self):
        writes = []

        class Enc:
            def command_long_encode(self, *args):
                writes.append(args)
                return self

            def pack(self, _encoder):
                return b"x"

        with tempfile.TemporaryDirectory() as tmp:
            marker = str(Path(tmp) / "can-forward-admitted")
            Path(marker).write_text("", encoding="utf-8")
            gate = CanForwardGate(Enc(), marker=marker, clock=lambda: 1.0)
            original = os.write
            os.write = lambda _fd, data: len(data)
            try:
                gate.tick(1, hold=False, disarmed=True, stop_latch=True, inhibit=True)
                self.assertEqual(writes, [])
                gate.tick(1, hold=True, disarmed=True, stop_latch=True, inhibit=True)
            finally:
                os.write = original
            self.assertEqual(writes[0][2], 32000)
            self.assertTrue(gate.enabled)


class AutoNavBootTests(unittest.TestCase):
    def test_sequence_origin_src2_home_without_alignment_write(self):
        class Diag:
            def __init__(self):
                self.local_ekf_state = "DISABLED"
                self.actions = []

            def configure_local_ekf(self, action, guard, claim):
                self.actions.append(action)
                self.local_ekf_state = "WAIT_SAFE_OWNER"

        diag = Diag()
        boot = AutoNavBoot(diag, lambda action: (lambda: None), lambda action: (lambda now: True))
        boot.tick()
        self.assertEqual(diag.actions, ["origin"])
        diag.local_ekf_state = "ORIGIN_CONFIRMED"
        boot.tick()
        boot.tick()
        self.assertEqual(diag.actions, ["origin", "src2"])
        diag.local_ekf_state = "SRC2_SOURCE_SET_CONFIRMED"
        boot.tick()
        boot.tick()
        self.assertEqual(diag.actions, ["origin", "src2", "home"])
        diag.local_ekf_state = "HOME_CONFIRMED"
        boot.tick()
        snap = boot.snapshot()
        self.assertEqual(snap["state"], "AUTO_NAV_CONFIRMED")
        self.assertFalse(snap["ack_is_source_proof"])
        self.assertFalse(snap["alignment_written"])
        self.assertFalse(snap["motion_ready"])

    def test_blocked_src2_unconfirmed_stops_sequence(self):
        class Diag:
            def __init__(self):
                self.local_ekf_state = "DISABLED"

            def configure_local_ekf(self, action, guard, claim):
                self.local_ekf_state = "WAIT_SAFE_OWNER"

        diag = Diag()
        boot = AutoNavBoot(diag, lambda action: (lambda: None), lambda action: (lambda now: True))
        boot.tick()
        diag.local_ekf_state = "ORIGIN_CONFIRMED"
        boot.tick()
        boot.tick()
        diag.local_ekf_state = "BLOCKED_SRC2_SOURCE_UNCONFIRMED"
        boot.tick()
        self.assertEqual(boot.state, "BLOCKED_SRC2_SOURCE_UNCONFIRMED")


class NavBootReadyTests(unittest.TestCase):
    def test_ack_and_boot_mismatch_do_not_open_ready(self):
        report = evaluate_nav_boot(
            diagnostics={
                "parameters": params(),
                "ekf_origin": origin(),
                "home_position": origin(),
                "statustext": [{"text": "S3SRC1 1 99", "at": 5.0, "age_s": 0.2}],
                "local_position_ned": {"north_m": 0.0, "east_m": 0.0},
            },
            nav={"tx_enabled": False, "sent": 0, "pose_fresh": True, "marker": 24,
                 "alignment_verified": False, "tx_fresh": False},
            alignment={"alignment_verified": False, "reason": "RECORD_BOOT_MISMATCH"},
            boot_id="boot",
            now=5.2,
            vesc=ready_vesc(),
        )
        self.assertTrue(report["gates"]["src2_selected"])
        self.assertFalse(report["gates"]["alignment_ready"])
        self.assertEqual(report["stage"], "WAIT_ALIGNMENT_COLD_BOOT")
        self.assertFalse(report["ack_is_source_proof"])
        self.assertFalse(report["alignment_verified_written"])
        self.assertFalse(report["owner_ready"])
        self.assertFalse(report["motion_ready"])

    def test_ready_requires_vesc_and_ekf_position(self):
        nav = {"tx_enabled": True, "sent": 3, "pose_fresh": True, "marker": 24,
               "alignment_verified": True, "tx_fresh": True}
        diagnostics = {
            "parameters": params(),
            "ekf_origin": origin(),
            "home_position": origin(),
            "statustext": [{"text": "S3SRC1 1 99", "at": 5.0, "age_s": 0.2}],
            "ekf_status": {"flags": 16},
            "local_position_ned": {"north_m": 0.1, "east_m": 0.0},
        }
        missing = evaluate_nav_boot(
            diagnostics=diagnostics, nav=nav,
            alignment={"alignment_verified": True, "reason": "VERIFIED"},
            vesc={"left": {"state": "НЕДОСТУПНО"}, "right": {"state": "НЕДОСТУПНО"}},
            now=5.2,
        )
        self.assertEqual(missing["stage"], "WAIT_VESC_RTDATA")
        self.assertFalse(missing["owner_ready"])
        self.assertFalse(missing["motion_ready"])
        ready = evaluate_nav_boot(
            diagnostics=diagnostics, nav=nav,
            alignment={"alignment_verified": True, "reason": "VERIFIED"},
            vesc=ready_vesc(),
            now=5.2,
        )
        self.assertEqual(ready["stage"], "READY")
        self.assertTrue(ready["owner_ready"])
        self.assertFalse(ready["motion_ready"])


class FakeHeartbeat:
    def __init__(self):
        self.autopilot = 3
        self.type = 10
        self.custom_mode = 4
        self.base_mode = 1


class FakeReader:
    def __init__(self):
        self.now = 10.0
        self.lock = threading.RLock()
        self.state = "READING"
        self.source = (1, 1)
        self.heartbeat_safety_serial = 1
        self.messages = {"HEARTBEAT": (self.now, FakeHeartbeat())}
        self.vesc_rtdata = SimpleNamespace(snapshot=lambda active=True: ready_vesc())

    def clock(self):
        return self.now


class FakeNav:
    def __init__(self, reader):
        self.reader = reader
        self.pose = {"x": 0.0, "y": 0.0, "q": (1.0, 0.0, 0.0, 0.0),
                     "acquired_at": reader.now, "source_marker": 24}

    def route_pose(self):
        return dict(self.pose, acquired_at=self.reader.now)

    def alignment_check(self):
        return True

    def snapshot(self):
        return {"tx_enabled": False, "sent": 0, "pose_fresh": True, "tx_fresh": False,
                "nav_bench_tx": False, "alignment_verified": True}


class FakeDiagnostics:
    def __init__(self, reader, local_position=None):
        self.reader = reader
        self.origin = {"at": reader.now, "latitude_deg": 45.0, "longitude_deg": 15.0, "altitude_msl_m": 0.0}
        self.home = dict(self.origin)
        self.readback_epoch = 1
        self.local_position = local_position

    def snapshot(self):
        row = None
        if self.local_position is not None:
            row = dict(self.local_position, at=self.reader.now, age_s=0.05)
        return {"local_position_ned": row}


class MissionOwnerStopTests(unittest.TestCase):
    def _owner(self, tmp, local_position=None):
        nav_dir = Path(tmp) / "pkg"
        (nav_dir / "navigation").mkdir(parents=True)
        support = ROOT / "BETA1-OWNER-MISSION-IPC-29.2" / "payload" / "navigation"
        for name in ("__init__.py", "dynamic_mission.py", "mission_transfer.py",
                     "mavlink_shuttle.py", "marker_catalog.py", "aruco_shuttle.py"):
            shutil.copy2(support / name, nav_dir / "navigation" / name)
        shutil.copy2(PAYLOAD / "navigation" / "mission_owner.py", nav_dir / "navigation" / "mission_owner.py")
        shutil.copy2(PAYLOAD / "navigation" / "platform_speed.py", nav_dir / "navigation" / "platform_speed.py")
        sys.path.insert(0, str(nav_dir))
        if "navigation.mission_owner" in sys.modules:
            del sys.modules["navigation.mission_owner"]
        if "navigation" in sys.modules:
            del sys.modules["navigation"]
        from navigation.mission_owner import MissionOwner
        config = json.loads((ROOT / "BETA1-OWNER-MISSION-IPC-29.2" / "test_vendor" /
                             "navigation" / "dynamic_mission.json").read_text(encoding="utf-8"))
        marker_map = json.loads((ROOT / "BETA1-OWNER-MISSION-IPC-29.2" / "test_vendor" /
                                 "marker_map.json").read_text(encoding="utf-8"))
        reader = FakeReader()
        nav = FakeNav(reader)
        diagnostics = FakeDiagnostics(reader, local_position=local_position)
        encoder = SimpleNamespace(srcSystem=255, srcComponent=190)
        owner = MissionOwner(
            reader, nav, diagnostics, encoder, config, marker_map, Path(tmp),
            lambda: True, lambda fd: None, surveyed_map=True, static_upload=True,
        )
        return owner, reader, nav

    def test_unknown_speed_does_not_confirm_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            owner, reader, nav = self._owner(tmp, local_position=None)
            nav.route_pose = lambda: None
            for _ in range(8):
                owner._evidence()
                reader.now += 0.1
            evidence = owner._evidence()
            self.assertIsNone(evidence.stationary_at)
            self.assertIsNone(owner.snapshot()["speed_m_s"])
            self.assertFalse(owner.snapshot()["speed_known"])

    def test_fresh_zero_speed_dwell_and_rpm_confirm_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            owner, reader, nav = self._owner(
                tmp, local_position={"north_m": 0.0, "east_m": 0.0, "vn_mps": 0.0, "ve_mps": 0.0},
            )
            evidence = None
            for _ in range(10):
                evidence = owner._evidence()
                reader.now += 0.1
            self.assertIsNotNone(evidence.stationary_at)
            self.assertEqual(owner.snapshot()["speed_m_s"], 0.0)

    def test_repeat_mission_allowed_after_completed(self):
        with tempfile.TemporaryDirectory() as tmp:
            owner, reader, nav = self._owner(
                tmp, local_position={"north_m": 0.0, "east_m": 0.0, "vn_mps": 0.0, "ve_mps": 0.0},
            )
            for _ in range(10):
                owner._evidence()
                reader.now += 0.1
            owner.state = "COMPLETED"
            result = owner.command(
                "MISSION_PREVIEW", 1, "operator",
                "123e4567-e89b-12d3-a456-426614174000",
                {"from": "HOME", "to": "HOME"},
            )
            self.assertNotEqual(result.get("error"), "Потрібне окреме приймання після помилки")
            owner.state = "FAILED"
            failed = owner.command(
                "MISSION_PREVIEW", 1, "operator",
                "123e4567-e89b-12d3-a456-426614174001",
                {"from": "HOME", "to": "HOME"},
            )
            self.assertEqual(failed.get("state"), "BLOCKED")


class InstallerTests(unittest.TestCase):
    def test_verify(self):
        result = subprocess.run([sys.executable, str(INSTALLER), "verify"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("VERIFY_OK", result.stdout)
        self.assertIn("CAN_FORWARD_GATE_PRESERVED", result.stdout)

    def test_apply_on_combined_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            payload, _first = seed_combined(tmp)
            hold_before = sha256(payload / "owner" / "stop_latch_test" / "hold_runner.py")
            apply = run_installer("apply", payload, tmp / "b29_5")
            self.assertEqual(apply.returncode, 0, apply.stderr + apply.stdout)
            hold = (payload / "owner" / "stop_latch_test" / "hold_runner.py").read_text(encoding="utf-8")
            self.assertIn("MOTION_OPERATIONS", hold)
            self.assertIn("/api/nav-boot", hold)
            self.assertIn("auto_owner_ready", hold)
            self.assertIn("admit_standard_marker", hold)
            self.assertIn("vesc_forward.tick(", hold)
            self.assertIn("0 <= now - hb[0] < 1.5", hold)
            self.assertIn("current-hold-only", hold)
            ast.parse(hold)
            mission = (payload / "navigation" / "mission_owner.py").read_text(encoding="utf-8")
            self.assertIn("speed_dwell_ok", mission)
            self.assertIn("unknown_is_zero", (payload / "navigation" / "platform_speed.py").read_text(encoding="utf-8"))
            rollback = run_installer("rollback", payload, tmp / "b29_5")
            self.assertEqual(rollback.returncode, 0, rollback.stderr + rollback.stdout)
            self.assertEqual(sha256(payload / "owner" / "stop_latch_test" / "hold_runner.py"), hold_before)
            restored = (payload / "owner" / "stop_latch_test" / "hold_runner.py").read_text(encoding="utf-8")
            self.assertIn("MOTION_OPERATIONS", restored)
            self.assertIn("/api/nav-boot", restored)
            self.assertNotIn("auto_owner_ready", restored)

    def test_refuse_without_combined(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            payload = tmp / "payload"
            (payload / "owner" / "stop_latch_test").mkdir(parents=True)
            (payload / "navigation").mkdir(parents=True)
            shutil.copy2(HOLD_HB, payload / "owner" / "stop_latch_test" / "hold_runner.py")
            shutil.copy2(DIAG, payload / "owner" / "stop_latch_test" / "diagnostics.py")
            result = run_installer("preflight", payload, tmp / "backup")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("REFUSE_COMBINED_29_4_REQUIRED", result.stderr)


if __name__ == "__main__":
    unittest.main()
