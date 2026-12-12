"""Firmware-derived Lua autoload vs MAVFTP omit tests. No FC access."""
from __future__ import annotations

import unittest

import full_fc_readback as readback
import lua_directory_completeness as completeness
from test_mavftp_directory import rover_pack


class LuaAutoloadTests(unittest.TestCase):
    def test_known_brake_script_autoloads_and_lists(self):
        name = "ugv_brake.lua"
        self.assertTrue(completeness.lua_autoload_script_name(name))
        self.assertFalse(completeness.mavftp_permanently_omits_file(name, 14370))
        self.assertFalse(completeness.executable_script_may_be_omitted(name, 14370))

    def test_hidden_and_non_lua_are_not_autoloaded(self):
        self.assertFalse(completeness.lua_autoload_script_name(".hidden.lua"))
        self.assertFalse(completeness.lua_autoload_script_name("x.lua.bak"))
        self.assertFalse(completeness.lua_autoload_script_name("UGV.LUA"))
        self.assertFalse(completeness.lua_autoload_script_name("lua"))

    def test_modules_are_not_autoloaded(self):
        self.assertFalse(completeness.lua_autoload_module_name("extra.lua"))
        self.assertFalse(completeness.lua_autoload_script_name("modules/extra.lua"))


class MavftpOmitTests(unittest.TestCase):
    def test_long_lua_name_can_execute_and_be_omitted(self):
        name = "x" * (completeness.MIN_UNLISTABLE_LUA_NAME - 4) + ".lua"
        self.assertEqual(len(name), 226)
        self.assertTrue(completeness.lua_autoload_script_name(name))
        self.assertTrue(completeness.mavftp_permanently_omits_file(name, 0xFFFFFFFF))
        self.assertTrue(completeness.executable_script_may_be_omitted(name))

    def test_max_name_len_lua_is_autoload_and_unlistable(self):
        name = "x" * (completeness.MAX_NAME_LEN - 4) + ".lua"
        self.assertEqual(len(name), 255)
        self.assertTrue(completeness.lua_autoload_script_name(name))
        self.assertTrue(completeness.executable_script_may_be_omitted(name, 0))

    def test_parser_still_accepts_listable_rover_page(self):
        page = rover_pack("D.", "D..", "Fugv_brake.lua\t14370", "Dmodules")
        self.assertEqual(
            readback.parse_directory(page),
            [("F", "ugv_brake.lua", 14370), ("D", "modules", None)],
        )


class EvidenceSeparationTests(unittest.TestCase):
    def test_listed_inventory_pass_is_not_executable_completeness(self):
        scripts = [("F", "ugv_brake.lua", 14370), ("D", "modules", None)]
        modules = [
            ("F", "rc_arbiter.lua", 2308),
            ("F", "web_manual_command.lua", 892),
        ]
        listed = completeness.listed_inventory_status(scripts, modules)
        identity = completeness.known_three_identity_status({
            "/APM/scripts/ugv_brake.lua": {"matches_candidate": True},
            "/APM/scripts/modules/rc_arbiter.lua": {"matches_candidate": True},
            "/APM/scripts/modules/web_manual_command.lua": {"matches_candidate": True},
        })
        executable = completeness.complete_executable_inventory_status()
        profile = completeness.active_runtime_profile_status(False)
        self.assertEqual(listed["status"], "PASS")
        self.assertEqual(identity["status"], "PASS")
        self.assertEqual(executable["status"], "UNPROVABLE")
        self.assertEqual(profile["status"], "UNCONFIRMED")
        self.assertTrue(completeness.merge_forbidden(listed, identity, executable, profile))
        self.assertNotEqual(executable["status"], "PASS")

    def test_listed_extra_lua_still_fails_listed_inventory(self):
        scripts = [
            ("F", "ugv_brake.lua", 14370),
            ("F", "extra.lua", 12),
        ]
        modules = [
            ("F", "rc_arbiter.lua", 2308),
            ("F", "web_manual_command.lua", 892),
        ]
        listed = completeness.listed_inventory_status(scripts, modules)
        self.assertEqual(listed["status"], "FAIL")
        with self.assertRaisesRegex(RuntimeError, "Unexpected Lua script"):
            readback.require_brake_files(scripts, modules)

    def test_hash_mismatch_fails_identity_only(self):
        identity = completeness.known_three_identity_status({
            "/APM/scripts/ugv_brake.lua": {"matches_candidate": False},
            "/APM/scripts/modules/rc_arbiter.lua": {"matches_candidate": True},
            "/APM/scripts/modules/web_manual_command.lua": {"matches_candidate": True},
        })
        self.assertEqual(identity["status"], "FAIL")
        self.assertEqual(completeness.complete_executable_inventory_status()["status"], "UNPROVABLE")

    def test_accepted_parser_helpers_are_unchanged(self):
        from pathlib import Path
        text = Path(readback.__file__).read_text(encoding="utf-8")
        self.assertIn("index += required_space + 1", text)
        self.assertIn("SKIP_RECORDS = (b\"S\", b\"D.\", b\"D..\")", text)
        self.assertIn("EXECUTABLE_LUA_INVENTORY_UNPROVABLE", text)
        self.assertIn("LISTED_LUA_IDENTITY_PASS", text)


if __name__ == "__main__":
    unittest.main()
