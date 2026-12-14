"""Offline-ready Motor Test journal schema (Owner-side).

Records COMMAND_ACK / ARM-DISARM / SERVO2-3 / VESC fields when wired by
live_hold_runner. No TX. Used for DAY44 acceptance logging.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path


class MotorTestJournal:
    def __init__(self, path: str | Path | None = None, max_events: int = 500):
        self.path = Path(path) if path else None
        self.max_events = max_events
        self.lock = threading.RLock()
        self.events: list[dict] = []

    def record(self, kind: str, **fields) -> dict:
        ev = {"t": time.time(), "kind": kind, **fields}
        with self.lock:
            self.events.append(ev)
            if len(self.events) > self.max_events:
                self.events = self.events[-self.max_events :]
            if self.path is not None:
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(ev, ensure_ascii=False) + "\n")
        return ev

    def snapshot(self) -> dict:
        with self.lock:
            return {"events": list(self.events), "n": len(self.events)}
