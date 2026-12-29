#!/usr/bin/env python3
"""Build a deterministic one-file ID24 detection-fix installer."""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAYLOAD = {
    "optical/owner_optical_worker.py": ROOT / "payload" / "optical" / "owner_optical_worker.py",
    "owner/stop_latch_test/externalnav.py": ROOT / "payload" / "owner" / "stop_latch_test" / "externalnav.py",
}
BASELINE = {
    "optical/owner_optical_worker.py": "5b1b2b3f6a8cf791b9439e5cdd7ee51f4f580f8c2747ad1bb61c2a399ad2fb11",
    "owner/stop_latch_test/externalnav.py": "9f8b91b958d6b9fc2bb1364448beb04ecfbfc5a767ecee3fcd76d0f68fed12a5",
}
ASSET_PINS = {
    "optical/marker_map.json": "b1a0707d53614c83869e4adffd5ab0d82a9a593969cc1fd606c4b0fabe49039d",
    "optical/camera_calibration_fisheye.npz": "ca315d373b97009a32c5e8c4b1b6fd8c5db651fc73db667c3b5d37167f45cf10",
    "optical/rover_config.json": "855c55022ec6fce6462f4e0df916bba490cdeab5fda66f64ba0492b1d9e68643",
    "optical/pose_transform_2d.py": "0580d2324699e65b2cc1cfb8f6a7886b8960e0a6c8731e18d6da1ae0a8ee5d4a",
}


RUNTIME = r'''#!/usr/bin/env python3
"""UGV Beta 1.0 ID24 detection-fix one-file installer.

Commands: verify | preflight | apply | status | rollback
Does not open the camera, restart Owner, enable TX, or change calibration.
Sets adaptiveThreshConstant=4 from the physical 16-frame dump.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import urllib.request

PAYLOAD_B64 = __PAYLOAD_B64__
PAYLOAD_SHA256 = __PAYLOAD_SHA256__
BASELINE_SHA256 = __BASELINE_SHA256__
ASSET_PINS = __ASSET_PINS__
DEFAULT_PAYLOAD = Path("/var/lib/ugv-day30-4e59f5a/payload")
DEFAULT_BACKUP = Path("/var/tmp/ugv-beta1-id24-detect-fix-backup")
API = "http://127.0.0.1:8084/api/externalnav"


def fail(message, code=2):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_digest(path: Path):
    return digest(path.read_bytes()) if path.is_file() else None


def decode_payload():
    raw = base64.b64decode(PAYLOAD_B64, validate=True)
    if digest(raw) != PAYLOAD_SHA256:
        fail("REFUSE_PAYLOAD_SHA256")
    files = json.loads(raw.decode("utf-8"))
    decoded = {}
    for name, item in files.items():
        data = base64.b64decode(item["b64"], validate=True)
        if digest(data) != item["sha256"]:
            fail("REFUSE_FILE_SHA256 " + name)
        decoded[name] = data
    if set(decoded) != set(BASELINE_SHA256):
        fail("REFUSE_FILE_SET")
    return decoded


def payload_paths(root: Path):
    return {name: root / name for name in BASELINE_SHA256}


def current_hashes(root: Path):
    return {name: file_digest(path) for name, path in payload_paths(root).items()}


def classify_install(hashes, decoded):
    expected_new = {name: digest(data) for name, data in decoded.items()}
    if hashes == expected_new:
        return "INSTALLED"
    if hashes == BASELINE_SHA256:
        return "BASELINE"
    return "MISMATCH"


def check_assets(root: Path, *, require_pins: bool):
    problems = []
    hashes = {}
    for name, expected in ASSET_PINS.items():
        path = root / name
        actual = file_digest(path)
        hashes[name] = actual
        if actual is None:
            problems.append(f"{name} missing")
        elif require_pins and actual != expected:
            problems.append(f"{name} live={actual} expected={expected}")
    return problems, hashes


def read_api():
    try:
        with urllib.request.urlopen(API, timeout=2) as resp:
            return json.load(resp)
    except Exception as exc:
        return {"_error": type(exc).__name__}


def cmd_verify():
    decoded = decode_payload()
    print("VERIFY_OK")
    print("PAYLOAD_SHA256", PAYLOAD_SHA256)
    for name, data in decoded.items():
        print(name, digest(data))
    print("BASELINE", json.dumps(BASELINE_SHA256, sort_keys=True))
    print("NO_INSTALL")
    print("DETECTOR_ADAPTIVE_THRESH_CONSTANT_4")


def cmd_preflight(root: Path, backup: Path):
    decoded = decode_payload()
    hashes = current_hashes(root)
    state = classify_install(hashes, decoded)
    print("PAYLOAD", root)
    print("HASHES", json.dumps(hashes, sort_keys=True))
    print("STATE", state)
    require_pins = root.resolve() == DEFAULT_PAYLOAD.resolve()
    assets, asset_hashes = check_assets(root, require_pins=require_pins)
    if assets:
        fail("REFUSE_ASSET_HASH " + " | ".join(assets))
    print("ASSETS_OK", json.dumps(asset_hashes, sort_keys=True))
    print("CALIBRATION_MAP_GEOMETRY_UNCHANGED")
    api = read_api()
    if "_error" in api:
        print("API_UNAVAILABLE", api["_error"])
    else:
        print("API tx_enabled=%s sent=%s pose_fresh=%s reason=%s" % (
            api.get("tx_enabled"), api.get("sent"), api.get("pose_fresh"), api.get("reason")))
        if api.get("tx_enabled") is True:
            fail("REFUSE_TX_ENABLED")
    if state == "MISMATCH":
        fail("REFUSE_LIVE_HASH_MISMATCH")
    print("PREFLIGHT_OK")
    print("BACKUP", backup)
    print("OWNER_RESTART_NOT_PERFORMED")
    print("CAMERA_NOT_OPENED")
    print("DETECTOR_ADAPTIVE_THRESH_CONSTANT_4")


def _write_atomic(path: Path, data: bytes):
    tmp = path.with_name(path.name + ".id24fix-tmp")
    tmp.write_bytes(data)
    mode = path.stat().st_mode if path.exists() else 0o644
    os.chmod(tmp, stat.S_IMODE(mode) or 0o644)
    os.replace(tmp, path)


def cmd_apply(root: Path, backup: Path):
    decoded = decode_payload()
    cmd_preflight(root, backup)
    hashes = current_hashes(root)
    state = classify_install(hashes, decoded)
    if state == "INSTALLED":
        print("APPLY_OK already installed; Owner not restarted")
        return
    backup.mkdir(parents=True, exist_ok=True)
    for name, path in payload_paths(root).items():
        target = backup / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        if file_digest(target) != BASELINE_SHA256[name]:
            fail("REFUSE_BACKUP_HASH " + name)
    try:
        for name, data in decoded.items():
            _write_atomic(root / name, data)
        after = current_hashes(root)
        expected = {name: digest(data) for name, data in decoded.items()}
        if after != expected:
            raise RuntimeError("post-apply hash mismatch")
    except Exception:
        for name, path in payload_paths(root).items():
            src = backup / name
            if src.is_file():
                shutil.copy2(src, path)
        raise
    print("APPLY_OK files replaced; Owner not restarted; TX unchanged; camera not opened")
    print("NOTE detector change appears after a separately admitted Owner restart")
    print("DETECTOR_ADAPTIVE_THRESH_CONSTANT_4")


def cmd_status(root: Path, backup: Path):
    decoded = decode_payload()
    hashes = current_hashes(root)
    print("STATE", classify_install(hashes, decoded))
    print("HASHES", json.dumps(hashes, sort_keys=True))
    print("BACKUP_PRESENT", backup.is_dir())
    if backup.is_dir():
        print("BACKUP_HASHES", json.dumps(
            {name: file_digest(backup / name) for name in BASELINE_SHA256}, sort_keys=True))
    api = read_api()
    print("API", json.dumps(api, ensure_ascii=False, default=str)[:4000])
    print("OWNER_RESTART_NOT_PERFORMED")
    dump = Path("/var/tmp/ugv-beta1-id24-frames")
    print("DUMP_DIR", dump, "PRESENT", dump.is_dir())


def cmd_rollback(root: Path, backup: Path):
    decode_payload()
    if not backup.is_dir():
        fail("REFUSE_BACKUP_MISSING")
    for name, expected in BASELINE_SHA256.items():
        src = backup / name
        if file_digest(src) != expected:
            fail("REFUSE_BACKUP_HASH " + name)
    for name, path in payload_paths(root).items():
        shutil.copy2(backup / name, path)
    hashes = current_hashes(root)
    if hashes != BASELINE_SHA256:
        fail("ROLLBACK_HASH_MISMATCH")
    require_pins = root.resolve() == DEFAULT_PAYLOAD.resolve()
    assets, _asset_hashes = check_assets(root, require_pins=require_pins)
    if assets:
        fail("REFUSE_ASSET_HASH " + " | ".join(assets))
    print("ROLLBACK_OK baseline restored; Owner not restarted; camera not opened")


def main():
    parser = argparse.ArgumentParser(description="ID24 detection-fix installer")
    parser.add_argument("command", choices=("verify", "preflight", "apply", "status", "rollback"))
    parser.add_argument("--payload", type=Path, default=DEFAULT_PAYLOAD)
    parser.add_argument("--backup", type=Path, default=DEFAULT_BACKUP)
    args = parser.parse_args()
    if args.command == "verify":
        cmd_verify()
        return
    if args.command == "preflight":
        cmd_preflight(args.payload, args.backup)
        return
    if args.command == "apply":
        cmd_apply(args.payload, args.backup)
        return
    if args.command == "status":
        cmd_status(args.payload, args.backup)
        return
    cmd_rollback(args.payload, args.backup)


if __name__ == "__main__":
    main()
'''


def main():
    files = {}
    for name, path in PAYLOAD.items():
        data = path.read_bytes().replace(b"\r\n", b"\n")
        files[name] = {"sha256": hashlib.sha256(data).hexdigest(),
                       "b64": base64.b64encode(data).decode("ascii")}
    raw = json.dumps(files, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload_sha = hashlib.sha256(raw).hexdigest()
    runtime = (RUNTIME
               .replace("__PAYLOAD_B64__", json.dumps(base64.b64encode(raw).decode("ascii")))
               .replace("__PAYLOAD_SHA256__", json.dumps(payload_sha))
               .replace("__BASELINE_SHA256__", json.dumps(BASELINE, sort_keys=True))
               .replace("__ASSET_PINS__", json.dumps(ASSET_PINS, sort_keys=True)))
    out = ROOT / "ugv-beta1-id24-detect-fix-installer.py"
    out.write_text(runtime, encoding="utf-8", newline="\n")
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    (ROOT / "INSTALLER-SHA256.txt").write_text(digest + "\n", encoding="utf-8")
    print("INSTALLER_BUILT", out.name, out.stat().st_size)
    print("SHA256", digest)
    print("PAYLOAD_SHA256", payload_sha)
    for name, item in files.items():
        print(name, item["sha256"])


if __name__ == "__main__":
    main()
