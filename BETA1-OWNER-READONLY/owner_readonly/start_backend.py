#!/usr/bin/env python3
"""Loopback launcher for Beta 1.0 Backend in LIVE_READONLY.

Does not start Simulator Owner. Does not open serial. LIVE remains reserved.
"""
from __future__ import annotations

import json
import os
import signal
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
PACKAGE = HERE.parents[1]
REPO = PACKAGE.parent


def require_readonly():
    transport = os.environ.get("UGV_BETA1_TRANSPORT", "").strip().upper()
    if transport != "LIVE_READONLY":
        raise SystemExit("REFUSE_TRANSPORT: set UGV_BETA1_TRANSPORT=LIVE_READONLY")
    if os.environ.get("UGV_BETA1_LIVE", "").strip() in {"1", "true", "TRUE", "yes"}:
        raise SystemExit("REFUSE_LIVE: command LIVE remains reserved")
    if os.environ.get("UGV_BETA1_PROFILE", "LIVE_READONLY").strip().upper() not in {"LIVE_READONLY", "READONLY"}:
        raise SystemExit("REFUSE_PROFILE")


def create_readonly_app():
    require_readonly()
    backend_root = Path(os.environ.get(
        "BETA1_BACKEND_ROOT",
        REPO / "deploy_snapshot_20261116" / "hmi" / "web_hmi",
    ))
    sys.path.insert(0, str(backend_root))
    from beta1 import create_app

    profile = json.loads(Path(os.environ.get(
        "BETA1_PROFILE",
        PACKAGE / "config" / "profile_physical_markers.json",
    )).read_text(encoding="utf-8-sig"))
    tokens = {role: os.environ["BETA_" + role.upper()] for role in ("operator", "engineer", "simulator")}
    data_dir = Path(os.environ.get("BETA1_DATA", str(PACKAGE / "runtime" / "backend-data")))
    return create_app(profile, tokens, data_dir, transport="LIVE_READONLY", enable_demo_cycles=False)


def main():
    host = os.environ.get("BETA1_BIND", "127.0.0.1")
    port = int(os.environ.get("BETA1_BACKEND_PORT", "5051"))
    if host not in {"127.0.0.1", "::1"}:
        raise SystemExit("REFUSE_BIND")
    app = create_readonly_app()

    def terminate(_signum, _frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, terminate)
    try:
        app.run(host=host, port=port, use_reloader=False, threaded=True)
    finally:
        app.extensions["beta1"][2]()


if __name__ == "__main__":
    main()
