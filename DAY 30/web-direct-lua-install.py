"""Swap and attest Lua while Owner is stopped and Pixhawk is in APPLY-only."""
import hashlib
import os
from pathlib import Path
import stat
import sys
import tempfile
import time
import uuid

from pymavlink import mavftp, mavutil

PORT = Path('/dev/ttyACM1')
ACTIVE = '/APM/scripts/ugv_brake.lua'
ATTESTED = Path('/var/lib/ugv-day30-4e59f5a/candidate.lua')
INHIBIT = Path('/run/ugv-disarm-policy/inhibit')
mav = mavutil.mavlink


def require(test, message):
    if not test:
        raise RuntimeError(message)


def atomic(path, data):
    fd, temporary = tempfile.mkstemp(prefix='.brake-', dir=path.parent)
    with os.fdopen(fd, 'wb') as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, path)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def verify_exclusive_usb():
    target = PORT.stat()
    require(stat.S_ISCHR(target.st_mode), 'Missing Pixhawk USB serial device')
    for fd in Path('/proc').glob('[0-9]*/fd/*'):
        try:
            opened = fd.stat()
        except FileNotFoundError:
            continue
        require(not (stat.S_ISCHR(opened.st_mode) and opened.st_rdev == target.st_rdev),
                'Pixhawk serial still has an owner')


def wait(connection, kind, matches, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        reply = connection.recv_match(type=kind, blocking=True, timeout=.25)
        if reply is not None and (reply.get_srcSystem(), reply.get_srcComponent()) == (1, 1) and matches(reply):
            return reply
    raise RuntimeError(f'No qualifying {kind} from Pixhawk')


def command(connection, identifier, first):
    connection.mav.command_long_send(1, 1, identifier, 0, first, 0, 0, 0, 0, 0, 0)


def verify_hold(connection):
    hb = wait(connection, 'HEARTBEAT', lambda row: row.autopilot == 3 and row.type == 10)
    require(hb.custom_mode == 4 and not hb.base_mode & 128, 'HOLD/DISARMED required')
    require(INHIBIT.is_file(), 'DISARM inhibit is missing')


def verify_apply_parameters(connection):
    verify_hold(connection)
    for name, expected in (('UGVB_APPLY_ONLY', 1), ('UGVB_SERVICE', 0)):
        for _ in range(3):
            connection.mav.param_request_read_send(1, 1, name.encode(), -1)
            try:
                row = wait(connection, 'PARAM_VALUE', lambda entry: entry.param_id == name, timeout=2)
            except RuntimeError:
                continue
            require(row.param_value == expected, f'Unexpected {name}')
            break
        else:
            raise RuntimeError(f'No readback for {name}')


def verify_apply(connection):
    verify_apply_parameters(connection)
    command(connection, mav.MAV_CMD_REQUEST_MESSAGE, mav.MAVLINK_MSG_ID_SERVO_OUTPUT_RAW)
    sample = wait(connection, 'SERVO_OUTPUT_RAW', lambda row: row.port == 0)
    require((sample.servo5_raw, sample.servo6_raw) == (999, 999), 'Expected 999/999')


def restart_lua(connection):
    verify_hold(connection)
    command(connection, mav.MAV_CMD_SCRIPTING, mav.SCRIPTING_CMD_STOP_AND_RESTART)
    ack = wait(connection, 'COMMAND_ACK', lambda row: row.command == mav.MAV_CMD_SCRIPTING)
    require(ack.result == mav.MAV_RESULT_ACCEPTED, 'Pixhawk rejected Lua restart')
    verify_apply(connection)


def check(reply):
    require(reply.error_code == 0, f'MAVFTP operation failed: {reply}')


def download(ftp, remote, output):
    output.unlink(missing_ok=True)
    check(ftp.cmd_get([remote, str(output)]))
    check(ftp.process_ftp_reply('OpenFileRO', timeout=15))
    return output.read_bytes()


def upload(ftp, local, remote, scratch):
    check(ftp.cmd_put([str(local), remote]))
    check(ftp.process_ftp_reply('CreateFile', timeout=20))
    require(download(ftp, remote, scratch) == local.read_bytes(), 'MAVFTP staged readback mismatch')


def transfer(action, backup, candidate):
    pending = backup / 'lua-swap-pending'
    marker = backup / 'pixhawk-original-name'
    saved = backup / 'pixhawk-original.lua'
    if action == 'install':
        require(not pending.exists(), 'Existing Lua rollback is pending')
    if action == 'restore' and not pending.exists():
        return
    verify_exclusive_usb()
    connection = mavutil.mavlink_connection(str(PORT), baud=115200, source_system=255,
                                            source_component=190, autoreconnect=False)
    try:
        if action == 'install':
            verify_apply(connection)
        else:
            verify_apply_parameters(connection)
        ftp = mavftp.MAVFTP(connection, 1, 1)
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp) / 'readback'
            if action == 'install':
                original = download(ftp, ACTIVE, scratch)
                require(original == ATTESTED.read_bytes(), 'Current Lua does not match the installed DAY 30 baseline')
                atomic(saved, original)
                suffix = uuid.uuid4().hex[:8]
                remote_backup = ACTIVE + '.web-' + suffix + '.bak'
                atomic(marker, remote_backup.encode())
                staged = remote_backup + '.staged'
                upload(ftp, candidate, staged, scratch)
                verify_hold(connection)
                atomic(pending, b'1\n')
                check(ftp.cmd_rename([ACTIVE, remote_backup]))
                check(ftp.cmd_rename([staged, ACTIVE]))
                expected = candidate.read_bytes()
            else:
                expected = saved.read_bytes()
                remote_backup = marker.read_text()
                # Keep the saved original intact while preparing the rollback image.
                staged = remote_backup + '.restore-' + uuid.uuid4().hex[:8]
                upload(ftp, saved, staged, scratch)
                displaced = ftp.cmd_rename([ACTIVE, staged + '.displaced'])
                if displaced.error_code not in (0, mavftp.FtpError.FileNotFound):
                    check(displaced)
                check(ftp.cmd_rename([staged, ACTIVE]))
            require(download(ftp, ACTIVE, scratch) == expected, 'Active Lua readback mismatch')
            restart_lua(connection)
            atomic(ATTESTED, expected)
            if action == 'restore':
                pending.unlink()
            print('Verified APPLY-only Lua SHA-256', hashlib.sha256(expected).hexdigest(), flush=True)
    finally:
        connection.close()


if __name__ == '__main__':
    action, backup, candidate = sys.argv[1:]
    require(os.geteuid() == 0 and action in ('install', 'restore'), 'Invalid maintenance invocation')
    transfer(action, Path(backup), Path(candidate))
