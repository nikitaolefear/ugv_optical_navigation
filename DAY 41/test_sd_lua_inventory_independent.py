"""Independent offline tests for the SD Lua inventory method. No FC, no live SD."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import lua_directory_completeness as completeness

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
SCRIPT = ROOT / "sd_lua_inventory.ps1"
ACCEPTED = {
    "ugv_brake.lua": (
        REPO / "DAY 31/patches/web-manual-service/payload/pixhawk/ugv_brake.lua",
        "e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7",
        14370,
    ),
    "rc_arbiter.lua": (
        REPO / "DAY 31/rc_arbiter.lua",
        "21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946",
        2308,
    ),
    "web_manual_command.lua": (
        REPO / "DAY 31/patches/web-manual-service/payload/pixhawk/web_manual_command.lua",
        "727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d",
        892,
    ),
}
WRITE_MARKERS = (
    "Set-Content",
    "Out-File",
    "Add-Content",
    "Copy-Item",
    "Move-Item",
    "Remove-Item",
    "Rename-Item",
    "New-Item",
    "Set-ItemProperty",
    "Clear-Content",
    "Set-Disk",
    "Format-Volume",
    "chkdsk",
)


def win_long(path: Path) -> str:
    text = str(path.resolve())
    if text.startswith("\\\\?\\"):
        return text
    return "\\\\?\\" + text


def sha256(path: Path) -> str:
    with open(win_long(path), "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def remove_tree(root: Path) -> None:
    long_root = win_long(root)
    if not os.path.exists(long_root):
        return
    for dirpath, dirnames, filenames in os.walk(long_root, topdown=False):
        for name in filenames:
            os.remove(os.path.join(dirpath, name))
        for name in dirnames:
            os.rmdir(os.path.join(dirpath, name))
    os.rmdir(long_root)


def snapshot(root: Path) -> dict[str, tuple[int, str, int]]:
    found = {}
    root_long = win_long(root)
    for dirpath, dirnames, filenames in os.walk(root_long):
        current = Path(dirpath)
        for name in sorted(dirnames + filenames):
            path = current / name
            rel = Path(str(path)[len(root_long):].lstrip("\\/")).as_posix()
            stat = os.stat(win_long(path) if not str(path).startswith("\\\\?\\") else str(path))
            is_file = os.path.isfile(str(path) if str(path).startswith("\\\\?\\") else win_long(path))
            digest = sha256(path) if is_file else ""
            found[rel] = (stat.st_size if is_file else 0, digest, int(stat.st_mtime_ns))
    return found


def populate_pass_tree(sd_root: Path) -> None:
    scripts = sd_root / "APM" / "scripts"
    modules = scripts / "modules"
    modules.mkdir(parents=True)
    shutil.copy2(ACCEPTED["ugv_brake.lua"][0], scripts / "ugv_brake.lua")
    shutil.copy2(ACCEPTED["rc_arbiter.lua"][0], modules / "rc_arbiter.lua")
    shutil.copy2(ACCEPTED["web_manual_command.lua"][0], modules / "web_manual_command.lua")


def run_inventory(sd_root: Path, output_dir: Path, extra: list[str] | None = None) -> subprocess.CompletedProcess[str]:
    command = [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(SCRIPT),
        "-SdRoot",
        str(sd_root),
        "-OutputDir",
        str(output_dir),
        "-AllowDirectoryFixture",
    ]
    if extra:
        command.extend(extra)
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")


def latest_run(output_dir: Path) -> Path:
    runs = sorted(path for path in output_dir.iterdir() if path.is_dir())
    if not runs:
        raise AssertionError("inventory produced no Windows output directory")
    return runs[-1]


class AcceptedHashTests(unittest.TestCase):
    def test_three_accepted_lua_hashes_match_baseline(self):
        for name, (path, expected, size) in ACCEPTED.items():
            data = path.read_bytes()
            self.assertEqual(len(data), size, name)
            self.assertEqual(hashlib.sha256(data).hexdigest(), expected, name)

    def test_observability_candidate_is_not_the_live_hash(self):
        candidate = ROOT / "candidate" / "ugv_brake.lua"
        self.assertEqual(
            sha256(candidate),
            "626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217",
        )
        self.assertNotEqual(sha256(candidate), ACCEPTED["ugv_brake.lua"][1])

    def test_readback_pins_match_accepted_hashes(self):
        text = (ROOT / "full_fc_readback.py").read_text(encoding="utf-8")
        for _name, (_path, expected, _size) in ACCEPTED.items():
            self.assertIn(expected, text)


class MavftpLimitationTests(unittest.TestCase):
    def test_complete_executable_inventory_stays_unprovable(self):
        status = completeness.complete_executable_inventory_status()
        self.assertEqual(status["status"], "UNPROVABLE")
        self.assertNotEqual(status["status"], "PASS")

    def test_omitted_long_lua_name_still_autoloads(self):
        name = "x" * (completeness.MIN_UNLISTABLE_LUA_NAME - 4) + ".lua"
        self.assertEqual(len(name), 226)
        self.assertTrue(completeness.lua_autoload_script_name(name))
        self.assertTrue(completeness.mavftp_permanently_omits_file(name, 0xFFFFFFFF))
        self.assertTrue(completeness.executable_script_may_be_omitted(name))

    def test_listed_identity_cannot_be_merged_into_completeness(self):
        listed = completeness.listed_inventory_status(
            [("F", "ugv_brake.lua", 14370), ("D", "modules", None)],
            [("F", "rc_arbiter.lua", 2308), ("F", "web_manual_command.lua", 892)],
        )
        identity = completeness.known_three_identity_status({
            "/APM/scripts/ugv_brake.lua": {"matches_candidate": True},
            "/APM/scripts/modules/rc_arbiter.lua": {"matches_candidate": True},
            "/APM/scripts/modules/web_manual_command.lua": {"matches_candidate": True},
        })
        executable = completeness.complete_executable_inventory_status()
        profile = completeness.active_runtime_profile_status(False)
        self.assertTrue(completeness.merge_forbidden(listed, identity, executable, profile))


class PowerShellScriptGuardTests(unittest.TestCase):
    def test_script_exists_and_requires_read_only_disk(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("IsReadOnly", text)
        self.assertIn("AllowDirectoryFixture", text)
        self.assertIn("FileAccess]::Read", text)
        self.assertIn("e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7", text)
        self.assertIn("21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946", text)
        self.assertIn("727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d", text)

    def test_script_does_not_write_to_sd_or_change_disk_mode(self):
        text = SCRIPT.read_text(encoding="utf-8")
        for marker in WRITE_MARKERS:
            self.assertNotIn(marker, text, marker)
        self.assertNotIn("[System.IO.FileAccess]::Write", text)
        self.assertNotIn("FileMode]::Create", text)
        self.assertNotIn("FileMode]::Append", text)

    def test_live_mode_refuses_a_writable_or_non_drive_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            sd_root = Path(tmp) / "sd"
            output = Path(tmp) / "out"
            populate_pass_tree(sd_root)
            command = [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(SCRIPT),
                "-SdRoot",
                str(sd_root),
                "-OutputDir",
                str(output),
            ]
            result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output.exists() and any(output.iterdir()))


class FixtureInventoryTests(unittest.TestCase):
    def test_pass_fixture_records_hashes_and_leaves_sd_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            sd_root = Path(tmp) / "sd"
            output = Path(tmp) / "out"
            populate_pass_tree(sd_root)
            before = snapshot(sd_root)
            result = run_inventory(sd_root, output)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("SD_LUA_INVENTORY_PASS", result.stdout)
            after = snapshot(sd_root)
            self.assertEqual(before, after)
            run_dir = latest_run(output)
            report = json.loads((run_dir / "inventory.json").read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["autoload_lua"], ["ugv_brake.lua"])
            self.assertEqual(
                report["module_lua"],
                [
                    "APM/scripts/modules/rc_arbiter.lua",
                    "APM/scripts/modules/web_manual_command.lua",
                ],
            )
            self.assertTrue(all(item["match"] for item in report["hashes"]))
            self.assertTrue((run_dir / "SHA256SUMS").is_file())
            self.assertTrue(str(run_dir).startswith(str(output)))

    def test_hidden_lua_is_recorded_and_not_autoloaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            sd_root = Path(tmp) / "sd"
            output = Path(tmp) / "out"
            populate_pass_tree(sd_root)
            hidden = sd_root / "APM" / "scripts" / ".hidden.lua"
            hidden.write_text("-- hidden\n", encoding="utf-8")
            before = snapshot(sd_root)
            result = run_inventory(sd_root, output)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(before, snapshot(sd_root))
            report = json.loads((latest_run(output) / "inventory.json").read_text(encoding="utf-8"))
            self.assertIn("APM/scripts/.hidden.lua", report["hidden_or_dot_names"])
            self.assertEqual(report["autoload_lua"], ["ugv_brake.lua"])

    def test_long_lua_name_is_recorded(self):
        tmp = tempfile.mkdtemp()
        try:
            sd_root = Path(tmp) / "sd"
            output = Path(tmp) / "out"
            populate_pass_tree(sd_root)
            long_name = "x" * 222 + ".lua"
            self.assertEqual(len(long_name), 226)
            long_path = sd_root / "APM" / "scripts" / long_name
            with open(win_long(long_path), "w", encoding="utf-8") as handle:
                handle.write("-- long\n")
            before = snapshot(sd_root)
            result = run_inventory(sd_root, output)
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertEqual(before, snapshot(sd_root))
            report = json.loads((latest_run(output) / "inventory.json").read_text(encoding="utf-8"))
            long_names = report["long_names"]
            if isinstance(long_names, str):
                long_names = [long_names]
            autoload = report["autoload_lua"]
            if isinstance(autoload, str):
                autoload = [autoload]
            self.assertIn("APM/scripts/" + long_name, long_names)
            self.assertIn(long_name, autoload)
            self.assertEqual(report["status"], "FAIL")
        finally:
            remove_tree(Path(tmp))

    def test_extra_autoload_lua_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            sd_root = Path(tmp) / "sd"
            output = Path(tmp) / "out"
            populate_pass_tree(sd_root)
            (sd_root / "APM" / "scripts" / "extra.lua").write_text("-- extra\n", encoding="utf-8")
            result = run_inventory(sd_root, output)
            self.assertEqual(result.returncode, 2)
            report = json.loads((latest_run(output) / "inventory.json").read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any(item.startswith("unexpected_autoload_set:") for item in report["errors"]))

    def test_hash_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            sd_root = Path(tmp) / "sd"
            output = Path(tmp) / "out"
            populate_pass_tree(sd_root)
            target = sd_root / "APM" / "scripts" / "ugv_brake.lua"
            target.write_bytes(target.read_bytes() + b"\n")
            result = run_inventory(sd_root, output)
            self.assertEqual(result.returncode, 2)
            report = json.loads((latest_run(output) / "inventory.json").read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any(item.startswith("hash_mismatch:") for item in report["errors"]))

    def test_nested_module_lua_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            sd_root = Path(tmp) / "sd"
            output = Path(tmp) / "out"
            populate_pass_tree(sd_root)
            nested = sd_root / "APM" / "scripts" / "modules" / "MAVLink"
            nested.mkdir()
            (nested / "mavlink_msgs.lua").write_text("-- nested\n", encoding="utf-8")
            result = run_inventory(sd_root, output)
            self.assertEqual(result.returncode, 2)
            report = json.loads((latest_run(output) / "inventory.json").read_text(encoding="utf-8"))
            self.assertIn("APM/scripts/modules/MAVLink/mavlink_msgs.lua", report["module_lua"])
            self.assertEqual(report["status"], "FAIL")

    def test_output_inside_sd_root_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            sd_root = Path(tmp) / "sd"
            populate_pass_tree(sd_root)
            before = snapshot(sd_root)
            result = run_inventory(sd_root, sd_root / "windows-out")
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(before, snapshot(sd_root))
            self.assertFalse((sd_root / "windows-out").exists())


if __name__ == "__main__":
    unittest.main()
