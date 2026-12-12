"""Rover 4.7.2 MAVFTP ListDirectory parser regressions.

The live FC payload was not captured. Fixtures follow GCS_FTP.cpp packing:
gen_dir_entry formats Fname\\tsize%c / Dname%c, list_dir advances
index += required_space + 1, and response.size is that packed length.
"""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from unittest import mock
import unittest

import full_fc_readback as readback


def rover_pack(*records):
    payload = bytearray()
    for record in records:
        payload.extend(record.encode("ascii") if isinstance(record, str) else record)
        payload.extend(b"\0\0")
    return bytes(payload)


SCRIPTS = [("F", "ugv_brake.lua", 14370), ("D", "modules", None)]
MODULES = [("F", "rc_arbiter.lua", 2308), ("F", "web_manual_command.lua", 892)]


class OffsetLink:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def ftp(self, opcode, *, offset=0, path=None, count=0):
        self.calls.append((opcode, offset, path, count))
        if opcode != readback.LIST:
            raise AssertionError(f"unexpected opcode {opcode}")
        if offset in self.pages:
            return readback.ACK, self.pages[offset]
        return readback.NAK, bytes([readback.EOF])


class DirectoryParserTests(unittest.TestCase):
    def test_valid_file_single_nul(self):
        self.assertEqual(
            readback.parse_directory(b"Fugv_brake.lua\t14370\0"),
            [("F", "ugv_brake.lua", 14370)],
        )

    def test_valid_file_rover_double_nul(self):
        page = rover_pack("Fugv_brake.lua\t14370")
        self.assertEqual(page, b"Fugv_brake.lua\t14370\0\0")
        self.assertEqual(readback.parse_directory(page), [("F", "ugv_brake.lua", 14370)])

    def test_valid_directory_rover_double_nul(self):
        self.assertEqual(readback.parse_directory(rover_pack("Dmodules")), [("D", "modules", None)])

    def test_live_like_scripts_page_is_accepted(self):
        page = rover_pack("D.", "D..", "Fugv_brake.lua\t14370", "Dmodules")
        self.assertEqual(
            readback.parse_directory(page),
            [("F", "ugv_brake.lua", 14370), ("D", "modules", None)],
        )

    def test_documented_skip_entries(self):
        page = rover_pack("D.", "S", "D..", "Fugv_brake.lua\t14370")
        self.assertEqual(readback.parse_directory(page), [("F", "ugv_brake.lua", 14370)])

    def test_pagination_counts_serialized_skips(self):
        link = OffsetLink({
            0: rover_pack("D.", "D..", "Fugv_brake.lua\t14370"),
            3: rover_pack("Dmodules"),
        })
        entries = readback.list_directory(link, "/APM/scripts")
        self.assertEqual(entries, [("F", "ugv_brake.lua", 14370), ("D", "modules", None)])
        self.assertEqual([call[1] for call in link.calls], [0, 3, 4])

    def test_eof_completes_listing(self):
        link = OffsetLink({})
        self.assertEqual(readback.list_directory(link, "/APM/scripts"), [])
        self.assertEqual(link.calls[0][:2], (readback.LIST, 0))

    def test_mixed_nul_widths_on_one_page(self):
        page = b"D.\0\0S\0D..\0Fugv_brake.lua\t14370\0\0Dmodules\0"
        self.assertEqual(
            readback.parse_directory(page),
            [("F", "ugv_brake.lua", 14370), ("D", "modules", None)],
        )

    def test_parse_error_logs_raw_payload_hex(self):
        link = OffsetLink({0: b"Xunknown\0"})
        stdout = io.StringIO()
        with mock.patch("sys.stdout", stdout), self.assertRaises(RuntimeError):
            readback.list_directory(link, "/APM/scripts")
        captured = json.loads(stdout.getvalue())
        self.assertTrue(captured["ftp_list_parse_error"])
        self.assertEqual(captured["directory"], "/APM/scripts")
        self.assertEqual(captured["offset"], 0)
        self.assertEqual(bytes.fromhex(captured["payload_hex"]), b"Xunknown\0")

    def test_firmware_and_hash_gates_remain(self):
        self.assertTrue(readback.firmware_ok((4 << 24) | (7 << 16) | (2 << 8)))
        self.assertFalse(readback.firmware_ok(67568383 ^ 0xFF000000))
        source = Path(readback.__file__).read_text(encoding="utf-8")
        self.assertIn('digest == FILES[path]', source)
        self.assertIn("Firmware is not confirmed Rover 4.7.2", source)
        self.assertIn("Unexpected Lua script", source)


class AdditionalNegativeTests(unittest.TestCase):
    def test_empty_ack_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Empty FTP directory ACK"):
            readback.parse_directory(b"")

    def test_truncated_page_without_nul_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Incomplete FTP directory page"):
            readback.parse_directory(b"Fugv_brake.lua\t14370")

    def test_lone_nul_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"\0")

    def test_triple_nul_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"Fugv_brake.lua\t14370\0\0\0")

    def test_unknown_type_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"Xbad\0")

    def test_skip_marker_with_payload_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"Shidden.lua\0")

    def test_file_without_tab_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"Fugv_brake.lua\0")

    def test_file_signed_size_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"Fugv_brake.lua\t+1\0")

    def test_file_size_overflow_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"Fugv_brake.lua\t4294967296\0")

    def test_directory_with_tab_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"Dmodules\t1\0")

    def test_slash_in_name_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"F../ugv_brake.lua\t1\0")

    def test_backslash_in_name_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"Fmod\\extra.lua\t1\0")

    def test_non_ascii_name_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"F\xff.lua\t1\0")

    def test_nak_non_eof_is_rejected(self):
        class Nak:
            def ftp(self, opcode, *, offset=0, path=None, count=0):
                return readback.NAK, bytes([1])

        with self.assertRaisesRegex(RuntimeError, "Directory listing rejected"):
            readback.list_directory(Nak(), "/APM/scripts")

    def test_nak_eof_with_extra_byte_is_rejected(self):
        class Nak:
            def ftp(self, opcode, *, offset=0, path=None, count=0):
                return readback.NAK, bytes([readback.EOF, 0])

        with self.assertRaisesRegex(RuntimeError, "Directory listing rejected"):
            readback.list_directory(Nak(), "/APM/scripts")

    def test_unexpected_lua_script_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unexpected Lua script"):
            readback.require_brake_files(SCRIPTS + [("F", "extra.lua", 12)], MODULES)

    def test_unexpected_lua_module_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unexpected Lua module"):
            readback.require_brake_files(SCRIPTS, MODULES + [("F", "extra.lua", 12)])

    def test_hash_mismatch_is_rejected(self):
        digest = hashlib.sha256(b"tampered-lua").hexdigest()
        self.assertNotEqual(digest, readback.FILES["/APM/scripts/ugv_brake.lua"])
        source = Path(readback.__file__).read_text(encoding="utf-8")
        self.assertIn("Active FC Lua does not match the WEB MANUAL candidate", source)
        self.assertIn("digest == FILES[path]", source)

    def test_missing_ugv_brake_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "missing or duplicated"):
            readback.require_brake_files([("D", "modules", None)], MODULES)

    def test_duplicate_ugv_brake_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "missing or duplicated"):
            readback.require_brake_files(SCRIPTS + [("F", "ugv_brake.lua", 1)], MODULES)

    def test_write_opcode_is_rejected(self):
        with self.assertRaises(ValueError):
            readback.ftp_payload(1, 6, path="/APM/scripts")

    def test_foreign_open_path_is_rejected(self):
        with self.assertRaises(ValueError):
            readback.ftp_payload(1, readback.OPEN_RO, path="/APM/scripts/extra.lua")

    def test_empty_file_name_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"F\t1\0")

    def test_empty_directory_name_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"D\0")

    def test_lowercase_type_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"fugv_brake.lua\t14370\0")

    def test_size_with_spaces_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(b"Fugv_brake.lua\t 1\0")

    def test_unknown_type_among_valid_files_is_not_skipped(self):
        page = rover_pack("Fugv_brake.lua\t14370", "Xhidden.lua", "Dmodules")
        with self.assertRaisesRegex(RuntimeError, "Unsupported FTP directory entry"):
            readback.parse_directory(page)

    def test_skip_does_not_hide_extra_lua(self):
        page = rover_pack("S", "Fugv_brake.lua\t14370", "Fextra.lua\t12", "Dmodules")
        scripts = readback.parse_directory(page)
        with self.assertRaisesRegex(RuntimeError, "Unexpected Lua script: extra.lua"):
            readback.require_brake_files(scripts, MODULES)

    def test_dot_entries_do_not_hide_extra_lua(self):
        page = rover_pack("D.", "D..", "Fugv_brake.lua\t14370", "Fstealth.lua\t4")
        scripts = readback.parse_directory(page)
        with self.assertRaisesRegex(RuntimeError, "Unexpected Lua script: stealth.lua"):
            readback.require_brake_files(scripts, MODULES)

    def test_listing_of_only_skips_still_fails_file_gate(self):
        scripts = readback.parse_directory(rover_pack("D.", "D..", "S"))
        self.assertEqual(scripts, [])
        with self.assertRaisesRegex(RuntimeError, "missing or duplicated"):
            readback.require_brake_files(scripts, MODULES)

    def test_directory_entry_limit_is_enforced(self):
        class Many:
            def ftp(self, opcode, *, offset=0, path=None, count=0):
                batch = tuple(f"F{offset + index}.dat\t1" for index in range(20))
                return readback.ACK, rover_pack(*batch)

        with self.assertRaisesRegex(RuntimeError, "FTP directory entry limit"):
            readback.list_directory(Many(), "/APM/scripts")


if __name__ == "__main__":
    unittest.main()
