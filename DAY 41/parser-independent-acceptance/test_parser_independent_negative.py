"""Independent MAVFTP directory parser and pagination negatives.

Candidate files are imported, not modified. Fixtures follow the published
Rover 4.7.2 GCS_FTP.cpp packing rules. They are source-shaped reproductions,
not a captured FC ListDirectory payload. No serial port is opened.
"""
from __future__ import annotations

import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

DAY41 = Path(__file__).resolve().parents[1]
if str(DAY41) not in sys.path:
    sys.path.insert(0, str(DAY41))

import full_fc_readback as readback

SCRIPTS = [("F", "ugv_brake.lua", 14370), ("D", "modules", None)]
MODULES = [("F", "rc_arbiter.lua", 2308), ("F", "web_manual_command.lua", 892)]


def rover_pack(*records):
    payload = bytearray()
    for record in records:
        raw = record.encode("ascii") if isinstance(record, str) else record
        payload.extend(raw)
        payload.extend(b"\0\0")
    return bytes(payload)


def previous_parse_directory(data):
    """Reproduce the previously accepted parser. Not an FC capture."""
    if not data.endswith(b"\0"):
        raise RuntimeError("Incomplete FTP directory page")
    entries = []
    for raw in data[:-1].split(b"\0"):
        if raw in (b"D.", b"D.."):
            continue
        text = raw.decode("ascii")
        name, separator, size = text[1:].partition("\t")
        if text.startswith("D") and not separator and name:
            entries.append(("D", name, None))
        elif text.startswith("F") and separator and size.isdecimal() and name:
            entries.append(("F", name, int(size)))
        else:
            raise RuntimeError("Unsupported FTP directory entry")
    return entries


class OffsetLink:
    def __init__(self, pages, eof_after=None):
        self.pages = pages
        self.eof_after = eof_after
        self.calls = []

    def ftp(self, opcode, *, offset=0, path=None, count=0):
        self.calls.append((opcode, offset, path, count))
        if opcode != readback.LIST:
            raise AssertionError(f"unexpected opcode {opcode}")
        if self.eof_after is not None and offset >= self.eof_after:
            return readback.NAK, bytes([readback.EOF])
        if offset in self.pages:
            return readback.ACK, self.pages[offset]
        return readback.NAK, bytes([readback.EOF])


def ftp_reply(sequence, opcode, size, offset, data, reply=readback.ACK, session=0, burst=0):
    payload = readback.HEADER.pack(
        (sequence + 1) & 0xFFFF, session, reply, size, opcode, burst, 0, offset
    ) + data
    return payload.ljust(readback.HEADER.size + max(size, len(data)), b"\0")


class PreviousParserReproductionTests(unittest.TestCase):
    def test_previous_parser_rejects_source_shaped_double_nul_page(self):
        page = rover_pack("D.", "D..", "Fugv_brake.lua\t14370", "Dmodules")
        self.assertTrue(page.endswith(b"\0\0"))
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            previous_parse_directory(page)

    def test_previous_parser_accepts_single_nul_spec_page(self):
        page = b"Fugv_brake.lua\t14370\0Dmodules\0"
        self.assertEqual(
            previous_parse_directory(page),
            [("F", "ugv_brake.lua", 14370), ("D", "modules", None)],
        )

    def test_fixed_parser_accepts_the_same_source_shaped_double_nul_page(self):
        page = rover_pack("D.", "D..", "Fugv_brake.lua\t14370", "Dmodules")
        self.assertEqual(
            readback.parse_directory(page),
            [("F", "ugv_brake.lua", 14370), ("D", "modules", None)],
        )


class ParserAcceptanceTests(unittest.TestCase):
    def test_single_nul_file_and_directory(self):
        page = b"Fugv_brake.lua\t14370\0Dmodules\0"
        self.assertEqual(
            readback.parse_directory(page),
            [("F", "ugv_brake.lua", 14370), ("D", "modules", None)],
        )

    def test_double_nul_file_and_directory(self):
        page = rover_pack("Fugv_brake.lua\t14370", "Dmodules")
        self.assertEqual(page, b"Fugv_brake.lua\t14370\0\0Dmodules\0\0")
        self.assertEqual(
            readback.parse_directory(page),
            [("F", "ugv_brake.lua", 14370), ("D", "modules", None)],
        )

    def test_multiple_records_keep_order(self):
        page = rover_pack("Fugv_brake.lua\t14370", "Dmodules", "Fnotes.txt\t4")
        self.assertEqual(
            readback.parse_directory(page),
            [("F", "ugv_brake.lua", 14370), ("D", "modules", None), ("F", "notes.txt", 4)],
        )

    def test_dot_directories_are_serialized_and_omitted_from_visible_listing(self):
        page = rover_pack("D.", "D..", "Dmodules")
        records = list(readback.directory_records(page))
        self.assertEqual(records, [b"D.", b"D..", b"Dmodules"])
        self.assertEqual(readback.parse_directory(page), [("D", "modules", None)])

    def test_documented_skip_s_is_omitted_from_visible_listing(self):
        page = rover_pack("S", "Fugv_brake.lua\t14370")
        self.assertEqual(list(readback.directory_records(page)), [b"S", b"Fugv_brake.lua\t14370"])
        self.assertEqual(readback.parse_directory(page), [("F", "ugv_brake.lua", 14370)])

    def test_unknown_type_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(rover_pack("Xhidden.lua"))

    def test_triple_nul_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"Fugv_brake.lua\t14370\0\0\0")

    def test_malformed_file_without_size_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(rover_pack("Fugv_brake.lua"))

    def test_truncated_response_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Incomplete FTP directory page"):
            readback.parse_directory(b"Fugv_brake.lua\t14370\0Dmod")

    def test_empty_ack_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Empty FTP directory ACK"):
            readback.parse_directory(b"")
        link = OffsetLink({0: b""})
        with self.assertRaisesRegex(RuntimeError, "Empty FTP directory ACK"):
            readback.list_directory(link, "/APM/scripts")

    def test_signed_size_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(rover_pack("Fugv_brake.lua\t-1"))

    def test_overflow_size_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(rover_pack("Fugv_brake.lua\t4294967296"))

    def test_uint32_max_size_is_listed_then_rejected_by_file_limit(self):
        entries = readback.parse_directory(rover_pack("Fugv_brake.lua\t4294967295"))
        self.assertEqual(entries, [("F", "ugv_brake.lua", 4294967295)])
        with self.assertRaisesRegex(RuntimeError, "FC script size outside the evidence limit"):
            readback.read_file(None, "/APM/scripts/ugv_brake.lua", 4294967295)

    def test_zero_size_is_listed_then_rejected_by_file_limit(self):
        entries = readback.parse_directory(rover_pack("Fugv_brake.lua\t0"))
        self.assertEqual(entries, [("F", "ugv_brake.lua", 0)])
        with self.assertRaisesRegex(RuntimeError, "FC script size outside the evidence limit"):
            readback.read_file(None, "/APM/scripts/ugv_brake.lua", 0)

    def test_tab_in_name_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(rover_pack("Fbad\tname.lua\t12"))

    def test_skip_s_with_payload_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(rover_pack("Sextra.lua"))


class PaginationAndEofTests(unittest.TestCase):
    def test_pagination_offset_counts_dot_entries(self):
        link = OffsetLink({
            0: rover_pack("D.", "D..", "Fugv_brake.lua\t14370"),
            3: rover_pack("Dmodules"),
        }, eof_after=4)
        entries = readback.list_directory(link, "/APM/scripts")
        self.assertEqual(entries, [("F", "ugv_brake.lua", 14370), ("D", "modules", None)])
        self.assertEqual([call[1] for call in link.calls], [0, 3, 4])

    def test_visible_only_offset_would_reread_serialized_skips(self):
        first = rover_pack("D.", "D..", "Fugv_brake.lua\t14370")
        visible = readback.parse_directory(first)
        self.assertEqual(len(visible), 1)
        self.assertEqual(len(list(readback.directory_records(first))), 3)

    def test_repeated_page_at_next_offset_is_not_silently_deduplicated(self):
        page = rover_pack("Fugv_brake.lua\t14370")
        link = OffsetLink({0: page, 1: page}, eof_after=2)
        entries = readback.list_directory(link, "/APM/scripts")
        self.assertEqual(entries, [("F", "ugv_brake.lua", 14370), ("F", "ugv_brake.lua", 14370)])
        with self.assertRaisesRegex(RuntimeError, "missing or duplicated"):
            readback.require_brake_files(entries, MODULES)

    def test_ack_offset_mismatch_is_rejected(self):
        payload = ftp_reply(4, readback.LIST, 4, 1, b"D.\0\0")
        with self.assertRaisesRegex(RuntimeError, "FTP offset mismatch"):
            readback.parse_ftp_reply(payload, 4, readback.LIST, 0)

    def test_ack_offset_match_is_accepted(self):
        data = rover_pack("D.")
        payload = ftp_reply(4, readback.LIST, len(data), 0, data)
        opcode, body = readback.parse_ftp_reply(payload, 4, readback.LIST, 0)
        self.assertEqual(opcode, readback.ACK)
        self.assertEqual(body, data)

    def test_eof_nak_completes_listing(self):
        link = OffsetLink({0: rover_pack("Fugv_brake.lua\t14370", "Dmodules")}, eof_after=2)
        entries = readback.list_directory(link, "/APM/scripts")
        self.assertEqual(entries, [("F", "ugv_brake.lua", 14370), ("D", "modules", None)])
        self.assertEqual(link.calls[-1][1], 2)

    def test_non_eof_nak_is_rejected(self):
        class Nak:
            def ftp(self, opcode, *, offset=0, path=None, count=0):
                return readback.NAK, bytes([1])

        with self.assertRaisesRegex(RuntimeError, "Directory listing rejected"):
            readback.list_directory(Nak(), "/APM/scripts")

    def test_eof_with_errno_byte_is_rejected(self):
        class Nak:
            def ftp(self, opcode, *, offset=0, path=None, count=0):
                return readback.NAK, bytes([readback.EOF, 2])

        with self.assertRaisesRegex(RuntimeError, "Directory listing rejected"):
            readback.list_directory(Nak(), "/APM/scripts")

    def test_empty_ack_is_not_treated_as_eof(self):
        class Empty:
            def ftp(self, opcode, *, offset=0, path=None, count=0):
                return readback.ACK, b""

        with self.assertRaisesRegex(RuntimeError, "Empty FTP directory ACK"):
            readback.list_directory(Empty(), "/APM/scripts")

    def test_parse_error_logs_payload_hex_and_still_fails_closed(self):
        link = OffsetLink({0: b"Xunknown\0\0"})
        stdout = io.StringIO()
        with mock.patch("sys.stdout", stdout), self.assertRaises(RuntimeError):
            readback.list_directory(link, "/APM/scripts")
        captured = json.loads(stdout.getvalue())
        self.assertTrue(captured["ftp_list_parse_error"])
        self.assertEqual(bytes.fromhex(captured["payload_hex"]), b"Xunknown\0\0")

    def test_pagination_limit_is_enforced(self):
        class Endless:
            def ftp(self, opcode, *, offset=0, path=None, count=0):
                return readback.ACK, rover_pack(f"F{offset}.dat\t1")

        with self.assertRaisesRegex(RuntimeError, "FTP directory pagination limit"):
            readback.list_directory(Endless(), "/APM/scripts")


class CompletenessAndExtraLuaTests(unittest.TestCase):
    def test_listed_extra_lua_is_rejected(self):
        scripts = readback.parse_directory(rover_pack("D.", "D..", "Fugv_brake.lua\t14370", "Fextra.lua\t8"))
        with self.assertRaisesRegex(RuntimeError, "Unexpected Lua script: extra.lua"):
            readback.require_brake_files(scripts, MODULES)

    def test_listed_extra_module_is_rejected(self):
        modules = readback.parse_directory(rover_pack("Frc_arbiter.lua\t2308", "Fweb_manual_command.lua\t892", "Fextra.lua\t8"))
        with self.assertRaisesRegex(RuntimeError, "Unexpected Lua module: extra.lua"):
            readback.require_brake_files(SCRIPTS, modules)

    def test_skip_s_does_not_hide_a_listed_extra_lua(self):
        scripts = readback.parse_directory(rover_pack("S", "Fugv_brake.lua\t14370", "Fstealth.lua\t4"))
        with self.assertRaisesRegex(RuntimeError, "Unexpected Lua script: stealth.lua"):
            readback.require_brake_files(scripts, MODULES)

    def test_listing_cannot_prove_absence_of_firmware_omitted_lua(self):
        """Firmware can omit a dirent. The client listing then has no name to reject.

        Rover 4.7.2 gen_dir_entry returns -1 when a file cannot be stat'ed.
        list_dir continues without emitting S. Offset counts only serialized
        entries. This fixture is the listing the client would see after such
        an omission. It is not an FC capture.
        """
        visible = readback.parse_directory(rover_pack("D.", "D..", "Fugv_brake.lua\t14370", "Dmodules"))
        self.assertEqual(visible, [("F", "ugv_brake.lua", 14370), ("D", "modules", None)])
        sizes = readback.require_brake_files(visible, MODULES)
        self.assertEqual(sizes["ugv_brake.lua"], 14370)
        names = [name for kind, name, _size in visible if kind == "F"]
        self.assertNotIn("omitted.lua", names)

    def test_uppercase_lua_is_not_rejected_by_the_case_sensitive_gate(self):
        scripts = SCRIPTS + [("F", "EXTRA.LUA", 8)]
        sizes = readback.require_brake_files(scripts, MODULES)
        self.assertEqual(sizes["ugv_brake.lua"], 14370)

    def test_directory_named_lua_is_not_treated_as_an_extra_script(self):
        scripts = SCRIPTS + [("D", "extra.lua", None)]
        sizes = readback.require_brake_files(scripts, MODULES)
        self.assertEqual(sizes["ugv_brake.lua"], 14370)


class SafetyPreservationTests(unittest.TestCase):
    def test_read_only_opcodes_and_no_param_set(self):
        source = Path(readback.__file__).read_text(encoding="utf-8")
        self.assertNotIn("param_set_send", source)
        self.assertNotIn("param_set", source)
        for opcode in (1, 3, 4, 5, 14):
            self.assertIn(opcode, (readback.TERMINATE, readback.LIST, readback.OPEN_RO, readback.READ, readback.CRC))
        with self.assertRaises(ValueError):
            readback.ftp_payload(1, 6, path="/APM/scripts/ugv_brake.lua")
        with self.assertRaises(ValueError):
            readback.ftp_payload(1, 8, path="/APM/scripts/ugv_brake.lua")

    def test_seven_parameters_firmware_and_restore_gates_remain(self):
        self.assertEqual(readback.PARAMS, (
            "UGVB_SERVICE", "UGVB_APPLY_ONLY", "UGVB_CH_APPLY", "UGVB_CH_RELEASE",
            "RC_OPTIONS", "SERVO5_FUNCTION", "SERVO6_FUNCTION",
        ))
        self.assertTrue(readback.firmware_ok((4 << 24) | (7 << 16) | (2 << 8)))
        self.assertFalse(readback.firmware_ok((4 << 24) | (7 << 16) | (1 << 8)))
        source = Path(readback.__file__).read_text(encoding="utf-8")
        self.assertIn("Firmware is not confirmed Rover 4.7.2", source)
        self.assertIn("digest == FILES[path]", source)
        self.assertIn("Source identity mismatch", source)
        self.assertIn("Exclusive window lost", source)
        self.assertIn("OWNER_RESTORED", source)
        self.assertIn("POST_RESTORE_60S_PASS", source)
        self.assertLess(source.index("OWNER_RESTORED"), source.index("FULL_FC_READBACK_PASS"))
        readback.verify_pins()

    def test_declared_payload_size_is_used_not_trailing_mavlink_padding(self):
        data = rover_pack("Fugv_brake.lua\t14370")
        padded = data + b"\0\0\0\0"
        payload = ftp_reply(2, readback.LIST, len(data), 0, padded)
        opcode, body = readback.parse_ftp_reply(payload, 2, readback.LIST, 0)
        self.assertEqual(opcode, readback.ACK)
        self.assertEqual(body, data)
        self.assertEqual(readback.parse_directory(body), [("F", "ugv_brake.lua", 14370)])

    def test_short_ftp_reply_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Short FTP reply"):
            readback.parse_ftp_reply(b"\0" * 4, 1, readback.LIST, 0)

    def test_burst_flag_is_rejected(self):
        data = rover_pack("D.")
        payload = ftp_reply(2, readback.LIST, len(data), 0, data, burst=1)
        with self.assertRaisesRegex(RuntimeError, "Uncorrelated FTP reply"):
            readback.parse_ftp_reply(payload, 2, readback.LIST, 0)


if __name__ == "__main__":
    unittest.main()
