import unittest
from pathlib import Path

from owner_readonly.adapter import ReadOnlyAdapter
from owner_readonly.http_reader import LoopbackReader, OwnerUnavailable


class Guards(unittest.TestCase):
    def test_non_loopback_is_refused(self):
        with self.assertRaises(OwnerUnavailable):
            LoopbackReader({"telemetry": "http://192.168.110.60:8082/api/telemetry"})

    def test_adapter_never_acks_motion(self):
        adapter = ReadOnlyAdapter(reader=None, backend=None)
        ack = adapter.decide_ack({"id": "abc", "action": "ARM"}, {"stop_latch": True})
        self.assertEqual(ack, {"id": "abc", "ok": False, "reason": "readonly"})
        ack = adapter.decide_ack({"id": "def", "action": "STOP"}, {"stop_latch": True})
        self.assertTrue(ack["ok"])

    def test_sources_do_not_open_serial(self):
        root = Path(__file__).resolve().parents[1] / "owner_readonly"
        banned = (
            "serial.Serial", "mavutil.mavlink_connection", "os.open(", "open_passive(",
            "can.interface", "socketcan", "RPi.GPIO", "gpiozero", "lgpio",
        )
        for path in root.glob("*.py"):
            text = path.read_text(encoding="utf-8")
            for token in banned:
                self.assertNotIn(token, text, path.name)

    def test_cookie_is_optional_and_never_invented(self):
        reader = LoopbackReader({"telemetry": "http://127.0.0.1:8082/api/telemetry"})
        self.assertIsNone(reader.cookie)
        reader = LoopbackReader(
            {"telemetry": "http://127.0.0.1:8082/api/telemetry"},
            cookie="ugv_session=example",
        )
        self.assertEqual(reader.cookie, "ugv_session=example")


if __name__ == "__main__":
    unittest.main()
