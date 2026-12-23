"""Integrated loopback DEMO. One worker, three HTTP listeners."""
import json
import os
import secrets
import sys
import threading
import time
from contextlib import ExitStack
from pathlib import Path
from urllib.request import build_opener, ProxyHandler, Request

ROOT = Path(__file__).resolve().parent
SIM = ROOT / "BETA1-SIMULATOR"
RUN = SIM / "runtime" / "integrated"
HOST = "127.0.0.1"
BASE = "http://127.0.0.1:8765/api/beta1/"
PLANT = "http://127.0.0.1:5062/demo/plant"
http = build_opener(ProxyHandler({}))
sys.path[:0] = [str(SIM), str(ROOT / "deploy_snapshot_20261116/hmi/web_hmi"),
                str(ROOT / "hmi/beta1-frontend")]


def api(path="state", body=None):
    data = None if body is None else json.dumps(body).encode()
    req = Request(path if path == PLANT else BASE + path, data,
                  {"Content-Type": "application/json"})
    with http.open(req, timeout=3) as response:
        return json.load(response)


def wait(predicate, timeout=6):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        s = api()
        if s["transport"] != "DEMO":
            raise RuntimeError("Wrong transport")
        if s["fresh"] and predicate(s):
            return s
        time.sleep(.08)
    raise RuntimeError((s["phase"], s["pending"], s["ack"], s["stop"]))


def command(action):
    p = api("commands", {"action": action})
    s = wait(lambda s: (s["ack"] or {}).get("id") == p["id"])
    if not s["ack"]["ok"]:
        raise RuntimeError(s["ack"])
    return s


def safe_idle():
    s = wait(lambda s: s["pending"] is None and s["phase"] == "IDLE" and
             s["armed"] is False and not s["service"] and not s["traction_allowed"]
             and s["confirmed_brake"] == "APPLY" and s["telemetry"]["stopped"])
    p = api(PLANT)
    if not (p["hold"] and p["stopped"] and not p["armed"] and p["brake"] == "APPLY"):
        raise RuntimeError("Plant mismatch")
    print("DISARMED APPLY IDLE HOLD", p["position_m"], p["speed_mps"], flush=True)


def park():
    s = api()
    if s["transport"] != "DEMO":
        raise RuntimeError("Wrong transport")
    if (s["pending"] or s.get("engineering_active") or not s["fresh"]
            or s["phase"] in ("RUNNING", "STOPPING", "PAUSED")):
        s = command("STOP")
    if s["service"]:
        s = command("SERVICE_OFF")
    if s["phase"] != "IDLE" or s["armed"] or s["confirmed_brake"] != "APPLY":
        command("DISARM")
    safe_idle()


def verify():
    initial = wait(lambda s: not s['pending'])
    if initial['phase'] == 'STOPPED' and not initial['armed'] and initial['stop']:
        command('DISARM')
    safe_idle()
    if api(PLANT)["position_m"] != 0:
        raise RuntimeError("Expected HOME")
    try:
        command("ARM")
        for kind, target in [("GO_TO_MARKER", 2.5), ("RETURN_HOME", 0)]:
            mission = dict(name=kind, type=kind, map_id="ugv1-demo-corridor-25m")
            if target:
                mission["marker_id"] = 1
            plan = api("plan", mission)
            if plan["target_m"] != target:
                raise RuntimeError(plan)
            command("START")
            s = wait(lambda s: s["phase"] in ("COMPLETE", "STOPPED"), 40)
            p = api(PLANT)
            if not (s["phase"] == "COMPLETE" and s["ack"]["action"] == "COMPLETE"
                    and s["ack"]["ok"] and p["hold"] and p["stopped"] and p["brake"] == "APPLY"
                    and abs(p["position_m"]-target) <= plan["mission"]["params"]["tolerance_m"]):
                raise RuntimeError((p, s["ack"]))
            print(kind, plan["direction"], p["position_m"], "COMPLETE HOLD APPLY", flush=True)
    finally:
        park()


def serve():
    from werkzeug.serving import make_server
    from beta1 import create_app
    from beta1_simulator.owner_client import OwnerClient
    from beta1_simulator.plant import Plant
    from beta1_simulator.ui_server import create_ui
    import serve as frontend
    import logging
    logging.getLogger("werkzeug").setLevel(logging.WARNING)

    class QuietHandler(frontend.Handler):
        def log_message(self, fmt, *args):
            pass

    os.environ["NO_PROXY"] = "*"
    tokens = {r: secrets.token_hex(24) for r in ("operator", "simulator", "engineer")}
    if os.environ.get("BETA_ENGINEER"):
        tokens["engineer"] = os.environ["BETA_ENGINEER"]
    os.environ["BETA_OPERATOR"] = tokens["operator"]
    os.environ["BETA_ENGINEER"] = tokens["engineer"]
    profile = json.loads((SIM / "profile_corridor_25m.json").read_text(encoding="utf8"))
    backend = "http://127.0.0.1:5051"
    plant = Plant(profile)
    owner = OwnerClient(plant, backend=backend, token=tokens["simulator"])
    ui = create_ui(plant, owner, backend=backend, operator_token=tokens["operator"])
    with ExitStack() as stack:
        frontend.ReuseServer.allow_reuse_address = False
        web = stack.enter_context(frontend.ReuseServer((HOST, 8765), QuietHandler))
        app = create_app(profile, tokens, RUN / "data")
        stack.callback(app.extensions["beta1"][2])
        servers = [stack.enter_context(make_server(HOST, port, obj, threaded=True))
                   for port, obj in [(5051, app), (5062, ui)]] + [web]
        for server in servers:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            stack.callback(server.shutdown)
        owner.start()
        stack.callback(owner.stop)
        wait(lambda s: not s["pending"])
        ready = RUN / "ready"
        ready.write_text(str(os.getpid()))
        stack.callback(ready.unlink, missing_ok=True)
        while not (RUN / "stop").exists():
            time.sleep(.2)
        park()
    (RUN / "closed").touch()


if __name__ == "__main__":
    if sys.argv[1] == "serve":
        serve()
    elif sys.argv[1] == "verify":
        verify()
