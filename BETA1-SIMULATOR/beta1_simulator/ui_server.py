"""Interactive DEMO plant console. Not the CURSOR №1 production Frontend."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_from_directory

from .owner_client import OwnerClient
from .plant import Plant

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"


def create_ui(plant: Plant, owner: OwnerClient, *, backend: str, operator_token: str) -> Flask:
    app = Flask(__name__, static_folder=str(STATIC), static_url_path="/static")

    def backend_call(path, method="GET", body=None, token=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Authorization": "Bearer " + (token or operator_token)}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(backend.rstrip("/") + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=3) as resp:
                raw = resp.read()
                ctype = resp.headers.get("Content-Type", "")
                if "json" in ctype:
                    return json.loads(raw.decode("utf-8") or "null"), resp.status
                return raw, resp.status
        except urllib.error.HTTPError as exc:
            payload = exc.read()
            try:
                return json.loads(payload.decode("utf-8")), exc.code
            except Exception:
                return {"error": {"code": "http", "status": exc.code}}, exc.code

    @app.get("/")
    def index():
        return send_from_directory(STATIC, "index.html")

    @app.get("/demo/plant")
    def plant_state():
        snap = plant.snapshot_motion()
        snap["owner_frames"] = owner.frames
        snap["owner_error"] = owner.last_error
        snap["label"] = "DEMO"
        return jsonify(snap)

    @app.post("/demo/fault")
    def fault():
        body = request.get_json(silent=True) or {}
        name = body.get("name")
        enabled = bool(body.get("enabled", True))
        if name == "clear":
            plant.clear_faults()
        else:
            plant.set_fault(name, enabled)
        return jsonify(plant.snapshot_motion())

    @app.post("/demo/operator")
    def operator():
        body = request.get_json(silent=True) or {}
        action = body.get("action")
        if action == "PLAN":
            payload, status = backend_call("/api/beta1/plan", "POST", body.get("mission"))
            return jsonify(payload), status
        payload, status = backend_call("/api/beta1/commands", "POST", {"action": action})
        return jsonify(payload), status

    @app.get("/demo/backend-state")
    def backend_state():
        payload, status = backend_call("/api/beta1/state")
        return jsonify(payload), status

    @app.get("/demo/logs/<level>")
    def logs(level):
        token = os.environ.get("BETA_ENGINEER") if level == "engineering" else operator_token
        fmt = request.args.get("format", "json")
        path = f"/api/beta1/logs/{level}?format={fmt}"
        payload, status = backend_call(path, token=token)
        if isinstance(payload, (bytes, bytearray)):
            mime = "application/zip" if fmt == "zip" else "application/octet-stream"
            return Response(payload, status=status, mimetype=mime)
        # Full engineering history can starve the 50 ms Owner loop (GIL + TTL 500 ms).
        # Interactive JSON shows the latest window; ZIP remains the full export.
        if fmt == "json" and isinstance(payload, list) and len(payload) > 200:
            payload = payload[-200:]
        return jsonify(payload), status

    return app


def main() -> None:
    raise SystemExit("UI is started by run_beta1_demo.py")


if __name__ == "__main__":
    main()
