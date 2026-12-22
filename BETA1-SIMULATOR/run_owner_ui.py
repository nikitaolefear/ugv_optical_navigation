#!/usr/bin/env python3
"""Owner loop + interactive DEMO console."""
from __future__ import annotations

import json
import os
from pathlib import Path

from beta1_simulator.owner_client import OwnerClient
from beta1_simulator.plant import Plant
from beta1_simulator.ui_server import create_ui

HERE = Path(__file__).resolve().parent


def main() -> None:
    profile = json.loads((HERE / "profile_corridor_25m.json").read_text(encoding="utf-8"))
    plant = Plant(profile)
    backend = os.environ.get("BETA1_BACKEND_URL", "http://127.0.0.1:" + os.environ.get("BETA1_BACKEND_PORT", "5061"))
    owner = OwnerClient(plant, backend=backend, token=os.environ["BETA_SIMULATOR"])
    owner.start()
    app = create_ui(plant, owner, backend=backend, operator_token=os.environ["BETA_OPERATOR"])
    try:
        app.run(
            host=os.environ.get("BETA1_BIND", "0.0.0.0"),
            port=int(os.environ.get("BETA1_UI_PORT", "5062")),
            use_reloader=False,
            threaded=True,
        )
    finally:
        owner.stop()


if __name__ == "__main__":
    main()
