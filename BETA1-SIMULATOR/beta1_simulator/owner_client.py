"""Owner loop: poll Backend ≤100 ms, execute pending once, publish DEMO frames.

No serial, CAN, or MAVLink. Link loss zeros traction. DEMO never switches to LIVE.
"""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request

from .plant import Plant
from .telemetry import build_frame


class OwnerClient:
    def __init__(self, plant: Plant, *, backend: str, token: str, period_s: float = 0.05):
        self.plant = plant
        self.backend = backend.rstrip("/")
        self.token = token
        self.period_s = min(period_s, 0.1)
        self.last_ts = 0
        self.last_error = ""
        self.frames = 0
        self.running = False
        self._thread = None
        self.lock = threading.RLock()

    def start(self) -> None:
        self.running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.running = False
        if self._thread:
            self._thread.join(timeout=2)

    def _headers(self) -> dict:
        return {
            "Authorization": "Bearer " + self.token,
            "Content-Type": "application/json",
        }

    def _get(self, path: str) -> dict:
        req = urllib.request.Request(self.backend + path, headers=self._headers())
        with urllib.request.urlopen(req, timeout=0.12) as resp:
            return json.load(resp)

    def _post(self, path: str, body: dict) -> dict:
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            self.backend + path, data=data, headers=self._headers(), method="POST"
        )
        with urllib.request.urlopen(req, timeout=0.12) as resp:
            raw = resp.read()
            return json.loads(raw.decode("utf-8") or "{}")

    def _lost(self) -> None:
        # Do not hold a newly issued RELEASE if publishing its ACK failed.
        if self.plant.service and self.plant.confirmed_brake != "RELEASE":
            self.plant.brake = "APPLY"
        self.plant.note_link(False)

    def step(self) -> dict | None:
        with self.lock:
            if self.plant.faults["link_loss"]:
                self._lost()
                self.plant.tick(self.period_s)
                self.last_error = "LINK_LOSS"
                return None
            try:
                request = self._get("/api/beta1/owner/request")
                # Publish a protected boot frame before accepting any old request.
                pending = request.get("pending") or {}
                if self.frames or pending.get("action") == "STOP":
                    self.plant.apply_request(request)
                self.plant.tick(self.period_s)
                if self.plant.faults["stale_telemetry"]:
                    self._lost()
                    self.last_error = "STALE_TELEMETRY"
                    return None
                ts = max(self.last_ts + 1, int(time.time() * 1000))
                ack = self.plant.consume_ack()
                frame = build_frame(self.plant, ts_ms=ts, ack=ack)
                self._post("/api/beta1/owner/frame", frame)
                self.plant.confirmed_brake = frame["brake"]
                self.last_ts = ts
                self.frames += 1
                self.last_error = ""
                return frame
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
                self._lost()
                self.plant.tick(self.period_s)
                self.last_error = type(exc).__name__
                return None

    def _loop(self) -> None:
        while self.running:
            started = time.monotonic()
            self.step()
            delay = self.period_s - (time.monotonic() - started)
            if delay > 0:
                time.sleep(delay)
