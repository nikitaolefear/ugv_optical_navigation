"""Private, peer-credential checked local command channel; no serial access."""
import errno
import json
import hmac
import os
from dataclasses import dataclass
from pathlib import Path
import socket
import socketserver
import stat
import struct
import secrets
import time
from threading import Thread

try:
    import fcntl
except ImportError:  # pragma: no cover - Owner runs on Linux
    fcntl = None

from .engine import Rejected, finite
from .stage3 import Refused
from .stage3_operator import OPS

from .log_queue import OPS as LOG_OPS

STAGE3_OPERATIONS = OPS | LOG_OPS

LIMIT = 4096
MISSION_STATUS_REPLY_LIMIT = 8192


@dataclass(frozen=True)
class SocketPolicy:
    """Explicit server filesystem identity, distinct from allowed client UID.

    Cross-UID endpoints require an exact trusted GID and 0710/0660 modes.
    Provision the directory and group outside the service; clients never gain
    directory write permission. The service only changes its newly bound inode.
    """
    uid: int
    gid: int | None = None
    directory_mode: int = 0o700
    socket_mode: int = 0o600

    def __post_init__(self):
        if type(self.uid) is not int or self.uid < 0:
            raise ValueError('Invalid server UID')
        if self.gid is not None and (type(self.gid) is not int or self.gid < 0):
            raise ValueError('Invalid trusted GID')
        if (self.directory_mode, self.socket_mode) not in ((0o700, 0o600), (0o710, 0o660)):
            raise ValueError('Unsupported socket policy modes')
        if self.directory_mode == 0o710 and self.gid is None:
            raise ValueError('Cross-UID policy requires an explicit trusted GID')

    def check_parent(self, path):
        info = path.parent.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != self.uid or
                stat.S_IMODE(info.st_mode) != self.directory_mode or
                (self.gid is not None and info.st_gid != self.gid)):
            raise PermissionError('Unexpected socket directory identity or mode')

    def check_socket(self, path):
        info = path.lstat()
        if (not stat.S_ISSOCK(info.st_mode) or info.st_uid != self.uid or
                stat.S_IMODE(info.st_mode) != self.socket_mode or
                (self.gid is not None and info.st_gid != self.gid)):
            raise PermissionError('Unexpected socket identity or mode')
        return info


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('Duplicate JSON field')
        value[key] = item
    return value


def reject_constant(value):
    raise ValueError('Non-finite JSON number')


def receive(stream, *, timeout=.7, limit=LIMIT):
    deadline = time.monotonic() + timeout
    data = bytearray()
    while b'\n' not in data and len(data) <= limit:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('Request deadline expired')
        stream.settimeout(remaining)
        part = stream.recv(min(1024, limit + 1 - len(data)))
        if not part:
            raise ValueError('Incomplete request')
        data.extend(part)
    if len(data) > limit or not data.endswith(b'\n'):
        raise ValueError('Invalid request size')
    value = json.loads(data, object_pairs_hook=unique_object, parse_constant=reject_constant)
    if type(value) is not dict:
        raise ValueError('Object required')
    return value


def private_parent(path, uid):
    SocketPolicy(uid).check_parent(path)


def peer_uid(stream):
    return struct.unpack('3i', stream.getsockopt(
        socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize('3i')))[1]


def peer_generation(pid):
    # /proc stat field 22. Split from the final ')' to handle process names.
    fields = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
    return int(fields[19])


MISSION_OPERATIONS = ('MISSION_PREVIEW', 'MISSION_REQUEST', 'MISSION_STATUS')
MOTION_OPERATIONS = ('MOTION_START', 'MOTION_PAUSE', 'MOTION_RESUME', 'MOTION_STOP', 'MOTION_STATUS')
BRAKE_OPERATIONS = ('BRAKE_APPLY', 'BRAKE_RELEASE', 'BRAKE_WEB_KEEP', 'BRAKE_RESET')
BRAKE_STATES = ('REQUESTED', 'BLOCKED', 'UNKNOWN')


def brake_reply_valid(reply, actor_id, request_id):
    return (type(reply) is dict and {'id', 'actor_id', 'state'} <= reply.keys() <= {'id', 'actor_id', 'state', 'reason'} and
            reply['id'] == request_id and type(reply['actor_id']) is int and
            reply['actor_id'] == actor_id and reply['state'] in BRAKE_STATES and
            ('reason' not in reply or
             (reply['state'] != 'REQUESTED' and type(reply['reason']) is str and
              0 < len(reply['reason']) <= 96 and reply['reason'].isascii() and
              reply['reason'].replace('_', '').isalnum() and reply['reason'].isupper())))


def reclaim_stale_unix_socket(path):
    """Clear a leftover Unix socket path using clear-backend-sock semantics.

    Unlink only when connect_ex returns ECONNREFUSED (nothing accepts).
    Refuse when a live listener exists, the path is not a socket, access fails,
    or the probe result is ambiguous. Never uses unconditional rm -f.
    Caller must hold an exclusive flock on the parent directory to close the
    check-vs-unlink race against a concurrent Owner start.
    """
    path = Path(path)
    try:
        present = path.exists()
    except OSError as exc:
        raise PermissionError(f'Socket path inaccessible: {exc}') from exc
    if not present:
        return 'absent'
    try:
        info = path.lstat()
    except OSError as exc:
        raise PermissionError(f'Socket path inaccessible: {exc}') from exc
    if not stat.S_ISSOCK(info.st_mode):
        raise PermissionError('Unexpected non-socket object at Owner socket path')
    probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        probe.settimeout(1)
        err = probe.connect_ex(str(path))
    except OSError as exc:
        raise PermissionError(f'Socket probe failed: {exc}') from exc
    finally:
        probe.close()
    if err == 0:
        raise PermissionError('Owner socket still active')
    if err != errno.ECONNREFUSED:
        raise PermissionError(f'Owner socket state ambiguous (errno {err})')
    try:
        path.unlink()
    except FileNotFoundError:
        return 'absent'
    except OSError as exc:
        raise PermissionError(f'Cannot clear stale Owner socket: {exc}') from exc
    return 'cleared'


class OwnerServer:
    """Explicit start only, one bounded request at a time.

    Normal close() unlinks this process's socket inode. Startup reclaim removes
    a stale path only after a refused connect (same rule as clear-backend-sock),
    under an exclusive parent-directory flock so a second Owner cannot steal an
    active socket or race the unlink. Serial ownership remains outside IPC.
    """
    def __init__(self, engine, path, *, allowed_uid=None, policy=None, stop_operations=None, arm_operations=None, disarm_request=None, brake_operations=None, mission_operations=None, motion_operations=None, stage3_dispatch=None, log_enabled=False):
        self.engine, self.path = engine, Path(path)
        self.stage3_dispatch = stage3_dispatch
        self.stage3_operations = STAGE3_OPERATIONS if log_enabled else OPS
        self.stop_operations = stop_operations or {}
        self.arm_operations = arm_operations or {}
        if set(self.arm_operations) - {'ARM', 'ARM_READY', 'ARM_STATUS'}:
            raise ValueError('Invalid ARM operations')
        self.disarm_request = disarm_request or engine.request
        if set(self.stop_operations) - {'STOP_STATUS', 'STOP_RESET'}:
            raise ValueError('Invalid STOP operations')
        self.mission_operations = mission_operations or {}
        if set(self.mission_operations) - set(MISSION_OPERATIONS):
            raise ValueError('Invalid mission operations')
        self.motion_operations = motion_operations or {}
        if set(self.motion_operations) - set(MOTION_OPERATIONS):
            raise ValueError('Invalid motion operations')
        self.brake_operations = brake_operations or {}
        if set(self.brake_operations) - set(BRAKE_OPERATIONS):
            raise ValueError('Invalid brake operations')
        self.allowed_uid = os.getuid() if allowed_uid is None else allowed_uid
        if type(self.allowed_uid) is not int or self.allowed_uid < 0:
            raise ValueError('Invalid allowed client UID')
        self.policy = policy or SocketPolicy(os.getuid())
        self.server = self.thread = self.inode = None

    def start(self):
        if self.policy.uid != os.getuid():
            raise PermissionError('Service cannot impersonate a different server UID')
        if fcntl is None:
            raise PermissionError('Owner socket reclaim requires flock')
        self.policy.check_parent(self.path)
        owner = self

        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                self.request.settimeout(.7)
                body = {}
                try:
                    if peer_uid(self.request) != owner.allowed_uid:
                        raise PermissionError('Peer refused')
                    body = receive(self.request)
                    nonce = body.get('nonce')
                    operation = body.get('op')
                    mission = type(operation) is str and operation in owner.mission_operations
                    motion = type(operation) is str and operation in owner.motion_operations
                    stage3 = (owner.stage3_dispatch is not None and type(operation) is str
                              and operation in owner.stage3_operations)
                    fields = {'op', 'actor_id', 'actor', 'request_id', 'nonce'}
                    if mission or motion or stage3:
                        fields.add('payload')
                    if (set(body) != fields or ((mission or motion or stage3) and type(body['payload']) is not dict) or
                            type(nonce) is not str or len(nonce) != 32 or
                            any(c not in '0123456789abcdef' for c in nonce)):
                        raise Rejected('INVALID_REQUEST')
                    if stage3:
                        pid, uid, _ = struct.unpack('3i', self.request.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                        value = owner.stage3_dispatch((uid, pid, peer_generation(pid)), operation, body['payload'])
                    elif motion:
                        value = owner.motion_operations[operation](body['actor_id'], body['actor'],
                                                                   body['request_id'], body['payload'])
                    elif mission:
                        value = owner.mission_operations[operation](body['actor_id'], body['actor'],
                                                                    body['request_id'], body['payload'])
                    elif body['op'] == 'DISARM':
                        value = owner.disarm_request(body['actor_id'], body['actor'], body['request_id'])
                    elif body['op'] == 'STATUS':
                        value = owner.engine.status(body['actor_id'], body['request_id'])
                    elif body['op'] in owner.stop_operations:
                        value = owner.stop_operations[body['op']](body['actor_id'], body['actor'], body['request_id'])
                    elif body['op'] in owner.arm_operations:
                        value = owner.arm_operations[body['op']](body['actor_id'], body['actor'], body['request_id'])
                    elif type(body['op']) is str and body['op'] in owner.brake_operations:
                        value = owner.brake_operations[body['op']](body['actor_id'], body['actor'], body['request_id'])
                    else:
                        raise Rejected('UNKNOWN_OPERATION')
                    response = {'ok': True, 'command': value}
                except (Rejected, Refused) as exc:
                    response = {'ok': False, 'error': str(exc)}
                except Exception:
                    response = {'ok': False, 'error': 'OWNER_UNAVAILABLE'}
                response.update(op=body.get('op'), request_id=body.get('request_id'), nonce=body.get('nonce'))
                try:
                    self.request.sendall(json.dumps(response, allow_nan=False).encode() + b'\n')
                except OSError:
                    pass  # command intent is durable; never repeat a lost reply

        flags = os.O_RDONLY
        if hasattr(os, 'O_DIRECTORY'):
            flags |= os.O_DIRECTORY
        dir_fd = os.open(str(self.path.parent), flags)
        try:
            fcntl.flock(dir_fd, fcntl.LOCK_EX)
            reclaim_stale_unix_socket(self.path)
            self.server = socketserver.UnixStreamServer(str(self.path), Handler)
            try:
                if self.policy.gid is not None:
                    os.chown(self.path, -1, self.policy.gid)
                os.chmod(self.path, self.policy.socket_mode)
                self.policy.check_socket(self.path)
            except BaseException:
                self.server.server_close()
                if self.path.exists():
                    self.path.unlink()
                self.server = None
                raise
            self.inode = self.path.stat().st_ino
            self.thread = Thread(target=self.server.serve_forever, kwargs={'poll_interval': .05}, daemon=True)
            try:
                self.thread.start()
            except BaseException:
                self.server.server_close()
                if self.path.exists() and self.path.stat().st_ino == self.inode:
                    self.path.unlink()
                self.server = self.thread = None
                raise
        finally:
            fcntl.flock(dir_fd, fcntl.LOCK_UN)
            os.close(dir_fd)

    def close(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.thread.join(timeout=2)
            if self.path.exists() and self.path.stat().st_ino == self.inode:
                self.path.unlink()


class OwnerClient:
    def __init__(self, path, *, expected_uid=None, policy=None, timeout=.9):
        self.path = str(path)
        if policy is not None and expected_uid is not None and policy.uid != expected_uid:
            raise ValueError('Conflicting server UID policies')
        self.policy = policy or SocketPolicy(os.getuid() if expected_uid is None else expected_uid)
        self.expected_uid = self.policy.uid
        if not finite(timeout) or not 0 < timeout <= 3:
            raise ValueError('Invalid IPC timeout')
        self.timeout = timeout

    def call(self, op, actor, request_id, *, payload=None):
        # No retries, redirects, TCP, environment proxies or serial openers.
        path = Path(self.path)
        self.policy.check_parent(path)
        info = self.policy.check_socket(path)
        nonce = secrets.token_hex(16)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
            stream.settimeout(self.timeout)
            stream.connect(self.path)
            self.policy.check_parent(path)
            current = self.policy.check_socket(path)
            if (peer_uid(stream) != self.expected_uid or
                    (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino)):
                raise PermissionError('Owner identity changed')
            body = dict(op=op, actor_id=actor['id'], actor=actor['username'],
                        request_id=request_id, nonce=nonce)
            if payload is not None:
                if op not in MISSION_OPERATIONS + MOTION_OPERATIONS + tuple(STAGE3_OPERATIONS) or type(payload) is not dict:
                    raise ValueError('Payload is restricted to allowlisted IPC')
                body['payload'] = payload
            stream.sendall(json.dumps(body, allow_nan=False).encode() + b'\n')
            limit = (32768 if op == 'S3_BENCH_RESULT' else
                     MISSION_STATUS_REPLY_LIMIT if op in ('MISSION_STATUS', 'MOTION_STATUS') else LIMIT)
            result = receive(stream, timeout=self.timeout, limit=limit)
            if (result.get('op') != op or result.get('request_id') != request_id or
                    type(result.get('nonce')) is not str or not result['nonce'].isascii() or
                    not hmac.compare_digest(result['nonce'], nonce)):
                raise ValueError('Unbound owner response')
            return result
