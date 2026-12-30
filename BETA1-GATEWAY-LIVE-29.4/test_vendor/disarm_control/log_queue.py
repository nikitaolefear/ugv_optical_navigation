"""Single-slot handoff to the existing Owner tick. Disk work stays in worker."""
from hashlib import blake2s, sha256
import os
from pathlib import Path
import stat
import threading
import uuid

from .log_disarmed import (FAILSAFE_BASELINE, FAILSAFE_TARGET, GUARDS, FailsafeJournal,
                           Journal, Refused, Transaction, execute_failsafe, identity)
from .owner_port import LogDisarmedPort, TARGET, mav
from .log_discovery import INDEX_INTERVAL, MAX_FRAMES, SCAN_SECONDS, Inventory

OPS = frozenset({'S3_LOG_STATUS', 'S3_LOG_BEGIN', 'S3_LOG_RESTORE', 'S3_LOG_RECOVER', 'S3_LOG_RESULT', 'S3_LOG_DISCOVER',
                 'S3_FS_APPLY', 'S3_FS_RESTORE'})
QUIET = .30


class LogQueue:
    def __init__(self, clock, directory, marker, pi_boot, port_path, gateway_uid, root_attested,
                 peer_alive, safety, telemetry=None):
        self.clock, self.marker, self.port_path = clock, marker, port_path
        self.pi_boot, self.root_attested, self.peer_alive = pi_boot.replace('-', ''), root_attested, peer_alive
        self.safety = safety
        self.telemetry = telemetry
        self.failure = None
        self.inventory = None
        self.last_param_received = None
        self.param_frames = 0
        self.scan_frames = 0
        self.next_index_send = float("-inf")
        self.fault = False
        self.lock = threading.Lock()
        self.slot = None
        self.last_param = float('-inf')
        self.session = uuid.uuid4().hex
        self.current = {}
        self.link = None
        self.fc_time = None
        self.job = self.peer = self.result = None
        self.journal = Journal(directory)
        self.failsafe_journal = FailsafeJournal(directory)
        self.gateway_uid = gateway_uid
        self.discovery = None

    def identity(self):
        return self.current.copy()

    def authorized(self, peer, action, transaction, current):
        if not self.peer_alive(peer):
            return False
        binding = ' '.join(current[key] for key in ('hardware', 'pi_boot', 'fc_boot', 'owner_session'))
        return self.root_attested(self.marker, f'B2-LOG {binding} {action} '
                                  f'{transaction if action not in ("begin", "discover", "failsafe_apply") else "-"}')

    def verified(self):
        record = self.discovery
        return record if record is not None and record['identity'] == self.current else None

    def snapshot_failure(self, code, sample=None, state=None):
        if self.failure is not None:
            return
        if sample is None:
            sample = self.telemetry() if self.telemetry else {}
        if state is None:
            state = self.safety()
        counters = self.inventory
        self.failure = dict(reason=code, at=self.clock(),
                            last_param_at=self.last_param_received,
                            received=self.scan_frames if counters else 0,
                            unique=len(counters.entries) if counters else 0,
                            **{k: sample.get(k) for k in ('servo5', 'servo6', 'pwm_age', 'heartbeat_age', 'tx_sent')},
                            **{k: state.get(k) for k in ('hold','disarmed','inhibit','stop_latch','tx_disabled','tx_zero')})

    def discover(self, peer):
        current = identity(self.identity())
        inventory = Inventory()
        self.inventory = inventory
        deadline = self.clock() + SCAN_SECONDS

        def guard():
            state = self.safety()
            sample = self.telemetry() if self.telemetry else {}
            age = sample.get('pwm_age')

            def fail(code):
                self.snapshot_failure(code, sample, state)
                raise Refused(code)

            if self.identity() != current:
                fail('LOG_DISCOVERY_SESSION_CHANGED')
            if not self.authorized(peer, 'discover', '-', current):
                fail('LOG_DISCOVERY_AUTHORIZATION_REVOKED')
            for key in GUARDS:
                if state.get(key) is not True:
                    fail('LOG_DISCOVERY_' + key.upper())
            if (not sample.get('pwm_current') or age is None or not 0 <= age < 3):
                fail('LOG_DISCOVERY_PWM_NOT_FRESH')
            if sample.get('servo5') != 999 or sample.get('servo6') != 999:
                fail('LOG_DISCOVERY_PWM_NOT_HOLD')
            if self.scan_frames > MAX_FRAMES:
                fail('LOG_DISCOVERY_FRAME_LIMIT')
            if self.clock() >= deadline:
                fail('LOG_DISCOVERY_DEADLINE')

        frame_start = self.param_frames
        guard()
        offset = 0
        while inventory.count is None or offset < inventory.count:
            def accept(message):
                if message.param_index != offset:
                    return False
                inventory.add(message)
                return True

            self.exchange(mav.MAVLink_param_request_read_message(*TARGET, b'', offset),
                          guard, min(2.0, deadline-self.clock()), accept,
                          quiet=QUIET if offset == 0 else 0, paced=True)
            offset += 1
        index, kind, value = inventory.target
        port = LogDisarmedPort(self.exchange, self.identity, self.safety, index)
        readback = port.read_log_disarmed(guard, expected_count=inventory.count)
        guard()
        if readback != value:
            raise Refused('LOG_DISCOVERY_READBACK_MISMATCH')
        failsafe_indices = {}
        for name in FAILSAFE_TARGET:
            fs_index = inventory.names.get(blake2s(name.encode(), digest_size=16).digest())
            if fs_index is not None:
                failsafe_indices[name] = (fs_index, inventory.entries[fs_index][1])
        return dict(identity=current, failsafe_indices=failsafe_indices, param_id='LOG_DISARMED', index=index,
                    param_type=kind, value=readback, count=inventory.count,
                    unique=len(inventory.entries), received=self.param_frames-frame_start)

    def _failsafe_wire(self, name, proof):
        if name not in FAILSAFE_TARGET:
            raise Refused("parameter outside failsafe scope")
        pair = proof.get("failsafe_indices", {}).get(name)
        kind = mav.MAV_PARAM_TYPE_REAL32 if name == "FS_GCS_TIMEOUT" else mav.MAV_PARAM_TYPE_INT8
        if (pair is None or pair[1] != kind or type(pair[0]) is not int
                or not 0 <= pair[0] < proof["count"]):
            raise Refused("failsafe index/type unverified")
        return pair

    def failsafe_read(self, name, proof, guard):
        index, kind = self._failsafe_wire(name, proof)

        def accept(message):
            return ((message.get_srcSystem(), message.get_srcComponent()) == TARGET
                    and message.param_id == name and message.param_index == index
                    and message.param_count == proof["count"] and message.param_type == kind)

        response = self.exchange(mav.MAVLink_param_request_read_message(*TARGET, name.encode(), index),
                                 guard, 2.0, accept)
        if response is None or not accept(response):
            raise Refused("independent failsafe readback missing")
        return response.param_value

    def failsafe_write(self, name, value, proof, guard):
        _, kind = self._failsafe_wire(name, proof)
        if type(value) is not int or value not in (FAILSAFE_BASELINE[name], FAILSAFE_TARGET[name]):
            raise Refused("value outside failsafe scope")
        self.exchange(mav.MAVLink_param_set_message(*TARGET, name.encode(), value, kind), guard, 2.0, None)

    def observe(self, message):
        if (message.get_srcSystem(), message.get_srcComponent()) != (1, 1):
            return
        kind = message.get_type()
        if kind in ('SYSTEM_TIME', 'ATTITUDE'):
            value = int(message.time_boot_ms)
            if self.fc_time is not None and value + 1000 < self.fc_time:
                self.link = None
                self.current = {}
                self.fc_time = None
            self.fc_time = max(self.fc_time or 0, value)
        if kind != 'PARAM_VALUE':
            return
        with self.lock:
            self.last_param_received = self.last_param = self.clock()
            self.param_frames += 1
            slot = self.slot
            if self.job == 'discover':
                self.scan_frames += 1
                if self.scan_frames > MAX_FRAMES and slot and not slot['done'].is_set():
                    slot['error'] = Refused('LOG_DISCOVERY_FRAME_LIMIT')
                    slot['done'].set()
                    return
            if not (slot and not slot['done'].is_set() and slot.get('sent')
                    and self.clock() < slot['expires'] and slot['accept'] is not None):
                return
            try:
                if slot['accept'](message):
                    slot['reply'] = message
                    slot['done'].set()
            except Refused as error:
                slot['error'] = error
                slot['done'].set()

    def exchange(self, message, check, timeout, accept, *, quiet=QUIET, paced=False):
        done = threading.Event()
        with self.lock:
            if self.slot is not None:
                raise Refused('LOG_QUEUE_BUSY')
            slot = dict(message=message, check=check, expires=self.clock()+timeout,
                        accept=accept, done=done, quiet=quiet, paced=paced)
            self.slot = slot
        try:
            if not done.wait(timeout):
                with self.lock:
                    self.fault = True
                raise TimeoutError('LOG_REQUEST_TIMEOUT')
            if 'error' in slot:
                raise slot['error']
            return slot.get('reply')
        finally:
            with self.lock:
                if self.slot is slot:
                    self.slot = None

    def tick(self, fd, send, *, connected, epoch, priority_clear):
        # Serial identity is tied to this Owner descriptor, not to a caller.
        if not connected:
            self.current = {}
            self.link = None
            self.fc_time = None
        elif self.link != (fd, epoch) and self.fc_time is not None:
            try:
                device = Path(self.port_path)
                live = device.stat()
                opened = os.fstat(fd)
                if not (device.is_symlink() and stat.S_ISCHR(opened.st_mode)
                        and (live.st_dev, live.st_ino, live.st_rdev) ==
                            (opened.st_dev, opened.st_ino, opened.st_rdev)):
                    raise ValueError('link mismatch')
                hardware = sha256(device.name.encode()).hexdigest()
                self.current = dict(hardware=hardware, pi_boot=self.pi_boot,
                                    fc_boot=uuid.uuid4().hex, owner_session=self.session)
                self.link = (fd, epoch)
            except (OSError, ValueError):
                self.current = {}
        with self.lock:
            slot = self.slot
            if not slot or slot['done'].is_set():
                return
            now = self.clock()
            try:
                if now >= slot['expires'] or not connected:
                    if slot.get('sent'):
                        self.fault = True
                    raise Refused('LOG_REQUEST_EXPIRED_OR_LINK_LOST')
                slot['check']()
                if slot.get('sent') or not priority_clear:
                    return
                if slot['paced'] and now < self.next_index_send:
                    return
                if slot['accept'] is not None and now-self.last_param < slot['quiet']:
                    return
                slot['check']()
                if self.clock() >= slot['expires']:
                    raise Refused('LOG_REQUEST_EXPIRED')
                send(slot['message'])
                if slot['paced']:
                    self.next_index_send = self.clock() + INDEX_INTERVAL
                slot['sent'] = True
                self.last_param = self.clock()
                if slot['accept'] is None:
                    slot['done'].set()
            except Exception as error:
                if slot.get('sent'):
                    self.fault = True
                if self.job == 'discover':
                    self.snapshot_failure(str(error) if isinstance(error, Refused) else 'LOG_DISCOVERY_IO')
                slot['error'] = error
                slot['done'].set()

    def status(self, other_job, logs_busy):
        with self.lock:
            active, queued = self.job, int(self.slot is not None and not self.slot.get('sent'))
        try:
            record = self.journal.load()
            pending = record if record and record['phase'] != 'restored' else None
        except (OSError, ValueError, KeyError, TypeError, Refused):
            pending = {'phase': 'invalid'}
        try:
            fs_row = self.failsafe_journal.load()
            failsafe = fs_row and {k: fs_row[k] for k in ('transaction', 'phase')}
        except (OSError, ValueError, KeyError, TypeError, Refused):
            failsafe = {'phase': 'invalid'}
        return dict(profile='B2-LOG', failsafe=failsafe, identity=self.identity(), active=active or other_job,
                    queued=queued + int(other_job is not None and not logs_busy), transport_fault=self.fault, unfinished=pending and {k: pending.get(k) for k in ('transaction','phase')},
                    recovery_required=bool(pending) and active is None,
                    discovery=self.verified(), failure_capture=self.failure,
                    dataflash='ACTIVE_OR_END_OWED' if logs_busy else 'IDLE')

    def dispatch(self, peer, op, payload, *, other_job, logs_busy):
        if op == 'S3_LOG_STATUS' and not payload:
            return self.status(other_job, logs_busy)
        with self.lock:
            if op == 'S3_LOG_RESULT' and not payload and peer == self.peer:
                return dict(active=self.job, result=self.result)
            action = {'S3_LOG_BEGIN':'begin','S3_LOG_RESTORE':'restore','S3_LOG_RECOVER':'recover', 'S3_LOG_DISCOVER':'discover', 'S3_FS_APPLY':'failsafe_apply',
                      'S3_FS_RESTORE':'failsafe_restore'}.get(op)
            fields = set() if action in ('begin', 'discover', 'failsafe_apply') else {'transaction'}
            if (action is None or set(payload) != fields or self.job or other_job or logs_busy
                    or self.fault or not self.peer_alive(peer)):
                raise Refused('LOG_OPERATION_REFUSED')
            proof = self.verified()
            if action == 'discover':
                self.discovery = None
                self.failure = None
                self.inventory = None
                self.scan_frames = 0
            elif proof is None:
                raise Refused('LOG_DISCOVERY_REQUIRED')
            self.job, self.peer, self.result = action, peer, None
        def run():
            try:
                if action == 'discover':
                    result = self.discover(peer)
                    self.discovery = result
                elif action in ('failsafe_apply', 'failsafe_restore'):
                    result = execute_failsafe(self, peer, action, payload, proof)
                else:
                    def authorized(p, act, transaction, current):
                        return (self.verified() == proof
                                and self.authorized(p, act, transaction, current))

                    port = LogDisarmedPort(self.exchange, self.identity, self.safety,
                                           proof['index'], proof['count'])
                    transaction = Transaction(self.journal, port, gateway_uid=self.gateway_uid,
                                              authorized=authorized, profile='B2-LOG')
                    row = transaction.execute(peer, action, payload)
                    result = {k: row[k] for k in ('transaction', 'phase', 'baseline')}
            except (Refused, TimeoutError, OSError, ValueError, KeyError, TypeError) as error:
                if action == 'discover':
                    self.snapshot_failure(str(error) if isinstance(error, Refused) else
                                          'LOG_DISCOVERY_TIMEOUT' if isinstance(error, TimeoutError) else 'LOG_DISCOVERY_IO')
                    result = {'error':self.failure['reason'], 'failure_capture':self.failure}
                else:
                    result = {'error':'LOG_FAILED_CHECK_STATUS_AND_JOURNAL'}
            finally:
                with self.lock:
                    self.result = locals().get('result', {'error':'LOG_WORKER_INTERRUPTED'})
                    self.inventory = None
                    self.job = None
        threading.Thread(target=run, daemon=True, name='log-disarmed').start()
        return {'queued':True}
