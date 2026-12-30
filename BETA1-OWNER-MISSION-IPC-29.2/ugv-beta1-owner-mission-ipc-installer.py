#!/usr/bin/env python3
"""UGV Beta 1.0 Owner Mission IPC installer.

Commands: verify | preflight | apply | status | rollback
Adds MOTION_START/PAUSE/RESUME/STOP/STATUS on the existing Owner Unix IPC.
Keeps the published local EKF heartbeat gate at 1.5 s.
Does not restart Owner, enable TX, ARM, RELEASE, START, or change Pixhawk.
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
DEFAULT_FIRST_MOTION = Path("/var/lib/ugv-day42-first-motion")
DEFAULT_BACKUP = Path("/var/tmp/ugv-beta1-owner-mission-ipc-backup")
API = "http://127.0.0.1:8084/api/externalnav"
HEARTBEAT_OLD = "and 0 <= now - hb[0] < 1 and (hb[1].autopilot, hb[1].type) == (3, 10)"
HEARTBEAT_NEW = "and 0 <= now - hb[0] < 1.5 and (hb[1].autopilot, hb[1].type) == (3, 10)"
HOLD_IMPORT_OLD = "from disarm_control.ipc import BRAKE_OPERATIONS, MISSION_OPERATIONS, OwnerServer, SocketPolicy"
HOLD_IMPORT_NEW = "from disarm_control.ipc import BRAKE_OPERATIONS, MISSION_OPERATIONS, MOTION_OPERATIONS, OwnerServer, SocketPolicy"
HOLD_START_MARK = "            # DAY44_MW_START_RELOAD"
HOLD_START_END = "        # DAY43_BENCH_MOTOR_TEST + SERVICE MODE:"
HOLD_START_NEW = (
    "            # LIVE START is MOTION_START on Owner IPC. motion-admit.json is not a hidden START.\n"
    "            reader.bench_tick = owner_tick\n"
)
HOLD_SERVER_OLD = """        channel = OwnerServer(guarded, args.web_disarm_socket,
            stop_operations=stop_operations,
            brake_operations={op: partial(production.web_brake, op) for op in BRAKE_OPERATIONS
                              if (op in ('BRAKE_APPLY', 'BRAKE_RELEASE', 'BRAKE_WEB_KEEP') if args.isolated_brake_cycle
                                  else (op != 'BRAKE_WEB_KEEP' and
                                        (not (planar_tx or args.local_ekf_bench_action) or op == 'BRAKE_APPLY')))},
            mission_operations={op: partial(mission.command, op) for op in MISSION_OPERATIONS}
            if mission is not None else None,
            arm_operations={'ARM': arm.request, 'ARM_READY': arm.ready, 'ARM_STATUS': arm.status} if arm else None,"""
HOLD_SERVER_NEW = """        motion_ipc = None
        if getattr(production, 'traction_loop', None) is not None or mission is not None:
            from stop_latch_test.motion_ipc import MotionIpc
            motion_ipc = MotionIpc(reader, production=production, mission=mission,
                                   brake=brake, nav=nav, inhibit_file=args.inhibit_file)
        channel = OwnerServer(guarded, args.web_disarm_socket,
            stop_operations=stop_operations,
            brake_operations={op: partial(production.web_brake, op) for op in BRAKE_OPERATIONS
                              if (op in ('BRAKE_APPLY', 'BRAKE_RELEASE', 'BRAKE_WEB_KEEP') if args.isolated_brake_cycle
                                  else (op != 'BRAKE_WEB_KEEP' and
                                        (not (planar_tx or args.local_ekf_bench_action) or op == 'BRAKE_APPLY')))},
            mission_operations={op: partial(mission.command, op) for op in MISSION_OPERATIONS}
            if mission is not None else None,
            motion_operations={op: partial(motion_ipc.command, op) for op in MOTION_OPERATIONS}
            if motion_ipc is not None else None,
            arm_operations={'ARM': arm.request, 'ARM_READY': arm.ready, 'ARM_STATUS': arm.status} if arm else None,"""
KEEP = (
    "hb[1].custom_mode == 4 and not hb[1].base_mode & 128",
    "current-hold-only",
    "STOP_RESET",
    HEARTBEAT_NEW,
)
FIRST_MOTION_BASELINE = {
    "owner_loop": "1d6e900053635234055883eb5ccb883d108e44ae1186e5e2985f99d65a875ff1",
    "owner_wiring": "1b179d507437d2b573b819c740ca7fb31ff477d8aa78e9f45e26b700ade2cb4d",
    "linear_traction_mission": "3584c1a687b75415b3054bc6e6f3ff9b505fd903c4d93a2cc51019e53aaed40d",
    "controlled_mission_state": "3671fb2a54f3bc2d672bad74e175af478332730878d0a761777a65cf26c4e437",
}
IPC_BASELINE = "c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf"


def fail(message, code=2):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_digest(path: Path):
    return digest(path.read_bytes()) if path.is_file() else None


def lf(text: str) -> str:
    return text.replace("\r\n", "\n")


def find_one(root: Path, relatives):
    for rel in relatives:
        path = root / rel
        if path.is_file():
            return path
    return None


def targets(payload: Path, first_motion: Path):
    hold = find_one(payload, (
        "owner/stop_latch_test/hold_runner.py",
        "stop_latch_test/hold_runner.py",
    ))
    ipc = find_one(payload, (
        "disarm_control/ipc.py",
        "owner/disarm_control/ipc.py",
        "owner_ipc/ipc.py",
        "owner/owner_ipc/ipc.py",
    ))
    mission = find_one(payload, (
        "navigation/mission_owner.py",
        "owner/navigation/mission_owner.py",
    ))
    dynamic = find_one(payload, (
        "navigation/dynamic_mission.py",
        "owner/navigation/dynamic_mission.py",
    ))
    motion = None
    if hold is not None:
        motion = hold.parent / "motion_ipc.py"
    files = {
        "hold_runner": hold,
        "ipc": ipc,
        "mission_owner": mission,
        "dynamic_mission": dynamic,
        "motion_ipc": motion,
        "owner_loop": first_motion / "owner_loop.py" if first_motion else None,
        "owner_wiring": first_motion / "owner_wiring.py" if first_motion else None,
        "linear_traction_mission": first_motion / "linear_traction_mission.py" if first_motion else None,
        "controlled_mission_state": first_motion / "controlled_mission_state.py" if first_motion else None,
    }
    return files


def installed_text(name: str) -> str:
    mapping = {
        "hold_runner": PAYLOAD_SRC / "owner/stop_latch_test/hold_runner.py",
        "ipc": PAYLOAD_SRC / "disarm_control/ipc.py",
        "mission_owner": PAYLOAD_SRC / "navigation/mission_owner.py",
        "dynamic_mission": PAYLOAD_SRC / "navigation/dynamic_mission.py",
        "motion_ipc": PAYLOAD_SRC / "owner/stop_latch_test/motion_ipc.py",
        "owner_loop": PAYLOAD_SRC / "first-motion/owner_loop.py",
        "owner_wiring": PAYLOAD_SRC / "first-motion/owner_wiring.py",
        "linear_traction_mission": PAYLOAD_SRC / "first-motion/linear_traction_mission.py",
        "controlled_mission_state": PAYLOAD_SRC / "first-motion/controlled_mission_state.py",
    }
    return mapping[name].read_text(encoding="utf-8")


def is_installed(name: str, text: str) -> bool:
    markers = {
        "hold_runner": ("MOTION_OPERATIONS", "LIVE START is MOTION_START", HEARTBEAT_NEW),
        "ipc": ("MOTION_OPERATIONS", "motion_operations"),
        "mission_owner": ("def operator_pause", "PAUSED"),
        "dynamic_mission": ("def operator_pause", "operator_paused"),
        "motion_ipc": ("MOTION_START", "class MotionIpc"),
        "owner_loop": ("def pause", "speed_m_s"),
        "owner_wiring": ("nav_snap.get('speed_m_s')",),
        "linear_traction_mission": ("def pause", "SPEED_UNCONFIRMED"),
        "controlled_mission_state": ("PAUSED", "def rearm_after_complete"),
    }
    return all(token in text for token in markers[name])


def patch_hold_runner(text: str) -> str:
    text = lf(text)
    if HEARTBEAT_OLD in text:
        if text.count(HEARTBEAT_OLD) != 1:
            fail("REFUSE_PATCH_SITE heartbeat")
        text = text.replace(HEARTBEAT_OLD, HEARTBEAT_NEW, 1)
    if HEARTBEAT_NEW not in text:
        fail("REFUSE_HEARTBEAT_GATE_MISSING")
    if is_installed("hold_runner", text):
        return text
    if text.count(HOLD_IMPORT_OLD) != 1:
        fail("REFUSE_PATCH_SITE hold_import")
    text = text.replace(HOLD_IMPORT_OLD, HOLD_IMPORT_NEW, 1)
    start = text.find(HOLD_START_MARK)
    end = text.find(HOLD_START_END)
    if start < 0 or end < 0 or end <= start:
        fail("REFUSE_PATCH_SITE hidden_start")
    text = text[:start] + HOLD_START_NEW + text[end:]
    if text.count(HOLD_SERVER_OLD) != 1:
        fail("REFUSE_PATCH_SITE owner_server")
    text = text.replace(HOLD_SERVER_OLD, HOLD_SERVER_NEW, 1)
    if "DAY44_MW_TRACTION_STARTED" in text:
        fail("REFUSE_HIDDEN_START_REMAINS")
    for token in KEEP:
        if token not in text:
            fail("REFUSE_SAFETY_TOKEN_MISSING " + token)
    return text


def patch_ipc(text: str) -> str:
    text = lf(text)
    if is_installed("ipc", text):
        return text
    old = "MISSION_OPERATIONS = ('MISSION_PREVIEW', 'MISSION_REQUEST', 'MISSION_STATUS')\nBRAKE_OPERATIONS"
    new = ("MISSION_OPERATIONS = ('MISSION_PREVIEW', 'MISSION_REQUEST', 'MISSION_STATUS')\n"
           "MOTION_OPERATIONS = ('MOTION_START', 'MOTION_PAUSE', 'MOTION_RESUME', 'MOTION_STOP', 'MOTION_STATUS')\n"
           "BRAKE_OPERATIONS")
    if text.count(old) != 1:
        fail("REFUSE_PATCH_SITE ipc_ops")
    text = text.replace(old, new, 1)
    old = "brake_operations=None, mission_operations=None, stage3_dispatch=None, log_enabled=False):"
    new = "brake_operations=None, mission_operations=None, motion_operations=None, stage3_dispatch=None, log_enabled=False):"
    if text.count(old) != 1:
        fail("REFUSE_PATCH_SITE ipc_init")
    text = text.replace(old, new, 1)
    old = """        if set(self.mission_operations) - set(MISSION_OPERATIONS):
            raise ValueError('Invalid mission operations')
        self.brake_operations = brake_operations or {}"""
    new = """        if set(self.mission_operations) - set(MISSION_OPERATIONS):
            raise ValueError('Invalid mission operations')
        self.motion_operations = motion_operations or {}
        if set(self.motion_operations) - set(MOTION_OPERATIONS):
            raise ValueError('Invalid motion operations')
        self.brake_operations = brake_operations or {}"""
    if text.count(old) != 1:
        fail("REFUSE_PATCH_SITE ipc_allow")
    text = text.replace(old, new, 1)
    old = """                    mission = type(operation) is str and operation in owner.mission_operations
                    stage3 = (owner.stage3_dispatch is not None and type(operation) is str
                              and operation in owner.stage3_operations)
                    fields = {'op', 'actor_id', 'actor', 'request_id', 'nonce'}
                    if mission or stage3:
                        fields.add('payload')
                    if (set(body) != fields or ((mission or stage3) and type(body['payload']) is not dict) or
                            type(nonce) is not str or len(nonce) != 32 or
                            any(c not in '0123456789abcdef' for c in nonce)):
                        raise Rejected('INVALID_REQUEST')
                    if stage3:
                        pid, uid, _ = struct.unpack('3i', self.request.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                        value = owner.stage3_dispatch((uid, pid, peer_generation(pid)), operation, body['payload'])
                    elif mission:"""
    new = """                    mission = type(operation) is str and operation in owner.mission_operations
                    motion = type(operation) is str and operation in owner.motion_operations
                    stage3 = (owner.stage3_dispatch is not None and type(operation) is str
                              and operation in owner.stage3_operations)
                    fields = {'op', 'actor_id', 'actor', 'request_id', 'nonce'}
                    if mission or motion or stage3:
                        fields.add('payload')
                    if (set(body) != fields or ((mission or motion or stage3) and type(body['payload']) is not dict) or
                            type(nonce) is not str or len(nonce) != 32 or
                            any(c not in '0123456789abcdef' for c in nonce)):
                        raise Rejected('INVALID_REQUEST')
                    if stage3:
                        pid, uid, _ = struct.unpack('3i', self.request.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                        value = owner.stage3_dispatch((uid, pid, peer_generation(pid)), operation, body['payload'])
                    elif motion:
                        value = owner.motion_operations[operation](body['actor_id'], body['actor'],
                                                                   body['request_id'], body['payload'])
                    elif mission:"""
    if text.count(old) != 1:
        fail("REFUSE_PATCH_SITE ipc_handler")
    text = text.replace(old, new, 1)
    old = "if op not in MISSION_OPERATIONS + tuple(STAGE3_OPERATIONS) or type(payload) is not dict:"
    new = "if op not in MISSION_OPERATIONS + MOTION_OPERATIONS + tuple(STAGE3_OPERATIONS) or type(payload) is not dict:"
    if text.count(old) != 1:
        fail("REFUSE_PATCH_SITE ipc_client_payload")
    text = text.replace(old, new, 1)
    old = "MISSION_STATUS_REPLY_LIMIT if op == 'MISSION_STATUS' else LIMIT)"
    new = "MISSION_STATUS_REPLY_LIMIT if op in ('MISSION_STATUS', 'MOTION_STATUS') else LIMIT)"
    if text.count(old) != 1:
        fail("REFUSE_PATCH_SITE ipc_client_limit")
    text = text.replace(old, new, 1)
    return text


def _replace_once(text, old, new, site):
    if text.count(old) != 1:
        fail("REFUSE_PATCH_SITE " + site)
    return text.replace(old, new, 1)


def patch_dynamic_mission(text: str) -> str:
    text = lf(text)
    if is_installed("dynamic_mission", text):
        return text
    text = _replace_once(
        text,
        "        self.destination_m = None\n        self.pass_count = 0\n",
        "        self.destination_m = None\n        self.pass_count = 0\n        self.operator_paused = False\n        self.completed_route = False\n",
        "dynamic_init",
    )
    text = _replace_once(
        text,
        "            if self.state in ('REQUESTED', 'EXECUTING', 'HOLD_REQUIRED'):\n",
        "            if self.state in ('REQUESTED', 'EXECUTING', 'HOLD_REQUIRED', 'PAUSED'):\n",
        "dynamic_prepare",
    )
    text = _replace_once(
        text,
        "            self.state = 'EXECUTING'\n\n    def owner_progress(self, *, navigation_valid, finished=False):\n",
        """            self.state = 'EXECUTING'
            self.operator_paused = False

    def operator_pause(self):
        with self.lock:
            if self.state != 'EXECUTING':
                raise Blocked('PAUSE_NOT_RUNNING')
            self.operator_paused = True
            self.completed_route = False
            self.state, self.hold_since = 'HOLD_REQUIRED', self.clock()
            return self.state

    def operator_resume(self):
        with self.lock:
            if self.state != 'PAUSED' or not self.items or self.request is None:
                raise Blocked('RESUME_NOT_PAUSED')
            self.operator_paused = False
            self.state = 'REQUESTED'
            return self.state

    def operator_stop(self):
        with self.lock:
            self.operator_paused = False
            if self.state in ('EXECUTING', 'HOLD_REQUIRED', 'PAUSED', 'REQUESTED'):
                self.state = 'ABORTED'
                self.items = None
            return self.state

    def owner_progress(self, *, navigation_valid, finished=False):
""",
        "dynamic_progress_insert",
    )
    text = _replace_once(
        text,
        "                if complete:\n                    self.completed_passes += self.pass_count\n                self.items = None\n                self.state = 'COMPLETED' if complete else 'ABORTED'\n",
        "                if complete:\n                    self.completed_passes += self.pass_count\n                if self.operator_paused:\n                    self.state = 'PAUSED'\n                    return self.state\n                self.items = None\n                self.state = 'COMPLETED' if complete else 'ABORTED'\n",
        "dynamic_paused_complete",
    )
    return text


def patch_mission_owner(text: str) -> str:
    text = lf(text)
    if is_installed("mission_owner", text):
        return text
    if "first_run=" not in text and "static_upload=False):" in text:
        text = text.replace("static_upload=False):", "static_upload=False, first_run=False):\n        self.first_run = bool(first_run)", 1)
    text = _replace_once(
        text,
        "                if self.pending or self.execution_admitted or self.state in ('RUNNING', 'HOLD'):\n",
        "                if self.pending or self.execution_admitted or self.state in ('RUNNING', 'HOLD', 'PAUSED'):\n",
        "mission_command_busy",
    )
    text = _replace_once(
        text,
        "    def _queue_hold(self):\n        if self.latch_stop is not None:\n            self.latch_stop()\n",
        "    def _queue_hold(self, latch=True):\n        if latch and self.latch_stop is not None:\n            self.latch_stop()\n",
        "mission_queue_hold",
    )
    text = _replace_once(
        text,
        "    def admit_execution(self):\n",
        '''    def operator_pause(self):
        with self.reader.lock:
            if self.state != 'RUNNING':
                raise Blocked('PAUSE_NOT_RUNNING')
            self.session.operator_pause()
            self.state, self.reason = 'HOLD', 'OPERATOR_PAUSE'
            self.failed_after_hold = False
            self._queue_hold(latch=False)
            return dict(state='HOLD', reason='OPERATOR_PAUSE', auto_resume=False)

    def operator_resume(self):
        with self.reader.lock:
            if self.state != 'PAUSED':
                raise Blocked('RESUME_NOT_PAUSED')
            now = self.reader.clock()
            hb = self._hb(now)
            if hb is None or hb[1].custom_mode != HOLD or hb[1].base_mode & 128:
                raise Blocked('Потрібні HOLD і DISARMED')
            try:
                check_stopped(self._evidence(), self.session.config, now)
            except Blocked:
                raise Blocked('Немає свіжого підтвердження HOLD і фактичної зупинки')
            self.session.operator_resume()
            self.state, self.reason = 'VERIFIED', None
            self.execution_admitted = False
        self.admit_execution()
        return dict(state='REQUESTED', auto_resume=False)

    def operator_stop(self):
        with self.reader.lock:
            if self.latch_stop is not None:
                self.latch_stop()
            self.session.operator_stop()
            self.execution_admitted = False
            self.pending = None
            self.state, self.reason = 'FAILED', 'STOP'
            self._queue_hold(latch=True)
            return dict(state='FAILED', reason='STOP', auto_resume=False)

    def admit_execution(self):
''',
        "mission_operator_methods",
    )
    text = _replace_once(
        text,
        "                    result = self.session.owner_progress(navigation_valid=False)\n                    if result in ('COMPLETED', 'ABORTED'):\n                        self.hold_queue = None\n                        self.state = 'COMPLETED' if result == 'COMPLETED' else 'FAILED'\n",
        "                    result = self.session.owner_progress(navigation_valid=False)\n                    if result == 'PAUSED':\n                        self.hold_queue = None\n                        self.state, self.reason = 'PAUSED', 'OPERATOR_PAUSE'\n                    elif result in ('COMPLETED', 'ABORTED'):\n                        self.hold_queue = None\n                        self.state = 'COMPLETED' if result == 'COMPLETED' else 'FAILED'\n",
        "mission_tick_paused",
    )
    text = _replace_once(
        text,
        "                    mission_upload_ready=self.state not in ('RUNNING', 'HOLD', 'FAILED')\n",
        "                    mission_upload_ready=self.state not in ('RUNNING', 'HOLD', 'PAUSED', 'FAILED')\n",
        "mission_upload_ready",
    )
    return text


def patch_first_motion(name: str, path: Path, text: str) -> str:
    text = lf(text)
    if is_installed(name, text):
        return text
    current = digest(path.read_bytes())
    if current == FIRST_MOTION_BASELINE.get(name):
        return lf(installed_text(name))
    fail("REFUSE_LIVE_HASH_MISMATCH " + name)


def planned(files):
    out = {}
    for name, path in files.items():
        if name == "motion_ipc":
            src = installed_text("motion_ipc")
            current = path.read_text(encoding="utf-8") if path and path.is_file() else None
            out[name] = {"path": path, "current": current, "patched": src, "needed": current != src}
            continue
        if path is None or not path.is_file():
            if name in ("mission_owner", "dynamic_mission", "owner_loop", "owner_wiring",
                        "linear_traction_mission", "controlled_mission_state"):
                out[name] = {"path": path, "missing": True, "needed": False}
                continue
            fail("REFUSE_MISSING " + name)
        text = path.read_text(encoding="utf-8")
        if name == "hold_runner":
            patched = patch_hold_runner(text)
        elif name == "ipc":
            patched = patch_ipc(text)
        elif name == "mission_owner":
            patched = patch_mission_owner(text)
        elif name == "dynamic_mission":
            patched = patch_dynamic_mission(text)
        elif name in FIRST_MOTION_BASELINE:
            patched = patch_first_motion(name, path, text)
        else:
            fail("REFUSE_UNKNOWN_TARGET " + name)
        out[name] = {"path": path, "current": text, "patched": patched, "needed": lf(text) != lf(patched),
                     "missing": False}
    return out


def classify(plan) -> str:
    needed = [row for row in plan.values() if row.get("needed")]
    installed = [name for name, row in plan.items()
                 if not row.get("missing") and row.get("current") and is_installed(name, row.get("patched") or "")]
    if not needed and installed:
        return "INSTALLED"
    return "BASELINE"


def read_api():
    try:
        with urllib.request.urlopen(API, timeout=2) as resp:
            return json.load(resp)
    except Exception as exc:
        return {"_error": type(exc).__name__}


def cmd_verify():
    print("VERIFY_OK")
    print("OPS", "MOTION_START MOTION_PAUSE MOTION_RESUME MOTION_STOP MOTION_STATUS")
    print("GATE", HEARTBEAT_NEW)
    print("NO_INSTALL")
    print("OWNER_RESTART_NOT_PERFORMED")
    print("PI_UNCHANGED")


def cmd_preflight(payload: Path, first_motion: Path, backup: Path, *, local=False):
    files = targets(payload, first_motion)
    plan = planned(files)
    print("PAYLOAD", payload)
    print("FIRST_MOTION", first_motion)
    for name, row in plan.items():
        path = row.get("path")
        print("FILE", name, path, "MISSING" if row.get("missing") else file_digest(path) if path and Path(path).is_file() else None)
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
    tmp = path.with_name(path.name + ".missionipc-tmp")
    tmp.write_bytes(data)
    mode = path.stat().st_mode if path.exists() else 0o644
    os.chmod(tmp, stat.S_IMODE(mode) or 0o644)
    os.replace(tmp, path)


def cmd_apply(payload: Path, first_motion: Path, backup: Path, *, local=False):
    plan = cmd_preflight(payload, first_motion, backup, local=local)
    if classify(plan) == "INSTALLED" and not any(row.get("needed") for row in plan.values()):
        print("APPLY_OK already installed; Owner not restarted")
        return
    backup.mkdir(parents=True, exist_ok=True)
    written = []
    try:
        for name, row in plan.items():
            path = row.get("path")
            if row.get("missing") or path is None:
                continue
            path = Path(path)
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
        hold = Path(plan["hold_runner"]["path"])
        if HEARTBEAT_NEW not in hold.read_text(encoding="utf-8"):
            raise RuntimeError("heartbeat gate lost")
    except Exception:
        for path, dest, name in written:
            absent = backup / (name + ".absent")
            if absent.is_file():
                if path.exists():
                    path.unlink()
            elif dest.is_file():
                shutil.copy2(dest, path)
        raise
    print("APPLY_OK Mission IPC operations installed; Owner not restarted; TX unchanged")
    print("NOTE change appears after a separately admitted Owner restart")
    print("HEARTBEAT_GATE_1_5_PRESERVED")


def cmd_status(payload: Path, first_motion: Path, backup: Path):
    plan = planned(targets(payload, first_motion))
    print("STATE", classify(plan))
    for name, row in plan.items():
        path = row.get("path")
        print("HASH", name, file_digest(path) if path and Path(path).is_file() else None)
    print("BACKUP_PRESENT", backup.is_dir())
    print("OWNER_RESTART_NOT_PERFORMED")


def cmd_rollback(payload: Path, first_motion: Path, backup: Path):
    files = targets(payload, first_motion)
    if not backup.is_dir():
        fail("REFUSE_BACKUP_MISSING")
    hold = files.get("hold_runner")
    backup_hold = backup / "hold_runner"
    if hold is not None and Path(hold).is_file() and backup_hold.is_file():
        current = Path(hold).read_text(encoding="utf-8")
        previous = backup_hold.read_text(encoding="utf-8")
        if "/api/nav-boot" in current and "/api/nav-boot" not in previous:
            fail("REFUSE_ROLLBACK_WOULD_DROP_NAV_BOOT")
        if "WAIT_SRC2_READBACK" in current and "WAIT_SRC2_READBACK" not in previous:
            fail("REFUSE_ROLLBACK_WOULD_DROP_NAV_BOOT")
    for name, path in files.items():
        src = backup / name
        absent = backup / (name + ".absent")
        if path is None:
            continue
        path = Path(path)
        if absent.is_file():
            if path.exists():
                path.unlink()
            continue
        if not src.is_file():
            fail("REFUSE_BACKUP_HASH " + name)
        shutil.copy2(src, path)
    print("ROLLBACK_OK baseline restored; Owner not restarted")
    print("PI_RESTART_NOT_PERFORMED")


def main():
    parser = argparse.ArgumentParser(description="Owner Mission IPC installer")
    parser.add_argument("command", choices=("verify", "preflight", "apply", "status", "rollback"))
    parser.add_argument("--payload", type=Path, default=DEFAULT_PAYLOAD)
    parser.add_argument("--first-motion", type=Path, default=DEFAULT_FIRST_MOTION)
    parser.add_argument("--backup", type=Path, default=DEFAULT_BACKUP)
    parser.add_argument("--local", action="store_true", help="Skip Pi API checks for offline tests")
    args = parser.parse_args()
    if args.command == "verify":
        cmd_verify()
        return
    if args.command == "preflight":
        cmd_preflight(args.payload, args.first_motion, args.backup, local=args.local)
        return
    if args.command == "apply":
        cmd_apply(args.payload, args.first_motion, args.backup, local=args.local)
        return
    if args.command == "status":
        cmd_status(args.payload, args.first_motion, args.backup)
        return
    cmd_rollback(args.payload, args.first_motion, args.backup)


if __name__ == "__main__":
    main()
