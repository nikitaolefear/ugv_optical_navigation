"""Opt-in, hardware-less DISARM/STATUS Unix gateway.

No listeners, databases, devices or child processes are opened on import.
The trusted frontend attests operator claims after its session/RBAC/CSRF
checks; peer credentials identify the service, not a human operator.
"""
import argparse
import copy
import logging
import os
import re
import signal
from functools import partial
from threading import Event
import time

from .engine import Rejected, UUID, finite
from .ipc import (BRAKE_OPERATIONS, MOTION_OPERATIONS, OwnerClient, OwnerServer,
                  SocketPolicy, brake_reply_valid)
from .inhibit import InhibitLatch

LOG = logging.getLogger(__name__)
DELIVERY = frozenset(('QUEUED', 'SENT', 'UNKNOWN', 'REJECTED'))
OBSERVATION = frozenset(('DISARMED_OBSERVED', 'ARMED_OBSERVED', 'UNKNOWN'))
HB_FIELDS = ('heartbeat_age_s', 'heartbeat_rx_serial', 'heartbeat_observed_at', 'heartbeat_source')
LIVE_WRITE_OPS = frozenset((
    'ARM', 'MISSION_PREVIEW', 'MISSION_REQUEST',
    'MOTION_START', 'MOTION_PAUSE', 'MOTION_RESUME',
))
LIVE_ALWAYS_OPS = frozenset(('STATUS', 'DISARM', 'MOTION_STOP', 'MOTION_STATUS'))


def validate_actor(actor_id, actor, request_id):
    if (type(actor_id) is not int or actor_id <= 0 or type(actor) is not str or
            not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', actor) or
            type(request_id) is not str or not UUID.fullmatch(request_id)):
        raise Rejected('INVALID_REQUEST')


def unknown_observation(command, reason):
    """Only remove confidence. Delivery and UUID are never invented here."""
    command['observation_state'] = 'UNKNOWN'
    command['observation_reason'] = reason
    command['observation_pending'] = False
    for field in HB_FIELDS:
        command[field] = None
    return command


class CommandGateway:
    """One-hop relay with no retries, serial FD, force/target fields or API enable.

    Backend failure produces a bound IPC error; it does not manufacture an
    owner transaction or a healthy observation. Durable request idempotency
    stays at the owner. STATUS remains available after disabling new requests.
    """
    def __init__(self, backend, *, enabled=False, live_enabled=False, clock=time.monotonic,
                 inhibit_file=None):
        if type(enabled) is not bool or type(live_enabled) is not bool:
            raise ValueError('enabled must be bool')
        self.backend, self._enabled, self._live_enabled, self.clock = backend, enabled, live_enabled, clock
        self.inhibit = InhibitLatch(inhibit_file) if inhibit_file is not None else None

    def set_enabled(self, enabled):
        if type(enabled) is not bool:
            raise ValueError('enabled must be bool')
        self._enabled = enabled

    def set_live_enabled(self, enabled):
        if type(enabled) is not bool:
            raise ValueError('enabled must be bool')
        self._live_enabled = enabled

    def _inhibited(self):
        return self.inhibit is not None and self.inhibit.blocked()

    def request(self, actor_id, actor, request_id):
        validate_actor(actor_id, actor, request_id)
        if not self._enabled:
            raise Rejected('DISARM_DISABLED')
        if self._inhibited():
            raise Rejected('DISARM_INHIBITED')
        LOG.info('disarm_gateway intent request_id=%s actor_id=%s', request_id, actor_id)
        return self._forward('DISARM', actor_id, actor, request_id)

    def status(self, actor_id, request_id):
        # STATUS does not create commands. Actor
        # name is display/audit data at this boundary; owner scopes by actor ID.
        validate_actor(actor_id, 'status', request_id)
        result = self._forward('STATUS', actor_id, 'status', request_id)
        if not self._enabled or self._inhibited():
            unknown_observation(result, 'GATEWAY_DISABLED_OR_INHIBITED')
        return result

    def mission_status(self, actor_id, actor, request_id, payload):
        validate_actor(actor_id, actor, request_id)
        if type(payload) is not dict:
            raise Rejected('INVALID_REQUEST')
        try:
            reply = self.backend.call('MISSION_STATUS', {'id': actor_id, 'username': actor},
                                      request_id, payload=payload)
        except (OSError, ValueError, RuntimeError):
            raise Rejected('BACKEND_RESULT_UNKNOWN') from None
        if type(reply) is not dict or reply.get('ok') is not True or type(reply.get('command')) is not dict:
            raise Rejected('BACKEND_RESULT_UNKNOWN')
        command = reply['command']
        if command.get('id') != request_id or command.get('actor_id') != actor_id or command.get('runtime') != 'owner':
            raise Rejected('INVALID_BACKEND_RESPONSE')
        return command

    def arm_request(self, actor_id, actor, request_id):
        return self._live_forward('ARM', actor_id, actor, request_id)

    def mission_preview(self, actor_id, actor, request_id, payload):
        return self._live_forward('MISSION_PREVIEW', actor_id, actor, request_id, payload)

    def mission_request(self, actor_id, actor, request_id, payload):
        return self._live_forward('MISSION_REQUEST', actor_id, actor, request_id, payload)

    def motion_request(self, operation, actor_id, actor, request_id, payload):
        if operation not in MOTION_OPERATIONS:
            raise Rejected('UNKNOWN_OPERATION')
        return self._live_forward(operation, actor_id, actor, request_id, payload)

    def _live_forward(self, operation, actor_id, actor, request_id, payload=None):
        validate_actor(actor_id, actor, request_id)
        if payload is not None and type(payload) is not dict:
            raise Rejected('INVALID_REQUEST')
        if operation in LIVE_WRITE_OPS:
            if not self._live_enabled:
                raise Rejected('LIVE_DISABLED')
            if self._inhibited():
                raise Rejected('LIVE_INHIBITED')
        elif operation not in LIVE_ALWAYS_OPS and operation != 'ARM':
            raise Rejected('UNKNOWN_OPERATION')
        try:
            reply = self.backend.call(operation, {'id': actor_id, 'username': actor},
                                      request_id, payload=payload)
        except (OSError, ValueError, RuntimeError):
            raise Rejected('BACKEND_RESULT_UNKNOWN') from None
        if type(reply) is not dict or type(reply.get('ok')) is not bool:
            raise Rejected('INVALID_BACKEND_RESPONSE')
        if not reply['ok']:
            error = reply.get('error')
            if type(error) is not str or not re.fullmatch(r'[A-Z0-9_]{1,96}', error):
                error = 'BACKEND_REJECTED'
            raise Rejected(error)
        command = reply.get('command')
        if type(command) is not dict:
            raise Rejected('INVALID_BACKEND_RESPONSE')
        return command

    def brake_request(self, operation, actor_id, actor, request_id):
        validate_actor(actor_id, actor, request_id)
        result = dict(id=request_id, actor_id=actor_id, state='UNKNOWN')
        # The Owner verifies the inhibit as a prerequisite of the isolated service cycle.
        try:
            reply = self.backend.call(operation, {'id': actor_id, 'username': actor}, request_id)
        except (OSError, ValueError, RuntimeError):
            return result
        if type(reply) is dict and reply.get('ok') is True:
            command = reply.get('command')
            if brake_reply_valid(command, actor_id, request_id):
                return command
        return result

    def _forward(self, operation, actor_id, actor, request_id):
        try:
            started = self.clock()
            if not finite(started):
                raise ValueError('Invalid clock')
            reply = self.backend.call(operation, {'id': actor_id, 'username': actor}, request_id)
            now = self.clock()
            if not finite(now) or now < started:
                raise ValueError('Invalid clock')
        except Exception:
            LOG.warning('disarm_gateway delivery_unknown request_id=%s actor_id=%s', request_id, actor_id)
            raise Rejected('BACKEND_RESULT_UNKNOWN') from None
        if type(reply) is not dict or type(reply.get('ok')) is not bool:
            raise Rejected('INVALID_BACKEND_RESPONSE')
        if not reply['ok']:
            error = reply.get('error')
            if type(error) is not str or not re.fullmatch(r'[A-Z0-9_]{1,96}', error):
                error = 'BACKEND_REJECTED'
            raise Rejected(error)
        result = reply.get('command')
        if (type(result) is not dict or result.get('id') != request_id or
                type(result.get('actor_id')) is not int or result['actor_id'] != actor_id or
                result.get('state') not in DELIVERY or result.get('delivery_state') != result['state'] or
                result.get('command_outcome') != 'UNKNOWN' or
                result.get('observation_state') not in OBSERVATION or
                type(result.get('observation_pending')) is not bool):
            raise Rejected('INVALID_BACKEND_RESPONSE')
        result = copy.deepcopy(result)
        freshness = result.get('heartbeat_freshness_s')
        if not finite(freshness) or not 0 < freshness <= 3.0:
            raise Rejected('INVALID_BACKEND_RESPONSE')
        if result['observation_state'] == 'UNKNOWN':
            if any(result.get(field) is not None for field in HB_FIELDS):
                raise Rejected('INVALID_BACKEND_RESPONSE')
        else:
            source = result.get('heartbeat_source')
            stamp, age = result.get('heartbeat_observed_at'), result.get('heartbeat_age_s')
            serial = result.get('heartbeat_rx_serial')
            if (result['delivery_state'] != 'SENT' or not finite(stamp) or not finite(age) or age < 0 or
                    type(serial) is not int or serial <= 0 or type(source) is not list or len(source) != 2 or
                    type(source[0]) is not int or not 1 <= source[0] <= 255 or type(source[1]) is not int or source[1] != 1):
                raise Rejected('INVALID_BACKEND_RESPONSE')
            # Both processes share the host monotonic clock. Also account for
            # all relay latency conservatively, without re-stamping evidence.
            current_age = max(age + now - started, now - stamp)
            if now < stamp or not finite(current_age) or current_age >= freshness:
                unknown_observation(result, 'STALE_DURING_GATEWAY_RELAY')
            else:
                result['heartbeat_age_s'] = current_age
        LOG.info('disarm_gateway result request_id=%s actor_id=%s delivery=%s observation=%s',
                 request_id, actor_id, result['delivery_state'], result['observation_state'])
        return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--socket', required=True, help='Private ingress Unix socket')
    parser.add_argument('--frontend-uid', required=True, type=int)
    parser.add_argument('--ingress-gid', required=True, type=int)
    parser.add_argument('--backend-socket', required=True)
    parser.add_argument('--owner-uid', required=True, type=int)
    parser.add_argument('--backend-gid', required=True, type=int)
    parser.add_argument('--enable-disarm', action='store_true', help='Explicit opt-in; default blocks new commands')
    parser.add_argument('--inhibit-file', default='/run/ugv-disarm-policy/inhibit',
                        help='Presence inhibits DISARM; parent must be root-owned/non-writable')
    parser.add_argument('--live-socket', help='UID-limited LIVE ingress Unix socket')
    parser.add_argument('--live-uid', type=int, help='Dedicated LIVE Control backend UID')
    parser.add_argument('--live-gid', type=int, help='Dedicated LIVE ingress client GID')
    parser.add_argument('--enable-live', action='store_true',
                        help='Explicit opt-in for LIVE ARM/MISSION/MOTION writes')
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(name)s %(message)s')
    uid = os.getuid()
    if os.geteuid() == 0 or uid == 0:
        parser.error('Gateway must run as its dedicated non-root service UID')
    if (args.frontend_uid <= 0 or args.owner_uid <= 0 or
            len({uid, args.frontend_uid, args.owner_uid}) != 3):
        parser.error('Frontend, gateway and owner require three distinct non-root UIDs')
    if min(args.ingress_gid, args.backend_gid) <= 0 or args.ingress_gid == args.backend_gid:
        parser.error('Ingress/backend require distinct non-root client groups')
    live_requested = any(value is not None for value in (args.live_socket, args.live_uid, args.live_gid))
    if live_requested and (not args.live_socket or args.live_uid is None or args.live_gid is None):
        parser.error('LIVE ingress requires --live-socket, --live-uid and --live-gid together')
    if live_requested:
        if (args.live_uid <= 0 or
                len({uid, args.frontend_uid, args.owner_uid, args.live_uid}) != 4):
            parser.error('LIVE UID must be distinct from frontend, gateway and owner')
        if (args.live_gid <= 0 or args.live_gid in (args.ingress_gid, args.backend_gid)):
            parser.error('LIVE ingress requires a distinct non-root client group')
        if args.live_socket == args.socket or args.live_socket == args.backend_socket:
            parser.error('LIVE socket must be distinct from legacy ingress and Owner backend')
    backend = OwnerClient(args.backend_socket,
        policy=SocketPolicy(args.owner_uid, args.backend_gid, 0o710, 0o660), timeout=.5)
    gateway = CommandGateway(backend, enabled=args.enable_disarm, live_enabled=args.enable_live,
                             inhibit_file=args.inhibit_file)
    server = OwnerServer(gateway, args.socket, allowed_uid=args.frontend_uid,
        brake_operations={op: partial(gateway.brake_request, op) for op in BRAKE_OPERATIONS},
        mission_operations={'MISSION_STATUS': gateway.mission_status},
        policy=SocketPolicy(os.getuid(), args.ingress_gid, 0o710, 0o660))
    live_server = None
    if live_requested:
        live_server = OwnerServer(
            gateway, args.live_socket, allowed_uid=args.live_uid,
            arm_operations={'ARM': gateway.arm_request},
            mission_operations={
                'MISSION_PREVIEW': gateway.mission_preview,
                'MISSION_REQUEST': gateway.mission_request,
            },
            motion_operations={op: partial(gateway.motion_request, op) for op in MOTION_OPERATIONS},
            policy=SocketPolicy(os.getuid(), args.live_gid, 0o710, 0o660))
    stop = Event()
    for number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(number, lambda *_: stop.set())
    server.start()
    if live_server is not None:
        live_server.start()
    try:
        stop.wait()
    finally:
        gateway.set_enabled(False)
        gateway.set_live_enabled(False)
        if live_server is not None:
            live_server.close()
        server.close()


if __name__ == '__main__':
    main()
