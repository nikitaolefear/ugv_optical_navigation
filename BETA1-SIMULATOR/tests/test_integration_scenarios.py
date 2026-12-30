"""Integration scenarios against CODEX LOCAL Backend. DEMO only."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
BACKEND_ROOT = Path(os.environ.get(
    "BETA1_BACKEND_ROOT",
    str(HERE.parent / "deploy_snapshot_20261116/hmi/web_hmi"),
))
PYTHON = os.environ.get(
    "BETA1_PYTHON",
    sys.executable,
)
if not Path(PYTHON).is_file():
    PYTHON = sys.executable

TOKENS = {
    "operator": "operator-token-demo-01",
    "engineer": "engineer-token-demo-01",
    "simulator": "simulator-token-demo1",
}


def free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


class Api:
    def __init__(self, base, token):
        self.base = base
        self.token = token

    def call(self, path, method="GET", body=None, raw=False):
        data = None if body is None else json.dumps(body).encode()
        headers = {"Authorization": "Bearer " + self.token}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=3) as resp:
                payload = resp.read()
                if raw:
                    return payload, resp.status, resp.headers.get("Content-Type")
                if not payload:
                    return {}, resp.status
                ctype = resp.headers.get("Content-Type", "")
                if "json" in ctype:
                    return json.loads(payload.decode()), resp.status
                return payload, resp.status
        except urllib.error.HTTPError as exc:
            payload = exc.read()
            try:
                return json.loads(payload.decode()), exc.code
            except Exception:
                return {"error": payload.decode(errors="replace")}, exc.code


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (BACKEND_ROOT / "beta1").is_dir():
            raise unittest.SkipTest("CODEX LOCAL Backend tree is missing")
        cls.port = free_port()
        cls.ui_port = free_port()
        cls.tmp = tempfile.TemporaryDirectory()
        env = os.environ.copy()
        env.update({
            "BETA_OPERATOR": TOKENS["operator"],
            "BETA_ENGINEER": TOKENS["engineer"],
            "BETA_SIMULATOR": TOKENS["simulator"],
            "BETA1_BACKEND_ROOT": str(BACKEND_ROOT),
            "BETA1_PROFILE": str(HERE / "profile_corridor_25m.json"),
            "BETA1_DATA": str(Path(cls.tmp.name) / "data"),
            "BETA1_BIND": "127.0.0.1",
            "BETA1_BACKEND_PORT": str(cls.port),
            "BETA1_UI_PORT": str(cls.ui_port),
            "BETA1_BACKEND_URL": f"http://127.0.0.1:{cls.port}",
            "PYTHONPATH": str(HERE) + os.pathsep + str(BACKEND_ROOT),
        })
        cls.env = env
        cls.backend = subprocess.Popen(
            [PYTHON, str(HERE / "beta1_simulator" / "backend_boot.py")],
            cwd=str(HERE), env=env,
        )
        cls.owner = subprocess.Popen(
            [PYTHON, str(HERE / "run_owner_ui.py")],
            cwd=str(HERE), env=env,
        )
        cls.op = Api(f"http://127.0.0.1:{cls.port}", TOKENS["operator"])
        cls.eng = Api(f"http://127.0.0.1:{cls.port}", TOKENS["engineer"])
        deadline = time.time() + 15
        last = None
        while time.time() < deadline:
            try:
                state, status = cls.op.call("/api/beta1/state")
                if status == 200 and state.get("fresh"):
                    return
                last = (status, state)
            except Exception as exc:  # noqa: BLE001
                last = exc
            time.sleep(0.1)
        raise RuntimeError(f"stack did not become fresh: {last}")

    @classmethod
    def tearDownClass(cls):
        for proc in (getattr(cls, "owner", None), getattr(cls, "backend", None)):
            if proc and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
        try:
            cls.tmp.cleanup()
        except OSError:
            pass

    def wait_state(self, pred, timeout=20):
        deadline = time.time() + timeout
        last = None
        while time.time() < deadline:
            state, status = self.op.call("/api/beta1/state")
            last = state
            if status == 200 and pred(state):
                return state
            time.sleep(0.05)
        self.fail(f"timeout waiting state: {last}")

    def cmd(self, action):
        payload, status = self.op.call("/api/beta1/commands", "POST", {"action": action})
        return payload, status

    def plan(self, mission):
        payload, status = self.op.call("/api/beta1/plan", "POST", mission)
        self.assertEqual(status, 200, payload)
        return payload

    def arm_ready(self):
        """ARM only when needed. DISARM resets Backend phase to IDLE, so plan after ARM."""
        state, _ = self.op.call("/api/beta1/state")
        if state.get("armed") and not state.get("stop"):
            return state
        if state.get("armed"):
            self.cmd("DISARM")
            self.wait_state(lambda s: s.get("armed") is False and not s.get("pending"), timeout=8)
        payload, status = self.cmd("ARM")
        if status != 202:
            self.cmd("DISARM")
            self.wait_state(lambda s: s.get("armed") is False and not s.get("pending"), timeout=8)
            payload, status = self.cmd("ARM")
        self.assertEqual(status, 202, payload)
        return self.wait_state(lambda s: s.get("armed") is True and not s.get("pending"), timeout=8)

    def prepare(self, mission):
        state, _ = self.op.call("/api/beta1/state")
        if state.get("phase") in ("RUNNING", "PAUSED", "STOPPING", "READY"):
            if state.get("phase") in ("RUNNING", "PAUSED", "STOPPING"):
                self.cmd("CANCEL")
                self.wait_state(lambda s: s.get("phase") in ("CANCELLED", "STOPPED", "IDLE", "COMPLETE") and not s.get("pending"), timeout=8)
        self.arm_ready()
        return self.plan(mission)

    def run_until(self, pred, timeout=80):
        payload, status = self.cmd("START")
        self.assertEqual(status, 202, payload)
        return self.wait_state(pred, timeout=timeout)

    def test_01_home_to_m4(self):
        self.prepare({"name": "HOME-M4", "map_id": "ugv1-demo-corridor-25m", "type": "GO_TO_MARKER", "marker_id": 4})
        state = self.run_until(lambda s: s.get("phase") == "COMPLETE" and not s.get("pending"))
        self.assertAlmostEqual(state["telemetry"]["position_m"], 10.0, delta=0.08)

    def test_02_m4_to_m2(self):
        self.prepare({"name": "M4-M2", "map_id": "ugv1-demo-corridor-25m", "type": "GO_TO_MARKER", "marker_id": 2})
        state = self.run_until(lambda s: s.get("phase") == "COMPLETE" and not s.get("pending"))
        self.assertAlmostEqual(state["telemetry"]["position_m"], 5.0, delta=0.08)

    def test_03_m2_to_12_7(self):
        self.prepare({"name": "to-12.7", "map_id": "ugv1-demo-corridor-25m", "type": "GO_TO_DISTANCE", "m": 12.7})
        state = self.run_until(lambda s: s.get("phase") == "COMPLETE" and not s.get("pending"))
        self.assertAlmostEqual(state["telemetry"]["position_m"], 12.7, delta=0.08)

    def test_04_127_to_home(self):
        self.prepare({"name": "HOME", "map_id": "ugv1-demo-corridor-25m", "type": "RETURN_HOME"})
        state = self.run_until(lambda s: s.get("phase") == "COMPLETE" and not s.get("pending"))
        self.assertAlmostEqual(state["telemetry"]["position_m"], 0.0, delta=0.08)

    def test_05_pause_resume(self):
        self.prepare({"name": "HOME-M4b", "map_id": "ugv1-demo-corridor-25m", "type": "GO_TO_MARKER", "marker_id": 4})
        payload, status = self.cmd("START")
        self.assertEqual(status, 202, payload)
        moving = self.wait_state(lambda s: s.get("phase") == "RUNNING" and abs(s["telemetry"]["speed_mps"] or 0) > 0.05, timeout=10)
        self.assertEqual(self.cmd("PAUSE")[1], 202)
        paused = self.wait_state(lambda s: s.get("phase") == "PAUSED" and not s.get("pending"), timeout=8)
        hold_pos = paused["telemetry"]["position_m"]
        time.sleep(0.4)
        still, _ = self.op.call("/api/beta1/state")
        self.assertAlmostEqual(still["telemetry"]["position_m"], hold_pos, delta=0.03)
        self.assertEqual(self.cmd("RESUME")[1], 202)
        done = self.wait_state(lambda s: s.get("phase") == "COMPLETE" and not s.get("pending"), timeout=40)
        self.assertAlmostEqual(done["telemetry"]["position_m"], 10.0, delta=0.08)
        self.assertGreater(moving["telemetry"]["position_m"], 0)

    def test_06_cancel(self):
        self.prepare({"name": "to-m2", "map_id": "ugv1-demo-corridor-25m", "type": "GO_TO_MARKER", "marker_id": 2})
        self.assertEqual(self.cmd("START")[1], 202)
        self.wait_state(lambda s: s.get("phase") == "RUNNING", timeout=8)
        self.assertEqual(self.cmd("CANCEL")[1], 202)
        state = self.wait_state(lambda s: s.get("phase") == "CANCELLED" and not s.get("pending"), timeout=8)
        self.assertEqual(state["phase"], "CANCELLED")

    def test_07_stop_no_autoresume(self):
        state, _ = self.op.call("/api/beta1/state")
        pos = (state.get("telemetry") or {}).get("position_m") or 0
        target = 20.0 if pos < 12 else 2.0
        self.prepare({"name": "stop-leg", "map_id": "ugv1-demo-corridor-25m", "type": "GO_TO_DISTANCE", "m": target})
        self.assertEqual(self.cmd("START")[1], 202)
        self.wait_state(lambda s: s.get("phase") == "RUNNING" and abs(s["telemetry"]["speed_mps"] or 0) > 0.05, timeout=10)
        self.assertEqual(self.cmd("STOP")[1], 202)
        stopped = self.wait_state(lambda s: s.get("stop") is True and s.get("phase") == "STOPPED", timeout=8)
        pos = stopped["telemetry"]["position_m"]
        time.sleep(0.6)
        later, _ = self.op.call("/api/beta1/state")
        self.assertTrue(later["stop"])
        self.assertAlmostEqual(later["telemetry"]["position_m"], pos, delta=0.03)
        payload, status = self.cmd("START")
        self.assertEqual(status, 409)

    def test_08_service_no_traction_and_brakes(self):
        state, _ = self.op.call("/api/beta1/state")
        if state.get("service"):
            self.cmd("SERVICE_OFF")
            self.wait_state(lambda s: s.get("service") is False and not s.get("pending"), timeout=8)
        self.cmd("STOP")
        self.wait_state(lambda s: s.get("stop") is True and s.get("phase") == "STOPPED" and not s.get("pending"), timeout=8)
        self.cmd("DISARM")
        self.wait_state(lambda s: s.get("armed") is False and s.get("stop") is True and not s.get("pending"), timeout=8)
        payload, status = self.cmd("SERVICE_ON")
        self.assertEqual(status, 409, payload)
        self.assertEqual(payload.get("error", {}).get("code"), "stop_latched")
        payload, status = self.cmd("RESET")
        self.assertEqual(status, 202, payload)
        reset_state = self.wait_state(lambda s: s.get("armed") is False and s.get("stop") is False and not s.get("pending"), timeout=8)
        self.assertEqual(reset_state.get("confirmed_brake"), "APPLY")
        self.assertFalse(reset_state.get("service"))
        self.assertFalse(reset_state.get("traction_allowed"))
        payload, status = self.cmd("SERVICE_ON")
        self.assertEqual(status, 202, payload)
        try:
            self.wait_state(lambda s: s.get("service") is True and not s.get("pending"), timeout=8)
            start_payload, start_status = self.cmd("START")
            self.assertEqual(start_status, 409)
            pos, _ = self.op.call("/api/beta1/state")
            before = pos["telemetry"]["position_m"]
            time.sleep(0.4)
            after, _ = self.op.call("/api/beta1/state")
            self.assertAlmostEqual(after["telemetry"]["position_m"], before, delta=0.01)
            self.assertEqual(self.cmd("APPLY")[1], 202)
            self.wait_state(lambda s: s.get("confirmed_brake") == "APPLY" and not s.get("pending"), timeout=8)
            self.assertEqual(self.cmd("RELEASE")[1], 202)
            self.wait_state(lambda s: s.get("confirmed_brake") == "RELEASE" and not s.get("pending"), timeout=8)
        finally:
            state, _ = self.op.call("/api/beta1/state")
            if state.get("service"):
                self.cmd("SERVICE_OFF")
                self.wait_state(lambda s: s.get("service") is False and not s.get("pending"), timeout=8)

    def test_09_logs_and_export(self):
        op_logs, status = self.op.call("/api/beta1/logs/operator")
        self.assertEqual(status, 200)
        self.assertIsInstance(op_logs, list)
        self.assertTrue(any(row.get("category") == "command" for row in op_logs))
        eng_logs, status = self.eng.call("/api/beta1/logs/engineering")
        self.assertEqual(status, 200)
        self.assertTrue(any(row.get("category") == "frame" for row in eng_logs))
        blob, status, ctype = self.eng.call("/api/beta1/logs/engineering?format=zip", raw=True)
        self.assertEqual(status, 200)
        self.assertIn("zip", ctype)
        self.assertGreater(len(blob), 40)
        denied, status = self.op.call("/api/beta1/logs/engineering")
        self.assertEqual(status, 403)

    def test_10_faults(self):
        ui = f"http://127.0.0.1:{self.ui_port}"
        def fault(name, enabled=True):
            data = json.dumps({"name": name, "enabled": enabled}).encode()
            req = urllib.request.Request(ui + "/demo/fault", data=data, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=2) as resp:
                return json.load(resp)
        # restore a movable state
        self.prepare({"name": "to-m2b", "map_id": "ugv1-demo-corridor-25m", "type": "GO_TO_MARKER", "marker_id": 2})
        fault("lost_position", True)
        time.sleep(0.3)
        state, _ = self.op.call("/api/beta1/state")
        self.assertTrue(state.get("stop") or state["telemetry"].get("localized") is False)
        fault("clear", True)
        req = urllib.request.Request(ui + "/demo/fault", data=json.dumps({"name": "clear"}).encode(), headers={"Content-Type": "application/json"}, method="POST")
        urllib.request.urlopen(req, timeout=2).read()
        self.wait_state(lambda s: s.get("fresh") and s["telemetry"].get("localized") is True
                        and s["telemetry"].get("position_m") is not None, timeout=8)

    def assert_demo_hold(self, state, target=None):
        self.assertEqual(state["transport"], "DEMO")
        self.assertTrue(state["fresh"])
        self.assertFalse(state["traction_allowed"])
        self.assertEqual(state["velocity_mps"], 0)
        self.assertIsNone(state["pending"])
        self.assertTrue(state["telemetry"]["stopped"])
        self.assertEqual(state["telemetry"]["speed_mps"], 0)
        self.assertEqual(state["confirmed_brake"], "APPLY")
        self.assertFalse(state["deployment"]["live_confirmed"])
        if target is not None:
            tolerance = state["plan"]["mission"]["params"]["tolerance_m"]
            self.assertAlmostEqual(state["telemetry"]["position_m"], target, delta=tolerance)

    def test_11_repeated_round_trips(self):
        """Three separate DEMO round trips. Every leg requires its own START."""
        state, status = self.op.call("/api/beta1/state")
        self.assertEqual(status, 200)
        self.assertEqual(state["transport"], "DEMO")
        self.assertFalse(state["deployment"]["live_confirmed"])
        # Make independent of previous tests, including a cancelled mission.
        if abs(state["telemetry"]["position_m"]) > 0.05:
            self.prepare({"name": "cycle-setup-home", "map_id": "ugv1-demo-corridor-25m", "type": "RETURN_HOME"})
            self.assert_demo_hold(self.run_until(lambda s: s["phase"] == "COMPLETE" and not s["pending"]), 0)
        for cycle in range(1, 4):
            for target, direction, mission in (
                (2.5, "FORWARD", {"type": "GO_TO_MARKER", "marker_id": 1}),
                (0.0, "BACKWARD", {"type": "RETURN_HOME"}),
            ):
                with self.subTest(cycle=cycle, direction=direction):
                    plan = self.prepare(dict(mission, name=f"cycle-{cycle}-{direction}",
                                             map_id="ugv1-demo-corridor-25m"))
                    self.assertEqual(plan["direction"], direction)
                    ready, status = self.op.call("/api/beta1/state")
                    self.assertEqual(status, 200)
                    self.assertEqual(ready["phase"], "READY")
                    self.assert_demo_hold(ready)
                    ready_pos = ready["telemetry"]["position_m"]
                    time.sleep(0.3)
                    waiting, _ = self.op.call("/api/beta1/state")
                    self.assertEqual(waiting["phase"], "READY")
                    self.assert_demo_hold(waiting)
                    self.assertEqual(waiting["telemetry"]["position_m"], ready_pos)
                    self.assertEqual(self.cmd("START")[1], 202)
                    sign = 1 if direction == "FORWARD" else -1
                    self.wait_state(lambda s: s["phase"] == "RUNNING"
                                    and sign * s["telemetry"]["speed_mps"] > 0.01, timeout=10)
                    done = self.wait_state(lambda s: s["phase"] == "COMPLETE" and not s["pending"], timeout=35)
                    self.assert_demo_hold(done, target)
                    print(f"CYCLE {cycle} {direction}: target={target:.3f} "
                          f"actual={done['telemetry']['position_m']:.3f} "
                          f"error={abs(done['telemetry']['position_m']-target):.3f} m", flush=True)
                    time.sleep(0.3)
                    parked, _ = self.op.call("/api/beta1/state")
                    self.assertEqual(parked["phase"], "COMPLETE")
                    self.assert_demo_hold(parked, target)
        self.assertEqual(self.cmd("DISARM")[1], 202)
        idle = self.wait_state(lambda s: s["phase"] == "IDLE" and s["armed"] is False
                               and not s["pending"])
        self.assert_demo_hold(idle)

    def test_tablet_ten_simulated_missions(self):
        """Ten independently admitted out-and-back missions on one DEMO stack."""
        state, status = self.op.call("/api/beta1/state")
        self.assertEqual(status, 200)
        self.assertEqual(state["transport"], "DEMO")
        self.assertFalse(state["deployment"]["live_confirmed"])
        self.assert_demo_hold(state)
        self.assertAlmostEqual(state["telemetry"]["position_m"], 0, delta=0.05)
        for number in range(1, 11):
            with self.subTest(mission=number):
                self.arm_ready()
                plan, status = self.op.call("/api/beta1/cycle/plan", "POST", {
                    "map_id": "ugv1-demo-corridor-25m", "target_m": 2.0, "repeats": 1,
                })
                self.assertEqual(status, 200, plan)
                self.assertEqual(plan["cycle"]["status"], "READY")
                self.assertEqual(self.cmd("START")[1], 202)
                done = self.wait_state(lambda s: (s.get("cycle") or {}).get("status") == "COMPLETE"
                                       and not s["pending"], timeout=45)
                self.assertEqual(done["cycle"]["completed"], 1)
                self.assert_demo_hold(done, 0)
                self.assertIsNone(self.backend.poll())
                self.assertIsNone(self.owner.poll())
                self.assertEqual(self.cmd("DISARM")[1], 202)
                idle = self.wait_state(lambda s: s["armed"] is False and not s["pending"])
                self.assert_demo_hold(idle)
                print(f"SIM MISSION {number}/10 COMPLETE: HOME, DISARMED, BRAKE APPLY", flush=True)

    def test_12_cycle_stop_no_automatic_restart(self):
        state, status = self.op.call("/api/beta1/state")
        self.assertEqual(status, 200)
        self.assertEqual(state["transport"], "DEMO")
        target = 2.5 if state["telemetry"]["position_m"] < 1.25 else 0
        self.prepare({"name": "cycle-stop", "map_id": "ugv1-demo-corridor-25m",
                      "type": "GO_TO_DISTANCE", "m": target})
        self.assertEqual(self.cmd("START")[1], 202)
        self.wait_state(lambda s: s["phase"] == "RUNNING" and
                        abs(s["telemetry"]["speed_mps"]) > 0.05, timeout=10)
        self.assertEqual(self.cmd("STOP")[1], 202)
        stopped = self.wait_state(lambda s: s["phase"] == "STOPPED" and s["stop"]
                                  and not s["pending"], timeout=8)
        self.assert_demo_hold(stopped)
        pos = stopped["telemetry"]["position_m"]
        for action in ("START", "RESUME"):
            self.assertEqual(self.cmd(action)[1], 409)
        for _ in range(5):
            time.sleep(0.2)
            held, _ = self.op.call("/api/beta1/state")
            self.assertTrue(held["stop"])
            self.assertEqual(held["phase"], "STOPPED")
            self.assert_demo_hold(held)
            self.assertEqual(held["telemetry"]["position_m"], pos)
        self.assertEqual(self.cmd("DISARM")[1], 202)
        final = self.wait_state(lambda s: s["phase"] == "IDLE" and s["armed"] is False
                                and not s["pending"])
        self.assert_demo_hold(final)
        self.assertTrue(final["stop"])
        print(f"STOP: position={pos:.3f} m; START/RESUME=409; DISARMED, APPLY, latched", flush=True)

    def test_13_automatic_demo_round_trips(self):
        state, _ = self.op.call("/api/beta1/state")
        self.assertTrue(state["cycle_supported"])
        self.assertEqual(state["transport"], "DEMO")
        self.arm_ready()
        state, _ = self.op.call("/api/beta1/state")
        if abs(state["telemetry"]["position_m"]) > 0.05:
            self.prepare({"name": "automatic-setup-home", "map_id": "ugv1-demo-corridor-25m", "type": "RETURN_HOME"})
            self.assert_demo_hold(self.run_until(lambda s: s["phase"] == "COMPLETE" and not s["pending"]), 0)
        data, status = self.op.call("/api/beta1/cycle/plan", "POST",
            {"map_id": "ugv1-demo-corridor-25m", "target_m": 2.5, "repeats": 2})
        self.assertEqual(status, 200, data)
        self.assertEqual(data["cycle"]["status"], "READY")
        self.assertEqual(self.cmd("START")[1], 202)
        done = self.wait_state(lambda s: s.get("cycle", {}).get("status") == "COMPLETE"
                               and not s["pending"], timeout=75)
        self.assertEqual(done["cycle"]["completed"], 2)
        self.assert_demo_hold(done, 0)
        print(f"AUTO CYCLE: 2/2, final={done['telemetry']['position_m']:.3f} m, one explicit START", flush=True)
        self.assertEqual(self.cmd("START")[1], 409)
        data, status = self.op.call("/api/beta1/cycle/plan", "POST",
            {"map_id": "ugv1-demo-corridor-25m", "target_m": 2.5, "repeats": 2})
        self.assertEqual(status, 200, data)
        self.assertEqual(self.cmd("START")[1], 202)
        self.wait_state(lambda s: s["phase"] == "RUNNING" and abs(s["telemetry"]["speed_mps"]) > 0.05)
        self.assertEqual(self.cmd("STOP")[1], 202)
        halted = self.wait_state(lambda s: s["stop"] and not s["pending"])
        self.assertEqual(halted["cycle"]["status"], "STOPPED")
        self.assert_demo_hold(halted)
        self.assertEqual(self.cmd("START")[1], 409)
        self.assertEqual(self.cmd("RESUME")[1], 409)
        time.sleep(1)
        later, _ = self.op.call("/api/beta1/state")
        self.assertEqual(later["telemetry"]["position_m"], halted["telemetry"]["position_m"])
        self.assertEqual(self.cmd("DISARM")[1], 202)
        final = self.wait_state(lambda s: s["armed"] is False and not s["pending"])
        self.assert_demo_hold(final)
        print("AUTO STOP: STOPPED, START/RESUME 409, final DISARMED", flush=True)

    @unittest.skipUnless(os.environ.get("BETA1_RUN_ENDURANCE") == "1", "opt-in DEMO endurance test")
    def test_14_endurance_twenty_cycles(self):
        """Real-time loopback, 20 round trips, exactly one operator START."""
        import sqlite3
        import statistics
        from contextlib import closing

        state, status = self.op.call("/api/beta1/state")
        self.assertEqual(status, 200)
        self.assertEqual(state["transport"], "DEMO")
        self.assertTrue(state["cycle_supported"])
        self.assertFalse(state["deployment"]["live_confirmed"])
        # Run independently on a new stack, not on an earlier scenario's state.
        self.assertEqual(state["stats"]["missions"], 0)
        self.assertAlmostEqual(state["telemetry"]["position_m"], 0.0, delta=0.05)
        self.arm_ready()
        data, code = self.op.call("/api/beta1/cycle/plan", "POST",
            {"map_id": "ugv1-demo-corridor-25m", "target_m": 2.5, "repeats": 20})
        self.assertEqual(code, 200, data)
        tolerance = data["cycle"]["params"]["tolerance_m"]
        started = time.monotonic()
        self.assertEqual(self.cmd("START")[1], 202)
        completed = 0
        db = Path(self.tmp.name) / "data" / "events.sqlite"

        def print_diagnostics():
            # Preserve sanitized failure evidence before TemporaryDirectory cleanup.
            with closing(sqlite3.connect(db)) as con:
                rows = [json.loads(row[0]) for row in con.execute("SELECT body FROM events ORDER BY n")]
            reasons = [row["details"].get("reason") for row in rows if row["category"] == "stop"]
            results = [row["details"].get("result") for row in rows if row["category"] == "mission"]
            rejects = [row["details"].get("code") for row in rows
                       if row["category"] == "rejected"]
            print(f"ENDURANCE DIAGNOSTICS stop_reasons={reasons} "
                  f"mission_results={results} rejected_codes={rejects}", flush=True)

        self.addCleanup(print_diagnostics)
        while time.monotonic() - started < 420:
            state, code = self.op.call("/api/beta1/state")
            self.assertEqual(code, 200)
            self.assertEqual(state["transport"], "DEMO")
            self.assertFalse(state["deployment"]["live_confirmed"])
            cycle = state["cycle"]
            if state["stop"] or cycle["status"] == "STOPPED":
                print(f"ENDURANCE ABORT completed={cycle['completed']} reason={cycle.get('reason')} "
                      f"phase={state['phase']} fresh={state['fresh']} "
                      f"traction={state['traction_allowed']} pending={(state['pending'] or {}).get('action')}",
                      flush=True)
                halted = self.wait_state(lambda s: s["stop"] and s["fresh"] and not s["pending"], timeout=12)
                self.assert_demo_hold(halted)
                self.assertEqual(self.cmd("START")[1], 409)
                self.assertEqual(self.cmd("RESUME")[1], 409)
                self.assertEqual(self.cmd("DISARM")[1], 202)
                idle = self.wait_state(lambda s: s["armed"] is False and not s["pending"])
                self.assert_demo_hold(idle)
                self.assertTrue(idle["stop"])
                self.fail(f"DEMO endurance stopped after {cycle['completed']} cycles: {cycle.get('reason')}; hold and DISARM confirmed")
            self.assertTrue(state["fresh"])
            self.assertFalse(state["stop"])
            self.assertEqual(state["log"]["lost"], 0)
            self.assertIn(cycle["status"], ("RUNNING", "COMPLETE"))
            self.assertGreaterEqual(cycle["completed"], completed)
            if cycle["completed"] > completed:
                completed = cycle["completed"]
                print(f"ENDURANCE {completed}/20 elapsed={time.monotonic()-started:.2f}s", flush=True)
            if cycle["status"] == "COMPLETE" and not state["pending"]:
                break
            time.sleep(0.15)
        else:
            self.fail("endurance timeout")
        elapsed = time.monotonic() - started
        self.assertEqual(completed, 20)
        self.assert_demo_hold(state, 0)
        self.assertEqual(self.cmd("START")[1], 409)
        self.assertEqual(self.cmd("DISARM")[1], 202)
        final = self.wait_state(lambda s: s["armed"] is False and not s["pending"])
        self.assert_demo_hold(final)
        self.assertEqual(final["log"]["lost"], 0)
        self.assertEqual(final["log"]["rotated"], 0)
        self.assertEqual(final["cycle"]["completed"], 20)
        self.assertEqual(final["cycle"]["status"], "COMPLETE")
        # Verify acknowledgements and measured endpoint frames from the actual
        # temporary Backend journal, not from a computed trajectory.
        db = Path(self.tmp.name) / "data" / "events.sqlite"
        deadline = time.monotonic() + 5
        while True:
            with closing(sqlite3.connect(db)) as con:
                events = [json.loads(row[0]) for row in con.execute("SELECT body FROM events ORDER BY n")]
            if any(x["category"] == "ack" and x["details"].get("action") == "DISARM" for x in events):
                break
            self.assertLess(time.monotonic(), deadline, "journal flush timeout")
            time.sleep(0.05)
        commands = [x for x in events if x["category"] == "command" and
                    x["details"].get("action") in ("START", "COMPLETE")]
        acks = [x for x in events if x["category"] == "ack" and
                x["details"].get("action") in ("START", "COMPLETE")]
        self.assertEqual(len(commands), 80)
        self.assertEqual(len(acks), 80)
        self.assertEqual([x["details"]["id"] for x in commands], [x["details"]["id"] for x in acks])
        self.assertEqual(len({x["details"]["id"] for x in commands}), 80)
        self.assertTrue(all(x["details"]["ok"] is True for x in acks))
        starts = [x for x in commands if x["details"]["action"] == "START"]
        self.assertEqual([x["actor"] for x in starts], ["operator"] + ["demo_cycle"] * 39)
        self.assertFalse(any(x["category"] == "stop" for x in events))
        missions = [x["details"] for x in events if x["category"] == "mission"]
        self.assertEqual(len(missions), 40)
        self.assertTrue(all(x["result"] == "COMPLETE" for x in missions))
        end_acks = [x["details"] for x in acks if x["details"]["action"] == "COMPLETE"]
        frame_by_ack = {}
        for event in events:
            if event["category"] == "frame":
                frame = event["details"]["frame"]
                if frame.get("ack"):
                    frame_by_ack.setdefault(frame["ack"]["id"], frame)
        errors = []
        for index, (mission, ack) in enumerate(zip(missions, end_acks), 1):
            target = 2.5 if index % 2 else 0.0
            frame = frame_by_ack[ack["id"]]
            self.assertEqual(mission["plan"]["target_m"], target)
            self.assertEqual(mission["plan"]["direction"], "FORWARD" if index % 2 else "BACKWARD")
            self.assertTrue(frame["stopped"])
            self.assertEqual(frame["speed_mps"], 0)
            self.assertEqual(frame["brake"], "APPLY")
            error = abs(frame["position_m"] - target)
            self.assertLessEqual(error, tolerance)
            errors.append(error)
            print(f"LEG {index:02d} target={target:.3f} actual={frame['position_m']:.6f} "
                  f"error={error:.6f} duration_ms={mission['duration_ms']}", flush=True)
        print(f"ENDURANCE PASS cycles=20 legs=40 acks=80 lost=0 rotated=0 "
              f"max_error_m={max(errors):.6f} mean_error_m={statistics.mean(errors):.6f} "
              f"elapsed_s={elapsed:.3f} mission_ms={sum(x['duration_ms'] for x in missions)} "
              f"distance_m={sum(x['distance_m'] for x in missions):.6f} "
              f"final_m={final['telemetry']['position_m']:.6f} DISARMED APPLY", flush=True)

    def test_15_stop_diagnostics_on_owner_link_loss(self):
        current, _ = self.op.call("/api/beta1/state")
        pos = current["telemetry"]["position_m"]
        self.prepare({"name": "diagnostic-test", "map_id": "ugv1-demo-corridor-25m",
                      "type": "GO_TO_DISTANCE", "m": 2.5 if pos < 1.25 else 0})
        self.assertEqual(self.cmd("START")[1], 202)
        self.wait_state(lambda s: s["phase"] == "RUNNING" and s["traction_allowed"], timeout=8)
        def fault(enabled):
            data = json.dumps({"name": "link_loss", "enabled": enabled}).encode()
            req = urllib.request.Request(f"http://127.0.0.1:{self.ui_port}/demo/fault",
                                         data=data, headers={"Content-Type": "application/json"},
                                         method="POST")
            with urllib.request.urlopen(req, timeout=2) as response:
                self.assertEqual(response.status, 200)
        try:
            fault(True)
            stopped = self.wait_state(lambda s: s["stop"] and not s["fresh"], timeout=8)
            d = stopped["stop_diagnostic"]
            self.assertEqual(d["reason"], "lost_permit")
            self.assertEqual(d["phase"], "RUNNING")
            self.assertGreater(d["age_ms"], 500)
            self.assertFalse(d["fresh"])
            self.assertFalse(stopped["traction_allowed"])
            self.assertEqual(stopped["brake"], "APPLY")
            self.assertEqual(self.cmd("STOP")[1], 202)
            self.assertEqual(self.op.call("/api/beta1/state")[0]["stop_diagnostic"], d)
        finally:
            fault(False)
        recovered = self.wait_state(lambda s: s["fresh"] and s["stop"] and not s["pending"], timeout=8)
        self.assert_demo_hold(recovered)
        self.assertEqual(recovered["stop_diagnostic"], d)
        for command in ("START", "RESUME"):
            self.assertEqual(self.cmd(command)[1], 409)
        events, status = self.op.call("/api/beta1/logs/operator?category=stop")
        self.assertEqual(status, 200)
        self.assertTrue(any(e["details"].get("diagnostic") == d for e in events))
        self.assertEqual(self.cmd("DISARM")[1], 202)
        final = self.wait_state(lambda s: s["armed"] is False and not s["pending"], timeout=8)
        self.assert_demo_hold(final)
        self.assertTrue(final["stop"])
        print(f"STOP DIAGNOSTICS PASS reason={d['reason']} age_ms={d['age_ms']} first_cause_retained "
              "link_recovered START/RESUME=409 DISARMED APPLY", flush=True)


if __name__ == "__main__":
    unittest.main()
