"""Exercise the staged Owner and brake consumer without hardware or actor commands."""
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'DAY 31/integration'))
import bundle
from test_hmi_bridge import load as load_hmi_bridge


def exercise(package, marker):
    owner = bundle.ROOTS['owner']
    candidate = package / 'candidate/owner'
    sys.path[:0] = [str(owner), str(owner / 'owner')]
    import production_stop
    import web_hmi
    production_stop.__path__.insert(0, str(candidate / 'production_stop'))
    web_hmi.__path__.insert(0, str(candidate / 'owner/web_hmi'))

    from disarm_control.inhibit import InhibitLatch
    from pymavlink.dialects.v20 import ardupilotmega as mav
    from production_stop.owner_bridge import OwnerProductionStop
    from production_stop.web_manual_link import WebManualBrakeLink
    from stop_latch_test.diagnostics import Diagnostics
    from stop_latch_test.externalnav import ExternalNav
    from web_hmi.pixhawk_telemetry import PixhawkTelemetry

    now = 10.0
    reader = PixhawkTelemetry(clock=lambda: now)
    reader.state = 'READING'
    encoder = mav.MAVLink(None, 255, 190)
    diagnostics = Diagnostics(reader, encoder, ch8_readback=True)
    reader.command_observer = diagnostics.observe
    stop = Mock(storage_fault=False, committed_latch=True)
    stop.core.snapshot.return_value = SimpleNamespace(stop_latch=True)
    stop.bench.disarm_pending.return_value = False
    inhibit = InhibitLatch(marker)
    marker.write_bytes(b'test inhibit\n')
    marker_before = marker.stat()
    output = []
    forbidden_tx = Mock(side_effect=AssertionError('ExternalNav transmitted'))
    nav = ExternalNav(reader, tx=False, write=forbidden_tx, alignment_check=lambda: False)
    disarm = Mock()
    disarm._heartbeat.side_effect = lambda stamp: (
        stamp, reader.messages['HEARTBEAT'][1], reader.source, reader.heartbeat_serial, 0)

    def write(_fd, data):
        output.extend(mav.MAVLink(None).parse_buffer(data))
        return len(data)

    brake = WebManualBrakeLink(
        reader, disarm, stop, encoder, inhibited=inhibit.blocked,
        parameters=lambda: diagnostics.params, write=write)
    reader.owner_lost = brake.owner_lost
    bridge = OwnerProductionStop(reader, stop.bench, marker.with_suffix('.sqlite'))
    bridge.brake = brake

    hmi = load_hmi_bridge(package / 'candidate/frontend/auth/web_hmi/telemetry_bridge.py')

    def hmi_status(*, fresh):
        routes = {
            'production-stop': dict(web_brake=bridge._web_brake_status(now),
                                    stop_latch=stop.core.snapshot().stop_latch),
            'state': (dict(heartbeat_age_s=0.1, pixhawk_mode=4, pixhawk_disarmed=True)
                      if fresh else dict(heartbeat_reason='HEARTBEAT_UNAVAILABLE')),
            'owner-diagnostics': dict(brake_pwm=dict(
                servo_age_s=0.1, servo_state='FRESH' if fresh else 'UNKNOWN',
                servo5_raw_us=999, servo6_raw_us=999)),
        }

        def mock_get(url, timeout):
            return BytesIO(json.dumps(routes[url.rsplit('/', 1)[-1]]).encode())

        with patch.object(hmi, 'build_opener', return_value=SimpleNamespace(open=mock_get)), \
                patch.object(hmi, 'enrich_web_brake', None):
            return hmi.TelemetryBridge.brakes(None)

    def packet(kind, system=1, **fields):
        reader.ingest(SimpleNamespace(
            get_type=lambda: kind, get_srcSystem=lambda: system, get_srcComponent=lambda: 1,
            **fields))

    params = {
        'UGVB_SERVICE': {'value': 3}, 'UGVB_APPLY_ONLY': {'value': 0},
        'UGVB_CH_APPLY': {'value': 999}, 'UGVB_CH_RELEASE': {'value': 2000},
        'RC_OPTIONS': {'value': 34},
    }
    packet('HEARTBEAT', autopilot=3, base_mode=0, custom_mode=4)
    packet('RC_CHANNELS', time_boot_ms=100_000, chancount=0, rssi=255)
    packet('ATTITUDE')
    diagnostics.params.update(params)
    brake.observe_front('RELEASED', now)
    brake.tick(None)
    before = hmi_status(fresh=True)
    assert brake.accept_web_release('prior-permit', 7)
    brake.tick(None)
    assert brake.arbiter_state(now)['brake'] == 'RELEASE'
    previous_epoch = reader.heartbeat_safety_serial

    packet('RC_CHANNELS', system=2, time_boot_ms=10, chancount=0, rssi=255)
    assert reader.heartbeat_safety_serial == previous_epoch
    assert brake.permit_id == 'prior-permit'
    now += 0.1
    packet('RC_CHANNELS', time_boot_ms=50, chancount=0, rssi=255)
    assert reader.heartbeat_safety_serial == previous_epoch + 1
    assert reader.messages == {}
    assert diagnostics.params == {}
    assert diagnostics.rc['time_boot_ms'] == 50
    assert brake.permit_id is None and brake.ready_epoch is None
    assert brake.web_keep_at is None and brake.last_sent is None
    assert not brake.keep_web_release('prior-permit', 7, now)
    assert not brake.accept_web_release('cached-request', 7)
    after = hmi_status(fresh=False)
    assert after['control_session'] != before['control_session']
    assert brake.arbiter_state(now, stop=True)['brake'] == 'APPLY'
    assert not brake.traction_ready()
    assert nav.snapshot()['tx_enabled'] is False
    assert nav.sent == 0
    forbidden_tx.assert_not_called()
    assert stop.core.snapshot().stop_latch is True
    assert inhibit.blocked()
    assert marker.stat() == marker_before
    assert marker.read_bytes() == b'test inhibit\n'

    # Fresh post-reboot data can restore APPLY readiness only.
    packet('HEARTBEAT', autopilot=3, base_mode=0, custom_mode=4)
    diagnostics.params.update(params)
    brake.observe_front('RELEASED', now)
    output.clear()
    brake.tick(None)
    assert {msg.get_type() for msg in output} == {'NAMED_VALUE_INT'}
    assert all(msg.value == brake.HOLD for msg in output)
    assert output and brake.last_state == brake.HOLD
    assert brake.arbiter_state(now)['brake'] == 'APPLY'
    assert brake.arbiter_state(now)['traction'] == 0
    assert brake.permit_id is None
    assert not brake.keep_web_release('prior-permit', 7, now)
    recovered = hmi_status(fresh=True)
    subprocess.run([
        'node', str(ROOT / 'DAY 33/test_hmi_reboot.cjs'),
        str(package / 'candidate/frontend/auth/web_hmi/static/brakes.js')
    ], input=json.dumps([before, after, recovered]), text=True, check=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        package = root / 'bundle'
        bundle.stage(package)
        exercise(package, root / 'inhibit')
    print('Stage B FC reboot invalidation verified on staged code')
