#!/usr/bin/env python3
"""Offline tests for read-only VESC config framing. No serial open."""
from __future__ import annotations

import unittest

from vesc_conf import (
    COMM_GET_APPCONF,
    COMM_GET_MCCONF,
    FLAG_EFF,
    SENDER_ID,
    LongAssembler,
    build_get_request,
    crc16,
    parse_reply,
    vesc_eid,
)
from vesc_conf_fields import APPCONF_SIGNATURE, MCCONF_SIGNATURE, parse_appconf, parse_mcconf


def append_u32(buf, value):
    buf.extend(((value >> 24) & 0xFF, (value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF))


class VescConfTests(unittest.TestCase):
    def test_crc16_empty(self):
        self.assertEqual(crc16(b""), 0)

    def test_only_read_commands_allowed(self):
        can_id, payload = build_get_request(2, COMM_GET_MCCONF)
        self.assertEqual(can_id, FLAG_EFF | (8 << 8) | 2)
        self.assertEqual(payload, bytes((SENDER_ID, 0, COMM_GET_MCCONF)))
        with self.assertRaises(ValueError):
            build_get_request(2, 13)
        with self.assertRaises(ValueError):
            build_get_request(1, 0)

    def test_reassemble_long_reply(self):
        blob = bytes([COMM_GET_MCCONF]) + bytes(range(20))
        assembler = LongAssembler()
        offset = 0
        while offset < len(blob):
            chunk = blob[offset:offset + 7]
            frame = bytes((offset,)) + chunk
            assembler.push(vesc_eid(5, SENDER_ID), frame, len(frame))
            offset += 7
        crc = crc16(blob)
        end = bytes((2, 1, (len(blob) >> 8) & 0xFF, len(blob) & 0xFF, (crc >> 8) & 0xFF, crc & 0xFF))
        got = assembler.push(vesc_eid(7, SENDER_ID), end, len(end))
        self.assertEqual(got, blob)
        self.assertTrue(assembler.crc_ok)

    def test_signature_constants(self):
        self.assertEqual(MCCONF_SIGNATURE, 1470992211)
        self.assertEqual(APPCONF_SIGNATURE, 2384027283)
        self.assertTrue(callable(parse_mcconf))
        self.assertTrue(callable(parse_appconf))
        self.assertTrue(callable(parse_reply))
        self.assertEqual(COMM_GET_APPCONF, 17)


if __name__ == "__main__":
    unittest.main()
