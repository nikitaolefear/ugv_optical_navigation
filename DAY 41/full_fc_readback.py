"""Read seven FC parameters and the active brake Lua files in one HOLD window.

The exclusive serial window, Owner stop, socket guard and restore come from the
accepted exclusive readback tool. This file adds the remaining parameter reads
and a read-only MAVFTP identity check. It does not write parameters, deploy Lua,
or select the WEB MANUAL service.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import time
from zlib import crc32

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import lua_directory_completeness as lua_completeness

READBACK_DIR = HERE if (HERE / "exclusive_readback.py").is_file() else HERE.parent / "DAY 39" / "readback"
RECORDER_CANDIDATES = (
    HERE / "record_hold_stability.py",
    HERE.parent / "DAY 31" / "integration" / "record_hold_stability.py",
)

PINS = {
    "exclusive_readback.py": "ddcdeb6bd23eba0082031e7a831f64635de987b400ff4f588301d02d02d6f888",
    "hold_observer.py": "ffdce15f187a893fed6bc50fc8129f1d40bd2900af0d8c1d978d243b8f91ad12",
    "clear-backend-sock": "eab18681c77175e8a239343616d5d5ef551ed3207a3b837793036a77c8a50c03",
    "record_hold_stability.py": "38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be",
}

PARAMS = (
    "UGVB_SERVICE",
    "UGVB_APPLY_ONLY",
    "UGVB_CH_APPLY",
    "UGVB_CH_RELEASE",
    "RC_OPTIONS",
    "SERVO5_FUNCTION",
    "SERVO6_FUNCTION",
)
HOLD_ONLY = {
    "UGVB_SERVICE": 0.0,
    "UGVB_APPLY_ONLY": 1.0,
    "UGVB_CH_APPLY": 999.0,
    "UGVB_CH_RELEASE": 2000.0,
    "SERVO5_FUNCTION": 94.0,
    "SERVO6_FUNCTION": 95.0,
}
WEB_MANUAL = dict(HOLD_ONLY, UGVB_SERVICE=3.0, UGVB_APPLY_ONLY=0.0)
ROVER_472 = (4, 7, 2)
FILES = {
    "/APM/scripts/ugv_brake.lua": "e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7",
    "/APM/scripts/modules/rc_arbiter.lua": "21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946",
    "/APM/scripts/modules/web_manual_command.lua": "727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d",
}
DIRECTORIES = ("/APM/scripts", "/APM/scripts/modules")
HOLD = 4
FTP_CAPABILITY = 0x20
TERMINATE, LIST, OPEN_RO, READ, CRC = 1, 3, 4, 5, 14
ACK, NAK, EOF, UNKNOWN_COMMAND = 128, 129, 6, 7
HEADER = struct.Struct("<HBBBBBBI")
MAX_DATA = 239
MAX_FILE = 256 * 1024
SERIAL_SECONDS = 180


def recorder_path():
    for path in RECORDER_CANDIDATES:
        if path.is_file():
            return path
    raise RuntimeError("Pinned recorder is missing")


def verify_pins():
    locations = {
        "exclusive_readback.py": READBACK_DIR / "exclusive_readback.py",
        "hold_observer.py": READBACK_DIR / "hold_observer.py",
        "clear-backend-sock": READBACK_DIR / "clear-backend-sock",
        "record_hold_stability.py": recorder_path(),
    }
    for name, expected in PINS.items():
        digest = hashlib.sha256(locations[name].read_bytes()).hexdigest()
        if digest != expected:
            raise RuntimeError(f"Source identity mismatch: {name}")
    return locations


def load_base():
    verify_pins()
    sys.path.insert(0, str(READBACK_DIR))
    import exclusive_readback as base
    return base


def heartbeat_ok(message, armed_flag):
    if message.base_mode & armed_flag or message.custom_mode != HOLD:
        raise RuntimeError("FC is no longer HOLD/DISARMED")
    return True


def param_value(message, expected):
    if message.get_type() != "PARAM_VALUE":
        return None
    name = message.param_id.decode("ascii") if isinstance(message.param_id, bytes) else message.param_id
    if name.rstrip("\0") != expected or not math.isfinite(message.param_value):
        return None
    return float(message.param_value)


def hold_only_errors(params):
    errors = []
    for name in PARAMS:
        value = params.get(name)
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            errors.append(name + "_UNREAD")
    for name, expected in HOLD_ONLY.items():
        if params.get(name) != expected:
            errors.append(name + "_HOLD_ONLY_MISMATCH")
    options = params.get("RC_OPTIONS")
    if not isinstance(options, (int, float)) or not math.isfinite(options) or int(options) & 2 == 0:
        errors.append("RC_OPTIONS_OVERRIDE_BIT_CLEAR")
    return errors


def web_manual_errors(params):
    errors = hold_only_errors(dict(params, UGVB_SERVICE=0.0, UGVB_APPLY_ONLY=1.0))
    errors = [item for item in errors if not item.startswith("UGVB_SERVICE") and not item.startswith("UGVB_APPLY_ONLY")]
    if params.get("UGVB_SERVICE") != 3.0:
        errors.append("UGVB_SERVICE_NOT_WEB_MANUAL")
    if params.get("UGVB_APPLY_ONLY") != 0.0:
        errors.append("UGVB_APPLY_ONLY_NOT_CLEARED")
    return errors


SKIP_RECORDS = (b"S", b"D.", b"D..")


def directory_records(data):
    """Walk one Rover 4.7.2 ListDirectory payload.

    ArduPilot Rover-4.7.2 GCS_FTP.cpp gen_dir_entry formats Fname\\tsize%c and
    Dname%c with an explicit NUL. list_dir then does index += required_space + 1,
    so each packed record is followed by the snprintf terminator NUL.
    response.size is that packed length. MAVLink spec pages may use a single
    NUL. Consume one optional extra NUL after each record. Empty records,
    missing delimiters, and leftover bytes fail closed.
    """
    if not data:
        raise RuntimeError("Empty FTP directory ACK")
    cursor = 0
    while cursor < len(data):
        end = data.find(b"\0", cursor)
        if end == -1:
            raise RuntimeError("Incomplete FTP directory page")
        if end == cursor:
            raise RuntimeError("Unsupported FTP directory entry")
        yield data[cursor:end]
        cursor = end + 1
        if data[cursor:cursor + 1] == b"\0":
            cursor += 1


def parse_directory_record(raw):
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise RuntimeError("Unsupported FTP directory entry") from exc
    if raw == b"S":
        return ("S", None, None)
    name, separator, size = text[1:].partition("\t")
    if not name or "/" in name or "\\" in name:
        raise RuntimeError("Unsupported FTP directory entry")
    if text.startswith("D") and not separator:
        return ("D", name, None)
    if (text.startswith("F") and separator and size.isdecimal()
            and len(size) <= 10 and int(size) <= 0xFFFFFFFF):
        return ("F", name, int(size))
    raise RuntimeError("Unsupported FTP directory entry")


def parse_directory(data):
    entries = []
    for raw in directory_records(data):
        if raw in SKIP_RECORDS:
            continue
        entries.append(parse_directory_record(raw))
    return entries


def firmware_ok(flight_sw_version):
    if not isinstance(flight_sw_version, int):
        return False
    major = (flight_sw_version >> 24) & 0xFF
    minor = (flight_sw_version >> 16) & 0xFF
    patch = (flight_sw_version >> 8) & 0xFF
    return (major, minor, patch) == ROVER_472


def require_brake_files(scripts, modules):
    names = [name for kind, name, _size in scripts if kind == "F"]
    if names.count("ugv_brake.lua") != 1:
        raise RuntimeError("Active ugv_brake.lua is missing or duplicated")
    unexpected_scripts = sorted(
        name for name in names if name.endswith(".lua") and name != "ugv_brake.lua"
    )
    if unexpected_scripts:
        raise RuntimeError("Unexpected Lua script: " + ",".join(unexpected_scripts))
    module_names = [name for kind, name, _size in modules if kind == "F"]
    for required in ("rc_arbiter.lua", "web_manual_command.lua"):
        if module_names.count(required) != 1:
            raise RuntimeError(f"Active module is missing or duplicated: {required}")
    unexpected = sorted(name for name in module_names if name.endswith(".lua") and name not in {
        "rc_arbiter.lua", "web_manual_command.lua",
    })
    if unexpected:
        raise RuntimeError("Unexpected Lua module: " + ",".join(unexpected))
    return {
        "ugv_brake.lua": next(size for kind, name, size in scripts if name == "ugv_brake.lua"),
        "rc_arbiter.lua": next(size for kind, name, size in modules if name == "rc_arbiter.lua"),
        "web_manual_command.lua": next(size for kind, name, size in modules if name == "web_manual_command.lua"),
    }


def ardupilot_crc(data):
    return crc32(data, 0xFFFFFFFF) ^ 0xFFFFFFFF


def ftp_payload(sequence, opcode, *, offset=0, path=None, count=0):
    if opcode not in (TERMINATE, LIST, OPEN_RO, READ, CRC):
        raise ValueError("FTP opcode is not read-only")
    if opcode in (LIST, OPEN_RO, CRC):
        allowed = DIRECTORIES if opcode == LIST else tuple(FILES)
        if path not in allowed:
            raise ValueError("FTP path is outside the evidence set")
        body = path.encode("ascii")
    else:
        if path is not None:
            raise ValueError("Unexpected FTP path")
        body = b""
    if opcode == READ and not 1 <= count <= MAX_DATA:
        raise ValueError("FTP read count is outside the protocol limit")
    size = count if opcode == READ else len(body)
    return HEADER.pack(sequence, 0, opcode, size, 0, 0, 0, offset) + body


def parse_ftp_reply(payload, sequence, opcode, offset):
    if len(payload) < HEADER.size:
        raise RuntimeError("Short FTP reply")
    number, session, reply_opcode, size, request, burst, _pad, reply_offset = HEADER.unpack_from(payload)
    if (number != (sequence + 1) & 0xFFFF or session != 0 or request != opcode
            or burst or size > MAX_DATA or reply_opcode not in (ACK, NAK)):
        raise RuntimeError("Uncorrelated FTP reply")
    data = payload[HEADER.size:HEADER.size + size]
    if reply_opcode == ACK and reply_offset != offset:
        raise RuntimeError("FTP offset mismatch")
    return reply_opcode, data


class Link:
    def __init__(self, dialect, fd, identity, base):
        import select

        self.select = select
        self.dialect = dialect
        self.fd = fd
        self.identity = identity
        self.base = base
        self.deadline = time.monotonic() + SERIAL_SECONDS
        self.operation_deadline = self.deadline
        self.parser = dialect.MAVLink(None)
        self.parser.robust_parsing = True
        self.sender = dialect.MAVLink(self, srcSystem=255, srcComponent=192)
        self.sequence = 0
        self.heartbeat_at = None

    def write(self, frame):
        remaining = self.operation_deadline - time.monotonic()
        if remaining <= 0 or not self.select.select([], [self.fd], [], remaining)[1]:
            raise TimeoutError("FC serial write deadline")
        if os.write(self.fd, frame) != len(frame):
            raise OSError("Short MAVLink write")
        return len(frame)

    def guard(self):
        if self.base.unit()[2] != 0 or self.base.ownership([os.getpid()]) != self.identity:
            raise RuntimeError("Exclusive window lost")

    def receive(self, match):
        while (remaining := self.operation_deadline - time.monotonic()) > 0:
            if not self.select.select([self.fd], [], [], remaining)[0]:
                break
            data = os.read(self.fd, 4096)
            if not data:
                raise OSError("FC serial EOF")
            found = None
            for message in self.parser.parse_buffer(data) or ():
                if (message.get_srcSystem(), message.get_srcComponent()) != (1, 1):
                    continue
                if message.get_type() == "HEARTBEAT":
                    heartbeat_ok(message, self.dialect.MAV_MODE_FLAG_SAFETY_ARMED)
                    self.heartbeat_at = time.monotonic()
                result = match(message)
                if result is not None:
                    found = result
            if found is not None:
                if self.heartbeat_at is None or time.monotonic() - self.heartbeat_at > 1.5:
                    raise RuntimeError("HOLD heartbeat is stale")
                return found
        raise TimeoutError("FC 1/1 response deadline")

    def parameter(self, name):
        self.guard()
        self.operation_deadline = min(self.deadline, time.monotonic() + 3)
        self.sender.param_request_read_send(1, 1, name.encode("ascii"), -1)
        return self.receive(lambda message: param_value(message, name))

    def autopilot_version(self):
        self.guard()
        self.operation_deadline = min(self.deadline, time.monotonic() + 3)
        self.sender.autopilot_version_request_send(1, 1)

        def match(message):
            if message.get_type() == "AUTOPILOT_VERSION":
                return int(message.capabilities), int(message.flight_sw_version)
            return None

        return self.receive(match)

    def ftp(self, opcode, *, offset=0, path=None, count=0):
        self.guard()
        self.operation_deadline = min(self.deadline, time.monotonic() + 3)
        sequence = self.sequence
        self.sequence = (sequence + 2) & 0xFFFF
        payload = ftp_payload(sequence, opcode, offset=offset, path=path, count=count)
        self.sender.file_transfer_protocol_send(0, 1, 1, list(payload.ljust(251, b"\0")))

        def match(message):
            if message.get_type() != "FILE_TRANSFER_PROTOCOL":
                return None
            if (message.target_system, message.target_component) != (255, 192):
                return None
            return parse_ftp_reply(bytes(message.payload), sequence, opcode, offset)

        return self.receive(match)


def list_directory(link, path):
    entries = []
    offset = 0
    for _ in range(32):
        opcode, data = link.ftp(LIST, offset=offset, path=path)
        if opcode == NAK and data == bytes([EOF]):
            return entries
        if opcode != ACK:
            raise RuntimeError(f"Directory listing rejected: {path}")
        try:
            records = list(directory_records(data))
            page = []
            for raw in records:
                if raw in SKIP_RECORDS:
                    continue
                page.append(parse_directory_record(raw))
        except RuntimeError:
            print(json.dumps({
                "source": "1/1",
                "directory": path,
                "ftp_list_parse_error": True,
                "offset": offset,
                "declared_size": len(data),
                "payload_hex": data[:MAX_DATA].hex(),
            }, sort_keys=True), flush=True)
            raise
        entries.extend(page)
        offset += len(records)
        if offset > 512:
            raise RuntimeError("FTP directory entry limit")
    raise RuntimeError("FTP directory pagination limit")


def read_file(link, path, listed_size):
    if not 0 < listed_size <= MAX_FILE:
        raise RuntimeError("FC script size outside the evidence limit")
    opcode, data = link.ftp(OPEN_RO, path=path)
    if opcode != ACK or len(data) != 4 or struct.unpack("<I", data)[0] != listed_size:
        raise RuntimeError(f"OpenFileRO refused or size changed: {path}")
    contents = bytearray()
    try:
        while len(contents) < listed_size:
            length = min(MAX_DATA, listed_size - len(contents))
            opcode, part = link.ftp(READ, offset=len(contents), count=length)
            if opcode != ACK or len(part) != length:
                raise RuntimeError(f"Incomplete FTP read: {path}")
            contents.extend(part)
    finally:
        opcode, data = link.ftp(TERMINATE)
        if opcode != ACK or data:
            raise RuntimeError("Read-only FTP session did not close")
    opcode, data = link.ftp(CRC, path=path)
    if opcode == ACK and len(data) == 4:
        remote = struct.unpack("<I", data)[0]
        if remote != ardupilot_crc(contents):
            raise RuntimeError(f"Remote CRC mismatch: {path}")
    elif not (opcode == NAK and data == bytes([UNKNOWN_COMMAND])):
        raise RuntimeError(f"CRC request failed: {path}")
    digest = hashlib.sha256(contents).hexdigest()
    return listed_size, digest, digest == FILES[path]


def sample(dialect, identity, base):
    import termios

    with base.exclusive_port(identity) as fd:
        termios.tcflush(fd, termios.TCIFLUSH)
        link = Link(dialect, fd, identity, base)
        link.operation_deadline = min(link.deadline, time.monotonic() + 4)
        link.receive(lambda message: True if message.get_type() == "HEARTBEAT" else None)
        params = {name: link.parameter(name) for name in PARAMS}
        print(json.dumps({"source": "1/1", "parameters": params}), flush=True)
        capabilities, flight_sw_version = link.autopilot_version()
        print(json.dumps({
            "source": "1/1",
            "flight_sw_version": flight_sw_version,
            "firmware_472": firmware_ok(flight_sw_version),
            "ftp_capability": bool(capabilities & FTP_CAPABILITY),
        }), flush=True)
        if not firmware_ok(flight_sw_version):
            raise RuntimeError("Firmware is not confirmed Rover 4.7.2")
        if capabilities & FTP_CAPABILITY == 0:
            raise RuntimeError("FC does not advertise MAVFTP capability 0x20")
        listing = {path: list_directory(link, path) for path in DIRECTORIES}
        for path, entries in listing.items():
            print(json.dumps({"source": "1/1", "directory": path, "entries": entries}), flush=True)
        sizes = require_brake_files(listing[DIRECTORIES[0]], listing[DIRECTORIES[1]])
        print(json.dumps(lua_completeness.listed_inventory_status(
            listing[DIRECTORIES[0]], listing[DIRECTORIES[1]],
        ), sort_keys=True), flush=True)
        print(json.dumps(lua_completeness.complete_executable_inventory_status(),
                         sort_keys=True), flush=True)
        files = {}
        for path, expected_size_name in (
            ("/APM/scripts/ugv_brake.lua", "ugv_brake.lua"),
            ("/APM/scripts/modules/rc_arbiter.lua", "rc_arbiter.lua"),
            ("/APM/scripts/modules/web_manual_command.lua", "web_manual_command.lua"),
        ):
            size, digest, matched = read_file(link, path, sizes[expected_size_name])
            files[path] = {"bytes": size, "sha256": digest, "matches_candidate": matched}
            print(json.dumps({"source": "1/1", "path": path, **files[path]}), flush=True)
        link.guard()
        errors = hold_only_errors(params)
        if errors:
            raise RuntimeError("HOLD-only profile mismatch: " + ",".join(errors))
        identity = lua_completeness.known_three_identity_status(files)
        print(json.dumps(identity, sort_keys=True), flush=True)
        print(json.dumps(lua_completeness.active_runtime_profile_status(False),
                         sort_keys=True), flush=True)
        if identity["status"] != "PASS":
            raise RuntimeError("Active FC Lua does not match the WEB MANUAL candidate")
        return params, files


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--owner-down-admitted", action="store_true")
    args = parser.parse_args()
    if not hasattr(os, "geteuid") or os.geteuid() != 0 or not args.owner_down_admitted:
        parser.error("Separate Owner-down admission and operator sudo are required")
    base = load_base()
    recorder, _ = base.load_recorder(recorder_path())
    from pymavlink.dialects.v20 import ardupilotmega

    with base.session_lock():
        base.trusted_socket_helper()
        base.socket_identity(base.SOCKET)
        before = base.prove_active()
        first = base.guarded_sample(recorder, modes=(HOLD,))
        if first["owner_pid"] != before[0]:
            raise RuntimeError("Owner changed before stop")
        for name in base.SIGNALS:
            base.signal.signal(getattr(base.signal, name), base.interrupted)
        try:
            base.run("systemctl", "stop", base.UNIT, seconds=35)
            sample(ardupilotmega, before[2], base)
        finally:
            for name in base.SIGNALS:
                base.signal.signal(getattr(base.signal, name), base.signal.SIG_IGN)
            restored = base.restore(recorder)
            if restored[2:] != before[2:]:
                raise RuntimeError("Restored serial identity or Owner profile changed")
            print("OWNER_RESTORED", restored[0], flush=True)
            base.observe_60(recorder, restored, first, modes=(HOLD,))
            print("POST_RESTORE_60S_PASS", flush=True)
        print("EXECUTABLE_LUA_INVENTORY_UNPROVABLE", flush=True)
        print("LISTED_LUA_IDENTITY_PASS", flush=True)
        print("FULL_FC_READBACK_PASS", flush=True)


if __name__ == "__main__":
    main()
