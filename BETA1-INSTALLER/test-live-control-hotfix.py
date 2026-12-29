import ast
import base64
from email.message import Message
from http.client import HTTPConnection, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import subprocess
import tempfile
from threading import Thread
import unittest
from unittest.mock import Mock

REPO = Path(__file__).resolve().parents[1]


def definitions(path, *names, **context):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    exec(compile(tree, str(path), "exec"), context)
    return context


class Hotfix(unittest.TestCase):
    def test_transaction(self):
        artifact = Path(__file__).resolve().parents[1] / "ugv-beta1-live-control-hotfix.sh"
        runtime = artifact.read_text(encoding="utf-8").split("\n", 2)[2].rsplit("\nUGV_HOTFIX\n", 1)[0]
        ctx = {"__name__": "hotfix_test"}
        exec(runtime, ctx)
        entries = ctx["load"]()
        self.assertEqual(len(entries), 4)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, (before, _) in entries.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(before)
            commands = Mock()
            site = root / "site.conf"
            nginx = (b"baseline", b"with-authentication-proof")
            site.write_bytes(nginx[0])
            ctx.update(ROOT=root, SITE=site, systemctl=commands, health=Mock(),
                       nginx_check=Mock(), check_role=Mock())
            for target in (1, 0):
                ctx["change"](entries, dict.fromkeys(entries, 1 - target), target, nginx, 1 - target)
                self.assertTrue(all((root / name).read_bytes() == pair[target]
                                    for name, pair in entries.items()))
                self.assertEqual(site.read_bytes(), nginx[target])
            ctx["health"].side_effect = RuntimeError("health failure")
            with self.assertRaisesRegex(RuntimeError, "health failure"):
                ctx["change"](entries, dict.fromkeys(entries, 0), 1, nginx, 0)
            self.assertTrue(all((root / name).read_bytes() == pair[0]
                                for name, pair in entries.items()))
            self.assertEqual(site.read_bytes(), nginx[0])
            for call in commands.call_args_list:
                self.assertIn(call.args, (("restart", *ctx["UNITS"]), ("reload", "nginx")))

    def test_gateway_role_is_observer_only(self):
        names = ("X-UGV-Observer-Proof", "X-UGV-Observer-User")
        sanitize = definitions(REPO / "hmi/beta1-frontend/serve.py", "observer_headers",
                               OBSERVER_HEADERS=names)["observer_headers"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            role = definitions(REPO / "BETA1-LIVE-CONTROL/start_backend.py", "observer_role",
                               ROOT=root, re=re, secrets=secrets)["observer_role"]
            token = "1" * 64
            config = root / ".observer-proxy.conf"
            self.assertIsNone(role(token, "authenticated"))
            config.write_text(f'proxy_set_header X-UGV-Observer-Proof "{token}";\n', encoding="ascii")
            for proof, user in (("", ""), ("0" * 64, "forged"), (token, ""), (token + ",forged", "admin")):
                self.assertIsNone(role(proof, user))
            self.assertEqual(role(token, "operator"), "observer")
            headers = Message()
            headers[names[0]] = token
            headers[names[1]] = "authenticated"
            self.assertEqual(sanitize(headers), dict(zip(names, (token, "authenticated"))))
            headers[names[0].lower()] = "forged"
            self.assertEqual(sanitize(headers), {})

    def test_exact_vhost_layout(self):
        ctx = {"__name__": "installer"}
        exec((REPO / "BETA1-INSTALLER/live-control-hotfix-runtime.py").read_text(), ctx)
        renderer = definitions(REPO / "BETA1-INSTALLER/live-control-installer-runtime.py",
                               "ssl_site", re=re, Path=Path,
                               AUTH=Path("/etc/nginx/ugv-beta1-readonly.htpasswd"))["ssl_site"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cert = root / "cert"
            cert.touch()
            site = root / "site"
            baseline = renderer(str(cert), str(cert)).encode("ascii")
            site.write_bytes(baseline)
            # Only the ownership check is simulated on an unprivileged test host.
            class Site:
                def lstat(self):
                    return type("Info", (), {"st_uid": 0, "st_mode": site.stat().st_mode})()

                def read_bytes(self):
                    return site.read_bytes()

            ctx.update(ROOT=root, SITE=Site())
            (before, after), state = ctx["nginx_layout"]()
            self.assertEqual((before, state), (baseline, 0))
            self.assertIn(b"proxy_set_header X-UGV-Observer-User $remote_user;", after)
            self.assertIn(b'auth_basic "UGV LIVE Control";', after)
            site.write_bytes(after)
            self.assertEqual(ctx["nginx_layout"](), ((before, after), 1))
            site.write_bytes(after.replace(b'auth_basic "UGV LIVE Control";', b"auth_basic off;"))
            with self.assertRaisesRegex(RuntimeError, "UNRECOGNIZED_8445_SITE"):
                ctx["nginx_layout"]()

    @unittest.skipUnless(os.environ.get("NGINX_BIN"), "set NGINX_BIN for isolated HTTPS integration")
    def test_https_replaces_untrusted_headers(self):
        frontend = {"__name__": "test_frontend"}
        path = REPO / "hmi/beta1-frontend/serve.py"
        frontend["__file__"] = str(path)
        exec(compile(path.read_bytes(), str(path), "exec"), frontend)
        frontend["HMI_PROFILE"] = "LIVE_CONTROL"
        frontend["operator_token"] = lambda: ""
        proof_header = "X-UGV-Observer-Proof"
        user_header = "X-UGV-Observer-User"
        token = secrets.token_hex(32)
        commands = {"STOP": {"allowed": False}, "DISARM": {"allowed": False}}

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            proof = root / ".observer-proxy.conf"
            proof.write_text(f'proxy_set_header {proof_header} "{token}";\n')
            role = definitions(REPO / "BETA1-LIVE-CONTROL/start_backend.py", "observer_role",
                               ROOT=root, re=re, secrets=secrets)["observer_role"]

            class Backend(BaseHTTPRequestHandler):
                def do_GET(self):
                    body = json.dumps({
                        "transport": "LIVE_CONTROL", "motion_ready": False,
                        "protective_command_available": False, "command_permissions": commands,
                        "authenticated_role": role(self.headers.get(proof_header, ""),
                                                   self.headers.get(user_header, "")),
                    }).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(body)

            backend = ThreadingHTTPServer(("127.0.0.1", 0), Backend)
            frontend["BACKEND_PORT"] = backend.server_port
            front = ThreadingHTTPServer(("127.0.0.1", 0), frontend["Handler"])
            for server in (backend, front):
                Thread(target=server.serve_forever, daemon=True).start()
                self.addCleanup(server.server_close)
                self.addCleanup(server.shutdown)

            with socket.socket() as reserve:
                reserve.bind(("127.0.0.1", 0))
                https_port = reserve.getsockname()[1]
            cert, key = root / "cert.pem", root / "key.pem"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                            "-subj", "/CN=localhost", "-days", "1", "-keyout", str(key),
                            "-out", str(cert)], check=True, capture_output=True)
            password = "isolated-pass"
            hashed = subprocess.check_output(["openssl", "passwd", "-apr1", password], text=True)
            auth = root / "auth"
            auth.write_text("test-observer:" + hashed)
            renderer = definitions(REPO / "BETA1-INSTALLER/live-control-installer-runtime.py",
                                   "ssl_site", re=re, Path=Path, AUTH=auth)["ssl_site"]
            site = renderer(str(cert), str(key)).replace("192.168.110.60:8445", f"127.0.0.1:{https_port}")
            site = site.replace("192.168.110.0/24", "127.0.0.1/32").replace(":8767", f":{front.server_port}")
            site = site.replace('proxy_set_header Authorization "";', 'proxy_set_header Authorization "";\n'
                                f"include {proof};\nproxy_set_header {user_header} $remote_user;")
            conf = root / "nginx.conf"
            conf.write_text("pid nginx.pid;\nerror_log stderr error;\nevents {}\nhttp {\n"
                            "access_log off;\nclient_body_temp_path body;\nproxy_temp_path proxy;\n"
                            "fastcgi_temp_path fastcgi;\nuwsgi_temp_path uwsgi;\nscgi_temp_path scgi;\n"
                            + site + "\n}\n")
            nginx = [os.environ["NGINX_BIN"], "-p", str(root) + "/", "-c", str(conf)]
            subprocess.run([*nginx, "-t"], check=True, capture_output=True)
            subprocess.run(nginx, check=True, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=5)
            try:
                tls = ssl.create_default_context(cafile=str(cert))

                def get(conn, headers):
                    try:
                        conn.request("GET", "/hmi/profile", headers=headers)
                        response = conn.getresponse()
                        data = json.loads(response.read()) if response.status == 200 else {}
                        return response.status, data
                    finally:
                        conn.close()

                fake = {proof_header: "0" * 64, user_header: "operator"}
                self.assertEqual(get(HTTPSConnection("localhost", https_port, context=tls), fake)[0], 401)
                credentials = base64.b64encode(f"test-observer:{password}".encode()).decode()
                status, profile = get(HTTPSConnection("localhost", https_port, context=tls),
                                      {**fake, "Authorization": "Basic " + credentials})
                self.assertEqual((status, profile["role"], profile["commands_allowed"]), (200, "observer", False))
                self.assertIsNone(get(HTTPConnection("127.0.0.1", front.server_port), fake)[1]["role"])
            finally:
                subprocess.run([*nginx, "-s", "quit"], check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
