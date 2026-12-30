"""Bounded owner cache and allowlisted PARAM_REQUEST_READ, never PARAM_SET/control."""
from collections import deque
from stop_latch_test.power_readback import PowerReadback
import math
import os
import time
from pymavlink.dialects.v20 import ardupilotmega as mav

def _finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


PARAMS=('RC5_OPTION','RCMAP_THROTTLE','RC_OPTIONS','RC_OVERRIDE_TIME','RC_PROTOCOLS','ARMING_CHECK','ARMING_REQUIRE','ARMING_SKIPCHK','VISO_TYPE',
        'SERIAL1_PROTOCOL','SERIAL2_PROTOCOL','SERIAL3_PROTOCOL','SERIAL4_PROTOCOL',
        'SERIAL5_PROTOCOL','SERIAL6_PROTOCOL','SERIAL7_PROTOCOL','SERIAL8_PROTOCOL')


BRAKE_PARAMS = tuple(
    f'SERVO{channel}_{field}'
    for field in ('FUNCTION', 'MIN', 'MAX', 'TRIM', 'REVERSED')
    for channel in range(1, 17)
) + (
    'RCMAP_ROLL', 'RCMAP_PITCH', 'RCMAP_THROTTLE', 'RCMAP_YAW',
    'RC8_OPTION', 'RC8_MIN', 'RC8_MAX', 'RC8_TRIM', 'RC8_DZ', 'RC8_REVERSED',
    'RC_OPTIONS', 'RC_PROTOCOLS', 'SERVO_RC_FS_MSK', 'SERVO_GPIO_MASK',
    'BRD_SAFETY_DEFLT', 'BRD_SAFETYOPTION', 'BRD_SAFETY_MASK', 'BRD_IO_ENABLE',
    'SERVO_RATE', 'SCR_ENABLE', 'FS_THR_ENABLE', 'FS_THR_VALUE', 'FS_TIMEOUT',
    'FS_ACTION', 'FS_OPTIONS', 'FS_GCS_ENABLE', 'FS_GCS_TIMEOUT', 'FS_EKF_ACTION',
    'FS_EKF_THRESH', 'FS_CRASH_CHECK',
)


MANUAL_READBACK = ('MODE_CH', 'INITIAL_MODE', 'FS_ACTION', 'AUTOPILOT_VERSION')
MODE_CHANNEL_READBACK = ('MODE_CH', 'RC5_OPTION', 'RC6_OPTION', 'RC8_OPTION',
                         'RCMAP_ROLL', 'RCMAP_PITCH', 'RCMAP_THROTTLE', 'RCMAP_YAW')
MODE_READBACK = MODE_CHANNEL_READBACK + ('MODE1', 'MODE2', 'MODE3', 'MODE4', 'MODE5', 'MODE6')
CH8_READBACK = MODE_CHANNEL_READBACK + ('RC3_TRIM', 'RC3_DZ',
                'RC_OPTIONS', 'UGVB_APPLY_ONLY', 'UGVB_CH_APPLY', 'UGVB_CH_RELEASE', 'UGVB_SERVICE')


DRIVE_PATH_READBACK = ('CAN_P1_DRIVER', 'CAN_D1_PROTOCOL', 'CAN_D1_UC_ESC_BM', 'CAN_D1_UC_ESC_RV',
                       'CAN_D1_UC_ESC_OF',
                       'SERVO1_FUNCTION', 'SERVO2_FUNCTION', 'SERVO3_FUNCTION', 'SERVO4_FUNCTION')

NAVIGATION_READBACK = MODE_READBACK + ('AHRS_EKF_TYPE', 'EK3_ENABLE', 'VISO_TYPE', 'VISO_POS_X',
                       'VISO_POS_Y', 'VISO_POS_Z', 'VISO_DELAY_MS', 'VISO_QUAL_MIN',
                       'EK3_SRC_OPTIONS', 'GPS_GLOBAL_ORIGIN', 'HOME_POSITION',
                       'AHRS_OPTIONS', 'AHRS_ORIGIN_LAT', 'AHRS_ORIGIN_LON', 'AHRS_ORIGIN_ALT') + tuple(
    f'EK3_SRC{source}_{field}' for source in (1, 2, 3)
    for field in ('POSXY', 'VELXY', 'POSZ', 'VELZ', 'YAW')) + DRIVE_PATH_READBACK

LOCAL_BENCH_ORIGIN_RAW = (450000000, 150000000, 0)
SRC2 = 42007
# HOME follows the confirmed origin; an existing different HOME is replaced only
# after the origin readback and is confirmed by separate HOME and origin reads.
HOME_SENDS = {
    'HOME_ORIGIN_CONFIRMED': (mav.MAVLINK_MSG_ID_HOME_POSITION, 'PROBING_HOME'),
    'HOME_REQUEST_READBACK': (mav.MAVLINK_MSG_ID_HOME_POSITION, 'WAIT_HOME_POSITION'),
    'HOME_ORIGIN_REREAD': (mav.MAVLINK_MSG_ID_GPS_GLOBAL_ORIGIN, 'WAIT_HOME_ORIGIN'),
}
HOME_STATES = tuple(HOME_SENDS) + ('PROBING_HOME', 'WAIT_HOME_ACK', 'WAIT_HOME_POSITION', 'WAIT_HOME_ORIGIN')
LOCAL_EKF_PENDING = ('PROBING_ORIGIN', 'WAIT_ID49', 'SRC2_ORIGIN_CONFIRMED', 'WAIT_SRC2_ACK',
                     'WAIT_SRC2_READBACK') + HOME_STATES
LOCAL_POSITION_INTERVALS = (100000, 0)
BRAKE_RC_INTERVAL_US = 100000
# Fetch service/RC profile before the longer CH8/MODE list so BENCH_READY can clear sooner.
BRAKE_SERVICE_FIRST = ('UGVB_SERVICE', 'UGVB_CH_APPLY', 'UGVB_CH_RELEASE', 'UGVB_APPLY_ONLY',
                       'RC3_TRIM', 'RC3_DZ', 'RC_OPTIONS', 'RC8_OPTION', 'RCMAP_THROTTLE')


class Diagnostics:
    def __init__(self,reader,encoder,query=False,write=os.write,*,brake_query=False,export_params=False, pwm_observe=False, pwm_interval=None, manual_readback=False, ch8_readback=False, navigation_readback=False, local_position_interval=None, brake_rc_readback=False):
        if local_position_interval is not None and (local_position_interval not in LOCAL_POSITION_INTERVALS
                                                    or not navigation_readback):
            raise ValueError('LOCAL_POSITION_NED interval requires navigation readback')
        self.reader,self.encoder,self.query,self.write=reader,encoder,query,write
        self.texts=deque(maxlen=100);self.rc=None;self.sys=None;self.params={}
        self.overrides=deque(maxlen=20)
        self.requested = tuple(dict.fromkeys((PARAMS if query else ()) +
                                             (BRAKE_PARAMS if brake_query else ())))
        self.manual_readback = manual_readback
        self.navigation_readback = navigation_readback
        self.track_readback_epoch = manual_readback or ch8_readback or navigation_readback or brake_rc_readback
        self.brake_rc_state = 'GET' if brake_rc_readback else 'DISABLED'
        self.brake_rc_deadline = None
        self.readback_epoch = reader.heartbeat_safety_serial if self.track_readback_epoch else None
        self.firmware = self.origin = self.home = None
        self.local_position = None
        self.local_ekf_action = None
        self.local_ekf_state = 'DISABLED'
        self.local_ekf_started = self.local_ekf_deadline = None
        self.local_ekf_guard = self.local_ekf_claim = None
        self.local_home_before = None
        self.src2_ack_at = None
        self.ekf_status = None
        self.lpn_interval = local_position_interval
        self.lpn_request_state = 'WAITING' if local_position_interval is not None else 'DISABLED'
        self.lpn_deadline = None
        self.lpn_samples = deque(maxlen=21)
        if manual_readback:
            self.requested += MANUAL_READBACK
        if ch8_readback:
            self.requested = tuple(dict.fromkeys(BRAKE_SERVICE_FIRST + CH8_READBACK + self.requested))
        if navigation_readback:
            self.requested = tuple(dict.fromkeys(NAVIGATION_READBACK + self.requested))
        self.queue = deque(self.requested)
        self.power_readback = None
        self.power_check_at = 0
        self.attempted=[];self.last_query=None;self.fault=False
        self.pwm_observe = pwm_observe
        self.pwm_interval = pwm_interval
        self.servo_pwm = None
        self.pwm_probe_started = None
        self.pwm_request_state = 'WAITING' if pwm_interval is not None else 'DISABLED'
        self.export_state = 'WAITING' if export_params else 'DISABLED'
        self.export_deadline = None
        self.export_rows = {}
        self.export_names = {}
        self.export_count = None

    def _observe_pwm(self, kind, msg, now):
        if not self.pwm_observe or self.reader.source != (1, 1):
            return
        if kind == 'SERVO_OUTPUT_RAW' and msg.port == 0:
            self.servo_pwm = {
                'at': now, 'received_unix_s': time.time(), 'port': 0,
                'owner_epoch': self.reader.heartbeat_safety_serial,
                'servo5_raw_us': msg.servo5_raw, 'servo6_raw_us': msg.servo6_raw,
            }
        elif (kind == 'COMMAND_ACK' and self.pwm_request_state == 'SENT' and
              msg.command == mav.MAV_CMD_SET_MESSAGE_INTERVAL and
              (msg.target_system, msg.target_component) in ((0, 0), (255, 190))):
            self.pwm_request_state = 'ACK_ACCEPTED' if msg.result == mav.MAV_RESULT_ACCEPTED else 'ACK_REJECTED'

    def _tick_pwm(self, fd, command_pending):
        if self.pwm_request_state != 'WAITING':
            return
        now = self.reader.clock()
        heartbeat = self.reader.messages.get('HEARTBEAT')
        if (command_pending or self.reader.state != 'READING' or self.reader.source != (1, 1) or
                heartbeat is None or not 0 <= now - heartbeat[0] < 1.5 or heartbeat[1].base_mode & 128):
            self.pwm_probe_started = None
            return
        if self.pwm_interval == 500000:
            if self.pwm_probe_started is None:
                self.pwm_probe_started = now
            if self.servo_pwm is not None and 0 <= now - self.servo_pwm['at'] < 3:
                self.pwm_request_state = 'PASSIVE_DATA_PRESENT'
                return
            if now - self.pwm_probe_started < 5:
                return
        packet = mav.MAVLink_command_long_message(
            1, 1, mav.MAV_CMD_SET_MESSAGE_INTERVAL, 0,
            mav.MAVLINK_MSG_ID_SERVO_OUTPUT_RAW, self.pwm_interval, 0, 0, 0, 0, 0,
        ).pack(self.encoder)
        try:
            if self.write(fd, packet) != len(packet):
                raise OSError('Partial telemetry interval request')
            self.encoder.seq = (self.encoder.seq + 1) % 256
            self.pwm_request_state = 'SENT'
        except OSError:
            self.pwm_request_state = 'IO_ERROR'

    def _tick_local_position(self, fd, command_pending):
        now = self.reader.clock()
        if self.lpn_request_state == 'SENT' and now >= self.lpn_deadline:
            self.lpn_request_state = 'ACK_TIMEOUT'
        if self.lpn_request_state != 'WAITING':
            return
        heartbeat = self.reader.messages.get('HEARTBEAT')
        if (command_pending or self.reader.state != 'READING' or self.reader.source != (1, 1) or
                heartbeat is None or not 0 <= now - heartbeat[0] < 1.5 or heartbeat[1].base_mode & 128):
            return
        packet = mav.MAVLink_command_long_message(
            1, 1, mav.MAV_CMD_SET_MESSAGE_INTERVAL, 0,
            mav.MAVLINK_MSG_ID_LOCAL_POSITION_NED, self.lpn_interval, 0, 0, 0, 0, 0,
        ).pack(self.encoder)
        try:
            if self.write(fd, packet) != len(packet):
                raise OSError('Partial telemetry interval request')
            self.encoder.seq = (self.encoder.seq + 1) % 256
            self.lpn_request_state, self.lpn_deadline = 'SENT', now + 3
        except OSError:
            self.lpn_request_state = 'IO_ERROR'

    def _local_position_rate(self, now):
        samples = list(self.lpn_samples)
        fresh = bool(samples) and _finite(now) and 0 <= now - samples[-1][0] < 1
        span_ms = samples[-1][1] - samples[0][1] if len(samples) > 1 else 0
        return dict(interval_us=self.lpn_interval, request=self.lpn_request_state,
                    samples=len(samples), fresh=fresh,
                    autopilot_rate_hz=(len(samples) - 1) * 1000 / span_ms if fresh and span_ms > 0 else None,
                    rate_source='LOCAL_POSITION_NED.time_boot_ms')

    def _pwm_snapshot(self, aged):
        servo = aged(self.servo_pwm)
        rc = aged(self.rc)
        rc8 = rc['channels'].get('8') if rc is not None else None
        current = self.reader.state == 'READING' and self.reader.source == (1, 1)

        def fresh(row):
            return current and row is not None and _finite(row['age_s']) and 0 <= row['age_s'] < 3

        rc_fresh, servo_fresh = fresh(rc), fresh(servo)
        command = 'UNKNOWN'
        if servo_fresh:
            pair = (servo['servo5_raw_us'], servo['servo6_raw_us'])
            if pair == (999, 999):
                command = 'APPLY'
            elif pair == (2000, 2000):
                command = 'RELEASE'
        return {
            'source': 'PIXHAWK_REPORTED_PWM',
            'brake_command': command,
            'mechanical_brake_state': 'UNCONFIRMED',
            'rc_state': 'FRESH' if rc_fresh else 'STALE' if rc else 'NOT_RECEIVED',
            'servo_state': 'FRESH' if servo_fresh else 'STALE' if servo else 'NOT_RECEIVED',
            'rc8_us': rc8 if rc_fresh and type(rc8) is int and 800 <= rc8 <= 2200 else None,
            'rc_received_unix_s': rc.get('received_unix_s') if rc else None,
            'rc_age_s': rc.get('age_s') if rc else None,
            'servo5_raw_us': servo['servo5_raw_us'] if servo_fresh else None,
            'servo6_raw_us': servo['servo6_raw_us'] if servo_fresh else None,
            'servo_received_unix_s': servo.get('received_unix_s') if servo else None,
            'servo_age_s': servo.get('age_s') if servo else None,
            'interval_request': self.pwm_request_state,
        }

    def servo_outputs(self, connected):
        """Report output commands from the current serial stream."""
        sample = self.servo_pwm
        if sample is not None and sample['owner_epoch'] != self.reader.heartbeat_safety_serial:
            sample = None
        age = self.reader.clock() - sample['at'] if sample else None
        fresh = connected and _finite(age) and 0 <= age < 3
        outputs = {}
        for channel in (5, 6):
            pwm = sample[f'servo{channel}_raw_us'] if sample else None
            valid = type(pwm) is int and 0 < pwm < 65535
            outputs[str(channel)] = dict(
                state=('FRESH' if fresh else 'STALE') if valid else 'UNKNOWN',
                pwm_us=pwm if valid and fresh else None,
                updated_unix_s=sample['received_unix_s'] if valid else None,
                age_s=age if valid and _finite(age) and age >= 0 else None,
            )
        return outputs

    def _export_observe(self, msg, now):
        if self.export_state != 'READING':
            return
        if now >= self.export_deadline:
            self.export_state = 'INCOMPLETE'
            return
        count, index = msg.param_count, msg.param_index
        name, value = str(msg.param_id), float(msg.param_value)
        if index == 65535:
            return  # An unsolicited parameter outside the indexed list.
        if (not 0 <= index < count <= 8192 or not 1 <= len(name) <= 16 or
                not name.isascii() or not math.isfinite(value) or msg.param_type not in (
                    mav.MAV_PARAM_TYPE_INT8, mav.MAV_PARAM_TYPE_INT16, mav.MAV_PARAM_TYPE_INT32,
                    mav.MAV_PARAM_TYPE_REAL32) or
                self.export_count not in (None, count)):
            self.export_state = 'INVALID'
            return
        row = {'name': name, 'value': value, 'type': msg.param_type}
        if self.export_rows.get(index, row) != row or self.export_names.get(name, index) != index:
            self.export_state = 'INVALID'
            return
        self.export_count = count
        self.export_rows[index] = row
        self.export_names[name] = index
        if len(self.export_rows) == count:
            self.export_state = 'COMPLETE'

    def _export_tick(self, fd, command_pending):
        if self.export_state not in ('WAITING', 'READING'):
            return
        now = self.reader.clock()
        hb = self.reader.messages.get('HEARTBEAT')
        ready = (not command_pending and self.reader.state == 'READING' and
                 self.reader.source == (1, 1) and hb is not None and
                 0 <= now - hb[0] < 1 and not hb[1].base_mode & 128)
        if self.export_state == 'READING':
            if not ready or now >= self.export_deadline:
                self.export_state = 'INCOMPLETE'
            return
        if ready:
            packet = mav.MAVLink_param_request_list_message(1, 1).pack(self.encoder)
            try:
                if self.write(fd, packet) != len(packet):
                    raise OSError('Partial parameter-list request')
                self.encoder.seq = (self.encoder.seq + 1) % 256
                self.export_state = 'READING'
                self.export_deadline = now + 180
            except OSError:
                self.export_state = 'IO_ERROR'

    def export_snapshot(self):
        with self.reader.lock:
            return {'state': self.export_state, 'received': len(self.export_rows),
                    'expected': self.export_count,
                    'parameters': [self.export_rows[i] for i in sorted(self.export_rows)]
                    if self.export_state == 'COMPLETE' else []}

    def service_rc(self):
        if (self.brake_rc_state == 'VERIFIED'
                and self.readback_epoch == self.reader.heartbeat_safety_serial):
            return self.rc
        return None

    def _observe_brake_rc_interval(self, kind, msg):
        state = self.brake_rc_state
        if kind == 'MESSAGE_INTERVAL' and msg.message_id == mav.MAVLINK_MSG_ID_RC_CHANNELS:
            if state in ('GET_SENT', 'VERIFY_SENT'):
                if msg.interval_us == BRAKE_RC_INTERVAL_US:
                    self.brake_rc_state = 'VERIFIED'
                else:
                    self.brake_rc_state = 'SET' if state == 'GET_SENT' else 'MISMATCH'
        elif (state == 'SET_SENT' and kind == 'COMMAND_ACK' and
              msg.command == mav.MAV_CMD_SET_MESSAGE_INTERVAL and
              (msg.target_system, msg.target_component) in ((0, 0), (255, 190))):
            self.brake_rc_state = 'VERIFY' if msg.result == mav.MAV_RESULT_ACCEPTED else 'REJECTED'

    def _tick_brake_rc_interval(self, fd, command_pending):
        state = self.brake_rc_state
        now = self.reader.clock()
        if state in ('GET_SENT', 'SET_SENT', 'VERIFY_SENT'):
            if now >= self.brake_rc_deadline:
                self.brake_rc_state = 'TIMEOUT'
            return
        if state not in ('GET', 'SET', 'VERIFY') or command_pending:
            return
        heartbeat = self.reader.messages.get('HEARTBEAT')
        if (self.reader.state != 'READING' or self.reader.source != (1, 1)
                or heartbeat is None or not 0 <= now - heartbeat[0] < 1
                or heartbeat[1].base_mode & 128 or heartbeat[1].custom_mode != 4):
            return
        setting = state == 'SET'
        command = mav.MAV_CMD_SET_MESSAGE_INTERVAL if setting else mav.MAV_CMD_GET_MESSAGE_INTERVAL
        message = mav.MAVLink_command_long_message(
            1, 1, command, 0, mav.MAVLINK_MSG_ID_RC_CHANNELS,
            BRAKE_RC_INTERVAL_US if setting else 0, 0, 0, 0, 0, 0,
        )
        try:
            packet = message.pack(self.encoder)
            if self.write(fd, packet) != len(packet):
                raise OSError('Partial RC interval request')
            self.encoder.seq = (self.encoder.seq + 1) % 256
            self.brake_rc_state, self.brake_rc_deadline = state + '_SENT', now + 2
        except OSError:
            self.brake_rc_state = 'IO_ERROR'

    def _refresh_readback_epoch(self):
        if not self.track_readback_epoch or self.readback_epoch == self.reader.heartbeat_safety_serial:
            return
        self.readback_epoch = self.reader.heartbeat_safety_serial
        if self.brake_rc_state != 'DISABLED':
            self.brake_rc_state = 'GET'
            self.brake_rc_deadline = None
        self.firmware = self.origin = self.home = self.rc = self.sys = self.servo_pwm = self.last_query = None
        self.local_position = None
        self.lpn_samples.clear()
        if self.local_ekf_state in LOCAL_EKF_PENDING:
            self.local_ekf_state = 'BLOCKED_OWNER_EPOCH_CHANGED'
        self.params.clear()
        self.attempted.clear()
        self.queue = deque(self.requested)
        self.fault = False

    def observe(self,msg):
        k=msg.get_type();now=self.reader.clock()
        with self.reader.lock:
            self._refresh_readback_epoch()
            # An echoed override can be evidence; lack of one cannot rule out other links.
            if k in ('RC_CHANNELS_OVERRIDE','MANUAL_CONTROL'):
                self.overrides.append(dict(type=k,source=[msg.get_srcSystem(),msg.get_srcComponent()],at=now))
            if (msg.get_srcSystem(),msg.get_srcComponent())!=(1,1):return
            if self.power_readback is not None and k in ('PARAM_VALUE', 'AUTOPILOT_VERSION'):
                self.power_readback.observe(now, source=(msg.get_srcSystem(), msg.get_srcComponent()),
                    epoch=self.reader.heartbeat_safety_serial, kind=k,
                    value=msg.param_value if k == 'PARAM_VALUE' else msg.flight_sw_version,
                    name=str(msg.param_id) if k == 'PARAM_VALUE' else None)
            if self.brake_rc_state != 'DISABLED':
                self._observe_brake_rc_interval(k, msg)
            if self.navigation_readback and self.reader.source == (1, 1):
                self._observe_local_ekf(k, msg, now)
            self._observe_pwm(k, msg, now)
            if (k == 'COMMAND_ACK' and self.lpn_request_state == 'SENT' and
                    msg.command == mav.MAV_CMD_SET_MESSAGE_INTERVAL and
                    (msg.target_system, msg.target_component) in ((0, 0), (255, 190))):
                self.lpn_request_state = 'ACK_ACCEPTED' if msg.result == mav.MAV_RESULT_ACCEPTED else 'ACK_REJECTED'
            if k == 'PARAM_VALUE':
                self._export_observe(msg, now)
            if k in ('GPS_GLOBAL_ORIGIN', 'HOME_POSITION') and self.navigation_readback and self.reader.source == (1, 1):
                lat, lon, alt = msg.latitude, msg.longitude, msg.altitude
                if (-900000000 <= lat <= 900000000 and -1800000000 <= lon <= 1800000000
                        and (lat != 0 or lon != 0)):
                    point = dict(at=now, latitude_deg=lat / 1e7, longitude_deg=lon / 1e7,
                                 altitude_msl_m=alt / 1000)
                    if k == 'GPS_GLOBAL_ORIGIN':
                        self.origin = point
                    else:
                        self.home = point
            if k == 'AUTOPILOT_VERSION' and k in self.attempted:
                raw = msg.flight_sw_version
                if raw:
                    self.firmware = dict(at=now, version='.'.join(
                        str((raw >> shift) & 255) for shift in (24, 16, 8)), release_type=raw & 255)
            if k=='STATUSTEXT':self.texts.append(dict(at=now,severity=int(msg.severity),text=str(msg.text)))
            elif k=='EKF_STATUS_REPORT':
                self.ekf_status = dict(at=now, flags=int(msg.flags))
            elif k=='RC_CHANNELS':
                self.rc=dict(at=now,channels={str(i):int(getattr(msg,f'chan{i}_raw')) for i in range(1,min(18,msg.chancount)+1)},rssi=int(msg.rssi),time_boot_ms=int(msg.time_boot_ms))
                if self.pwm_observe:
                    self.rc['received_unix_s'] = time.time()
            elif k=='SYS_STATUS':
                self.sys=dict(at=now,present=int(msg.onboard_control_sensors_present),enabled=int(msg.onboard_control_sensors_enabled),health=int(msg.onboard_control_sensors_health))
            elif k=='PARAM_VALUE' and (str(msg.param_id) in PARAMS or
                                      (str(msg.param_id) in BRAKE_PARAMS + MANUAL_READBACK + CH8_READBACK + NAVIGATION_READBACK and str(msg.param_id) in self.attempted)):
                value=float(msg.param_value)
                if math.isfinite(value):self.params[str(msg.param_id)]=dict(value=value,at=now)

    def configure_local_ekf(self, action, guard, claim):
        if not self.navigation_readback or action not in ('origin', 'src2', 'home'):
            raise ValueError('Local EKF action requires navigation readback')
        self.local_ekf_action = action
        self.local_home_before = None
        self.local_ekf_guard, self.local_ekf_claim = guard, claim
        self.local_ekf_deadline = self.reader.clock() + 90
        self.local_ekf_state = 'WAIT_SAFE_OWNER'

    def _observe_local_ekf(self, kind, msg, now):
        if kind == 'LOCAL_POSITION_NED' and all(_finite(v) for v in (msg.x, msg.y, msg.z)):
            self.local_position = dict(at=now, time_boot_ms=msg.time_boot_ms,
                                       north_m=msg.x, east_m=msg.y, down_m=msg.z,
                                       vn_mps=msg.vx, ve_mps=msg.vy)
            if self.lpn_samples and msg.time_boot_ms <= self.lpn_samples[-1][1]:
                self.lpn_samples.clear()  # Autopilot reboot or reordered stream.
            self.lpn_samples.append((now, msg.time_boot_ms))
        if self.local_ekf_started is None or not self.local_ekf_started < now <= self.local_ekf_deadline:
            return
        state = self.local_ekf_state
        point = (getattr(msg, 'latitude', None), getattr(msg, 'longitude', None), getattr(msg, 'altitude', None))
        if kind == 'GPS_GLOBAL_ORIGIN' and state in ('PROBING_ORIGIN', 'WAIT_ID49'):
            if point != LOCAL_BENCH_ORIGIN_RAW:
                self.local_ekf_state = 'BLOCKED_ORIGIN_MISMATCH'
            elif state == 'WAIT_ID49' or self.local_ekf_action == 'origin':
                self.local_ekf_state = 'ORIGIN_CONFIRMED'
            elif self.local_ekf_action == 'home':
                self.local_ekf_state = 'HOME_ORIGIN_CONFIRMED'
            else:
                self.local_ekf_state = 'SRC2_ORIGIN_CONFIRMED'
        if kind == 'HOME_POSITION' and state == 'PROBING_HOME':
            self.local_home_before = point
        if (kind == 'COMMAND_ACK' and state == 'WAIT_HOME_ACK' and msg.command == mav.MAV_CMD_DO_SET_HOME
                and (msg.target_system, msg.target_component) ==
                (self.encoder.srcSystem, self.encoder.srcComponent)):
            self.local_ekf_state = ('HOME_REQUEST_READBACK' if msg.result == mav.MAV_RESULT_ACCEPTED
                                    else f'BLOCKED_HOME_ACK_{msg.result}')
        if kind == 'HOME_POSITION' and state == 'WAIT_HOME_POSITION':
            self.local_ekf_state = ('HOME_ORIGIN_REREAD' if point == LOCAL_BENCH_ORIGIN_RAW
                                    else 'BLOCKED_HOME_MISMATCH')
        if kind == 'GPS_GLOBAL_ORIGIN' and state == 'WAIT_HOME_ORIGIN':
            self.local_ekf_state = ('HOME_CONFIRMED' if point == LOCAL_BENCH_ORIGIN_RAW
                                    else 'BLOCKED_ORIGIN_CHANGED')
        if (kind == 'COMMAND_ACK' and state == 'WAIT_SRC2_ACK' and msg.command == SRC2
                and (msg.target_system, msg.target_component) ==
                (self.encoder.srcSystem, self.encoder.srcComponent)):
            if msg.result == mav.MAV_RESULT_ACCEPTED:
                # ACK is not source-set proof. Wait for a fresh observer sample.
                self.src2_ack_at = now
                self.local_ekf_deadline = now + 10
                self.local_ekf_state = 'WAIT_SRC2_READBACK'
            else:
                self.local_ekf_state = 'BLOCKED_SRC2_ACK'

    def _local_ekf_send(self, fd, message, state, now):
        packet = message.pack(self.encoder)
        try:
            if self.write(fd, packet) != len(packet):
                raise OSError('Partial local EKF write')
        except OSError:
            self.local_ekf_state = 'BLOCKED_EKF_SERIAL_WRITE'
            return
        self.encoder.seq = (self.encoder.seq + 1) % 256
        self.local_ekf_started, self.local_ekf_deadline = now, now + 3
        self.local_ekf_state = state

    def _tick_local_ekf(self, fd, command_pending):
        state = self.local_ekf_state
        if state not in ('WAIT_SAFE_OWNER',) + LOCAL_EKF_PENDING:
            return False
        now = self.reader.clock()
        safe = not command_pending and self.local_ekf_guard(now)
        if state == 'WAIT_SAFE_OWNER':
            if now >= self.local_ekf_deadline:
                self.local_ekf_state = 'BLOCKED_SAFETY_TIMEOUT'
            elif safe:
                try:
                    self.local_ekf_claim()
                except OSError:
                    self.local_ekf_state = 'BLOCKED_EKF_APPROVAL_ALREADY_USED_OR_UNAVAILABLE'
                    return True
                self._local_ekf_send(fd, mav.MAVLink_command_long_message(
                    1, 1, mav.MAV_CMD_REQUEST_MESSAGE, 0, mav.MAVLINK_MSG_ID_GPS_GLOBAL_ORIGIN,
                    0, 0, 0, 0, 0, 0), 'PROBING_ORIGIN', now)
            else:
                return False  # Let readback populate the source configuration.
        elif not safe:
            self.local_ekf_state = 'BLOCKED_EKF_SAFETY_CHANGED'
        elif state == 'PROBING_ORIGIN' and now >= self.local_ekf_deadline:
            if self.local_ekf_action != 'origin' or self.origin is not None:
                self.local_ekf_state = 'BLOCKED_ID49_REQUIRED'
            else:
                self._local_ekf_send(fd, mav.MAVLink_set_gps_global_origin_message(
                    1, *LOCAL_BENCH_ORIGIN_RAW), 'WAIT_ID49', now)
        elif state == 'PROBING_HOME' and now >= self.local_ekf_deadline:
            if self.local_home_before == LOCAL_BENCH_ORIGIN_RAW:
                self.local_ekf_state = 'HOME_REQUEST_READBACK'
            else:
                lat, lon, alt = LOCAL_BENCH_ORIGIN_RAW
                self._local_ekf_send(fd, mav.MAVLink_command_int_message(
                    1, 1, mav.MAV_FRAME_GLOBAL, mav.MAV_CMD_DO_SET_HOME,
                    0, 0, 0, 0, 0, 0, lat, lon, alt / 1000), 'WAIT_HOME_ACK', now)
        elif state in HOME_SENDS:
            message_id, waiting = HOME_SENDS[state]
            self._local_ekf_send(fd, mav.MAVLink_command_long_message(
                1, 1, mav.MAV_CMD_REQUEST_MESSAGE, 0, message_id, 0, 0, 0, 0, 0, 0), waiting, now)
        elif state == 'WAIT_SRC2_READBACK':
            from stop_latch_test.ekf_source_set import latest_source_sample, selected_src2
            sample = latest_source_sample([
                dict(row, age_s=(now - row['at']) if row.get('at') is not None else None)
                for row in self.texts
            ])
            if selected_src2(sample, now=now, after=self.src2_ack_at):
                self.local_ekf_state = 'SRC2_SOURCE_SET_CONFIRMED'
            elif now >= self.local_ekf_deadline:
                self.local_ekf_state = 'BLOCKED_SRC2_SOURCE_UNCONFIRMED'
        elif now >= self.local_ekf_deadline:
            self.local_ekf_state = 'BLOCKED_EKF_CONFIRMATION_TIMEOUT'
        elif state == 'SRC2_ORIGIN_CONFIRMED':
            self._local_ekf_send(fd, mav.MAVLink_command_long_message(
                1, 1, SRC2, 0, 2, 0, 0, 0, 0, 0, 0), 'WAIT_SRC2_ACK', now)
        return True


    def _tick_power_readback(self, fd, command_pending):
        now = self.reader.clock()
        hb = self.reader.messages.get('HEARTBEAT')
        safe = (self.reader.state == 'READING' and hb is not None
                and 0 <= now-hb[0] < 1 and not hb[1].base_mode & 128
                and hb[1].custom_mode == 4 and self.reader.source == (1, 1)
                and os.path.isfile('/run/ugv-disarm-policy/inhibit'))
        if self.power_readback is None and safe and now >= self.power_check_at:
            self.power_check_at = now + 1
            try:
                marker = os.open('/run/ugv-beta1-power-readback', os.O_RDONLY | os.O_NOFOLLOW)
                with os.fdopen(marker, 'r', encoding='ascii') as file:
                    info = os.fstat(file.fileno())
                    pid, started, expiry = file.read(128).split()
                with open('/proc/self/stat', encoding='ascii') as proc:
                    start = proc.read().rsplit(')', 1)[1].split()[19]
                if (info.st_uid == 0 and not info.st_mode & 0o022 and int(pid) == os.getpid()
                        and started == start and time.monotonic() < float(expiry)):
                    self.power_readback = PowerReadback(self.reader.source,
                                                        self.reader.heartbeat_safety_serial)
            except (OSError, ValueError):
                pass
        job = self.power_readback
        if job is None or job.done:
            return False

        def send(message):
            packet = message.pack(self.encoder)
            if self.write(fd, packet) != len(packet):
                raise OSError('Partial power readback request')
            self.encoder.seq = (self.encoder.seq + 1) % 256

        job.tick(now, source=self.reader.source, epoch=self.reader.heartbeat_safety_serial,
                 fresh_disarmed=safe, command_pending=command_pending,
                 request_parameter=lambda target, name: send(
                     mav.MAVLink_param_request_read_message(*target, name.encode('ascii'), -1)),
                 request_version=lambda target: send(mav.MAVLink_command_long_message(
                     *target, mav.MAV_CMD_REQUEST_MESSAGE, 0,
                     mav.MAVLINK_MSG_ID_AUTOPILOT_VERSION, 0, 0, 0, 0, 0, 0)))
        return True

    def tick(self,fd,command_pending=False):
        with self.reader.lock:
            self._refresh_readback_epoch()
            if self._tick_local_ekf(fd, command_pending):
                return
            self._tick_brake_rc_interval(fd, command_pending)
            self._tick_pwm(fd, command_pending)
            if self.pwm_request_state != 'SENT' or self.lpn_request_state != 'WAITING':
                self._tick_local_position(fd, command_pending)
            if self.export_state != 'DISABLED':
                self._export_tick(fd, command_pending)
                return
            if self._tick_power_readback(fd, command_pending):
                return
            if not self.queue or self.fault or command_pending:return
            now=self.reader.clock();hb=self.reader.messages.get('HEARTBEAT')
            if self.reader.state!='READING' or hb is None or not 0<=now-hb[0]<1:return
            if hb[1].base_mode&128:return # Diagnostic requests only while fresh DISARMED.
            if self.last_query is not None and now-self.last_query<1:return
            target=self.reader.source
            if target is None:return
            name=self.queue.popleft();self.last_query=now;self.attempted.append(name)
            if name in ('AUTOPILOT_VERSION', 'GPS_GLOBAL_ORIGIN', 'HOME_POSITION'):
                message_id = getattr(mav, 'MAVLINK_MSG_ID_' + name)
                message = mav.MAVLink_command_long_message(
                    *target, mav.MAV_CMD_REQUEST_MESSAGE, 0, message_id,
                    0, 0, 0, 0, 0, 0,
                )
            else:
                message = mav.MAVLink_param_request_read_message(*target, name.encode('ascii'), -1)
            packet = message.pack(self.encoder)
            try:
                if self.write(fd,packet)!=len(packet):raise OSError('Partial diagnostic request')
                self.encoder.seq=(self.encoder.seq+1)%256
            except OSError:self.fault=True # No retry and no owner shutdown.

    def _attitude(self, now):
        # Use the source-validated receive cache, not the before-filter observer.
        result = dict(state='UNKNOWN', valid=False, fresh=False, source=None,
                      received_monotonic_s=None, time_boot_ms=None, age_s=None,
                      freshness_s=None, roll_rad=None, pitch_rad=None, yaw_rad=None,
                      roll_deg=None, pitch_deg=None, yaw_deg=None, yaw_deg_360=None,
                      convention='AERONAUTICAL_FRD_INTRINSIC_ZYX',
                      validity_scope='SOURCE_FINITE_EULER_AND_RECEIPT_FRESHNESS_ONLY',
                      reason='NOT_RECEIVED')
        try:
            sample = self.reader.messages.get('ATTITUDE')
            if sample is None:
                return result
            result.update(state='INVALID', reason='INVALID_ATTITUDE_SAMPLE')
            if type(sample) not in (tuple, list) or len(sample) != 2:
                return result
            received_at, message = sample
            if _finite(received_at):
                result['received_monotonic_s'] = received_at
            source = (message.get_srcSystem(), message.get_srcComponent())
            if (any(type(v) is not int for v in source) or
                    not 1 <= source[0] <= 255 or not 0 <= source[1] <= 255):
                result['reason'] = 'INVALID_SOURCE'
                return result
            result['source'] = list(source)
            boot_ms = getattr(message, 'time_boot_ms', None)
            if type(boot_ms) is int and 0 <= boot_ms <= 0xffffffff:
                result['time_boot_ms'] = boot_ms
            else:
                result['reason'] = 'INVALID_PACKET_TIME'
                return result
            if source != self.reader.source:
                result['reason'] = 'SOURCE_MISMATCH'
                return result
            if not _finite(now) or not _finite(received_at):
                result['reason'] = 'INVALID_RECEIPT_CLOCK'
                return result
            age = now - received_at
            if not _finite(age):
                result['reason'] = 'INVALID_RECEIPT_CLOCK'
                return result
            result['age_s'] = age
            if age < 0:
                result['reason'] = 'TIMESTAMP_IN_FUTURE'
                return result
            timeout = self.reader.timeout
            if not _finite(timeout) or timeout <= 0:
                result['reason'] = 'INVALID_FRESHNESS_LIMIT'
                return result
            result['freshness_s'] = timeout
            angles = (getattr(message, 'roll', None), getattr(message, 'pitch', None),
                      getattr(message, 'yaw', None))
            if not all(_finite(v) for v in angles):
                result['reason'] = 'NONFINITE_OR_MISSING_EULER'
                return result
            degrees = tuple(math.degrees(v) for v in angles)
            if not all(_finite(v) for v in degrees):
                result['reason'] = 'ANGLE_CONVERSION_OVERFLOW'
                return result
            if self.reader.state != 'READING':
                result.update(state='STALE', reason='READER_NOT_READING')
                return result
            if age > timeout:
                result.update(state='STALE', reason='ATTITUDE_STALE')
                return result
            result.update(state='FRESH', valid=True, fresh=True, reason=None,
                          roll_rad=angles[0], pitch_rad=angles[1], yaw_rad=angles[2],
                          roll_deg=degrees[0], pitch_deg=degrees[1], yaw_deg=degrees[2],
                          yaw_deg_360=degrees[2] % 360.0)
            return result
        except Exception:
            # Malformed diagnostics must not turn the read-only endpoint into500.
            result.update(state='INVALID', valid=False, fresh=False,
                          reason='INVALID_ATTITUDE_SAMPLE')
            return result

    def snapshot(self):
        with self.reader.lock:
            self._refresh_readback_epoch()
            try:now=self.reader.clock()
            except Exception:now=None
            def aged(row):
                if not row:return None
                at=row.get('at')
                age=now-at if _finite(now) and _finite(at) else None
                return dict(row,age_s=age if _finite(age) else None)
            result = dict(attitude=self._attitude(now),rc=aged(self.rc),sys_status=aged(self.sys),statustext=[aged(x) for x in self.texts],
                        parameters={k:aged(v) for k,v in self.params.items()},
                        diagnostic_requests_attempted=list(self.attempted),query_fault=self.fault,
                        power_readback=(dict(done=self.power_readback.done,
                            results=dict(self.power_readback.results)) if self.power_readback else None),
                        echoed_override_messages=[aged(x) for x in self.overrides],
                        absence_of_echo_does_not_prove_no_override=True)

            if self.manual_readback:
                result['firmware'] = aged(self.firmware)
            if self.navigation_readback:
                result['ekf_origin'] = aged(self.origin)
                result['home_position'] = aged(self.home)
                result['local_position_ned'] = aged(self.local_position)
                result['ekf_status'] = aged(self.ekf_status)
                result['local_ekf_setup'] = self.local_ekf_state
                from stop_latch_test.ekf_source_set import latest_source_sample
                result['ekf_source_set'] = latest_source_sample(result.get('statustext'))
                if self.local_ekf_action == 'home':
                    result['local_ekf_home_before_raw'] = (list(self.local_home_before)
                                                           if self.local_home_before else None)
                if self.lpn_interval is not None:
                    result['local_position_rate'] = self._local_position_rate(now)
            if self.brake_rc_state != 'DISABLED':
                result['brake_rc_interval'] = self.brake_rc_state
            if self.pwm_observe:
                result['brake_pwm'] = self._pwm_snapshot(aged)
            return result
