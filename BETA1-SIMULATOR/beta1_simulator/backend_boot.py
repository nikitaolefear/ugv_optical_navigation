"""Start CODEX LOCAL Beta1 Backend without modifying its files.

Binds 0.0.0.0 so laptop, phone, and tablet on the LAN can reach the API.
Transport stays DEMO. LIVE is never substituted.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
DEFAULT_BACKEND = Path(os.environ.get(
    "BETA1_BACKEND_ROOT",
    r"C:\Users\user\UGV-Day30\beta1-hmi-backend\deploy_snapshot_20261116\hmi\web_hmi",
))
DEFAULT_PROFILE = HERE / "profile_corridor_25m.json"


def main() -> None:
    backend_root = Path(os.environ.get("BETA1_BACKEND_ROOT", DEFAULT_BACKEND))
    if not (backend_root / "beta1" / "API.md").is_file() and not (backend_root / "beta1").is_dir():
        raise SystemExit("BACKEND_MISSING: " + str(backend_root))
    sys.path.insert(0, str(backend_root))
    from beta1 import create_app  # noqa: WPS433  imported from CODEX LOCAL tree

    profile_path = Path(os.environ.get("BETA1_PROFILE", DEFAULT_PROFILE))
    profile = json.loads(profile_path.read_text(encoding="utf-8-sig"))
    tokens = {role: os.environ["BETA_" + role.upper()] for role in ("operator", "engineer", "simulator")}
    data_dir = Path(os.environ.get("BETA1_DATA", Path(os.environ.get("LOCALAPPDATA", ".")) / "UGV-Beta1-DEMO"))
    host = os.environ.get("BETA1_BIND", "0.0.0.0")
    port = int(os.environ.get("BETA1_BACKEND_PORT", "5051"))
    # The extension is available only from the isolated loopback simulator.
    # Legacy external Backend worktrees remain compatible.
    if host == "127.0.0.1" and (backend_root / "beta1" / "demo_cycles.py").is_file():
        app = create_app(profile, tokens, data_dir, enable_demo_cycles=True)
    else:
        app = create_app(profile, tokens, data_dir)
    try:
        app.run(host=host, port=port, use_reloader=False, threaded=True)
    finally:
        app.extensions["beta1"][2]()


if __name__ == "__main__":
    main()
