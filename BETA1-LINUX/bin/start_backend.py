#!/usr/bin/env python3
"""Linux loopback launcher for the published Beta 1.0 Backend.

Does not modify API.md or Backend sources. Transport stays DEMO.
Binds 127.0.0.1 so the published Frontend proxy can reach port 5051.
"""
from __future__ import annotations

import json
import os
import signal
import sys
from pathlib import Path


def require_demo() -> None:
    profile = os.environ.get("UGV_BETA1_PROFILE", "DEMO").strip().upper()
    transport = os.environ.get("UGV_BETA1_TRANSPORT", "DEMO").strip().upper()
    if profile != "DEMO" or transport != "DEMO":
        raise SystemExit("REFUSE_NON_DEMO: Linux package starts only the DEMO profile")
    if os.environ.get("UGV_BETA1_LIVE", "").strip() in {"1", "true", "TRUE", "yes"}:
        raise SystemExit("REFUSE_LIVE: automatic LIVE transition is forbidden")


def main() -> None:
    require_demo()
    root = Path(os.environ["UGV_BETA1_ROOT"]).resolve()
    backend_root = Path(os.environ.get(
        "BETA1_BACKEND_ROOT",
        root / "deploy_snapshot_20261116" / "hmi" / "web_hmi",
    ))
    if not (backend_root / "beta1" / "API.md").is_file():
        raise SystemExit("BACKEND_MISSING: " + str(backend_root))
    sys.path.insert(0, str(backend_root))
    from beta1 import create_app  # published CODEX LOCAL tree, unmodified

    profile_path = Path(os.environ.get(
        "BETA1_PROFILE",
        root / "BETA1-SIMULATOR" / "profile_corridor_25m.json",
    ))
    profile = json.loads(profile_path.read_text(encoding="utf-8-sig"))
    tokens = {role: os.environ["BETA_" + role.upper()] for role in ("operator", "engineer", "simulator")}
    data_dir = Path(os.environ["BETA1_DATA"])
    host = os.environ.get("BETA1_BIND", "127.0.0.1")
    port = int(os.environ.get("BETA1_BACKEND_PORT", "5051"))
    if host not in {"127.0.0.1", "::1"}:
        raise SystemExit("REFUSE_BIND: Pi DEMO Backend must stay on loopback")
    # Opt-in cycles are available only in this explicitly DEMO, loopback launcher.
    app = create_app(profile, tokens, data_dir, transport="DEMO", enable_demo_cycles=True)
    # Normal service termination drains the existing journal queue in finally.
    def terminate(_signum, _frame):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, terminate)
    try:
        app.run(host=host, port=port, use_reloader=False, threaded=True)
    finally:
        app.extensions["beta1"][2]()


if __name__ == "__main__":
    main()
