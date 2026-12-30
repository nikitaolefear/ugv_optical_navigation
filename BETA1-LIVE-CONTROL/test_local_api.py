import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "deploy_snapshot_20261116/hmi/web_hmi"
sys.path.insert(0, str(BACKEND))
from beta1 import create_app


class LocalProxy(unittest.TestCase):
    def test_refusal_crosses_real_http_boundary(self):
        frontend = ROOT / "hmi/beta1-frontend/serve.py"
        spec = importlib.util.spec_from_file_location("local_hmi", frontend)
        proxy = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(proxy)
        tokens = {x: x * 4 for x in ("operator", "engineer", "simulator")}
        with tempfile.TemporaryDirectory() as data, patch.dict(os.environ, {"BETA_OPERATOR": tokens["operator"]}):
            profile = json.loads((BACKEND / "beta1/demo.json").read_text(encoding="utf-8-sig"))
            app = create_app(profile, tokens, data, transport="LIVE_CONTROL")
            backend = make_server("127.0.0.1", 0, app)
            proxy.BACKEND_PORT = backend.server_port
            proxy.HMI_PROFILE = "LIVE_CONTROL"
            proxy.HMI_FIXTURES = False
            with backend, proxy.ReuseServer(("127.0.0.1", 0), proxy.Handler) as hmi:
                for server in (backend, hmi):
                    threading.Thread(target=server.serve_forever, daemon=True).start()
                try:
                    origin = f"http://127.0.0.1:{hmi.server_address[1]}"
                    login = Request(origin + "/hmi/operator/login",
                                    json.dumps({"secret": tokens["operator"]}).encode(),
                                    {"Content-Type": "application/json"})
                    with urlopen(login, timeout=3) as response:
                        cookie = response.headers.get("Set-Cookie", "").split(";", 1)[0]
                    root = origin + "/api/beta1"
                    with urlopen(Request(root + "/state", headers={"Cookie": cookie}), timeout=3) as response:
                        self.assertFalse(json.load(response)["motion_ready"])
                    denied = Request(root + "/commands", json.dumps({"action": "START"}).encode(),
                                     {"Content-Type": "application/json"})
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(denied, timeout=3)
                    self.assertEqual(caught.exception.code, 403)
                    for action in ("STOP", "DISARM", "START"):
                        request = Request(root + "/commands", json.dumps({"action": action}).encode(),
                                          {"Content-Type": "application/json", "Cookie": cookie})
                        with self.assertRaises(HTTPError) as caught:
                            urlopen(request, timeout=3)
                        with caught.exception as response:
                            self.assertEqual(response.code, 503)
                            result = json.load(response)
                        self.assertFalse(result["delivered"])
                        self.assertIsNone(result["ack"])
                        self.assertEqual(result["independent_stop_required"], action != "START")
                finally:
                    hmi.shutdown()
                    backend.shutdown()
                    app.extensions["beta1"][2]()
