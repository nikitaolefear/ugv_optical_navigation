"""Candidate Owner/HMI ingest tests. No serial open."""
from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "candidate" / "owner"))

if "fcntl" not in sys.modules:
    sys.modules["fcntl"] = types.ModuleType("fcntl")
if "termios" not in sys.modules:
    termios = types.ModuleType("termios")
    for name, value in {
        "CS8": 0, "CREAD": 0, "CLOCAL": 0, "VMIN": 0, "VTIME": 0,
        "TCSANOW": 0, "B115200": 0, "TIOCEXCL": 0,
    }.items():
        setattr(termios, name, value)
    sys.modules["termios"] = termios

from test_vesc_rtdata import frames_for, rtdata_blob  # noqa: E402
from web_hmi.pixhawk_telemetry import PixhawkTelemetry  # noqa: E402


class CandidateIngestTests(unittest.TestCase):
    def test_owner_snapshot_exposes_both_rtdata_drives(self):
        reader = PixhawkTelemetry(clock=lambda: 5.0)
        reader.state = "READING"
        for src, vesc_id, duty, volt in ((2, 2, 0.00056, 64.3125), (1, 1, -0.00021, 64.5625)):
            blob = rtdata_blob(vesc_id, duty, 0.0, volt, 0.0, 0.0, 0)
            for can_id, data in frames_for(src, 20601, blob, tid=src):
                msg = SimpleNamespace(
                    get_type=lambda: "CAN_FRAME",
                    get_srcSystem=lambda: 1,
                    get_srcComponent=lambda: 1,
                    bus=0,
                    id=can_id,
                    data=list(data),
                    len=len(data),
                )
                reader.ingest(msg)
        snap = reader.snapshot()
        self.assertIn("vesc_rtdata", snap)
        self.assertEqual(snap["vesc_rtdata"]["left"]["vesc_id"], 2)
        self.assertEqual(snap["vesc_rtdata"]["right"]["vesc_id"], 1)
        self.assertEqual(snap["vesc_rtdata"]["left"]["pixhawk_slot"], 1)
        self.assertEqual(snap["vesc_rtdata"]["right"]["function"], "ThrottleRight")
        self.assertFalse(snap["vesc_rtdata"]["second_serial_owner"])

    def test_missing_module_path_keeps_unavailable(self):
        reader = PixhawkTelemetry()
        snap = reader.snapshot()
        self.assertEqual(snap["vesc_rtdata"]["left"]["duty"], "НЕДОСТУПНО")


if __name__ == "__main__":
    unittest.main()
