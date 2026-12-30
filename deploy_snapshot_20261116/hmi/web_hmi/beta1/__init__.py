"""Flask integration for the Windows HMI worker."""
import hmac
import json
import threading
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, Flask, g, request

from .controller import Controller, Rejected, check
from .journal import Journal
from .engineering import Engineering


ALLOWED_TRANSPORTS = {"DEMO", "LIVE_READONLY", "LIVE_CONTROL"}
PROTECTIVE_ACTIONS = {"STOP", "DISARM"}
LIVE_CONTROL_ACTIONS = (
    "STOP", "DISARM", "ARM", "START", "PAUSE", "RESUME", "RESET",
    "SERVICE_ON", "SERVICE_OFF", "APPLY", "RELEASE", "CANCEL",
)


def live_control_contract():
    """Local admission contract; no physical command channel is bound."""
    return dict(
        motion_ready=False,
        protective_command_available=False,
        handshake=dict(backend_ready=True, owner_ready=False),
        command_permissions={
            action: dict(allowed=False, reason=("protective_channel_unavailable"
                                                if action in PROTECTIVE_ACTIONS
                                                else "physical_admission_unavailable"))
            for action in LIVE_CONTROL_ACTIONS
        },
    )


def install(app, profile, tokens, directory, transport="DEMO", enable_demo_cycles=False):
    check(set(tokens) == {"operator", "engineer", "simulator"} and len(set(tokens.values())) == 3
          and all(len(t) >= 16 and t.isascii() and not t.isspace() for t in tokens.values()))
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    path = root / "library.json"
    library = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
    restart = (root / "events.sqlite").exists()
    journal = Journal(root, transport=transport)
    if enable_demo_cycles and transport == "DEMO":
        from .demo_cycles import DemoCycleController
        c = DemoCycleController(profile, journal.emit, transport=transport)
    else:
        c = Controller(profile, journal.emit,
                       transport="LIVE_READONLY" if transport == "LIVE_CONTROL" else transport)
    eng = c.eng = Engineering(c, root)
    if restart:
        c.last_stop_diagnostic = journal.last_stop()
        c.halt("restart")
    if library.get("map_id") == profile["map_id"]:
        c.defaults = c.params(library["defaults"])
    missions = library.get("missions", {})
    lock = threading.RLock()
    bp = Blueprint("beta1", __name__, url_prefix="/api/beta1")

    def save(items, defaults):
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(dict(map_id=profile["map_id"], missions=items,
                                        defaults=defaults)), encoding="utf8")
        temp.replace(path)
        missions.clear()
        missions.update(items)
        c.defaults = defaults

    @bp.before_request
    def authorize():
        check(transport in ALLOWED_TRANSPORTS, "transport_unavailable", 503)
        header = request.headers.get("Authorization", "").encode()
        g.role = next((r for r,t in tokens.items() if hmac.compare_digest(
                       header, ("Bearer "+t).encode())), None)
        if g.role is None and transport == "LIVE_CONTROL":
            proof = request.headers.get("X-UGV-Observer-Proof", "")
            user = request.headers.get("X-UGV-Observer-User", "")
            if user and len(proof) == 64 and all(c in "0123456789abcdef" for c in proof):
                g.role = "observer"
        check(g.role, "unauthorized", 401)
        check((g.role == "simulator") == request.path.startswith("/api/beta1/owner/"),
              "forbidden", 403)
        if transport == "LIVE_CONTROL":
            check(not request.path.startswith("/api/beta1/owner/"), "owner_channel_unavailable", 503)
            if g.role == "observer" and request.method not in ("GET", "HEAD"):
                check(False, "forbidden", 403)
            if request.method not in ("GET", "HEAD"):
                allowed_write = (
                    request.path == "/api/beta1/commands"
                    or request.path == "/api/beta1/plan"
                    or request.path == "/api/beta1/defaults"
                    or request.path.startswith("/api/beta1/missions")
                )
                check(allowed_write, "physical_admission_unavailable", 503)
        if request.path.startswith("/api/beta1/engineering/"):
            check(g.role == "engineer", "forbidden", 403)
            check(transport == "DEMO", "readonly", 503)
        if transport == "LIVE_READONLY" and request.method != "GET":
            check(request.path.startswith("/api/beta1/owner/"), "readonly", 409)
        if request.method in ("POST", "PUT", "PATCH"):
            g.body = request.get_json(silent=True) if request.data else {}
            check(type(g.body) is dict)
            try:
                json.dumps(g.body, allow_nan=False)
            except ValueError:
                check(False)

    @bp.errorhandler(413)
    def too_large(exc):
        return {"error":{"code":"too_large"}}, 413

    @bp.errorhandler(Rejected)
    def error(exc):
        code, status = exc.args
        if getattr(g, "role", None):
            journal.emit(g.role, "rejected", dict(code=code, endpoint=request.endpoint),
                         request.path.startswith("/api/beta1/engineering/"))
        return {"error":{"code":code}}, status

    @bp.after_request
    def cache(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    @bp.get("/engineering/brakes/state")
    def brake_state():
        with lock:
            c.guard()
            result = eng.poll(request.headers.get("X-Brake-Request"))
            journal.emit(g.role, "brake_state_read",
                         dict(active=eng.active, lease_ms=result["lease_ms"]), True)
            return result

    @bp.post("/engineering/brakes/commands")
    def brake_command():
        with lock:
            c.guard()
            return eng.command(g.body, g.role), 202

    @bp.route("/engineering/brakes/calibration", methods=["GET", "PUT"])
    def calibration():
        with lock:
            c.guard()
            if request.method == "GET":
                journal.emit(g.role, "brake_calibration_read", dict(revision=eng.profile["revision"]), True)
                return eng.profile
            return eng.save(g.body, g.role)

    @bp.get("/state")
    @bp.get("/telemetry")
    def state():
        with lock:
            c.guard()
            result = c.state(g.role == "engineer")
            if transport == "LIVE_CONTROL":
                result.update(live_control_contract(), transport=transport,
                              pending=None, ack=None, phase="UNAVAILABLE",
                              stop_source=None, stop_diagnostic=None, last_stop_diagnostic=None)
                result["deployment"].update(transport=transport, live_control_ready=False,
                                            live_owner_connected=False, commands_blocked=True)
        return dict(result, **journal.status())

    @bp.post("/commands")
    def command():
        with lock:
            c.guard()
            action = g.body.get("action")
            if transport == "LIVE_CONTROL":
                check(isinstance(action, str) and action in LIVE_CONTROL_ACTIONS)
                bridge = app.extensions.get("live_bridge")
                if bridge is not None:
                    actor = {"id": 1, "username": g.role}
                    body, status = bridge.command(action, actor, g.role)
                    return body, status
                permission = live_control_contract()["command_permissions"][action]
                return dict(error=dict(code=permission["reason"]), action=action, stage="refused",
                            delivered=False, ack=None, physical_execution=None,
                            independent_stop_required=action in PROTECTIVE_ACTIONS), 503
            if transport == "LIVE_READONLY":
                check(False, "readonly", 409)
            return c.command(action, g.role), 202

    @bp.post("/owner/frame")
    def receive():
        with lock:
            c.receive(g.body)
        return {}

    @bp.get("/owner/request")
    def owner():
        with lock:
            c.guard()
            result = c.request()
            if c.pending and c.pending["action"] == "STOP":
                result["pending"] = dict(c.pending, calibration=eng.profile)
            return result

    @bp.post("/plan")
    def plan():
        with lock:
            if transport == "LIVE_CONTROL":
                bridge = app.extensions.get("live_bridge")
                if bridge is None:
                    check(False, "physical_admission_unavailable", 503)
                actor = {"id": 1, "username": g.role}
                body, status = bridge.prepare_mission(actor, g.role, g.body)
                return body, status
            selected = c.select(g.body)
            journal.emit(g.role, "plan", selected)
            return selected

    @bp.post("/cycle/plan")
    def cycle_plan():
        with lock:
            check(enable_demo_cycles and transport == "DEMO", "cycle_unavailable", 503)
            c.guard()
            return c.select_cycle(g.body)

    @bp.put("/defaults")
    def defaults():
        with library_lock:
            old = c.defaults
            save(missions.copy(), c.params(g.body))
            journal.emit(g.role, "settings", dict(old=old, new=c.defaults))
            return c.defaults

    library_lock = threading.Lock()

    @bp.route("/missions", methods=["GET", "POST"])
    @bp.post("/missions/import")
    @bp.route("/missions/<key>", methods=["GET", "PATCH", "DELETE"])
    @bp.get("/missions/<key>/export")
    @bp.post("/missions/<key>/copy")
    def library_api(key=None):
        with library_lock:
            old = missions.get(key)
            check(key is None or old, "missing", 404)
            if request.method == "GET":
                if key:
                    return old
                q = request.args.get("q", "").casefold()
                return [v for v in missions.values() if q in v["name"].casefold()]
            items = missions.copy()
            if request.method == "DELETE":
                del items[key]
                result = {}
            else:
                body = dict(old or {}, **g.body)
                if request.path.endswith("/import"):
                    check("params" in body)
                if old and "type" in g.body and old["type"] != body["type"]:
                    for k in ("marker_id", "m"):
                        if k not in g.body:
                            body.pop(k, None)
                ident = key if request.method == "PATCH" else uuid4().hex
                result = c.validate(dict(body, id=ident))
                items[ident] = result
            save(items, c.defaults)
            journal.emit(g.role, "library", dict(old=old, new=result))
            return result

    @bp.get("/logs/<level>")
    def logs(level):
        check(level in ("operator", "engineering"), "missing", 404)
        check(level == "operator" or g.role == "engineer", "forbidden", 403)
        return journal.export(level == "engineering", request.args, c.defaults)

    app.register_blueprint(bp)
    shutdown = threading.Event()

    def watchdog():
        while not shutdown.wait(.05):
            with lock:
                c.guard()

    thread = threading.Thread(target=watchdog, daemon=True)
    thread.start()

    def close():
        shutdown.set()
        thread.join()
        journal.close()

    app.extensions["beta1"] = (c, journal, close)


def create_app(*args, **kwargs):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 65536
    install(app, *args, **kwargs)
    return app
