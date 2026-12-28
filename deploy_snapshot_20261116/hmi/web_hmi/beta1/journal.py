from contextlib import closing
import csv
import io
import json
import queue
import shutil
import sqlite3
import threading
import zipfile
from uuid import uuid4

from .controller import now, check

VERSION = "beta1.0"
# Diagnostic archive is deliberately structured. No raw text, arbitrary keys or files.
SAFE = set(("ts_ms armed stopped safe localized oriented position_m speed_mps inhibit watchdog_ok "
            "estop pwm_l_us pwm_r_us voltage_v current_a power_w soc_pct temp_c duty rpm motor_a "
            "battery_a hz yaw_deg heartbeat ekf3 command_ack failsafe gpio17 rx tx fault "
            "forward_mps reverse_mps accel_mps2 decel_mps2 tolerance_m").split())


class Journal:
    def __init__(self, root, capacity=50000, transport="DEMO"):
        self.root = root
        self.db = root / "events.sqlite"
        self.capacity = capacity
        self.transport = transport
        self.boot = uuid4().hex
        self.started = now()
        self.queue = queue.Queue(1024)
        self.lost = self.rotated = 0
        self.free = shutil.disk_usage(root).free
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("CREATE TABLE IF NOT EXISTS events(n INTEGER PRIMARY KEY AUTOINCREMENT,"
                        "ts INTEGER, eng INTEGER, body TEXT)")
            con.execute("CREATE TABLE IF NOT EXISTS boots(id TEXT PRIMARY KEY, elapsed INTEGER)")
            con.execute("CREATE TABLE IF NOT EXISTS last_stop(id INTEGER PRIMARY KEY, body TEXT NOT NULL)")
            con.execute("INSERT INTO boots VALUES(?,0)", (self.boot,))
            con.execute("CREATE TABLE IF NOT EXISTS totals(count INTEGER, distance REAL, duration INTEGER)")
            if not con.execute("SELECT 1 FROM totals").fetchone():
                con.execute("INSERT INTO totals VALUES(0,0,0)")
        self.worker = threading.Thread(target=self.write, daemon=True)
        self.worker.start()
        self.emit("system", "boot", {})

    def emit(self, actor, category, details, engineering=False):
        try:
            self.queue.put_nowait((engineering, dict(ts_ms=now(), boot=self.boot,
                version=VERSION, transport=self.transport, actor=actor, category=category, details=details)))
        except queue.Full:
            self.lost += 1

    def write(self):
        with closing(sqlite3.connect(self.db)) as con, con:
            while True:
                item = self.queue.get()
                try:
                    if item is None:
                        return
                    eng, event = item
                    with con:
                        n = con.execute("INSERT INTO events(ts,eng,body) VALUES(?,?,?)",
                            (event["ts_ms"], eng, json.dumps(event))).lastrowid
                        con.execute("UPDATE boots SET elapsed=? WHERE id=?",
                                    (max(0, event["ts_ms"]-self.started), self.boot))
                        if event["category"] == "stop":
                            diagnostic = event["details"].get("diagnostic")
                            if diagnostic and diagnostic["reason"] != "restart":
                                # One retained non-restart incident, independent of log rotation.
                                con.execute("INSERT OR REPLACE INTO last_stop VALUES(1,?)",
                                            (json.dumps(diagnostic),))
                        if event["category"] == "mission":
                            d = event["details"]
                            con.execute("UPDATE totals SET count=count+1,distance=distance+?,"
                                        "duration=duration+?", (d["distance_m"], d["duration_ms"]))
                        self.rotated += con.execute("DELETE FROM events WHERE n<=?",
                                                    (n-self.capacity,)).rowcount
                    if n % 100 == 0:
                        self.free = shutil.disk_usage(self.root).free
                except (sqlite3.Error, OSError, ValueError, TypeError):
                    self.lost += 1
                finally:
                    self.queue.task_done()

    def close(self):
        if not self.worker.is_alive():
            return
        self.queue.put(None)
        self.worker.join()

    def last_stop(self):
        with closing(sqlite3.connect(self.db)) as con:
            row = con.execute("SELECT body FROM last_stop WHERE id=1").fetchone()
        return json.loads(row[0]) if row else None

    def status(self):
        with closing(sqlite3.connect(self.db)) as con, con:
            prior = con.execute("SELECT COALESCE(SUM(elapsed),0) FROM boots WHERE id<>?",
                                (self.boot,)).fetchone()[0]
            count, distance, duration = con.execute("SELECT * FROM totals").fetchone()
        return dict(stats=dict(runtime_ms=prior+now()-self.started, missions=count, distance_m=distance, mission_ms=duration),
                    log=dict(lost=self.lost, rotated=self.rotated, free_bytes=self.free,
                             queued=self.queue.qsize()))

    def export(self, engineering, args, defaults):
        try:
            start, end = int(args.get("from_ms", 0)), int(args.get("to_ms", 2**63-1))
        except ValueError:
            check(False)
        check(0 <= start <= end < 2**63)
        fmt = args.get("format", "json")
        check(fmt in ("csv", "jsonl", "json") or engineering and fmt == "zip")
        with closing(sqlite3.connect(self.db)) as con, con:
            rows = [json.loads(row[0]) for row in con.execute(
                "SELECT body FROM events WHERE eng<=? AND ts BETWEEN ? AND ? ORDER BY n",
                (engineering, start, end))]
        rows = [r for r in rows if all(k not in args or args[k] == r[k] for k in ("actor", "category"))]
        if fmt == "json":
            return rows
        if fmt == "csv":
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(["ts_ms", "actor", "category", "details"])
            for r in rows:
                writer.writerow([r["ts_ms"], r["actor"], r["category"], json.dumps(r["details"])])
            return buf.getvalue(), 200, {"Content-Type": "text/csv"}
        if fmt == "jsonl":
            return lines(rows), 200, {"Content-Type": "application/x-ndjson"}
        buf = io.BytesIO()
        frames, pixhawk = [], []
        for r in rows:
            frame = r["details"].get("frame", {})
            entry = {k:r[k] for k in ("ts_ms", "boot", "category", "actor", "version")}
            entry["values"] = numeric(frame)
            details = r["details"]
            for key in ("action", "phase", "result", "reason"):
                value = details.get(key)
                if type(value) is str:
                    entry[key] = value
            for key in ("ok", "stop", "service", "enabled", "duration_ms", "distance_m",
                        "start_m", "peak_mps", "confirmed_ms"):
                if type(details.get(key)) in (int, float, bool):
                    entry[key] = details[key]
            if r["category"] == "stop" and "diagnostic" in details:
                # Snapshot was constructed by Controller from fixed fields, never raw Owner data.
                entry["diagnostic"] = details["diagnostic"]
            for key in ("old", "new"):
                if r["category"] == "settings":
                    entry[key] = numeric(details[key])
            for source in ("battery", "vesc_c", "vesc_d", "pixhawk", "externalnav", "pi",
                           "elrs", "safety", "brakes", "owner", "traction"):
                values = numeric(frame.get("data", {}).get(source, {}))
                if values:
                    entry[source] = values
                    if source == "pixhawk":
                        pixhawk.append(values)
            frames.append(entry)
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("events.jsonl", lines(frames))
            archive.writestr("pixhawk.jsonl", lines(pixhawk))
            archive.writestr("config.json", json.dumps(dict(version=VERSION, defaults=numeric(defaults))))
        return buf.getvalue(), 200, {"Content-Type": "application/zip"}


def numeric(obj):
    return {k:v for k,v in obj.items() if k in SAFE and type(v) in (int, float, bool)}


def lines(rows):
    return "".join(json.dumps(row)+"\n" for row in rows)
