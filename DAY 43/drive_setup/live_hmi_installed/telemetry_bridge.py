"""Read-only HTTP adapter; never opens a transport to Pixhawk."""
import copy
import json
import math
import sys
import time
from pathlib import Path
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler
try:
    from .pixhawk_telemetry import PixhawkTelemetry
except ImportError:
    from pixhawk_telemetry import PixhawkTelemetry

try:
    from brake_test_phase import read_phase, enrich_web_brake
except ImportError:
    try:
        from production_stop.brake_test_phase import read_phase, enrich_web_brake
    except ImportError:
        read_phase = None
        enrich_web_brake = None

URL = 'http://127.0.0.1:8082/api/telemetry'
TIMEOUT = 0.7

_DRIVE_SETUP = Path(__file__).resolve().parents[1]
if str(_DRIVE_SETUP) not in sys.path:
    sys.path.insert(0, str(_DRIVE_SETUP))
try:
    from vesc_hmi_display import enrich_rtdata_snapshot
except ImportError:  # pragma: no cover
    enrich_rtdata_snapshot = None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

def fresh(age):
    return number(age) and 0 <= age < 3

def select_voltage(data):
    """Keep upstream battery selection; otherwise select matching ESC slot 3."""
    data = copy.deepcopy(data)
    field = data.get('voltage_v', {})
    connected = data.get('connection') == 'CONNECTED'
    diagnostics = data.get('voltage_diagnostics', {})
    source = diagnostics.get('selected_source')
    record = diagnostics.get(source, {}) if isinstance(source, str) else {}
    age = record.get('age_s')
    if (connected and source in ('BATTERY_STATUS', 'SYS_STATUS') and field.get('state') == 'FRESH'
            and number(field.get('value')) and field['value'] > 0 and fresh(age)):
        data['voltage_detail'] = dict(source=source, age_s=age)
        return data
    stale = None
    for group in data.get('esc_diagnostics', {}).get('groups', []):
        if group.get('matches_current_autopilot') is not True:
            continue
        for esc in group.get('controllers', []):
            value = esc.get('voltage_v')
            if esc.get('esc_number') != 3 or not number(value) or value <= 0:
                continue
            age = group.get('age_s')
            candidate = dict(source='Вхід ESC №3', age_s=age)
            if connected and group.get('state') == 'FRESH' and fresh(age):
                data['voltage_v'] = dict(state='FRESH', value=value)
                data['voltage_detail'] = candidate
                return data
            if number(age) and (age >= 3 or not connected):
                stale = candidate
    data['voltage_v'] = dict(state='STALE' if stale else 'UNKNOWN', value=None)
    data['voltage_detail'] = stale or dict(source=None, age_s=None)
    return data

class TelemetryBridge:
    def __init__(self, fetch=None):
        self.fetch = fetch or self._fetch

    @staticmethod
    def _fetch():
        # Ignore proxy environment and prohibit redirects from the fixed loopback URL.
        with build_opener(ProxyHandler({}), NoRedirect()).open(URL, timeout=TIMEOUT) as response:
            raw = response.read(262145)
        if len(raw) > 262144:
            raise ValueError('Oversized telemetry')
        return json.loads(raw)

    def brakes(self):
        result = dict(command='UNKNOWN', pwm=None, service_mode='UNKNOWN', permit=None, apply_available=False,
                      release_blocker='BRAKE_CONTROL_UNAVAILABLE', owner_available=False,
                      pixhawk_available=None, telemetry_fresh=False, movement_allowed=None,
                      traction_readiness=None, physical_drive_interlocked=None)
        opener = build_opener(ProxyHandler({}), NoRedirect())

        def read(route):
            with opener.open('http://127.0.0.1:8084/api/' + route, timeout=TIMEOUT) as response:
                return json.loads(response.read(262145))

        started = time.monotonic()
        try:
            production = read('production-stop')
            service = production['web_brake']
            if not isinstance(service, dict) or not isinstance(service.get('mode'), str):
                raise ValueError('Invalid brake status')
            result['owner_available'] = True
            for key in ('movement_allowed', 'physical_drive_interlocked'):
                if type(production.get(key)) is bool:
                    result[key] = production[key]
            if type(production.get('stop_latch')) is bool:
                result['stop_latch'] = production['stop_latch']
            session = service.get('control_session')
            if isinstance(session, str) and session:
                result['control_session'] = session
            serial = service.get('heartbeat_safety_serial')
            if type(serial) is int and serial >= 0:
                result['heartbeat_safety_serial'] = serial
            traction = production.get('traction_readiness')
            if isinstance(traction, dict) and type(traction.get('ready')) is bool:
                result['traction_readiness'] = {'ready': traction['ready']}
        except (OSError, ValueError, KeyError, TypeError):
            result['apply_blocker'] = 'BRAKE_CONTROL_UNAVAILABLE'
            return result
        age = None
        try:
            pwm = read('owner-diagnostics')['brake_pwm']
            age = pwm['servo_age_s']
            if pwm['servo_state'] == 'FRESH' and number(age) and fresh(age + time.monotonic() - started):
                pair = (pwm['servo5_raw_us'], pwm['servo6_raw_us'])
                if all(type(value) is int and 800 <= value <= 2200 for value in pair):
                    result['pwm'] = list(pair)
                    result['telemetry_fresh'] = True
                    result['command'] = {(999, 999): 'APPLY', (2000, 2000): 'RELEASE'}.get(pair, 'UNKNOWN')

        except (OSError, ValueError, KeyError, TypeError):
            pass
        try:
            blocker = service['release_blocker']
            if blocker is None and result['command'] != 'APPLY':
                blocker = 'BRAKE_PWM_UNCONFIRMED'
            apply_ok = service['apply_available'] is True
            result.update(service_mode=service['mode'], permit=service.get('permit'),
                          apply_available=apply_ok,
                          apply_blocker=(None if apply_ok
                                         else (service.get('apply_blocker') or 'BRAKE_CONTROL_UNAVAILABLE')),
                          release_blocker=blocker,
                          ready_blocker=service.get('ready_blocker'),
                          setup_remaining_s=service.get('setup_remaining_s'),
                          release_remaining_s=service.get('release_remaining_s'),
                          test_phase=service.get('test_phase'),
                          test_reason=service.get('test_reason'),
                          test_id=service.get('test_id'),
                          go_remaining_s=service.get('go_remaining_s'),
                          record_remaining_s=service.get('record_remaining_s'))
            # Defense in depth: re-apply GO/armed gate from phase files if Owner omitted it.
            if enrich_web_brake is not None:
                enrich_web_brake(result, now=time.time())
        except (OSError, ValueError, KeyError, TypeError):
            result.update(apply_available=False, apply_blocker='BRAKE_CONTROL_UNAVAILABLE',
                          release_blocker='BRAKE_CONTROL_UNAVAILABLE')
        try:
            state = read('state')
            heartbeat_age = state.get('heartbeat_age_s')
            mode = state.get('pixhawk_mode')
            disarmed = state.get('pixhawk_disarmed')
            if state.get('heartbeat_reason') in ('HEARTBEAT_UNAVAILABLE', 'HEARTBEAT_STALE',
                                                'NOT_ARDUPILOT_ROVER', 'AUTOPILOT_CHANGED'):
                result['pixhawk_available'] = False
            elif number(heartbeat_age) and 0 <= heartbeat_age + time.monotonic() - started <= 1.5:
                result['pixhawk_available'] = True
                if type(mode) is int:
                    result['flight_mode'] = mode
                if type(disarmed) is bool:
                    result['armed'] = not disarmed
            elif number(heartbeat_age) and heartbeat_age >= 0:
                result['pixhawk_available'] = False
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        if result['pixhawk_available'] is not None:
            result['heartbeat_fresh'] = result['pixhawk_available']
        if result['telemetry_fresh'] and not fresh(age + time.monotonic() - started):
            result.update(telemetry_fresh=False, pwm=None, command='UNKNOWN')
            if result['release_blocker'] is None:
                result['release_blocker'] = 'BRAKE_PWM_UNCONFIRMED'
        return result

    def snapshot(self):
        started = time.monotonic()
        try:
            data = self.fetch()
            # Validate the fields consumed by the existing UI before publishing them.
            for key in ('armed', 'flight_mode', 'voltage_v', 'yaw_deg', 'ekf', 'messages'):
                if not isinstance(data[key], dict):
                    raise ValueError('Invalid telemetry schema')
            if not isinstance(data['connection'], str):
                raise ValueError('Invalid connection')
            elapsed = time.monotonic() - started
            data = copy.deepcopy(data)
            for section in (data['messages'].values(), data.get('voltage_diagnostics', {}).values(),
                            data.get('esc_diagnostics', {}).get('groups', [])):
                for record in section:
                    if isinstance(record, dict) and number(record.get('age_s')):
                        record['age_s'] += elapsed
            data = select_voltage(data)
            rtdata = data.get('vesc_rtdata')
            if isinstance(rtdata, dict):
                for side in ('left', 'right'):
                    item = rtdata.get(side)
                    if isinstance(item, dict) and number(item.get('age_s')):
                        item['age_s'] += elapsed
                        if item.get('state') == 'FRESH' and not fresh(item['age_s']):
                            item['state'] = 'STALE'
                if enrich_rtdata_snapshot is not None:
                    data['vesc_rtdata'] = enrich_rtdata_snapshot(rtdata)
            data['telemetry_bridge'] = dict(state='OK')
            return data
        except Exception:
            # No previous physical value survives a failed upstream read.
            data = PixhawkTelemetry().snapshot()
            data['connection'] = 'DISCONNECTED'
            data['voltage_v'] = dict(state='UNKNOWN', value=None)
            data['voltage_detail'] = dict(source=None, age_s=None)
            data['telemetry_bridge'] = dict(state='UNAVAILABLE')
            return data
