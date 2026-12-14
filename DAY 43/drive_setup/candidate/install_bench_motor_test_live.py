#!/usr/bin/env python3
"""Live install minimal DAY43 bench Motor Test path on current Owner package.

Requires sudo. Does not open a second serial. Does not change VESC config.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

BOOT = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
PAYLOAD = Path("/var/lib/ugv-day30-4e59f5a/payload")
OWNER = PAYLOAD / "owner"
STOP = OWNER / "stop_latch_test"
SRC_DIR = Path(__file__).resolve().parent
NGINX = Path("/etc/nginx/conf.d/ugv-hmi.conf")
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-bench-service.conf")


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.check_call(cmd)


def write(path: Path, text: str, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.chmod(tmp, mode)
    os.replace(tmp, path)
    print("WROTE", path)


def patch_server():
    path = STOP / "server.py"
    text = path.read_text(encoding="utf-8")
    marker = "DAY43_BENCH_POST"
    if marker in text:
        print("server.py already patched")
        return
    old = """    @app.before_request
    def guard():
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            return jsonify(error='LEGACY_CONTROL_DISABLED',
                           detail='8084 доступний лише для читання. Керування через авторизований HMI.'), 403
"""
    new = f"""    @app.before_request
    def guard():
        # {marker}: loopback bench service posts only.
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            if (request.path.startswith('/api/bench/') and
                    request.remote_addr in ('127.0.0.1', '::1', 'localhost')):
                return None
            return jsonify(error='LEGACY_CONTROL_DISABLED',
                           detail='8084 доступний лише для читання. Керування через авторизований HMI.'), 403
"""
    if old not in text:
        raise SystemExit("server.py guard block not found")
    write(path, text.replace(old, new, 1))


def patch_hold_runner():
    path = STOP / "hold_runner.py"
    text = path.read_text(encoding="utf-8")
    if "DAY43_BENCH_MOTOR_TEST" in text:
        print("hold_runner.py already patched")
        return

    import_anchor = "from stop_latch_test.hold_bench import HoldBench, hold_sender\n"
    if import_anchor not in text:
        raise SystemExit("hold_runner import anchor missing")
    text = text.replace(
        import_anchor,
        import_anchor
        + "from stop_latch_test.bench_motor_test import BenchMotorTest  # DAY43_BENCH_MOTOR_TEST\n",
        1,
    )

    # Create global controller near top of main after parser setup is hard;
    # instead inject after production object exists and before channel.start,
    # and wrap owner_tick.
    wrap_anchor = "        reader.bench_tick = owner_tick\n        if args.first_motion_traction:"
    if wrap_anchor not in text:
        # live file may already have first_motion block; try without assuming next line
        wrap_anchor = "        reader.bench_tick = owner_tick\n"
        if text.count(wrap_anchor) < 1:
            raise SystemExit("hold_runner bench_tick anchor missing")
        # only first assignment before channel
        idx = text.find(wrap_anchor)
        # find the one just before first_motion or stop_operations
        candidates = []
        start = 0
        while True:
            i = text.find(wrap_anchor, start)
            if i < 0:
                break
            candidates.append(i)
            start = i + 1
        # use last occurrence before stop_operations
        stop_i = text.find("        stop_operations = {'STOP_STATUS': production.status}")
        idx = max(i for i in candidates if stop_i < 0 or i < stop_i)
        insert = (
            "        reader.bench_tick = owner_tick\n"
            "        # DAY43_BENCH_MOTOR_TEST\n"
            "        bench_mt = BenchMotorTest()\n"
            "        bench_mt.enable(bool(args.isolated_brake_cycle))\n"
            "        _owner_tick = owner_tick\n"
            "        def owner_tick(fd):\n"
            "            _owner_tick(fd)\n"
            "            guards = dict(\n"
            "                service_enabled=bool(args.isolated_brake_cycle),\n"
            "                sole_serial=True,\n"
            "                disarmed=(not bool(reader.messages.get('HEARTBEAT') and\n"
            "                    (reader.messages['HEARTBEAT'][1].base_mode & 128))),\n"
            "                inhibit=os.path.isfile(args.inhibit_file),\n"
            "                hold_mode=True,\n"
            "                stop_latched=bool(getattr(production, 'committed_latch', False) or\n"
            "                    (hasattr(production, 'core') and production.core.snapshot().stop_latch)),\n"
            "            )\n"
            "            try:\n"
            "                hb = reader.messages.get('HEARTBEAT')\n"
            "                if hb is not None:\n"
            "                    guards['hold_mode'] = (hb[1].custom_mode == 4)\n"
            "                    guards['disarmed'] = not bool(hb[1].base_mode & 128)\n"
            "            except Exception:\n"
            "                pass\n"
            "            bench_mt.tick(fd, encoder, guards=guards)\n"
            "        reader.bench_tick = owner_tick\n"
            "        page_app_bench_mt = bench_mt\n"
        )
        text = text[:idx] + insert + text[idx + len(wrap_anchor) :]
    else:
        text = text.replace(
            wrap_anchor,
            "        reader.bench_tick = owner_tick\n"
            "        # DAY43_BENCH_MOTOR_TEST\n"
            "        bench_mt = BenchMotorTest()\n"
            "        bench_mt.enable(bool(args.isolated_brake_cycle))\n"
            "        _owner_tick = owner_tick\n"
            "        def owner_tick(fd):\n"
            "            _owner_tick(fd)\n"
            "            guards = dict(\n"
            "                service_enabled=bool(args.isolated_brake_cycle),\n"
            "                sole_serial=True,\n"
            "                disarmed=True,\n"
            "                inhibit=os.path.isfile(args.inhibit_file),\n"
            "                hold_mode=True,\n"
            "                stop_latched=True,\n"
            "            )\n"
            "            try:\n"
            "                hb = reader.messages.get('HEARTBEAT')\n"
            "                if hb is not None:\n"
            "                    guards['hold_mode'] = (hb[1].custom_mode == 4)\n"
            "                    guards['disarmed'] = not bool(hb[1].base_mode & 128)\n"
            "                if production is not None:\n"
            "                    snap = production.status(0, 'diagnostic', '')\n"
            "                    guards['stop_latched'] = bool(snap.get('stop_latch'))\n"
            "            except Exception:\n"
            "                pass\n"
            "            bench_mt.tick(fd, encoder, guards=guards)\n"
            "        reader.bench_tick = owner_tick\n"
            "        page_app_bench_mt = bench_mt\n"
            "        if args.first_motion_traction:",
            1,
        )

    route_anchor = "    page = make_server('127.0.0.1', 8084, page_app, threaded=True)\n"
    if route_anchor not in text:
        raise SystemExit("hold_runner page server anchor missing")
    if "api/bench/motor-test" in text:
        print("routes already present")
    else:
        routes = '''    # DAY43_BENCH_MOTOR_TEST routes (loopback POST via server.py guard)
    def _bench_mt():
        return page_app_bench_mt
    @page_app.post('/api/bench/motor-test')
    def bench_motor_test_route():
        from flask import request as _req
        body = _req.get_json(silent=True) or {}
        return jsonify(_bench_mt().request_motor_test(
            body.get('motor'), float(body.get('throttle_pct', 5)), float(body.get('duration_s', 1))))
    @page_app.post('/api/bench/param-set')
    def bench_param_set_route():
        from flask import request as _req
        body = _req.get_json(silent=True) or {}
        return jsonify(_bench_mt().request_param_set(body.get('name'), float(body.get('value'))))
    @page_app.get('/api/bench/motor-test/status')
    def bench_motor_test_status():
        return jsonify(_bench_mt().status())
    @page_app.post('/api/bench/brakes/<action>')
    def bench_brakes_route(action):
        from flask import request as _req
        if production is None:
            return jsonify(ok=False, reason='BRAKE_CONTROL_UNAVAILABLE'), 503
        op = {'apply': 'BRAKE_APPLY', 'release': 'BRAKE_RELEASE', 'keep': 'BRAKE_WEB_KEEP'}.get(action)
        if op is None:
            return jsonify(ok=False, reason='INVALID_ACTION'), 404
        body = _req.get_json(silent=True) or {}
        request_id = body.get('request_id') or __import__('uuid').uuid4().hex
        actor_id = int(body.get('actor_id') or 43)
        actor = str(body.get('actor') or 'day43-bench')
        reply = production.web_brake(op, actor_id, actor, request_id)
        return jsonify(dict(reply, ok=reply.get('state') == 'REQUESTED'))
'''
        text = text.replace(route_anchor, routes + route_anchor, 1)

    write(path, text)


def install_module():
    src = SRC_DIR / "bench_motor_test.py"
    if not src.is_file():
        # when copied to /tmp
        src = Path("/tmp/bench_motor_test.py")
    dst = STOP / "bench_motor_test.py"
    shutil.copy2(src, dst)
    os.chmod(dst, 0o644)
    print("COPIED", dst)


def patch_nginx():
    text = NGINX.read_text(encoding="utf-8")
    if "location = /api/pixhawk/brakes/release" in text:
        print("nginx already has brakes release")
        return
    marker = "    location = /api/pixhawk/brakes/status {"
    if marker not in text:
        raise SystemExit("nginx status location missing")
    block = """    location = /api/pixhawk/brakes/status {
        if ($request_uri !~ "^/api/pixhawk/brakes/status([?]|$)") { return 404; }
        if ($request_method !~ "^(GET|HEAD)$") { return 405; }
        proxy_pass http://127.0.0.1:8083/api/pixhawk/brakes/status;
    }

    location = /api/pixhawk/brakes/release {
        if ($request_uri !~ "^/api/pixhawk/brakes/release([?]|$)") { return 404; }
        if ($request_method !~ "^(POST)$") { return 405; }
        proxy_pass http://127.0.0.1:8083/api/pixhawk/brakes/release;
    }
    location = /api/pixhawk/brakes/apply {
        if ($request_uri !~ "^/api/pixhawk/brakes/apply([?]|$)") { return 404; }
        if ($request_method !~ "^(POST)$") { return 405; }
        proxy_pass http://127.0.0.1:8083/api/pixhawk/brakes/apply;
    }
    location = /api/pixhawk/brakes/keep {
        if ($request_uri !~ "^/api/pixhawk/brakes/keep([?]|$)") { return 404; }
        if ($request_method !~ "^(POST)$") { return 405; }
        proxy_pass http://127.0.0.1:8083/api/pixhawk/brakes/keep;
    }
"""
    # replace the existing status-only block with extended block
    import re

    text2, n = re.subn(
        r"    location = /api/pixhawk/brakes/status \{.*?\n    \}\n",
        block,
        text,
        count=1,
        flags=re.S,
    )
    if n != 1:
        raise SystemExit("failed to patch nginx brakes locations")
    write(NGINX, text2)


def install_dropin():
    conf = f"""# DAY43 bench service Owner — isolated WEB MANUAL for boot {BOOT}
[Service]
ExecStart=
ExecStart=/opt/ugv-disarm/venv-owner/bin/python -u -m stop_latch_test.hold_runner \\
  --journal /home/ugvs2/.local/state/ugv-hmi/hold-bench.jsonl \\
  --web-disarm-socket /run/ugv-pixhawk-control/backend.sock \\
  --web-disarm-db /var/lib/ugv-pixhawk/disarm.sqlite3 \\
  --web-disarm-client-uid ${{UGV_GATEWAY_UID}} \\
  --web-disarm-client-gid ${{UGV_OWNER_RPC_GID}} \\
  --inhibit-file /run/ugv-disarm-policy/inhibit \\
  --externalnav-observe-only \\
  --observe-brake-pwm \\
  --diagnostic-params \\
  --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL \\
  --functional-brake-boot-id {BOOT}
WorkingDirectory=/var/lib/ugv-day30-4e59f5a/payload/owner
Environment=PYTHONPATH=/var/lib/ugv-day30-4e59f5a/payload/owner:/var/lib/ugv-day30-4e59f5a/payload/optical:/var/lib/ugv-day30-4e59f5a/payload
"""
    write(DROPIN, conf)


def main():
    if os.geteuid() != 0:
        raise SystemExit("need root")
    live = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
    if live != BOOT:
        raise SystemExit(f"boot mismatch installer={BOOT} live={live}")
    install_module()
    patch_server()
    patch_hold_runner()
    patch_nginx()
    install_dropin()
    run(["nginx", "-t"])
    run(["systemctl", "reload", "nginx"])
    run(["systemctl", "daemon-reload"])
    run(["systemctl", "restart", "ugv-hmi.service"])
    print("INSTALL_OK", live)


if __name__ == "__main__":
    main()
