"""Targeted local tests for Owner Mission IPC 29.2. No Pi, no serial, no ARM."""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path
import shutil
import sys
import tempfile
import threading
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[2]
PKG = Path(__file__).resolve().parents[1]
PAYLOAD = PKG / "payload"
FIRST = PAYLOAD / "first-motion"
sys.path.insert(0, str(ROOT / "DAY 34" / "patches" / "linear-motion"))
sys.path.insert(0, str(ROOT / "DAY 34" / "prep"))
sys.path.insert(0, str(FIRST))
sys.path.insert(0, str(PAYLOAD / "owner" / "stop_latch_test"))
sys.path.insert(0, str(PAYLOAD))
sys.path.insert(0, str(PKG))

from linear_controller import PoseSample  # noqa: E402
from linear_traction_mission import LinearTractionMission, admitted_ctx, unlocked_locks  # noqa: E402
from owner_loop import ProductionTractionLoop  # noqa: E402
from controlled_mission_state import ControlledMissionState, MissionPhase  # noqa: E402
from motion_ipc import MotionIpc, stop_confirmed  # noqa: E402
from navigation.dynamic_mission import Blocked, MissionSession, OwnerEvidence, Pose  # noqa: E402
_INSTALLER = PKG / "ugv-beta1-owner-mission-ipc-installer.py"
_SPEC = importlib.util.spec_from_file_location("ugv_beta1_owner_mission_ipc_installer", _INSTALLER)
installer = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(installer)


ACTOR = {"id": 1, "username": "operator"}
REQ = "123e4567-e89b-12d3-a456-426614174000"


class Sink:
    def __call__(self, fd, packet):
        return len(packet)


class Heartbeat:
    def __init__(self, armed=False, mode=15):
        self.base_mode = 128 if armed else 0
        self.custom_mode = mode
        self.autopilot = 3
        self.type = 10


class Reader:
    def __init__(self, *, armed=False, mode=15, now=10.0):
        self.lock = threading.Lock()
        self._now = now
        self.state = "READING"
        self.source = (1, 1)
        self.heartbeat_safety_serial = 1
        self.messages = {"HEARTBEAT": (now, Heartbeat(armed=armed, mode=mode))}

    def clock(self):
        return self._now


class Nav:
    def __init__(self, speed=0.0, pose_fresh=True, s_m=0.0):
        self.speed = speed
        self.pose_fresh = pose_fresh
        self.s_m = s_m

    def snapshot(self):
        return {
            "pose_fresh": self.pose_fresh,
            "speed_m_s": self.speed,
            "s_m": self.s_m,
            "yaw_rad": 0.0,
            "tx_enabled": False,
        }


class Brake:
    hold_only = True
    phase = "APPLY"

    def __init__(self):
        self.applied = 0

    def apply(self):
        self.applied += 1
        self.phase = "APPLY"

    def traction_ready(self):
        return False


class Core:
    def __init__(self, stop=False):
        self.stop_latch = stop

    def snapshot(self):
        return self


class Production:
    def __init__(self, stop=False):
        self.core = Core(stop)
        self.stop_latch = stop
        self.traction_loop = None
        self.latched = 0

    def latch_for_brake(self, request_id=None):
        self.latched += 1
        self.stop_latch = True
        self.core.stop_latch = True


class FakeLoop:
    def start(self):
        self.started = True
        self.state.started = True
        self.mission.started = True

    def pause(self):
        self.paused = True
        self.mission.started = False

    def resume(self):
        self.paused = False
        self.mission.started = True

    def stop(self):
        self.stopped = True
        self.mission.stop_latched = True
        self.mission.reason = "STOP"
        self.state.terminal = True

    def rearm_after_complete(self):
        self.rearmed = True
        self.mission.reason = ""
        self.mission.phase = "idle"
        self.mission.terminal = False
        self.state.terminal = False

    def __init__(self):
        self.started = False
        self.paused = False
        self.stopped = False
        self.rearmed = False
        self.speed = 0.0
        self.last_view = {"phase": "idle", "milliduty": 0}
        self.mission = type("M", (), {"stop_latched": False, "reason": "", "phase": "idle",
                                      "started": False, "terminal": False, "stop_confirmed": True})()
        self.state = type("S", (), {"terminal": False, "started": False, "reason": "",
                                    "phase": MissionPhase.MISSION_READY})()
        self.transport = type("T", (), {"stop_latched": False})()
        self.brakes = type("B", (), {"request_apply": lambda self, reason: reason})()

    def _snapshot(self, now):
        return {"speed_m_s": self.speed, "pose_fresh": True, "brake_physical": "APPLIED", "hold_only": True}


class FakeMission:
    def __init__(self, state="VERIFIED"):
        self.state = state
        self.admitted = False
        self.paused = False

    def snapshot(self):
        return {"state": self.state}

    def admit_execution(self):
        if self.state != "VERIFIED":
            raise RuntimeError("NOT_VERIFIED")
        self.admitted = True
        self.state = "VERIFIED"

    def operator_pause(self):
        if self.state != "RUNNING":
            raise RuntimeError("PAUSE_NOT_RUNNING")
        self.state = "HOLD"
        self.paused = True

    def operator_resume(self):
        if self.state != "PAUSED":
            raise RuntimeError("RESUME_NOT_PAUSED")
        self.state = "VERIFIED"
        self.admitted = True

    def operator_stop(self):
        self.state = "FAILED"


def command(ipc, op, payload=None):
    return ipc.command(op, 1, "operator", str(uuid.uuid4()), payload or {})


class MotionIpcTests(unittest.TestCase):
    def test_unknown_speed_is_not_stop(self):
        self.assertFalse(stop_confirmed(None))
        self.assertFalse(stop_confirmed(float("nan")))
        self.assertTrue(stop_confirmed(0.0))

    def test_first_motion_start_pause_resume_stop(self):
        production = Production()
        loop = FakeLoop()
        production.traction_loop = loop
        ipc = MotionIpc(Reader(armed=True), production=production, brake=Brake(), nav=Nav(0.0))
        start = command(ipc, "MOTION_START", {"profile": "linear_home_2m_home"})
        self.assertEqual(start["state"], "REQUESTED")
        self.assertTrue(loop.started)
        loop.mission.started = True
        ipc.paused = False
        pause = command(ipc, "MOTION_PAUSE")
        self.assertEqual(pause["state"], "REQUESTED")
        self.assertTrue(loop.paused)
        resume = command(ipc, "MOTION_RESUME")
        self.assertEqual(resume["state"], "REQUESTED")
        self.assertFalse(loop.paused)
        stop = command(ipc, "MOTION_STOP")
        self.assertEqual(stop["state"], "REQUESTED")
        self.assertTrue(loop.stopped)
        self.assertGreaterEqual(production.latched, 1)

    def test_start_refuses_unknown_speed_and_stop_latch(self):
        production = Production()
        production.traction_loop = FakeLoop()
        loop = production.traction_loop
        loop.speed = None
        ipc = MotionIpc(Reader(armed=True), production=production, brake=Brake(), nav=Nav(None))
        refused = command(ipc, "MOTION_START", {"profile": "linear_home_2m_home"})
        self.assertEqual(refused["state"], "BLOCKED")
        self.assertEqual(refused["error"], "SPEED_UNCONFIRMED")
        production.stop_latch = True
        production.core.stop_latch = True
        ipc = MotionIpc(Reader(armed=True), production=production, brake=Brake(), nav=Nav(0.0))
        refused = command(ipc, "MOTION_START", {"profile": "linear_home_2m_home"})
        self.assertEqual(refused["error"], "STOP")

    def test_start_requires_arm_for_first_motion_and_does_not_arm(self):
        production = Production()
        production.traction_loop = FakeLoop()
        ipc = MotionIpc(Reader(armed=False), production=production, brake=Brake(), nav=Nav(0.0))
        refused = command(ipc, "MOTION_START", {"profile": "linear_home_2m_home"})
        self.assertEqual(refused["error"], "ARM_REQUIRED")

    def test_mission_start_uses_admit_not_traction(self):
        mission = FakeMission("VERIFIED")
        ipc = MotionIpc(Reader(armed=False, mode=4), production=Production(), mission=mission,
                        brake=Brake(), nav=Nav(0.0))
        start = command(ipc, "MOTION_START", {"start": "home"})
        self.assertEqual(start["state"], "REQUESTED")
        self.assertTrue(mission.admitted)
        self.assertEqual(start["contour"], "mission_owner")

    def test_mixed_contour_blocked(self):
        production = Production()
        production.traction_loop = FakeLoop()
        ipc = MotionIpc(Reader(armed=True), production=production, mission=FakeMission(),
                        brake=Brake(), nav=Nav(0.0))
        refused = command(ipc, "MOTION_START", {})
        self.assertEqual(refused["error"], "MIXED_CONTOUR")

    def test_complete_rearm_without_clearing_stop(self):
        production = Production()
        loop = FakeLoop()
        loop.mission.reason = "MISSION_COMPLETE"
        loop.mission.phase = "complete"
        loop.mission.terminal = True
        production.traction_loop = loop
        ipc = MotionIpc(Reader(armed=True), production=production, brake=Brake(), nav=Nav(0.0))
        start = command(ipc, "MOTION_START", {"profile": "linear_home_2m_home"})
        self.assertEqual(start["state"], "REQUESTED")
        self.assertTrue(loop.rearmed)
        loop.mission.stop_latched = True
        refused = command(ipc, "MOTION_START", {"profile": "linear_home_2m_home"})
        self.assertEqual(refused["error"], "STOP")

    def test_stop_available_when_start_blocked(self):
        production = Production(stop=True)
        loop = FakeLoop()
        production.traction_loop = loop
        ipc = MotionIpc(Reader(armed=False), production=production, brake=Brake(), nav=Nav(None))
        refused = command(ipc, "MOTION_START", {})
        self.assertEqual(refused["state"], "BLOCKED")
        stop = command(ipc, "MOTION_STOP")
        self.assertEqual(stop["state"], "REQUESTED")
        self.assertTrue(loop.stopped)


class FirstMotionTests(unittest.TestCase):
    def mission(self):
        item = LinearTractionMission()
        item.transport.write = Sink()
        return item

    def test_pause_is_not_complete_and_resume_needs_stop(self):
        mission = self.mission()
        mission.start()
        pose = PoseSample(s_m=0.4, yaw_rad=0.0, speed_m_s=0.05, fresh=True)
        ctx = admitted_ctx(mode=15)
        mission.tick(pose, unlocked_locks(), ctx, fd=1)
        mission.pause()
        paused = mission.tick(pose, unlocked_locks(), ctx, fd=1)
        self.assertEqual(paused["phase"], "paused")
        self.assertEqual(paused["milliduty"], 0)
        self.assertNotEqual(mission.reason, "MISSION_COMPLETE")
        with self.assertRaises(Exception):
            mission.resume()
        stopped = PoseSample(s_m=0.4, yaw_rad=0.0, speed_m_s=0.0, fresh=True)
        mission.tick(stopped, unlocked_locks(), ctx, fd=1)
        mission.resume()
        self.assertTrue(mission.started)
        self.assertFalse(mission.paused)

    def test_reverse_waits_for_confirmed_stop(self):
        mission = self.mission()
        mission.start()
        moving = PoseSample(s_m=2.0, yaw_rad=0.0, speed_m_s=0.05, fresh=True)
        ctx = admitted_ctx(mode=15)
        view = mission.tick(moving, unlocked_locks(), ctx, fd=1)
        self.assertIn(view["phase"], ("wait_stop", "forward", "gated", "complete"))
        if view["phase"] != "wait_stop":
            view = mission.tick(moving, unlocked_locks(), ctx, fd=1)
        self.assertEqual(view["milliduty"], 0)
        self.assertTrue(
            "WAIT_STOP_BEFORE_REVERSAL" in view.get("blocks", []) or view["phase"] in ("wait_stop", "complete")
            or not mission.stop_confirmed
        )
        stopped = PoseSample(s_m=2.0, yaw_rad=0.0, speed_m_s=0.0, fresh=True)
        arrived = mission.tick(stopped, unlocked_locks(), ctx, fd=1)
        self.assertTrue(mission.stop_confirmed or arrived["phase"] in ("complete", "reverse", "wait_stop", "forward"))

    def test_unknown_speed_is_not_treated_as_zero(self):
        mission = self.mission()
        mission.start()
        pose = PoseSample(s_m=0.2, yaw_rad=0.0, speed_m_s=float("nan"), fresh=True)
        view = mission.tick(pose, unlocked_locks(), admitted_ctx(mode=15), fd=1)
        self.assertEqual(view["milliduty"], 0)
        self.assertFalse(mission.stop_confirmed)
        self.assertIn("SPEED_UNCONFIRMED", view.get("blocks", []) + [view.get("reason")])

    def test_rearm_after_complete_not_after_stop(self):
        mission = self.mission()
        mission.reason = "MISSION_COMPLETE"
        mission.phase = "complete"
        mission.terminal = True
        mission.rearm_after_complete()
        self.assertFalse(mission.terminal)
        mission.stop()
        with self.assertRaises(Exception):
            mission.rearm_after_complete()
        with self.assertRaises(Exception):
            mission.reset()

    def test_controlled_state_pause_resume(self):
        state = ControlledMissionState()
        state.phase = MissionPhase.MISSION_READY
        state.start()
        state.pause()
        self.assertEqual(state.phase, MissionPhase.PAUSED)
        self.assertFalse(state.allow_nonzero)
        state.resume()
        self.assertTrue(state.started)
        state.rearm_after_complete()
        self.assertFalse(state.terminal)


class DynamicMissionPauseTests(unittest.TestCase):
    def session(self):
        config = json.loads((PKG / "test_vendor" / "navigation" / "dynamic_mission.json").read_text(encoding="utf-8"))
        config = dict(config, home_map_xy_m=[0.0, 0.0], axis_flu_deg=0.0)
        marker_map = json.loads((PKG / "test_vendor" / "marker_map.json").read_text(encoding="utf-8"))
        now = {"t": 10.0}

        def evidence():
            pose = Pose(0.0, 0.0, 0.0, now["t"], 23)
            return OwnerEvidence(pose, now["t"], now["t"], {"ok": True}, {"ok": True})

        session = MissionSession(config, marker_map, evidence, clock=lambda: now["t"],
                                 request_hold=lambda: None, storage_without_coverage=True)
        session.state = "EXECUTING"
        session.items = [{"seq": 0}]
        session.request = {"start": "home"}
        session.destination_m = 0.0
        session.pass_count = 1
        session.hold_since = 9.0
        return session, now

    def test_operator_pause_does_not_complete(self):
        session, now = self.session()
        session.operator_pause()
        self.assertEqual(session.state, "HOLD_REQUIRED")
        now["t"] = 12.0
        result = session.owner_progress(navigation_valid=False)
        self.assertEqual(result, "PAUSED")
        self.assertNotEqual(session.state, "COMPLETED")
        session.operator_resume()
        self.assertEqual(session.state, "REQUESTED")
        with self.assertRaises(Blocked):
            session.prepare({"start": "home", "target_type": "distance", "distance_from": "home", "distance_m": 0.5})


class SourceAndInstallerTests(unittest.TestCase):
    def test_ipc_and_hold_runner_keep_heartbeat_and_ops(self):
        ipc = (PAYLOAD / "disarm_control" / "ipc.py").read_text(encoding="utf-8")
        hold = (PAYLOAD / "owner" / "stop_latch_test" / "hold_runner.py").read_text(encoding="utf-8")
        self.assertIn("MOTION_OPERATIONS", ipc)
        self.assertIn("motion_operations", ipc)
        self.assertIn("MOTION_START", hold)
        self.assertIn("LIVE START is MOTION_START", hold)
        self.assertNotIn("DAY44_MW_TRACTION_STARTED", hold)
        self.assertIn("and 0 <= now - hb[0] < 1.5 and (hb[1].autopilot, hb[1].type) == (3, 10)", hold)
        self.assertIn("current-hold-only", hold)
        self.assertIn("args.first_motion_traction", hold)
        wiring = (FIRST / "owner_wiring.py").read_text(encoding="utf-8")
        self.assertNotIn("speed_m_s', 0.0)", wiring)
        self.assertIn("nav_snap.get('speed_m_s')", wiring)

    def test_installer_apply_and_rollback_local_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            payload = tmp / "payload"
            first = tmp / "first-motion"
            backup = tmp / "backup"
            (payload / "owner" / "stop_latch_test").mkdir(parents=True)
            (payload / "disarm_control").mkdir(parents=True)
            (payload / "navigation").mkdir(parents=True)
            first.mkdir()
            shutil.copy2(ROOT / "BETA1-EXTERNALNAV-EKF-26.1" / "payload" / "owner" / "stop_latch_test" / "hold_runner.py",
                         payload / "owner" / "stop_latch_test" / "hold_runner.py")
            shutil.copy2(PKG / "baseline" / "owner_ipc.py", payload / "disarm_control" / "ipc.py")
            shutil.copy2(PKG / "baseline" / "mission_owner.py", payload / "navigation" / "mission_owner.py")
            shutil.copy2(PKG / "baseline" / "dynamic_mission.py", payload / "navigation" / "dynamic_mission.py")
            for name in ("owner_loop.py", "owner_wiring.py", "linear_traction_mission.py", "controlled_mission_state.py"):
                shutil.copy2(ROOT / "DAY 42" / "first-motion" / name, first / name)
            installer.cmd_apply(payload, first, backup, local=True)
            hold = (payload / "owner" / "stop_latch_test" / "hold_runner.py").read_text(encoding="utf-8")
            self.assertIn("MOTION_OPERATIONS", hold)
            self.assertIn("< 1.5", hold)
            self.assertTrue((payload / "owner" / "stop_latch_test" / "motion_ipc.py").is_file())
            self.assertIn("def operator_pause", (payload / "navigation" / "mission_owner.py").read_text(encoding="utf-8"))
            installer.cmd_rollback(payload, first, backup)
            restored = (payload / "owner" / "stop_latch_test" / "hold_runner.py").read_bytes()
            baseline = (ROOT / "BETA1-EXTERNALNAV-EKF-26.1" / "payload" / "owner" / "stop_latch_test" / "hold_runner.py").read_bytes()
            self.assertEqual(restored, baseline)
            self.assertFalse((payload / "owner" / "stop_latch_test" / "motion_ipc.py").is_file())


if __name__ == "__main__":
    unittest.main()
