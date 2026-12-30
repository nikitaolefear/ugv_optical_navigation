"""Explicit bench replacement entry point for 8082's sole serial owner.
No hardware access at import. Do not run alongside ugv-hmi.service.
"""
import argparse
import atexit
import os
import threading
from functools import partial
from werkzeug.serving import make_server
from web_hmi.app import create_app as telemetry_app
from web_hmi.pixhawk_telemetry import PixhawkTelemetry
from vesc_rtdata import CanForwardGate
from vesc_conf import ConfReader
from web_hmi.pixhawk_owner_client import open_with_owner_helper
from stop_latch_test.hold_bench import HoldBench, hold_sender
from stop_latch_test.bench_motor_test import BenchMotorTest  # DAY43_BENCH_MOTOR_TEST
try:
    from stop_latch_test.motor_test_journal import MotorTestJournal  # DAY43_MT_JOURNAL
except ImportError:
    from motor_test_journal import MotorTestJournal  # deployed beside hold_runner
from stop_latch_test.stop_latch import monitor
from stop_latch_test.server import create_app


def root_attested(path, expected):
    import stat
    if not path:
        return False
    try:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(path, flags), 'rb') as approval:
            info = os.fstat(approval.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                return False
            return approval.read(256) == (expected + '\n').encode()
    except OSError:
        return False


def root_directory(path):
    import stat
    try:
        meta = os.lstat(os.path.dirname(path))
    except OSError:
        return False
    return stat.S_ISDIR(meta.st_mode) and meta.st_uid == 0 and not meta.st_mode & 0o022


def mission_admission(mission, marker, pi_boot, claim_directory, blocked, *, admit=None):
    """One-shot Owner-local admission of the verified mission; never retried."""
    status = dict(state='CLOSED', reason=None, request_id=None)

    def tick():
        if status['state'] != 'CLOSED' or mission.state != 'VERIFIED' or mission.execution_admitted:
            return
        request_id = getattr(mission.transfer, 'request_id', None)
        if not request_id or not root_directory(marker) or not root_attested(
                marker, f'FIRST-RUN {pi_boot} {request_id}'):
            return
        status['request_id'] = request_id
        claim = os.path.join(claim_directory, f'mission-admission-{request_id}')
        try:
            fd = os.open(claim, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError:
            status.update(state='REFUSED', reason='ADMISSION_ALREADY_USED_OR_UNAVAILABLE')
            return
        try:
            (admit or mission.admit_execution)()
        except blocked as exc:
            status.update(state='REFUSED', reason=str(exc))
            return
        status['state'] = 'ADMITTED'

    return status, tick




def build_owner_heartbeat(clock, encoder, message, write=os.write):
    """Write only when called by a completed serial tick."""
    last_sent = None

    def send_if_due(fd, ready):
        nonlocal last_sent
        if not ready:
            return
        now = clock()
        if last_sent is not None and now - last_sent < 0.5:
            return
        packet = message.pack(encoder)
        if write(fd, packet) != len(packet):
            raise OSError('Partial Owner HEARTBEAT write')
        encoder.seq = (encoder.seq + 1) % 256
        last_sent = now
        return now

    return send_if_due
def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--journal', required=True)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--externalnav-observe-only',action='store_true')
    group.add_argument('--externalnav-tx',action='store_true')
    parser.add_argument('--nav-bench-tx', action='store_true',
                        help='Opt in to bounded planar TX with HOLD-only and a verified alignment record')
    parser.add_argument('--nav-mission-tx', action='store_true',
                        help='Planar ExternalNav and mission storage for an isolated HOLD-only mission session')
    parser.add_argument('--local-ekf-bench-action', choices=('origin', 'src2', 'home'),
                        help='Separately approved one-shot local EKF action with VESC physically isolated')
    parser.add_argument('--externalnav-bench-profile',
                        help='Measured ID24 6DoF profile; OBSERVE_ONLY, never TX')
    parser.add_argument('--diagnostic-params',action='store_true')
    parser.add_argument('--ch6-mode-change', choices=('apply', 'rollback'))
    parser.add_argument('--dynamic-mission-profile',
                        help='Separately approved mission storage profile in HOLD-only')
    parser.add_argument('--navigation-readback', action='store_true',
                        help='Read EKF source parameters and GPS_GLOBAL_ORIGIN while DISARMED')
    parser.add_argument('--navigation-hold-watchdog', action='store_true',
                        help='Separately approved AUTO supervision on the existing owner')
    parser.add_argument('--diagnostic-brake-params', action='store_true')
    parser.add_argument('--export-pixhawk-params', action='store_true')
    parser.add_argument('--enable-bench-hold', action='store_true',
                        help='Maintenance only; legacy HTTP mutations remain disabled')
    parser.add_argument('--web-disarm-socket', help='Explicit opt-in; private Unix socket path')
    parser.add_argument('--web-disarm-db', help='Durable DISARM audit database path')
    parser.add_argument('--web-disarm-client-uid', type=int, help='Dedicated gateway UID')
    parser.add_argument('--web-disarm-client-gid', type=int, help='Private backend client GID')
    parser.add_argument('--inhibit-file', default='/run/ugv-disarm-policy/inhibit')
    parser.add_argument('--web-arm-boot-id', help='Current boot UUID for a transient ARM opt-in')
    parser.add_argument('--functional-brake-boot-id', help='Bench-approved functional brake lease for this boot')
    parser.add_argument('--brake-hold-only', action='store_true',
                        help='Bench GPIO17 verification with HOLD as the only brake message')
    parser.add_argument('--first-motion-traction', action='store_true',
                        help='Attach DAY42 traction behind STOP cutoff. Default off. Does not ARM.')
    parser.add_argument('--isolated-brake-cycle', choices=('VESC_ISOLATED_OPERATOR_PRESENT', 'VESC_ISOLATED_WEB_CONFIRM', 'VESC_ISOLATED_WEB_ONLY', 'VESC_ISOLATED_WEB_MANUAL'),
                        help='One explicitly approved stationary brake service cycle')
    pwm = parser.add_mutually_exclusive_group()
    pwm.add_argument('--observe-brake-pwm', action='store_true')
    pwm.add_argument('--brake-pwm-interval-us', type=int, choices=(500000, 0, -1),
                     help='Observe outputs and opt into one telemetry-only interval request')
    parser.add_argument('--stage3-operator-mode', choices=('B1', 'B2'))
    parser.add_argument('--stage3-bench-approval-file')
    parser.add_argument('--stage3-lua-attestation-file')
    parser.add_argument('--stage3-log-approval-file')
    parser.add_argument('--stage3-log-journal-directory')
    parser.add_argument('--ekf-xy-marker', choices=('/run/ugv-stage3-ekf-xy/authorization',))
    parser.add_argument('--local-position-interval-us', type=int, choices=(100000, 0),
                        help='One telemetry-only LOCAL_POSITION_NED interval request while DISARMED')
    parser.add_argument('--mission-admission-marker', choices=('/run/ugv-first-run/admission',),
                        help='Root-owned one-shot admission of the verified mission for this boot')
    parser.add_argument('--gcs-heartbeat-bench', action='store_true',
                        help='Opt in to Owner GCS heartbeat for an isolated B2-LOG bench')
    parser.add_argument('--first-run-auto-bench', action='store_true',
                        help='Permit one physically isolated DISARMED AUTO observation')
    args = parser.parse_args(argv)
    # DAY44: VisOdom TX may share WEB MANUAL isolated brakes for SERVICE MODE.
    # Other isolated cycles and mission/nav writes stay TX-off.
    web_manual_visodom_tx = (
        args.isolated_brake_cycle == 'VESC_ISOLATED_WEB_MANUAL' and args.externalnav_tx)
    if args.isolated_brake_cycle and (
            not args.brake_hold_only or args.web_arm_boot_id
            or (args.externalnav_tx and not web_manual_visodom_tx)
            or args.externalnav_bench_profile or args.nav_bench_tx
            or args.nav_mission_tx or args.dynamic_mission_profile or args.stage3_operator_mode
            or args.enable_bench_hold or args.ch6_mode_change or args.local_ekf_bench_action
            or args.navigation_hold_watchdog or args.ekf_xy_marker or args.first_run_auto_bench
            or args.gcs_heartbeat_bench or args.local_position_interval_us is not None
            or args.mission_admission_marker):
        parser.error('Isolated brake cycle requires HOLD-only without mission or navigation writes')
    if args.first_run_auto_bench and not (
            args.gcs_heartbeat_bench and args.stage3_lua_attestation_file
            and args.dynamic_mission_profile and args.mission_admission_marker):
        parser.error('Isolated AUTO requires the B2-LOG heartbeat and verified mission profile')
    if args.gcs_heartbeat_bench and not (args.web_disarm_socket and
            args.stage3_operator_mode == 'B2' and args.stage3_log_approval_file and
            args.externalnav_observe_only and args.brake_hold_only and not args.ekf_xy_marker):
        parser.error('Owner heartbeat requires an isolated TX-off B2-LOG Owner')
    if args.local_position_interval_us is not None and not (args.brake_hold_only and args.navigation_readback):
        parser.error('LOCAL_POSITION_NED interval requires the HOLD-only navigation readback owner')
    if args.mission_admission_marker and not args.dynamic_mission_profile:
        parser.error('Mission admission requires the mission storage profile')
    if args.ekf_xy_marker and (not args.stage3_log_approval_file
            or not args.stage3_lua_attestation_file or not args.externalnav_observe_only
            or args.dynamic_mission_profile or args.externalnav_bench_profile):
        parser.error('EKF XY requires isolated B2-LOG observe-only and excludes missions')
    if (bool(args.stage3_log_approval_file) != bool(args.stage3_log_journal_directory)
            or (args.stage3_log_approval_file and (args.stage3_operator_mode != 'B2'
                or args.diagnostic_params or args.diagnostic_brake_params
                or args.export_pixhawk_params or args.navigation_hold_watchdog))):
        parser.error('B2-LOG requires B2 and dedicated journal/authorization')
    if args.stage3_operator_mode and (not args.brake_hold_only or not args.navigation_readback
            or args.nav_bench_tx or args.nav_mission_tx or args.externalnav_tx
            or args.web_arm_boot_id or args.local_ekf_bench_action or args.ch6_mode_change
            or args.enable_bench_hold or args.brake_pwm_interval_us
            or ((args.local_position_interval_us is not None or args.mission_admission_marker)
                and not args.first_run_auto_bench)):
        parser.error('operator profile requires observe-only HOLD-only; no TX or write actions')
    if bool(args.stage3_bench_approval_file) != (args.stage3_operator_mode == 'B2'):
        parser.error('B2 requires an independent physical isolation approval file')
    if args.stage3_lua_attestation_file and args.stage3_operator_mode != 'B2':
        parser.error('Lua attestation requires B2')
    if args.nav_mission_tx and (args.nav_bench_tx or not args.dynamic_mission_profile):
        parser.error('NAV_MISSION_TX requires mission storage and excludes the short bench TX profile')
    planar_tx = args.nav_bench_tx or args.nav_mission_tx
    auto_hold = args.functional_brake_boot_id == 'current-hold-only'
    if auto_hold:
        if (not args.brake_hold_only or not args.web_disarm_socket
                or not args.observe_brake_pwm or not args.externalnav_observe_only
                or any((args.isolated_brake_cycle, args.web_arm_boot_id, args.externalnav_tx,
                        args.enable_bench_hold, planar_tx, args.first_motion_traction,
                        args.dynamic_mission_profile, args.externalnav_bench_profile,
                        args.navigation_hold_watchdog, args.ch6_mode_change,
                        args.local_ekf_bench_action, args.stage3_operator_mode))
                or not os.path.isfile(args.inhibit_file)):
            parser.error('Automatic HOLD-only requires passive observations and trusted inhibit')
        with open('/proc/sys/kernel/random/boot_id', encoding='ascii') as boot_file:
            args.functional_brake_boot_id = boot_file.read().strip()
        if not args.functional_brake_boot_id:
            parser.error('Current boot identity unavailable')
    pwm_enabled = args.observe_brake_pwm or args.brake_pwm_interval_us is not None
    if pwm_enabled and (not args.web_disarm_socket or args.enable_bench_hold or args.diagnostic_params or args.diagnostic_brake_params or args.export_pixhawk_params or
                        args.web_arm_boot_id):
        parser.error('PWM observation requires the sole owner in a dedicated diagnostic profile')
    if args.export_pixhawk_params and any((not args.web_disarm_socket, args.enable_bench_hold,
                                          args.functional_brake_boot_id, args.web_arm_boot_id,
                                          args.diagnostic_params, args.diagnostic_brake_params)):
        parser.error('Parameter export requires the sole owner and a dedicated diagnostic profile')
    if args.functional_brake_boot_id and (args.enable_bench_hold or not args.web_disarm_socket):
        parser.error('Functional brakes require the DISARM owner and exclude maintenance HOLD')
    if args.functional_brake_boot_id and args.brake_pwm_interval_us is not None:
        parser.error('Functional brakes allow only passive PWM observation')
    if args.functional_brake_boot_id and args.web_arm_boot_id:
        parser.error('Functional brake bench excludes Web ARM')
    # DAY44: ExternalNav TX may share HOLD-only functional brakes, and WEB MANUAL
    # isolated SERVICE, for VisOdom. Other isolated cycles stay TX-off.
    # Automatic current-hold-only reboot path still forbids TX via auto_hold above.
    if (args.functional_brake_boot_id and args.externalnav_tx
            and (not args.brake_hold_only
                 or (args.isolated_brake_cycle
                     and args.isolated_brake_cycle != 'VESC_ISOLATED_WEB_MANUAL'))):
        parser.error(
            'ExternalNav TX with functional brakes requires HOLD-only or WEB MANUAL isolated')
    if args.brake_hold_only and not (args.functional_brake_boot_id and
                                     args.observe_brake_pwm and
                                     (args.externalnav_observe_only or args.externalnav_tx)):
        parser.error(
            'Brake HOLD-only requires the functional owner and ExternalNav observe-only or TX')
    if planar_tx and (not (args.brake_hold_only and args.navigation_readback)
            or args.externalnav_bench_profile or args.ch6_mode_change
            or args.navigation_hold_watchdog or args.diagnostic_params or args.diagnostic_brake_params):
        parser.error('NAV_BENCH_TX requires a standalone HOLD-only navigation readback profile')
    if args.local_ekf_bench_action and (not (args.brake_hold_only and args.navigation_readback)
            or planar_tx or args.externalnav_bench_profile or args.dynamic_mission_profile
            or args.ch6_mode_change or args.navigation_hold_watchdog
            or args.diagnostic_params or args.diagnostic_brake_params):
        parser.error('Local EKF action requires a standalone, TX-off HOLD-only owner')
    if args.web_arm_boot_id and (args.enable_bench_hold or not args.web_disarm_socket):
        parser.error('Web ARM requires the DISARM owner and excludes maintenance HOLD')
    if args.externalnav_bench_profile and not args.externalnav_observe_only:
        parser.error('Bench geometry requires --externalnav-observe-only and forbids TX')
    if args.ch6_mode_change and not (args.navigation_readback and args.brake_hold_only):
        parser.error('CH6 mode change requires navigation readback and HOLD-only')
    if args.dynamic_mission_profile and not (args.brake_hold_only and args.navigation_readback and
                                             not args.externalnav_bench_profile and not args.ch6_mode_change):
        parser.error('Mission storage requires HOLD-only, navigation readback and surveyed map geometry')
    if args.navigation_readback and (not args.web_disarm_socket or args.export_pixhawk_params):
        parser.error('Navigation readback requires the existing owner and excludes full export')
    if args.navigation_hold_watchdog and (not args.externalnav_tx or args.web_arm_boot_id or
                                         args.enable_bench_hold or args.export_pixhawk_params):
        parser.error('Navigation watchdog requires the approved ExternalNav TX owner profile')
    if bool(args.web_disarm_socket) != bool(args.web_disarm_db):
        parser.error('DISARM requires both socket and database')
    if args.web_disarm_socket:
        if (args.web_disarm_client_uid is None or args.web_disarm_client_uid <= 0 or
                args.web_disarm_client_uid == os.getuid() or
                args.web_disarm_client_gid is None or args.web_disarm_client_gid <= 0):
            parser.error('DISARM requires a distinct nonroot gateway UID and private client GID')
    elif args.web_disarm_client_uid is not None or args.web_disarm_client_gid is not None:
        parser.error('Gateway credentials require the explicit DISARM socket/database')
    if (args.externalnav_observe_only or args.externalnav_tx or args.diagnostic_params or args.diagnostic_brake_params) and not args.web_disarm_socket:
        parser.error('ExternalNav/diagnostics require the existing DISARM owner profile')
    return args


def main(*, interlock_io=None, native_interlock=None):
    if interlock_io is not None and native_interlock is not None:
        raise ValueError('Supply only one verified hardware interlock provider')
    args = parse_args()
    if args.isolated_brake_cycle and (interlock_io is not None or native_interlock is not None):
        raise ValueError('Isolated brake service must not provide traction interlock authority')
    planar_tx = args.nav_bench_tx or args.nav_mission_tx
    if args.brake_hold_only and not os.path.isfile(args.inhibit_file):
        raise RuntimeError('Brake HOLD-only requires the DISARM inhibit marker')
    reader = PixhawkTelemetry(opener=partial(open_with_owner_helper,
        bench_write=bool(args.web_disarm_socket or args.enable_bench_hold)))
    encoder = None
    vesc_forward = None
    if args.web_disarm_socket:
        from pymavlink.dialects.v20 import ardupilotmega as mav
        encoder = mav.MAVLink(None, srcSystem=255, srcComponent=190)
    raw_hold_sender = hold_sender(encoder=encoder)
    from stop_latch_test.diagnostics import Diagnostics
    if encoder is None:
        from pymavlink.dialects.v20 import ardupilotmega as mav
        encoder=mav.MAVLink(None,srcSystem=255,srcComponent=190)
    vesc_forward = CanForwardGate(encoder)
    vesc_conf = ConfReader()
    reader.can_frame_observer = vesc_conf.observe_mavlink
    diagnostics=Diagnostics(reader,encoder,query=args.diagnostic_params,
                            brake_query=args.diagnostic_brake_params, export_params=args.export_pixhawk_params,
                            pwm_observe=(args.observe_brake_pwm or args.brake_pwm_interval_us is not None),
                            pwm_interval=args.brake_pwm_interval_us,
                            manual_readback=args.brake_hold_only,
                            ch8_readback=bool(args.isolated_brake_cycle or
                                              (args.functional_brake_boot_id and not args.brake_hold_only)),
                            navigation_readback=args.navigation_readback,
                            local_position_interval=args.local_position_interval_us,
                            brake_rc_readback=(args.isolated_brake_cycle in (
                                'VESC_ISOLATED_OPERATOR_PRESENT', 'VESC_ISOLATED_WEB_CONFIRM')))
    nav=None
    if args.externalnav_observe_only or args.externalnav_tx:
        from stop_latch_test.externalnav import ExternalNav
        nav=ExternalNav(reader,tx=args.externalnav_tx,bench_profile=args.externalnav_bench_profile)
        reader.tick_interval=.02
        atexit.register(nav.close)

    navigation_hold = None
    if args.navigation_hold_watchdog:
        from stop_latch_test.navigation_hold import NavigationHold
        navigation_hold = NavigationHold(reader, nav.snapshot, raw_hold_sender)

    def maintenance_hold(fd, target):
        if not args.enable_bench_hold:
            raise OSError('Bench HOLD disabled')
        return raw_hold_sender(fd, target)

    bench = HoldBench(args.journal, reader, maintenance_hold)
    reader.bench_tick = bench.tick
    production = None
    mode_change = None
    mission = None
    admission = admission_tick = None
    auto_bench_gate = None
    arm = None
    operator = None
    log_queue = None
    gpio_observer = None
    xy_window = None
    stop_cutoff = None
    if args.web_disarm_socket:
        from disarm_control.engine import DisarmEngine, disarm_sender
        from disarm_control.ipc import BRAKE_OPERATIONS, MISSION_OPERATIONS, OwnerServer, SocketPolicy
        from disarm_control.inhibit import InhibitedControl, InhibitLatch
        control = DisarmEngine(reader, bench, disarm_sender(encoder=encoder), args.web_disarm_db,
                               clock=reader.clock)
        bench.disarm_pending = lambda: control.active is not None or control.storage_fault or control.clock_fault
        guarded = InhibitedControl(control, InhibitLatch(args.inhibit_file))
        def observe(message):
            guarded.observe(message)
            diagnostics.observe(message)
            if operator is not None:
                operator.observe(message)
            if log_queue is not None:
                log_queue.observe(message)
            if xy_window is not None:
                with operator.lock:
                    xy_window.observe(message)
            if mission is not None:
                mission.observe(message)
        reader.command_observer = observe

        from production_stop.owner_bridge import OwnerProductionStop
        native = native_interlock
        if interlock_io is not None:
            from production_stop.hardwired_interlock import HardwiredInterlock
            native = HardwiredInterlock(interlock_io, reader)
        production = OwnerProductionStop(reader, bench, args.web_disarm_db + '.stop-reset.sqlite3',
                                         native=native)
        atexit.register(production.close)
        gpio_observer = production.gpio_observed
        stop_cutoff = None
        enable_stop_cutoff_tx = None
        try:
            from production_stop.owner_hook import OwnerCutoffHook, maybe_enable_live_tx
            stop_cutoff = OwnerCutoffHook(
                encoder=encoder, production=production, reader=reader,
                inhibit_file=args.inhibit_file, live_tx=False)
            enable_stop_cutoff_tx = maybe_enable_live_tx
            enable_stop_cutoff_tx(stop_cutoff)
            production.stop_cutoff = stop_cutoff
        except Exception:
            stop_cutoff = None
            enable_stop_cutoff_tx = None
            production.stop_cutoff = None

        from pathlib import Path
        from production_stop.web_arm import WebArm, arm_sender
        brake = None
        if args.functional_brake_boot_id:
            from production_stop.brake_link import BrakeLink
            try:
                if args.functional_brake_boot_id == Path('/proc/sys/kernel/random/boot_id').read_text().strip():
                    if args.isolated_brake_cycle:
                        from production_stop.bench_brake_link import BenchBrakeLink
                        if not os.path.isfile(args.inhibit_file) or not guarded.policy.blocked():
                            raise RuntimeError('Isolated brake cycle requires the active inhibit marker')
                        web_only = args.isolated_brake_cycle == 'VESC_ISOLATED_WEB_ONLY'
                        if args.isolated_brake_cycle == 'VESC_ISOLATED_WEB_MANUAL':
                            from production_stop.brake_test_phase import read_armed
                            from production_stop.web_manual_link import WebManualBrakeLink
                            brake = WebManualBrakeLink(
                                reader, control, production, encoder,
                                parameters=lambda: diagnostics.params,
                                diagnostic_armed=lambda: read_armed() is not None,
                                inhibited=lambda: os.path.isfile(args.inhibit_file) and guarded.policy.blocked())
                        else:
                            brake = BenchBrakeLink(
                                reader, control, production, encoder,
                                (lambda: None) if web_only else diagnostics.service_rc,
                                rc_health=lambda: diagnostics.sys,
                                parameters=lambda: diagnostics.params,
                                web_confirm=args.isolated_brake_cycle == 'VESC_ISOLATED_WEB_CONFIRM',
                                web_direct=web_only,
                                rc_interval_blocker=(
                                    (lambda: None) if web_only else
                                    (lambda: None if diagnostics.brake_rc_state == 'VERIFIED'
                                     else 'BRAKE_RC_INTERVAL_' + diagnostics.brake_rc_state)),
                                inhibited=lambda: os.path.isfile(args.inhibit_file) and guarded.policy.blocked())

                        def gpio_observer(contact, observed_at):
                            with reader.lock:
                                brake.observe_front(contact, observed_at)
                                production.gpio_observed(contact, observed_at)
                    else:
                        brake = BrakeLink(reader, control, production, encoder,
                                          lambda: diagnostics.rc, hold_only=args.brake_hold_only,
                                          rc_health=lambda: diagnostics.sys,
                                          parameters=lambda: diagnostics.params,
                                          release_inhibited=guarded.policy.blocked)
                    production.brake = brake
                    reader.owner_lost = brake.owner_lost
                elif args.brake_hold_only or args.isolated_brake_cycle:
                    raise RuntimeError('Brake HOLD-only requires the current Pi boot id')
            except OSError:
                if args.brake_hold_only:
                    raise
                pass  # Without an owner lease, configured Pixhawk brakes hold.
        if args.dynamic_mission_profile:
            from navigation.mission_owner import MissionOwner
            if args.mission_admission_marker:
                diagnostics.requested += ('WP_SPEED', 'WP_RADIUS')
                diagnostics.queue.extend(('WP_SPEED', 'WP_RADIUS'))
            mission = MissionOwner.from_profile(args.dynamic_mission_profile,
                Path(__file__).resolve().parents[2] / 'optical' / 'marker_map.json',
                reader, nav, diagnostics, encoder, directory=Path(args.web_disarm_db).parent,
                safety_ready=lambda: (brake is not None and brake.hold_only and
                                      os.path.isfile(args.inhibit_file) and production.core.snapshot().stop_latch),
                send_hold=raw_hold_sender, require_live_tx=True, static_upload=not planar_tx,
                first_run=bool(args.mission_admission_marker),
                traction_readiness=production.traction_readiness, latch_stop=production.latch_for_brake,
                brake_command=lambda: brake.phase if brake is not None else None)
            def mission_owner_lost():
                if args.first_run_auto_bench and mission.isolated_auto_active():
                    nav.static_revoked = True
                brake.owner_lost()
                mission.owner_lost()
            reader.owner_lost = mission_owner_lost
            if args.mission_admission_marker and not args.first_run_auto_bench:
                from navigation.dynamic_mission import Blocked
                admission, admission_tick = mission_admission(
                    mission, args.mission_admission_marker,
                    Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                    str(Path(args.web_disarm_db).parent), Blocked)
        if args.local_ekf_bench_action:
            def local_ekf_safe(now):
                hb = reader.messages.get('HEARTBEAT')
                stop_state = production.core.snapshot()
                if args.local_ekf_bench_action == 'src2':
                    expected = {'AHRS_EKF_TYPE': 3, 'EK3_ENABLE': 1, 'EK3_SRC2_POSXY': 6, 'EK3_SRC2_YAW': 6}
                    if any(diagnostics.params.get(key, {}).get('value') != value
                           for key, value in expected.items()):
                        return False
                return (reader.state == 'READING' and reader.source == (1, 1) and hb is not None
                        and 0 <= now - hb[0] < 1.5 and (hb[1].autopilot, hb[1].type) == (3, 10)
                        and hb[1].custom_mode == 4 and not hb[1].base_mode & 128
                        and brake is not None and brake.hold_only
                        and os.path.isfile(args.inhibit_file) and guarded.policy.blocked()
                        and not production.storage_fault and stop_state.stop_latch and not stop_state.reasons)

            def claim_local_ekf_action():
                directory = Path(args.web_disarm_db).parent
                claim = directory / f'local-ekf-{args.functional_brake_boot_id}-{args.local_ekf_bench_action}'
                fd = os.open(claim, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
                fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)

            diagnostics.configure_local_ekf(args.local_ekf_bench_action, local_ekf_safe, claim_local_ekf_action)
        if planar_tx:
            from stop_latch_test.externalnav import alignment_record, static_planar_message
            initial_alignment = None

            def static_writer(pose, now):
                nonlocal initial_alignment
                hb = reader.messages.get('HEARTBEAT')
                stop_state = production.core.snapshot()
                if (reader.state != 'READING' or reader.source != (1, 1) or hb is None
                        or not 0 <= now-hb[0] <= 1 or hb[1].autopilot != 3 or hb[1].type != 10
                        or hb[1].custom_mode != 4 or hb[1].base_mode & 128
                        or brake is None or not brake.hold_only
                        or not os.path.isfile(args.inhibit_file) or not guarded.policy.blocked()
                        or production.storage_fault or stop_state.reasons or not stop_state.stop_latch
                        or diagnostics.readback_epoch != reader.heartbeat_safety_serial):
                    return None
                record = alignment_record()
                if not record or (initial_alignment is not None and record != initial_alignment):
                    return None
                packet = static_planar_message(pose, now, diagnostics.origin, diagnostics.params, record,
                                               mission_session=args.nav_mission_tx)
                if packet is not None and initial_alignment is None:
                    initial_alignment = record
                return packet

            nav.static_writer = static_writer

            def static_owner_lost():
                brake.owner_lost()
                nav.static_revoked = True
                if mission is not None:
                    mission.owner_lost()

            reader.owner_lost = static_owner_lost
        if args.ch6_mode_change:
            from stop_latch_test.ch6_mode_change import ModeChange
            mode_change = ModeChange(reader, diagnostics, encoder,
                lambda: (brake is not None and brake.hold_only and
                         os.path.isfile(args.inhibit_file) and production.core.snapshot().stop_latch),
                args.ch6_mode_change, Path(args.web_disarm_db).parent / 'ch6-mode-change.jsonl')
        if navigation_hold is not None:
            reader.owner_lost = navigation_hold.owner_lost
        if args.web_arm_boot_id:
            try:
                if args.web_arm_boot_id != Path('/proc/sys/kernel/random/boot_id').read_text().strip():
                    raise ValueError('ARM opt-in belongs to a different boot')
                arm = WebArm(reader, control, production, args.web_disarm_db + '.arm.sqlite3',
                             arm_sender(encoder))
                atexit.register(arm.close)
            except Exception:
                import logging
                logging.exception('Web ARM unavailable')

        def priority_disarm(actor_id, actor, request_id):
            with reader.lock:
                if arm is not None:
                    arm.preempt()
                previous = control.active
                reply = guarded.request(actor_id, actor, request_id)
                if brake is not None:
                    brake.on_disarm(request_id, previous)
                return reply

        if args.stage3_operator_mode:
            import stat
            from pathlib import Path
            from disarm_control.stage3_operator import BenchOperator, PARAMETERS
            pi_boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()

            def approved_isolation():
                return root_attested(args.stage3_bench_approval_file, 'B2 ISOLATED ' + pi_boot)

            def approved_lua():
                return root_attested(args.stage3_lua_attestation_file,
                                     'B2 LUA ' + pi_boot + ' 960f125c87258957cf07c2c13c5c83c4395f478fa0758fbffbd0263b98e49499')
 
            def operator_status():
                hb = reader.messages.get('HEARTBEAT')
                age = reader.clock()-hb[0] if hb else None
                valid = (reader.state == 'READING' and reader.source == (1, 1)
                         and hb is not None and 0 <= age < 1.5
                         and (hb[1].autopilot, hb[1].type) == (3, 10))
                stop = production.core.snapshot()
                return dict(heartbeat_age=age, hold=bool(valid and hb[1].custom_mode == 4),
                            disarmed=bool(valid and not hb[1].base_mode & 128),
                            inhibit=os.path.isfile(args.inhibit_file) and guarded.policy.blocked(),
                            stop_latch=stop.stop_latch is True and not stop.reasons,
                            hold_only=brake is not None and brake.hold_only and not production.storage_fault,
                            tx_enabled=nav.snapshot()['tx_enabled'] or
                            (xy_window is not None and xy_window.hold_transport()))

            def operator_guard():
                s = operator_status()
                return (approved_isolation() and s['tx_enabled'] is False
                        and all(s[k] is True for k in ('hold','disarmed','inhibit','stop_latch','hold_only')))

            def checked_send(fd, msg):
                if os.get_blocking(fd):
                    raise OSError('operator fd must be nonblocking')
                packet = msg.pack(encoder)
                if os.write(fd, packet) != len(packet):
                    raise OSError('partial Owner frame')
                encoder.seq = (encoder.seq + 1) % 256

            def operator_send(fd, op, *values):
                builders = {
                    'list': lambda: mav.MAVLink_log_request_list_message(1, 1, 0, 65535),
                    'data': lambda: mav.MAVLink_log_request_data_message(1, 1, *values),
                    'end': lambda: mav.MAVLink_log_request_end_message(1, 1),
                    'timesync': lambda: mav.MAVLink_timesync_message(0, *values),
                    'memory': lambda: mav.MAVLink_command_long_message(1, 1, mav.MAV_CMD_REQUEST_MESSAGE, 0,
                                                      mav.MAVLINK_MSG_ID_MEMINFO, 0, 0, 0, 0, 0, 0),
                }
                if op in PARAMETERS:
                    msg = mav.MAVLink_param_request_read_message(1, 1, PARAMETERS[op].encode(), -1)
                else:
                    msg = builders[op]()
                checked_send(fd, msg)

            operator = BenchOperator(args.stage3_operator_mode, reader.clock, operator_guard,
                                     operator_status, pi_boot=pi_boot, provenance=approved_lua)

        heartbeat_sent_at = None
        if args.stage3_log_approval_file:
            from disarm_control.log_queue import OPS as LOG_OPS, LogQueue
            from disarm_control.ipc import peer_generation
            from disarm_control.stage3 import Refused
            from web_hmi.pixhawk_telemetry import PORT

            def log_peer(peer):
                uid, pid, generation = peer
                try:
                    return uid == args.web_disarm_client_uid and peer_generation(pid) == generation
                except (OSError, ValueError, IndexError):
                    return False

            def log_safety():
                s = operator_status()
                return dict(failsafe_heartbeat=bool(heartbeat_sent_at is not None and
                            0 <= reader.clock() - heartbeat_sent_at < .75),
                            fresh_heartbeat=s['heartbeat_age'] is not None and 0 <= s['heartbeat_age'] < 1.5,
                            hold=s['hold'], disarmed=s['disarmed'], inhibit=s['inhibit'],
                            stop_latch=s['stop_latch'], isolated=approved_isolation(),
                            tx_disabled=s['tx_enabled'] is False,
                            # The legacy sender must never run. operator_status also excludes
                            # the separate XY sender and its tail before LOG restore.
                            tx_zero=nav.snapshot()['sent'] == 0,
                            exclusive_owner=s['hold_only'] and reader.state == 'READING')

            def log_telemetry():
                sample = diagnostics.servo_pwm
                nav_state = nav.snapshot()
                status = operator_status()
                return dict(servo5=sample['servo5_raw_us'] if sample else None,
                            servo6=sample['servo6_raw_us'] if sample else None,
                            pwm_age=reader.clock()-sample['at'] if sample else None,
                            pwm_current=bool(sample and sample['owner_epoch'] == reader.heartbeat_safety_serial
                                             and reader.state == 'READING' and reader.source == (1, 1)),
                            heartbeat_age=status['heartbeat_age'], tx_sent=nav_state['sent'])

            log_queue = LogQueue(reader.clock, args.stage3_log_journal_directory,
                                 args.stage3_log_approval_file, pi_boot, PORT,
                                 args.web_disarm_client_uid, root_attested, log_peer, log_safety, log_telemetry)

            def log_send(fd, message):
                if os.get_blocking(fd):
                    raise OSError('blocking owner descriptor')
                packet = message.pack(encoder)
                if os.write(fd, packet) != len(packet):
                    raise OSError('partial LOG_DISARMED request')
                encoder.seq = (encoder.seq + 1) % 256

            if args.ekf_xy_marker:
                from disarm_control.ekf_xy import StaticXYWindow
                from disarm_control.log_disarmed import Refused as LogRefused
                from stop_latch_test.externalnav import alignment_record, static_planar_message

                xy_identity = None
                xy_alignment = None

                def xy_marker(token):
                    directory = Path(args.ekf_xy_marker).parent
                    try:
                        meta = directory.lstat()
                    except OSError:
                        return False
                    return (stat.S_ISDIR(meta.st_mode) and meta.st_uid == 0 and not meta.st_mode & 0o022
                            and root_attested(args.ekf_xy_marker, f'EKF-XY {pi_boot} {token}'))

                def xy_safe():
                    s = operator_status()
                    pwm = log_telemetry()
                    pose = nav.route_pose()
                    return (approved_isolation() and not bench.disarm_pending() and not diagnostics.fault
                            and (diagnostics.firmware or {}).get('version') == '4.7.2'
                            and diagnostics.readback_epoch == reader.heartbeat_safety_serial
                            and all(s[key] is True for key in ('hold', 'disarmed', 'inhibit',
                                                              'stop_latch', 'hold_only'))
                            and pwm['pwm_current'] and 0 <= pwm['pwm_age'] < 3
                            and pwm['servo5'] == pwm['servo6'] == 999
                            and nav.tx is False and nav.static_writer is None
                            and (xy_identity is None or log_queue.identity() == xy_identity))

                def xy_idle():
                    return (operator.job is None and not operator.logs.busy and
                            not log_queue.job and log_queue.slot is None and not log_queue.fault)

                def xy_log_ready():
                    nonlocal xy_identity
                    try:
                        row = log_queue.journal.load()
                    except (OSError, ValueError, KeyError, TypeError, LogRefused):
                        return False
                    proof = log_queue.verified()
                    if proof is None:
                        return False
                    current = log_queue.identity()
                    enabled = row and row['phase'] == 'enabled' and row['last_session'] == current
                    baseline = (row is None or row['phase'] == 'restored') and proof['value'] in (1, 2, 3)
                    if not (enabled or baseline):
                        return False
                    xy_identity = current
                    return True

                def xy_build(now):
                    nonlocal xy_alignment
                    pose = nav.route_pose()
                    record = alignment_record()
                    if pose is None or not record or (xy_alignment is not None and xy_alignment != record):
                        return None
                    frame = static_planar_message(pose, now, diagnostics.origin, diagnostics.params, record)
                    if frame is not None:
                        xy_alignment = record
                    return frame

                xy_window = StaticXYWindow(reader.clock, operator.probe, operator.source,
                                           xy_marker, xy_safe, xy_idle, xy_log_ready,
                                           xy_build, checked_send)
                previous_owner_lost = reader.owner_lost

                def xy_owner_lost():
                    with operator.lock:
                        xy_window.stop('OWNER_LOST')
                    if previous_owner_lost is not None:
                        previous_owner_lost()

                reader.owner_lost = xy_owner_lost

            if args.first_run_auto_bench:
                from navigation.dynamic_mission import Blocked
                from stop_latch_test.externalnav import alignment_record, static_planar_message

                bench_record = None


                def auto_bench_gate():
                    status = operator_status()
                    pwm = log_telemetry()
                    return (approved_isolation() and status['disarmed'] and status['inhibit']
                            and status['stop_latch'] and status['hold_only']
                            and not diagnostics.fault and not log_queue.fault
                            and not log_queue.job and operator.job is None and not operator.logs.busy
                            and not bench.disarm_pending()
                            and pwm['pwm_current'] and 0 <= pwm['servo_age'] < 3
                            and pwm['servo5'] == pwm['servo6'] == 999
                            and operator.source.read() == 2
                            and root_directory(args.mission_admission_marker)
                            and root_attested(args.mission_admission_marker,
                                f'FIRST-RUN {pi_boot} {mission.transfer.request_id}')
                            and bench_record is not None and alignment_record() == bench_record
                            and diagnostics.readback_epoch == reader.heartbeat_safety_serial
                            and pose is not None and pose['source_marker'] == 23)

                def begin_auto_bench():
                    nonlocal bench_record
                    record = alignment_record()
                    bench_record = record
                    pose = nav.route_pose()
                    if (not auto_bench_gate() or pose is None or pose['source_marker'] != 23
                            or static_planar_message(pose, reader.clock(), diagnostics.origin,
                                                      diagnostics.params, record, mission_session=True) is None
                            or nav.sent != 0):
                        raise Blocked('ISOLATED_AUTO_PREFLIGHT_REQUIRED')
                    mission.begin_isolated_auto()
                    nav.static_writer = auto_bench_writer

                def auto_bench_writer(pose, now):
                    # Gate sampled on the serial tick before taking the nav lock.
                    stop = production.core.snapshot()
                    if (not auto_bench_tick_ok or pose['source_marker'] != 23
                            or not stop.stop_latch or stop.reasons or bench.disarm_pending()
                            or not guarded.policy.blocked() or not approved_isolation()
                            or not root_attested(args.mission_admission_marker,
                                f'FIRST-RUN {pi_boot} {mission.transfer.request_id}')):
                        return None
                    return static_planar_message(pose, now, diagnostics.origin, diagnostics.params,
                                                 bench_record, mission_session=True)

                admission, admission_tick = mission_admission(
                    mission, args.mission_admission_marker, pi_boot,
                    str(Path(args.web_disarm_db).parent), Blocked, admit=begin_auto_bench)

            def dispatch(peer, op, payload):
                with operator.lock:
                    if (auto_bench_gate is not None and mission.isolated_auto_active()
                            and (op == 'S3_BENCH_REQUEST' or op in LOG_OPS - {'S3_LOG_STATUS', 'S3_LOG_RESULT'})):
                        raise Refused('ISOLATED_AUTO_TRANSPORT_HELD')
                    if (xy_window is not None and xy_window.hold_transport()
                            and (op == 'S3_BENCH_REQUEST' or op in LOG_OPS - {'S3_LOG_STATUS', 'S3_LOG_RESULT'})):
                        raise Refused('STATIC_XY_TRANSPORT_HELD')
                    if op in LOG_OPS:
                        return log_queue.dispatch(peer, op, payload,
                                                  other_job=operator.job and operator.job['kind'],
                                                  logs_busy=operator.logs.busy)
                    if op == 'S3_BENCH_REQUEST' and log_queue.job:
                        raise Refused('LOG_TRANSACTION_BUSY')
                    return operator.dispatch(peer, op, payload)
        else:
            dispatch = operator.dispatch if operator is not None else None

        last_bench_sync = None
        auto_bench_tick_ok = False
        owner_heartbeat = None
        # Filled after ServiceMode construction; used to pause UGVSTOPC1 during MT window.
        service_mode_ref = {'svc': None}
        if args.gcs_heartbeat_bench:
            owner_heartbeat = build_owner_heartbeat(reader.clock, encoder,
                mav.MAVLink_heartbeat_message(
                    mav.MAV_TYPE_GCS, mav.MAV_AUTOPILOT_INVALID, 0, 0, mav.MAV_STATE_ACTIVE, 3))

        def owner_tick(fd):
            nonlocal heartbeat_sent_at, auto_bench_tick_ok, last_bench_sync
            guarded.tick(fd)
            if brake is not None:
                brake.tick(fd)
            svc = service_mode_ref.get('svc')
            if stop_cutoff is not None and not (svc is not None and svc.suppress_cutoff_tx()):
                if enable_stop_cutoff_tx is not None:
                    enable_stop_cutoff_tx(stop_cutoff)
                stop_cutoff.tick(fd)
            production.tick()
            if arm is not None:
                arm.tick(fd)
            bench.tick(fd)
            if navigation_hold is not None:
                navigation_hold.tick(fd, command_pending=bench.disarm_pending())
            if mode_change is not None:
                mode_change.tick(fd, command_pending=bench.disarm_pending())
            auto_bench_tick_ok = False
            auto_bench_active = auto_bench_gate is not None and mission.isolated_auto_active()
            if auto_bench_active:
                with operator.lock:
                    safe = auto_bench_gate()
                    mission.tick_isolated_auto(safe)
                    auto_bench_tick_ok = safe and mission.isolated_auto_active()
                    now = reader.clock()
                    if auto_bench_tick_ok and (last_bench_sync is None or now - last_bench_sync >= 1):
                        if operator.probe.poll(lambda nonce: operator_send(fd, 'timesync', nonce)):
                            last_bench_sync = now
            diagnostics.tick(fd,command_pending=auto_bench_active or bench.disarm_pending() or
                             (log_queue is not None and
                              log_queue.job in ('failsafe_apply', 'failsafe_restore')) or
                             (xy_window is not None and xy_window.hold_transport()) or
                             (arm is not None and arm.active is not None) or
                             (mode_change is not None and mode_change.writing))
            if operator is not None and not auto_bench_active:
                operator.tick(lambda op, *fields: operator_send(fd, op, *fields),
                              connected=reader.state == 'READING' and reader.source == (1, 1),
                              priority_clear=not bench.disarm_pending())
            if log_queue is not None:
                log_queue.tick(fd, lambda m: log_send(fd, m),
                               connected=reader.state == 'READING' and reader.source == (1, 1),
                               epoch=reader.heartbeat_safety_serial,
                               priority_clear=not bench.disarm_pending())
            if xy_window is not None:
                with operator.lock:
                    xy_window.tick(fd, lambda nonce: operator_send(fd, 'timesync', nonce))
            if nav is not None:
                nav.tick(fd,command_pending=bench.disarm_pending())
            if mission is not None:
                mission.tick(fd, command_pending=bench.disarm_pending())
            if admission_tick is not None and not bench.disarm_pending():
                admission_tick()
            if vesc_forward is not None:
                hb = reader.messages.get('HEARTBEAT')
                stop_state = production.core.snapshot() if production is not None else None
                vesc_forward.tick(
                    fd,
                    hold=bool(hb and hb[1].custom_mode == 4),
                    disarmed=bool(hb and not (hb[1].base_mode & 128)),
                    stop_latch=bool(stop_state is not None and stop_state.stop_latch is True),
                    inhibit=os.path.isfile(args.inhibit_file),
                )
            if vesc_conf is not None:
                hb = reader.messages.get('HEARTBEAT')
                stop_state = production.core.snapshot() if production is not None else None
                vesc_conf.tick(
                    fd,
                    encoder,
                    hold=bool(hb and hb[1].custom_mode == 4),
                    disarmed=bool(hb and not (hb[1].base_mode & 128)),
                    stop_latch=bool(stop_state is not None and stop_state.stop_latch is True),
                    inhibit=os.path.isfile(args.inhibit_file),
                )

            if owner_heartbeat is not None:
                status = operator_status()
                sent_at = owner_heartbeat(fd, approved_isolation()
                    and (auto_bench_gate is None or mission.isolated_auto_phase not in ('REVOKED', 'FINISHED'))
                    and status['heartbeat_age'] is not None and 0 <= status['heartbeat_age'] < 1.5
                    and status['disarmed'] and status['inhibit'] and status['stop_latch']
                    and (not status['tx_enabled'] or auto_bench_tick_ok) and not diagnostics.fault
                    and not production.storage_fault and not bench.disarm_pending())
                if sent_at is not None:
                    heartbeat_sent_at = sent_at
        reader.bench_tick = owner_tick
        if args.first_motion_traction:
            import sys
            root = os.environ.get('UGV_FIRST_MOTION_ROOT', '/var/lib/ugv-day42-first-motion')
            lock = os.path.join(root, 'TRACTION.lock')
            if os.path.isfile(lock):
                raise SystemExit('TRACTION_LOCKED_EXISTING_HARDWARE')
            if stop_cutoff is None:
                raise SystemExit('STOP_CUTOFF_REQUIRED')
            if root not in sys.path:
                sys.path.insert(0, root)
            from owner_wiring import attach_owner_traction
            # DAY44_MOTION_ADMIT_LOAD
            _adm = {}
            _adm_path = os.environ.get('UGV_MOTION_ADMIT_FILE', '/run/ugv-day44/motion-admit.json')
            try:
                if _adm_path and os.path.isfile(_adm_path):
                    import json as _json
                    from pathlib import Path as _Path
                    _adm = _json.loads(_Path(_adm_path).read_text(encoding='utf-8'))
                    if not isinstance(_adm, dict):
                        _adm = {}
            except Exception:
                _adm = {}
            owner_tick = attach_owner_traction(
                owner_tick, owner=production, reader=reader, encoder=encoder,
                brake=brake, nav=nav, diagnostics=diagnostics, production=production,
                inhibit_file=args.inhibit_file, hold_only=bool(args.brake_hold_only),
                admitted=True, stop_cutoff=stop_cutoff, admissions=_adm)
            reader.bench_tick = owner_tick
            # DAY44_MW_START_RELOAD
            _mw_started = {'v': False}
            _inner_mw = owner_tick
            def owner_tick(fd, _inner=_inner_mw, _started=_mw_started, _prod=production):
                _inner(fd)
                try:
                    p = os.environ.get('UGV_MOTION_ADMIT_FILE', '/run/ugv-day44/motion-admit.json')
                    if not p or not os.path.isfile(p):
                        return
                    import json as _json
                    from pathlib import Path as _Path
                    adm = _json.loads(_Path(p).read_text(encoding='utf-8'))
                    if not isinstance(adm, dict):
                        return
                    loop = getattr(_prod, 'traction_loop', None)
                    if loop is None:
                        return
                    if adm.get('start_traction') is not True:
                        if _started['v']:
                            try:
                                loop.stop()
                            except Exception:
                                pass
                            try:
                                loop.transport.publish(fd, 0.0, {'stop': True, 'cutoff_active': True})
                            except Exception:
                                pass
                        _started['v'] = False
                        return
                    # Hung creep: existing UGVTRACTN1 transport at duty_limit (default 0.02)
                    if adm.get('hung_creep') is True:
                        duty = float(adm.get('duty_limit', 0.02))
                        if abs(duty) > 0.02:
                            duty = 0.02 if duty > 0 else -0.02
                        ctx = {
                            'stop': False,
                            'cutoff_active': False,
                            'owner_fresh': True,
                            'rc_fresh': True,
                            'heartbeat_fresh': True,
                            'pose_fresh': True,
                            'movement_permission': True,
                            'inhibit': False,
                            'fault': False,
                            'telemetry_fresh': True,
                            'mode': 0,
                            'brake_physical': 'RELEASED',
                            'brake_observation': 'OPERATOR_PHYSICAL',
                            'steering': 0,
                            'direction': 'FORWARD',
                            'now_s': __import__('time').time(),
                        }
                        view = loop.transport.publish(fd, duty, ctx)
                        if not _started['v']:
                            print('DAY44_MW_HUNG_CREEP', view.get('milliduty'), view.get('reason'), flush=True)
                            _started['v'] = True
                        return
                    if not _started['v']:
                        loop.start()
                        _started['v'] = True
                        print('DAY44_MW_TRACTION_STARTED', flush=True)
                except Exception as exc:
                    print('DAY44_MW_START_RELOAD_ERR', type(exc).__name__, exc, flush=True)
            reader.bench_tick = owner_tick
        # DAY43_BENCH_MOTOR_TEST + SERVICE MODE: gated DO_MOTOR_TEST on sole Owner FD.
        # Session starts inactive after every Owner process start / reboot.
        bench_mt = BenchMotorTest()
        mt_journal = MotorTestJournal(
            Path('/home/ugvs2/.local/state/ugv-hmi/motor-test-journal.jsonl'))
        try:
            from stop_latch_test.service_mode import ServiceMode  # DAY43_SERVICE_MODE
        except ImportError:
            from service_mode import ServiceMode  # deployed beside hold_runner
        service_mode = ServiceMode(
            boot_id=Path('/proc/sys/kernel/random/boot_id').read_text(encoding='ascii').strip(),
            bench_mt=bench_mt,
            production=production,
            inhibit_file=args.inhibit_file,
        )
        service_mode_ref['svc'] = service_mode
        bench_mt.enable(False)
        # GPIO / physical STOP: clear timed MT and exit service session.
        _prev_gpio = gpio_observer
        def gpio_observer(contact, observed_at, _prev=_prev_gpio, _svc=service_mode):
            if contact != 'RELEASED':
                _svc.emergency_stop(reason=f'GPIO_{contact}')
            if _prev is not None:
                _prev(contact, observed_at)
        _bench_prev_tick = reader.bench_tick
        _mt_rx_state = {
            'last_arm': None,
            'last_servo': None,
            'latched_ack_209': None,
            'statustext_seen': set(),
        }
        def service_bench_tick(fd, _prev=_bench_prev_tick, _mt=bench_mt, _svc=service_mode,
                               _rx=_mt_rx_state):
            # Emit timed UGVSRVMT01 before the main tick (which may skip UGVSTOPC1).
            _svc.tick(fd, encoder)
            # Owner auto-KEEP while SERVICE MODE holds a RELEASE lease (survives helper death).
            _svc.tick_release_keep()
            if _prev is not None:
                _prev(fd)
            # Re-assert MT permit after KEEP flood.
            _svc.tick(fd, encoder)
            guards = dict(
                service_enabled=bool(_svc.active),
                sole_serial=True,
                disarmed=True,
                inhibit=os.path.isfile(args.inhibit_file),
                hold_mode=True,
                stop_latched=True,
            )
            try:
                item = reader.messages.get('HEARTBEAT')
                if item is not None:
                    hb = item[1]
                    guards['hold_mode'] = hb.custom_mode == 4
                    guards['disarmed'] = not bool(hb.base_mode & 128)
                if production is not None:
                    snap = production.status(0, 'diagnostic', '')
                    guards['stop_latched'] = bool(snap.get('stop_latch'))
            except Exception:
                pass
            before = _mt.status().get('last')
            _mt.tick(fd, encoder, guards=guards)
            after = _mt.status().get('last')
            if after is not None and after != before and after.get('kind') == 'MOTOR_TEST':
                mt_journal.record(
                    'MOTOR_TEST_TX',
                    ok=after.get('ok'),
                    tx_only=True,
                    reason=after.get('reason'),
                    motor=after.get('motor'),
                    throttle_pct=after.get('throttle_pct'),
                    duration_s=after.get('duration_s'),
                    instance=after.get('instance'),
                    throttle_type=after.get('throttle_type'),
                    sent_at=after.get('sent_at'),
                    service=_svc.status(),
                )
                # New MT TX: clear latch so the next ACK 209 / STATUSTEXT is captured fresh.
                _rx['latched_ack_209'] = None
                _rx['statustext_seen'].clear()
            # Journal RX only while SERVICE MT window is open (avoid flood).
            st = _svc.status()
            if st.get('mt_deadline') or (after and after.get('kind') == 'MOTOR_TEST'):
                try:
                    ack = reader.messages.get('COMMAND_ACK')
                    if ack is not None:
                        msg = ack[1]
                        cmd = int(getattr(msg, 'command', -1) or -1)
                        result = int(getattr(msg, 'result', -1))
                        # Latch DO_MOTOR_TEST (209) even if later Diagnostics ACKs overwrite cache.
                        if cmd == 209 and _rx['latched_ack_209'] != (cmd, result):
                            _rx['latched_ack_209'] = (cmd, result)
                            mt_journal.record('COMMAND_ACK', command=cmd, result=result, latched=True)
                        elif cmd in (400, 401):
                            mt_journal.record('COMMAND_ACK', command=cmd, result=result)
                    hb = reader.messages.get('HEARTBEAT')
                    if hb is not None:
                        base = int(hb[1].base_mode)
                        arm_row = (bool(base & 128), int(hb[1].custom_mode))
                        if arm_row != _rx['last_arm']:
                            _rx['last_arm'] = arm_row
                            mt_journal.record(
                                'ARM_STATE',
                                armed=arm_row[0],
                                custom_mode=arm_row[1],
                            )
                    servo = reader.messages.get('SERVO_OUTPUT_RAW')
                    if servo is not None:
                        s = servo[1]
                        servo_row = (
                            int(getattr(s, 'servo2_raw', 0) or 0),
                            int(getattr(s, 'servo3_raw', 0) or 0),
                        )
                        if servo_row != _rx['last_servo']:
                            _rx['last_servo'] = servo_row
                            mt_journal.record(
                                'SERVO_OUTPUT_RAW',
                                servo2=servo_row[0],
                                servo3=servo_row[1],
                            )
                    if diagnostics is not None:
                        snap = diagnostics.snapshot() or {}
                        vr = snap.get('vesc_rtdata') or snap.get('vesc') or {}
                        if vr:
                            mt_journal.record('VESC_RTDATA', left=vr.get('left'), right=vr.get('right'))
                        for row in snap.get('statustext') or []:
                            text = str((row or {}).get('text') or '')
                            key = text.strip()
                            if not key or key in _rx['statustext_seen']:
                                continue
                            low = key.lower()
                            if any(tok in low for tok in (
                                    'motor test', 'throttle armed', 'throttle disarmed',
                                    'arming', 'prearm', 'safety')):
                                _rx['statustext_seen'].add(key)
                                mt_journal.record(
                                    'STATUSTEXT',
                                    severity=row.get('severity'),
                                    text=key[:120],
                                )
                except Exception:
                    pass
        reader.bench_tick = service_bench_tick
        stop_operations = {'STOP_STATUS': production.status}
        if not args.brake_hold_only:
            stop_operations['STOP_RESET'] = production.reset
        channel = OwnerServer(guarded, args.web_disarm_socket,
            stop_operations=stop_operations,
            brake_operations={op: partial(production.web_brake, op) for op in BRAKE_OPERATIONS
                              if (op in ('BRAKE_APPLY', 'BRAKE_RELEASE', 'BRAKE_WEB_KEEP') if args.isolated_brake_cycle
                                  else (op != 'BRAKE_WEB_KEEP' and
                                        (not (planar_tx or args.local_ekf_bench_action) or op == 'BRAKE_APPLY')))},
            mission_operations={op: partial(mission.command, op) for op in MISSION_OPERATIONS}
            if mission is not None else None,
            arm_operations={'ARM': arm.request, 'ARM_READY': arm.ready, 'ARM_STATUS': arm.status} if arm else None,
            stage3_dispatch=dispatch, log_enabled=log_queue is not None,
            disarm_request=priority_disarm,
            allowed_uid=args.web_disarm_client_uid,
            policy=SocketPolicy(os.getuid(), args.web_disarm_client_gid, 0o710, 0o660))
        channel.start()
        atexit.register(control.close)
        atexit.register(channel.close)
    stop = threading.Event()
    gpio = threading.Thread(target=monitor, args=(bench, stop),
                            kwargs={'observer': gpio_observer},
                            daemon=True)
    page_app=create_app(bench,hold=True)
    from flask import jsonify
    page_app.add_url_rule('/api/owner-diagnostics','owner_diagnostics',lambda:jsonify(diagnostics.snapshot()),methods=['GET'])
    if args.export_pixhawk_params:
        page_app.add_url_rule('/api/pixhawk-params-export', 'parameter_export',
                              lambda: jsonify(diagnostics.export_snapshot()), methods=['GET'])
    if production is not None:
        page_app.add_url_rule('/api/production-stop', 'production_stop',
            lambda: jsonify(production.status(0, 'diagnostic', '')), methods=['GET'])
    if nav is not None:
        page_app.add_url_rule('/api/externalnav','externalnav',lambda:jsonify(nav.snapshot()),methods=['GET'])
        from stop_latch_test.externalnav import alignment_status

        def alignment_reason():
            record, reason = alignment_status()
            return jsonify(alignment_verified=bool(record), reason=reason)
        page_app.add_url_rule('/api/alignment-status', 'alignment_status', alignment_reason, methods=['GET'])
        from stop_latch_test.nav_boot import evaluate_nav_boot

        def nav_boot_status():
            from pathlib import Path as _BootPath
            record, reason = alignment_status()
            boot_id = _BootPath('/proc/sys/kernel/random/boot_id').read_text(encoding='ascii').strip()
            return jsonify(evaluate_nav_boot(
                diagnostics=diagnostics.snapshot(),
                nav=nav.snapshot(),
                alignment={'alignment_verified': bool(record), 'reason': reason},
                boot_id=boot_id,
            ))
        page_app.add_url_rule('/api/nav-boot', 'nav_boot', nav_boot_status, methods=['GET'])
        nav.start()
    if admission is not None:
        page_app.add_url_rule('/api/mission-admission', 'mission_admission',
                              lambda: jsonify(dict(admission, mission_state=mission.state)), methods=['GET'])
    if xy_window is not None:
        def xy_status():
            with operator.lock:
                return jsonify(xy_window.snapshot())
        page_app.add_url_rule('/api/ekf-xy-static', 'ekf_xy_static', xy_status, methods=['GET'])
    if mode_change is not None:
        page_app.add_url_rule('/api/ch6-mode-change', 'ch6_mode_change',
                              lambda: jsonify(mode_change.snapshot()), methods=['GET'])
    if navigation_hold is not None:
        page_app.add_url_rule('/api/navigation-hold', 'navigation_hold',
                              lambda: jsonify(navigation_hold.snapshot()), methods=['GET'])
    # DAY43_BENCH_MOTOR_TEST + SERVICE MODE loopback routes
    if 'bench_mt' not in locals():
        bench_mt = BenchMotorTest()
    if 'service_mode' not in locals():
        try:
            from stop_latch_test.service_mode import ServiceMode as _SM
        except ImportError:
            from service_mode import ServiceMode as _SM
        service_mode = _SM(
            boot_id=Path('/proc/sys/kernel/random/boot_id').read_text(encoding='ascii').strip(),
            bench_mt=bench_mt,
            production=production,
            inhibit_file=args.inhibit_file,
        )

    @page_app.get('/api/service/status')
    def service_status_route():
        return jsonify(service_mode.status())

    @page_app.post('/api/service/enter')
    def service_enter_route():
        if args.isolated_brake_cycle != 'VESC_ISOLATED_WEB_MANUAL':
            return jsonify(ok=False, reason='SEPARATE_WEB_MANUAL_ADMISSION_REQUIRED'), 403
        from flask import request as _req
        body = _req.get_json(silent=True) or {}
        return jsonify(service_mode.enter(
            actor_id=int(body.get('actor_id') or 43),
            actor=str(body.get('actor') or 'day43-service'),
        ))

    @page_app.post('/api/service/exit')
    def service_exit_route():
        from flask import request as _req
        body = _req.get_json(silent=True) or {}
        return jsonify(service_mode.exit(
            actor_id=int(body.get('actor_id') or 43),
            actor=str(body.get('actor') or 'day43-service'),
            request_id=body.get('request_id'),
        ))

    @page_app.post('/api/service/stop')
    def service_stop_route():
        from flask import request as _req
        body = _req.get_json(silent=True) or {}
        if body.get('emergency'):
            return jsonify(service_mode.emergency_stop(str(body.get('reason') or 'EMERGENCY_STOP')))
        return jsonify(service_mode.stop_test(str(body.get('reason') or 'STOP_TEST')))

    @page_app.get('/api/service/telemetry')
    def service_telemetry_route():
        # VESC both sides via existing owner-diagnostics / shared telemetry shape.
        snap = diagnostics.snapshot() if diagnostics is not None else {}
        tel = {}
        try:
            import urllib.request as _u
            import json as _j
            with _u.urlopen('http://127.0.0.1:8082/api/telemetry', timeout=2) as resp:
                tel = _j.loads(resp.read().decode() or '{}')
        except Exception as exc:  # noqa: BLE001
            tel = {'error': type(exc).__name__}
        vr = (tel.get('vesc_rtdata') or {})
        return jsonify({
            'service': service_mode.status(),
            'brake_pwm': snap.get('brake_pwm') or {},
            'left': vr.get('left'),
            'right': vr.get('right'),
            'sole_serial_owner': vr.get('sole_serial_owner'),
            'armed': tel.get('armed'),
        })

    @page_app.post('/api/bench/motor-test')
    def bench_motor_test_route():
        from flask import request as _req
        body = _req.get_json(silent=True) or {}
        # Prefer SERVICE MODE gated path (timed UGVSRVMT01 + DO_MOTOR_TEST).
        return jsonify(service_mode.request_motor_test(
            body.get('motor'),
            float(body.get('throttle_pct', 5)),
            float(body.get('duration_s', 1)),
            use_pwm=bool(body.get('use_pwm')),
        ))

    @page_app.post('/api/bench/param-set')
    def bench_param_set_route():
        from flask import request as _req
        body = _req.get_json(silent=True) or {}
        # One-time install helper only; not required for enter/exit after SERVICE=3.
        if not service_mode.active and not bool(args.isolated_brake_cycle):
            return jsonify(ok=False, reason='SERVICE_MODE_INACTIVE')
        bench_mt.enable(True)
        try:
            return jsonify(bench_mt.request_param_set(body.get('name'), float(body.get('value'))))
        finally:
            if not service_mode.active:
                bench_mt.enable(False)

    @page_app.post('/api/bench/scripting-restart')
    def bench_scripting_restart_route():
        if not service_mode.active and not bool(args.isolated_brake_cycle):
            return jsonify(ok=False, reason='SERVICE_MODE_INACTIVE')
        bench_mt.enable(True)
        try:
            return jsonify(bench_mt.request_scripting_restart())
        finally:
            if not service_mode.active:
                bench_mt.enable(False)

    @page_app.get('/api/bench/motor-test/status')
    def bench_motor_test_status():
        return jsonify(dict(bench_mt.status(), service=service_mode.status()))

    @page_app.get('/api/bench/stop-reset-status')
    def bench_stop_reset_status():
        # WEB MANUAL keeps Owner stop_latch; production.reset is intentionally
        # unavailable under --brake-hold-only. Surface blockers without bypass.
        if production is None:
            return jsonify(ok=False, reason='OWNER_UNAVAILABLE', reset_available=False)
        snap = production.status(43, 'day43-bench', '00000000-0000-4000-8000-000000000001')
        return jsonify({
            'ok': True,
            'stop_latch': snap.get('stop_latch'),
            'reset_available': snap.get('reset_available'),
            'blocking_reasons': snap.get('blocking_reasons'),
            'stop_reset_registered': (not args.brake_hold_only),
            'service_mode': service_mode.status(),
            'note': 'WEB_MANUAL_KEEPS_STOP_LATCH; Lua STOP clears via RESET_RELEASE / UGVSTOPC1',
        })

    @page_app.post('/api/bench/brakes/<action>')
    def bench_brakes_route(action):
        from flask import request as _req
        import uuid as _uuid
        if production is None:
            return jsonify(ok=False, reason='BRAKE_CONTROL_UNAVAILABLE'), 503
        # DAY44_MW_BRAKE_RELEASE: MOTION WINDOW admit may RELEASE without WEB MANUAL SERVICE.
        if action in ('release', 'keep') and not service_mode.active:
            _mw_ok = False
            try:
                import json as _json, os as _os
                from pathlib import Path as _Path
                _p = _os.environ.get('UGV_MOTION_ADMIT_FILE', '/run/ugv-day44/motion-admit.json')
                if _p and _Path(_p).is_file():
                    _adm = _json.loads(_Path(_p).read_text(encoding='utf-8'))
                    _mw_ok = isinstance(_adm, dict) and _adm.get('motion_window') is True and action == 'release'
            except Exception:
                _mw_ok = False
            if not _mw_ok:
                return jsonify(ok=False, reason='SERVICE_MODE_INACTIVE'), 403
        op = {'apply': 'BRAKE_APPLY', 'release': 'BRAKE_RELEASE', 'keep': 'BRAKE_WEB_KEEP'}.get(action)
        if op is None:
            return jsonify(ok=False, reason='INVALID_ACTION'), 404
        body = _req.get_json(silent=True) or {}
        request_id = body.get('request_id') or str(_uuid.uuid4())
        actor_id = int(body.get('actor_id') or 43)
        actor = str(body.get('actor') or 'day43-bench')
        reply = production.web_brake(op, actor_id, actor, request_id)
        if action == 'release' and reply.get('state') == 'REQUESTED':
            service_mode.note_release(request_id, actor_id=actor_id, actor=actor)
        elif action == 'apply':
            service_mode.note_apply()
        return jsonify(dict(reply, ok=reply.get('state') == 'REQUESTED',
                            service=service_mode.status()))
    page = make_server('127.0.0.1', 8084, page_app, threaded=True)
    threading.Thread(target=page.serve_forever, daemon=True).start()
    gpio.start()
    atexit.register(stop.set)
    atexit.register(reader.close)
    atexit.register(page.shutdown)
    reader.start()
    telemetry_app(telemetry=reader, servo_outputs=diagnostics.servo_outputs).run(
        host='127.0.0.1', port=8082, debug=False, use_reloader=False)


if __name__ == '__main__':
    main()
