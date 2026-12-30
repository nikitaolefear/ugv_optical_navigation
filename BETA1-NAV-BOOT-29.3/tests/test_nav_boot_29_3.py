#!/usr/bin/env python3
"""Targeted 29.3 checks. No serial, no Pi writes, no alignment apply."""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from pymavlink.dialects.v20 import ardupilotmega as mav

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = ROOT / "payload" / "owner"
sys.path.insert(0, str(PAYLOAD))

from stop_latch_test.diagnostics import Diagnostics, LOCAL_BENCH_ORIGIN_RAW  # noqa: E402
from stop_latch_test.ekf_source_set import (  # noqa: E402
    latest_source_sample,
    optical_aiding,
    parse_s3src,
    selected_src2,
)
from stop_latch_test.nav_boot import evaluate_nav_boot  # noqa: E402

if not hasattr(os, "O_NOFOLLOW"):
    os.O_NOFOLLOW = 0

INSTALLER = ROOT / "ugv-beta1-nav-boot-installer.py"
POSTCHECK = ROOT / "op_window_postcheck.py"
LUA = ROOT.parent / "DAY 27" / "06-operator" / "stage3_src_observer.lua"
HOLD_HEARTBEAT = ROOT / "baseline" / "hold_runner_heartbeat.py"
HOLD_29_2 = ROOT.parent / "BETA1-OWNER-MISSION-IPC-29.2" / "payload" / "owner" / "stop_latch_test" / "hold_runner.py"
DIAG_BASELINE = ROOT / "baseline" / "diagnostics.py"
DIAG_BASELINE_SHA = "adc044562fd4c7810cdbfe37171bcd82e8f08d4c336b4703ab50b901804c11db"
HOLD_HEARTBEAT_SHA = "e64eda9c06baa2d4ad249bff2005e022711ba8444a81dd288f3c25f55f0e27ca"
FC = mav.MAVLink(None, srcSystem=1, srcComponent=1)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def from_fc(message):
    parser = mav.MAVLink(None)
    return parser.parse_buffer(message.pack(FC))[0]


def decode(packet):
    return mav.MAVLink(None).parse_buffer(packet)[0]


def origin_msg(raw=LOCAL_BENCH_ORIGIN_RAW):
    return mav.MAVLink_gps_global_origin_message(*raw, 0)


def ack(command, result=mav.MAV_RESULT_ACCEPTED):
    return mav.MAVLink_command_ack_message(command, result, 0, 0, 255, 190)


def statustext(text):
    return mav.MAVLink_statustext_message(6, text.encode("ascii"))


class Reader:
    def __init__(self):
        self.now = 100.0
        self.lock = threading.RLock()
        self.heartbeat_safety_serial = 1
        self.state, self.source, self.timeout = "READING", (1, 1), 1.5
        self.messages = {}
        self.heartbeat()

    def clock(self):
        return self.now

    def heartbeat(self):
        hb = from_fc(mav.MAVLink_heartbeat_message(10, 3, 1, 4, 4, 3))
        self.messages["HEARTBEAT"] = (self.now, hb)


class SourceSetTests(unittest.TestCase):
    def test_lua_always_prefixes_s3src1(self):
        text = LUA.read_text(encoding="utf-8")
        self.assertIn('string.format("S3SRC1 %u %u"', text)
        self.assertNotIn("S3SRC2", text)

    def test_prefix_s3src1_is_not_src1_proof(self):
        parsed = parse_s3src("S3SRC1 1 1234")
        self.assertEqual(parsed["selected"], "SRC2")
        self.assertEqual(parsed["index"], 1)
        self.assertIsNone(parse_s3src("S3SRC2 1 1234"))
        self.assertFalse("S3SRC1 1 1234".startswith("S3SRC2"))

    def test_stale_src1_is_not_src2(self):
        sample = latest_source_sample([
            {"text": "S3SRC1 0 10", "at": 1.0, "age_s": 0.1},
        ])
        self.assertFalse(selected_src2(sample, now=1.1, after=1.05))

    def test_fresh_src2_after_command_is_selected(self):
        sample = latest_source_sample([
            {"text": "S3SRC1 0 10", "at": 1.0, "age_s": 0.4},
            {"text": "S3SRC1 1 20", "at": 2.0, "age_s": 0.1},
        ])
        self.assertTrue(selected_src2(sample, now=2.1, after=1.5))

    def test_ack_text_is_not_a_source_sample(self):
        self.assertIsNone(parse_s3src("SRC2_ACK_ACCEPTED_SOURCE_UNVERIFIED"))

    def test_optical_pose_without_tx_is_not_aiding(self):
        self.assertFalse(optical_aiding({
            "tx_enabled": False,
            "tx_fresh": False,
            "sent": 0,
            "pose_fresh": True,
            "marker": 24,
        }, ekf_flags=16, local_position={"north_m": 0.0}))


class NavBootEvalTests(unittest.TestCase):
    def origin(self):
        return {"latitude_deg": 45.0, "longitude_deg": 15.0, "altitude_msl_m": 0.0}

    def params(self):
        return {
            "AHRS_EKF_TYPE": {"value": 3},
            "EK3_ENABLE": {"value": 1},
            "EK3_SRC2_POSXY": {"value": 6},
            "EK3_SRC2_YAW": {"value": 6},
        }

    def test_src2_does_not_wait_for_tx_or_alignment(self):
        report = evaluate_nav_boot(
            diagnostics={
                "parameters": self.params(),
                "ekf_origin": self.origin(),
                "home_position": self.origin(),
                "statustext": [{"text": "S3SRC1 1 99", "at": 5.0, "age_s": 0.2}],
            },
            nav={"tx_enabled": False, "sent": 0, "pose_fresh": True, "marker": 24,
                 "alignment_verified": False},
            alignment={"alignment_verified": False, "reason": "RECORD_BOOT_MISMATCH"},
            boot_id="boot",
            now=5.2,
        )
        self.assertTrue(report["gates"]["src2_selected"])
        self.assertFalse(report["gates"]["optical_aiding"])
        self.assertFalse(report["gates"]["alignment_ready"])
        self.assertEqual(report["alignment"]["reason"], "RECORD_BOOT_MISMATCH")
        self.assertEqual(report["stage"], "WAIT_ALIGNMENT_COLD_BOOT")
        self.assertFalse(report["ack_is_source_proof"])
        self.assertFalse(report["s3src_prefix_is_set_proof"])
        self.assertFalse(report["optical_pose_is_aiding_proof"])
        self.assertFalse(report["motion_ready"])

    def test_boot_mismatch_never_sets_alignment_verified(self):
        report = evaluate_nav_boot(
            diagnostics={"parameters": self.params(), "ekf_origin": self.origin(),
                         "home_position": self.origin(), "statustext": []},
            nav={"alignment_verified": False, "pose_fresh": True, "marker": 24},
            alignment={"alignment_verified": False, "reason": "RECORD_BOOT_MISMATCH"},
        )
        self.assertFalse(report["alignment"]["ready"])
        self.assertTrue(report["alignment"]["cold_boot_required"])
        self.assertNotEqual(report["nav"]["alignment_verified"], True)


class DiagnosticsSrc2Tests(unittest.TestCase):
    def make(self):
        self.reader = Reader()
        self.sent = []
        encoder = mav.MAVLink(None, srcSystem=255, srcComponent=190)

        def write(fd, packet):
            self.sent.append(decode(packet))
            return len(packet)

        self.diag = Diagnostics(self.reader, encoder, write=write, navigation_readback=True)
        self.diag.queue.clear()
        return self.diag

    def step(self, dt=0.05):
        self.reader.now += dt
        self.reader.heartbeat()

    def tick(self):
        self.step()
        self.diag.tick(3)

    def observe(self, message):
        self.step(0.01)
        self.diag.observe(from_fc(message))

    def to_src2_ack_wait(self):
        self.make()
        self.diag.configure_local_ekf("src2", lambda now: True, lambda: None)
        self.tick()
        self.observe(origin_msg())
        self.assertEqual(self.diag.local_ekf_state, "SRC2_ORIGIN_CONFIRMED")
        self.tick()
        self.assertEqual(self.diag.local_ekf_state, "WAIT_SRC2_ACK")
        self.assertEqual(self.sent[-1].command, 42007)
        self.assertEqual(self.sent[-1].param1, 2)

    def test_ack_alone_does_not_confirm_src2(self):
        self.to_src2_ack_wait()
        self.observe(ack(42007))
        self.assertEqual(self.diag.local_ekf_state, "WAIT_SRC2_READBACK")
        self.assertNotEqual(self.diag.local_ekf_state, "SRC2_ACK_ACCEPTED_SOURCE_UNVERIFIED")

    def test_stale_s3src1_prefix_does_not_confirm(self):
        self.to_src2_ack_wait()
        self.observe(statustext("S3SRC1 0 111"))
        self.observe(ack(42007))
        self.tick()
        self.assertEqual(self.diag.local_ekf_state, "WAIT_SRC2_READBACK")

    def test_fresh_set_1_after_ack_confirms_src2(self):
        self.to_src2_ack_wait()
        self.observe(ack(42007))
        self.observe(statustext("S3SRC1 1 222"))
        self.tick()
        self.assertEqual(self.diag.local_ekf_state, "SRC2_SOURCE_SET_CONFIRMED")
        snap = self.diag.snapshot()
        self.assertEqual(snap["ekf_source_set"]["selected"], "SRC2")
        self.assertEqual(snap["local_ekf_setup"], "SRC2_SOURCE_SET_CONFIRMED")

    def test_timeout_without_fresh_src2_blocks(self):
        self.to_src2_ack_wait()
        self.observe(ack(42007))
        self.reader.now += 10.1
        self.reader.heartbeat()
        self.diag.tick(3)
        self.assertEqual(self.diag.local_ekf_state, "BLOCKED_SRC2_SOURCE_UNCONFIRMED")

    def test_src2_confirm_does_not_require_externalnav_tx(self):
        self.to_src2_ack_wait()
        self.observe(ack(42007))
        self.observe(statustext("S3SRC1 1 333"))
        self.tick()
        self.assertEqual(self.diag.local_ekf_state, "SRC2_SOURCE_SET_CONFIRMED")
        self.assertFalse(any(m.get_type() == "VISION_POSITION_ESTIMATE" for m in self.sent))


class PackageTests(unittest.TestCase):
    def test_postcheck_no_longer_requires_s3src2_prefix(self):
        text = POSTCHECK.read_text(encoding="utf-8")
        self.assertNotIn('startswith("S3SRC2")', text)
        self.assertIn("SRC2_SOURCE_SET_CONFIRMED", text)
        self.assertIn("WAIT_SRC2_READBACK", text)

    def test_payload_keeps_heartbeat_and_hold_locks(self):
        hold = (ROOT / "payload" / "owner" / "stop_latch_test" / "hold_runner.py").read_text(encoding="utf-8")
        self.assertIn("0 <= now - hb[0] < 1.5", hold)
        self.assertIn("current-hold-only", hold)
        self.assertIn("/api/nav-boot", hold)
        self.assertEqual(sha256(HOLD_HEARTBEAT), HOLD_HEARTBEAT_SHA)
        self.assertEqual(sha256(DIAG_BASELINE), DIAG_BASELINE_SHA)

    def test_installer_apply_rollback_temp_payload(self):
        verify = subprocess.run(
            [sys.executable, str(INSTALLER), "verify"], capture_output=True, text=True
        )
        self.assertEqual(verify.returncode, 0, verify.stderr)
        self.assertIn("VERIFY_OK", verify.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            payload = Path(tmp) / "payload" / "owner" / "stop_latch_test"
            payload.mkdir(parents=True)
            shutil.copy2(HOLD_HEARTBEAT, payload / "hold_runner.py")
            shutil.copy2(DIAG_BASELINE, payload / "diagnostics.py")
            backup = Path(tmp) / "backup"
            apply = subprocess.run(
                [sys.executable, str(INSTALLER), "apply", "--payload", str(Path(tmp) / "payload"),
                 "--backup", str(backup), "--local"],
                capture_output=True, text=True,
            )
            self.assertEqual(apply.returncode, 0, apply.stderr + apply.stdout)
            hold = (payload / "hold_runner.py").read_text(encoding="utf-8")
            diag = (payload / "diagnostics.py").read_text(encoding="utf-8")
            self.assertIn("/api/nav-boot", hold)
            self.assertIn("0 <= now - hb[0] < 1.5", hold)
            self.assertIn("WAIT_SRC2_READBACK", diag)
            self.assertTrue((payload / "ekf_source_set.py").is_file())
            self.assertTrue((payload / "nav_boot.py").is_file())
            rollback = subprocess.run(
                [sys.executable, str(INSTALLER), "rollback", "--payload", str(Path(tmp) / "payload"),
                 "--backup", str(backup)],
                capture_output=True, text=True,
            )
            self.assertEqual(rollback.returncode, 0, rollback.stderr + rollback.stdout)
            self.assertEqual(sha256(payload / "hold_runner.py"), HOLD_HEARTBEAT_SHA)
            self.assertEqual(sha256(payload / "diagnostics.py"), DIAG_BASELINE_SHA)
            self.assertFalse((payload / "ekf_source_set.py").is_file())
            self.assertFalse((payload / "nav_boot.py").is_file())

    def test_installer_patches_29_2_hold_runner_when_present(self):
        if not HOLD_29_2.is_file():
            self.skipTest("29.2 hold_runner missing")
        with tempfile.TemporaryDirectory() as tmp:
            payload = Path(tmp) / "payload" / "owner" / "stop_latch_test"
            payload.mkdir(parents=True)
            shutil.copy2(HOLD_29_2, payload / "hold_runner.py")
            shutil.copy2(DIAG_BASELINE, payload / "diagnostics.py")
            backup = Path(tmp) / "backup"
            apply = subprocess.run(
                [sys.executable, str(INSTALLER), "apply", "--payload", str(Path(tmp) / "payload"),
                 "--backup", str(backup), "--local"],
                capture_output=True, text=True,
            )
            self.assertEqual(apply.returncode, 0, apply.stderr + apply.stdout)
            hold = (payload / "hold_runner.py").read_text(encoding="utf-8")
            self.assertIn("/api/nav-boot", hold)
            self.assertIn("MOTION_OPERATIONS", hold)
            self.assertIn("0 <= now - hb[0] < 1.5", hold)


if __name__ == "__main__":
    unittest.main()
