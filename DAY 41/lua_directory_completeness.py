"""Rover 4.7.2 Lua autoload versus MAVFTP ListDirectory completeness.

Firmware tag Rover-4.7.2, commit fb773567896014da007bca58358704d4a0d8516f.

This module does not talk to the FC. It records firmware limits so a listed
directory is not treated as the set of executable Lua files.
"""
from __future__ import annotations

FIRMWARE_TAG = "Rover-4.7.2"
FIRMWARE_COMMIT = "fb773567896014da007bca58358704d4a0d8516f"
SCRIPTING_DIRECTORY = "/APM/scripts"
MODULES_DIRECTORY = "/APM/scripts/modules"
MAX_DATA = 239
MAX_NAME_LEN = 255
# gen_dir_entry F%s\t%u%c: 1 + name + 1 + digits + 1. Ten-digit size is the
# worst case that still packs. needed_space >= MAX_DATA is never emitted.
MIN_UNLISTABLE_LUA_NAME = MAX_DATA - 13  # 226
EXPECTED_SCRIPTS = ("ugv_brake.lua",)
EXPECTED_MODULES = ("rc_arbiter.lua", "web_manual_command.lua")


def lua_autoload_script_name(name):
    """True if load_all_scripts_in_dir would attempt luaL_loadfile on this d_name.

    lua_scripts.cpp: length is uint8_t strlen; skip if length < 5, d_name[0]=='.',
    or last four bytes are not exactly '.lua'. Only SCRIPTING_DIRECTORY is scanned.
    Modules are not autoloaded.
    """
    if not isinstance(name, str) or not name or len(name) > MAX_NAME_LEN:
        return False
    if "/" in name or "\\" in name:
        return False
    if len(name) < 5 or name[0] == ".":
        return False
    return name.endswith(".lua")


def lua_autoload_module_name(name):
    """Modules are not autoloaded. require() uses package.path under /modules/."""
    return False


def mavftp_file_needed_space(name, size):
    """GCS_FTP.cpp gen_dir_entry snprintf return for a regular file."""
    if not isinstance(name, str) or not isinstance(size, int) or size < 0:
        raise ValueError("invalid FTP file record")
    return 1 + len(name.encode("ascii")) + 1 + len(str(size)) + 1


def mavftp_permanently_omits_file(name, size):
    """True when ListDirectory never emits this file.

    Offset burn drops needed_space > 239. Packing at index 0 drops
    needed_space >= 239 (required_space + 0 >= sizeof data, then EOF).
    """
    try:
        needed = mavftp_file_needed_space(name, size)
    except (ValueError, UnicodeEncodeError):
        return True
    return needed >= MAX_DATA


def executable_script_may_be_omitted(name, size=0xFFFFFFFF):
    """A SCRIPTING_DIRECTORY autoload name that MAVFTP can silently drop."""
    return lua_autoload_script_name(name) and mavftp_permanently_omits_file(name, size)


def listed_lua_names(entries):
    return [name for kind, name, _size in entries if kind == "F" and name.endswith(".lua")]


def listed_inventory_status(scripts, modules):
    """Status of names MAVFTP actually returned. Absence of extras is not completeness."""
    script_names = listed_lua_names(scripts)
    module_names = listed_lua_names(modules)
    errors = []
    if script_names.count("ugv_brake.lua") != 1:
        errors.append("listed_ugv_brake_missing_or_duplicated")
    extras = sorted(name for name in script_names if name != "ugv_brake.lua")
    if extras:
        errors.append("listed_unexpected_script:" + ",".join(extras))
    for required in EXPECTED_MODULES:
        if module_names.count(required) != 1:
            errors.append("listed_module_missing_or_duplicated:" + required)
    extra_modules = sorted(name for name in module_names if name not in EXPECTED_MODULES)
    if extra_modules:
        errors.append("listed_unexpected_module:" + ",".join(extra_modules))
    return {
        "source": "1/1",
        "evidence": "listed_directory_inventory",
        "status": "FAIL" if errors else "PASS",
        "errors": errors,
        "listed_scripts": script_names,
        "listed_modules": module_names,
    }


def known_three_identity_status(files):
    expected = {
        "/APM/scripts/ugv_brake.lua",
        "/APM/scripts/modules/rc_arbiter.lua",
        "/APM/scripts/modules/web_manual_command.lua",
    }
    if set(files) != expected:
        return {
            "source": "1/1",
            "evidence": "known_three_lua_identity",
            "status": "FAIL",
            "reason": "identity set is not the three WEB MANUAL files",
        }
    matched = all(item.get("matches_candidate") is True for item in files.values())
    return {
        "source": "1/1",
        "evidence": "known_three_lua_identity",
        "status": "PASS" if matched else "FAIL",
    }


def complete_executable_inventory_status():
    """MAVFTP cannot prove the autoload set. Do not treat this as PASS."""
    return {
        "source": "1/1",
        "evidence": "complete_executable_lua_inventory",
        "status": "UNPROVABLE",
        "firmware_tag": FIRMWARE_TAG,
        "firmware_commit": FIRMWARE_COMMIT,
        "autoload_directory": SCRIPTING_DIRECTORY,
        "modules_not_autoloaded": MODULES_DIRECTORY,
        "reason": (
            "Rover 4.7.2 load_all_scripts_in_dir loads every non-hidden *.lua in "
            "/APM/scripts. GCS_FTP gen_dir_entry omits files whose packed record "
            "is >= 239 bytes (d_name length 226-255 with a large size, or 235-255 "
            "with a small size). Those names still autoload. FatFs d_type is "
            "DT_REG for files, so omission is length/stat, not skip markers. "
            "Listed extra-Lua absence is not proof that omitted names are absent."
        ),
        "operator_procedure": "DAY 41/LUA-DIRECTORY-COMPLETENESS-RESOLUTION.md",
    }


def active_runtime_profile_status(confirmed):
    return {
        "source": "1/1",
        "evidence": "active_runtime_profile",
        "status": "PASS" if confirmed else "UNCONFIRMED",
        "note": "UGVB_PROFILE session evidence is a separate window. It is not a directory inventory.",
    }


def merge_forbidden(listed, identity, executable, profile):
    """True when a caller tries to promote three listed hashes into executable completeness."""
    return (
        listed.get("status") == "PASS"
        and identity.get("status") == "PASS"
        and executable.get("status") != "PASS"
        and profile.get("status") in ("PASS", "UNCONFIRMED")
    )
