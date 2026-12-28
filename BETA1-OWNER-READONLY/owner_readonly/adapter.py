"""Read physical Owner snapshots and publish LIVE_READONLY frames.

The adapter never POSTs to Owner, never opens serial, CAN, or GPIO, and never
executes ARM/START/RELEASE. Operator STOP POST is blocked by Backend. Internal
restart STOP may still be acknowledged only as a local Beta latch after Owner
still reports stop_latch. Other pending actions are NACKed readonly.
"""
from __future__ import annotations

import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .http_reader import LoopbackReader, OwnerUnavailable, _loopback
from .mapper import FrameRejected, map_owner_snapshots

DEFAULT_ENDPOINTS = {
    "telemetry": "http://127.0.0.1:8082/api/telemetry",
    "production_stop": "http://127.0.0.1:8084/api/production-stop",
    "diagnostics": "http://127.0.0.1:8084/api/owner-diagnostics",
    "externalnav": "http://127.0.0.1:8084/api/externalnav",
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


class BackendClient:
    def __init__(self, base, token, timeout=0.35):
        self.base = _loopback(base.rstrip("/"))
        self.token = token
        self.timeout = timeout
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def _call(self, path, body=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = Request(
            self.base + path,
            data=data,
            method="GET" if body is None else "POST",
            headers={
                "Authorization": "Bearer " + self.token,
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                raw = response.read(65537)
        except HTTPError as exc:
            raise OwnerUnavailable(f"backend {path}: HTTP {exc.code}") from exc
        except (URLError, OSError) as exc:
            raise OwnerUnavailable(f"backend {path}: {exc}") from exc
        if not raw:
            return {}
        return json.loads(raw)

    def request(self):
        return self._call("/owner/request")

    def frame(self, payload):
        return self._call("/owner/frame", payload)


class ReadOnlyAdapter:
    def __init__(self, reader, backend, *, clock=time.time_ns):
        self.reader = reader
        self.backend = backend
        self.clock = clock
        self.last_pending = None
        self.last_ack = None

    def observe(self):
        snapshots = {}
        errors = {}
        for name in ("telemetry", "production_stop", "diagnostics", "externalnav"):
            try:
                snapshots[name] = self.reader.get(name)
            except (OwnerUnavailable, KeyError) as exc:
                errors[name] = str(exc)
                snapshots[name] = None
        if snapshots.get("production_stop") is None:
            raise OwnerUnavailable("production_stop unavailable: " + errors.get("production_stop", ""))
        return snapshots, errors

    def decide_ack(self, pending, production_stop):
        if not pending or not isinstance(pending, dict) or not isinstance(pending.get("id"), str):
            return None
        action = pending.get("action")
        stop_latch = isinstance(production_stop, dict) and production_stop.get("stop_latch") is True
        if action == "STOP":
            return dict(id=pending["id"], ok=stop_latch, reason=None if stop_latch else "owner_stop_unconfirmed")
        return dict(id=pending["id"], ok=False, reason="readonly")

    def step(self):
        snapshots, errors = self.observe()
        pending = None
        try:
            pending = self.backend.request().get("pending")
        except OwnerUnavailable:
            pending = None
        ack = self.decide_ack(pending, snapshots["production_stop"])
        ts = self.clock() // 1_000_000
        try:
            frame = map_owner_snapshots(
                telemetry=snapshots.get("telemetry"),
                production_stop=snapshots.get("production_stop"),
                diagnostics=snapshots.get("diagnostics"),
                externalnav=snapshots.get("externalnav"),
                ts_ms=ts,
                ack=ack,
            )
        except FrameRejected as exc:
            raise OwnerUnavailable(str(exc)) from exc
        self.backend.frame(frame)
        self.last_pending = pending
        self.last_ack = ack
        return dict(frame=frame, errors=errors, pending=pending, ack=ack)

    def run(self, period_s=0.1, stop=None):
        while stop is None or not stop.is_set():
            try:
                self.step()
            except OwnerUnavailable:
                pass
            time.sleep(period_s)
