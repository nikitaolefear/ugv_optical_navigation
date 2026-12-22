#!/usr/bin/env python3
"""Isolated DEMO Simulator Owner. Equipment model only.

No serial, CAN, MAVLink, GPIO, Pixhawk, or VESC. Does not start a LIVE Owner.
Does not ARM, START, or RELEASE. Publishes DEMO frames to the local Backend.
"""
from __future__ import annotations

import json
import os
import signal
import sys
import time
from pathlib import Path


FORBIDDEN_PREFIXES = ("/dev/tty", "/dev/serial", "/dev/pixhawk", "/dev/vesc")


def require_demo() -> None:
    profile = os.environ.get("UGV_BETA1_PROFILE", "DEMO").strip().upper()
    transport = os.environ.get("UGV_BETA1_TRANSPORT", "DEMO").strip().upper()
    if profile != "DEMO" or transport != "DEMO":
        raise SystemExit("REFUSE_NON_DEMO: Simulator Owner starts only in DEMO")
    if os.environ.get("UGV_BETA1_LIVE", "").strip() in {"1", "true", "TRUE", "yes"}:
        raise SystemExit("REFUSE_LIVE: Simulator Owner is not a LIVE Owner")


def assert_no_hardware_fds() -> None:
    fd_dir = Path("/proc/self/fd")
    if not fd_dir.is_dir():
        return
    for entry in fd_dir.iterdir():
        try:
            target = os.readlink(entry)
        except OSError:
            continue
        if target.startswith(FORBIDDEN_PREFIXES):
            raise SystemExit("REFUSE_HARDWARE_FD: " + target)


def main() -> None:
    require_demo()
    root = Path(os.environ["UGV_BETA1_ROOT"]).resolve()
    sim_root = root / "BETA1-SIMULATOR"
    sys.path.insert(0, str(sim_root))
    from beta1_simulator.owner_client import OwnerClient
    from beta1_simulator.plant import Plant

    profile = json.loads((sim_root / "profile_corridor_25m.json").read_text(encoding="utf-8"))
    plant = Plant(profile)
    backend = os.environ.get("BETA1_BACKEND_URL", "http://127.0.0.1:5051")
    if not backend.startswith("http://127.0.0.1:") and not backend.startswith("http://localhost:"):
        raise SystemExit("REFUSE_BACKEND: Simulator Owner talks only to loopback DEMO Backend")
    owner = OwnerClient(plant, backend=backend, token=os.environ["BETA_SIMULATOR"])
    stop = {"flag": False}

    def handle(_signum, _frame):
        stop["flag"] = True

    signal.signal(signal.SIGTERM, handle)
    signal.signal(signal.SIGINT, handle)
    owner.start()
    try:
        while not stop["flag"]:
            assert_no_hardware_fds()
            time.sleep(0.5)
    finally:
        owner.stop()


if __name__ == "__main__":
    main()
