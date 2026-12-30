#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = Path(__file__).resolve().parent
PAYLOAD = PKG / "payload"
FILES = (
    "BETA1-LIVE-CONTROL/start_backend.py",
    "BETA1-LIVE-CONTROL/owner_status.py",
    "BETA1-LIVE-CONTROL/gateway_live.py",
    "BETA1-LIVE-CONTROL/live_admission.py",
    "BETA1-LIVE-CONTROL/mission_api.py",
    "BETA1-LIVE-CONTROL/ugv-beta1-live-control-autostart.sh",
    "hmi/beta1-frontend/serve.py",
    "hmi/beta1-frontend/index.html",
    "hmi/beta1-frontend/static/adapter.js",
    "hmi/beta1-frontend/static/app.js",
    "hmi/beta1-frontend/static/profile.js",
    "hmi/beta1-frontend/static/engineering.js",
    "hmi/beta1-frontend/static/style.css",
    "deploy_snapshot_20261116/hmi/web_hmi/beta1/__init__.py",
)


def main():
    if PAYLOAD.exists():
        shutil.rmtree(PAYLOAD)
    hashes = {}
    for name in FILES:
        src = ROOT / name
        dest = PAYLOAD / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        data = src.read_bytes().replace(b"\r\n", b"\n")
        dest.write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    (PAYLOAD / "MANIFEST.json").write_text(
        json.dumps({"files": hashes}, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print("PAYLOAD_COPIED", len(hashes))


if __name__ == "__main__":
    main()
