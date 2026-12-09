"""D6.3 targeted checks: exact Stage B bytes, mission mount, one Owner runtime."""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import math
import re
import sqlite3
import sys
import types
import unittest
from contextlib import contextmanager
from pathlib import Path

from jinja2 import ChoiceLoader, FileSystemLoader

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CANDIDATE = HERE / 'candidate'
APP_PATH = CANDIDATE / 'web_hmi' / 'app.py'
INDEX_PATH = CANDIDATE / 'web_hmi' / 'templates' / 'index.html'
HOLD_PATH = CANDIDATE / 'owner' / 'stop_latch_test' / 'hold_runner.py'
SECTION_PATH = CANDIDATE / 'web_hmi' / 'templates' / 'mission_section.html'
HMI_DIR = ROOT / 'deploy_snapshot_20261116' / 'hmi' / 'web_hmi'

APP_PIN = '7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b'
INDEX_STAGED = '84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da'
HOLD_STAGED = 'ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488'
ORIGIN = 'http://127.0.0.1'
CONFIG = {'PUBLIC_ORIGIN': ORIGIN, 'COOKIE_SECURE': False}
READ = ('status.view', 'telemetry.view', 'audit.view', 'statistics.view')
OPERATOR = (*READ, 'demo.control')
MISSION_PERMISSIONS = {
    'mission_status': 'status.view',
    'mission_prepare': 'demo.control',
    'mission_confirm': 'demo.control',
    'mission_start': 'demo.control',
    'mission_cancel': 'demo.control',
    'mission_stop': 'demo.control',
    'mission_observation': 'demo.control',
    'mission_scenario': 'demo.control',
}

APP_SIGNATURE = (
    'def create_app(simulator=None, telemetry=None, *, config=None, auth_store=None, '
    'disarm_client=None, mission_desk=None):'
)
APP_SIGNATURE_BASE = (
    'def create_app(simulator=None, telemetry=None, *, config=None, auth_store=None, disarm_client=None):'
)
APP_PERMS = """        'pixhawk_disarm': 'pixhawk.disarm', 'pixhawk_disarm_status': 'pixhawk.disarm',
        'mission_status': 'status.view', 'mission_prepare': 'demo.control',
        'mission_confirm': 'demo.control', 'mission_start': 'demo.control',
        'mission_cancel': 'demo.control', 'mission_stop': 'demo.control',
        'mission_observation': 'demo.control', 'mission_scenario': 'demo.control',
    }"""
APP_PERMS_BASE = """        'pixhawk_disarm': 'pixhawk.disarm', 'pixhawk_disarm_status': 'pixhawk.disarm',
    }"""
APP_BIND = '''def _published_runtime():
    """Return the Owner runtime already attached in this process, if it is open."""
    import sys
    directories = [parent / 'DAY 37' / 'stage-d63' for parent in Path(__file__).resolve().parents]
    directories.append(Path('/var/lib/ugv-day30-4e59f5a/payload/DAY 37/stage-d63'))
    for directory in directories:
        if not (directory / 'mission_owner_hook.py').is_file():
            continue
        if str(directory) not in sys.path:
            sys.path.insert(0, str(directory))
        import mission_owner_hook
        runtime = getattr(mission_owner_hook, 'existing_runtime', None)
        if runtime is not None and not getattr(runtime, 'closed', False):
            return runtime
    return None


def _bind_existing_mission(mission_desk):
    """Attach the existing MissionBackend. Do not construct an Owner or a second one."""
    runtime = _published_runtime()
    if runtime is None:
        return mission_desk
    if mission_desk is not None and getattr(mission_desk, 'mission', None) is not runtime.mission:
        raise RuntimeError('Refusing a second MissionBackend')
    if runtime.desk is not None:
        if mission_desk is not None and mission_desk is not runtime.desk:
            raise RuntimeError('Owner runtime already has a mission desk')
        runtime.desk.runtime = runtime
        return runtime.desk
    if mission_desk is not None:
        mission_desk.runtime = runtime
        runtime.attach(mission_desk)
        return mission_desk
    import sys
    for parent in Path(__file__).resolve().parents:
        mission_dir = parent / 'DAY 36' / 'stage-d4'
        if (mission_dir / 'hmi_mission.py').is_file():
            if str(mission_dir) not in sys.path:
                sys.path.insert(0, str(mission_dir))
            break
    from hmi_mission import MissionHmi
    clock = runtime.clock if runtime.clock is not None else time.monotonic
    desk = MissionHmi(runtime.mission, clock)
    desk.runtime = runtime
    runtime.attach(desk)
    return desk


'''
APP_MOUNT = """    app.extensions['route_permissions'] = route_permissions
    mission_desk = _bind_existing_mission(mission_desk)
    if mission_desk is not None:
        import sys
        for parent in Path(__file__).resolve().parents:
            mission_dir = parent / 'DAY 36' / 'stage-d4'
            if (mission_dir / 'hmi_mission.py').is_file():
                if str(mission_dir) not in sys.path:
                    sys.path.insert(0, str(mission_dir))
                break
        from hmi_mission import register as register_mission
        register_mission(app, mission_desk)
        app.extensions['owner_runtime'] = getattr(mission_desk, 'runtime', None)
    return app
"""

INDEX_SCRIPT = (
    '<script src="/static/app.js?v=telemetry-no-freshness-20261116" defer></script>'
    '<script src="/static/mission_hmi.js?v=day37-d63" defer></script></head>'
)
INDEX_SCRIPT_BASE = (
    '<script src="/static/app.js?v=telemetry-no-freshness-20261116" defer></script></head>'
)
INDEX_INCLUDE = "</section></section>\n{% include 'mission_section.html' %}\n{% if not can('demo.control') %}"
INDEX_INCLUDE_BASE = "</section></section>\n{% if not can('demo.control') %}"
INDEX_DISPLAY = '<span id="voltage-age"></span></p></div>'
INDEX_DISPLAY_BASE = '<span id="voltage-age"></span></p><p>Yaw: <b id="yaw">UNKNOWN</b></p></div>'

HOLD_INIT = '    production = None\n    mission_runtime = None\n    mode_change = None\n'
HOLD_INIT_BASE = '    production = None\n    mode_change = None\n'
HOLD_BIND = '''        from pathlib import Path as _MissionPath
        import sys as _mission_sys
        for _parent in _MissionPath(__file__).resolve().parents:
            _hook = _parent / 'DAY 37' / 'stage-d63' / 'mission_owner_hook.py'
            if _hook.is_file():
                if str(_hook.parent) not in _mission_sys.path:
                    _mission_sys.path.insert(0, str(_hook.parent))
                break
        from mission_owner_hook import attach_existing_owner_runtime
        mission_runtime = attach_existing_owner_runtime(production, reader, nav, diagnostics)

        def owner_tick(fd):
'''
HOLD_BIND_BASE = '        def owner_tick(fd):\n'
HOLD_CYCLE = '''            if admission_tick is not None and not bench.disarm_pending():
                admission_tick()
            if mission_runtime is not None:
                mission_runtime.cycle(reader.clock())

            if owner_heartbeat is not None:
'''
HOLD_CYCLE_BASE = '''            if admission_tick is not None and not bench.disarm_pending():
                admission_tick()

            if owner_heartbeat is not None:
'''
HOLD_CLOSE = (
    '    if mission_runtime is not None:\n'
    '        atexit.register(mission_runtime.close)\n'
    '    atexit.register(reader.close)\n'
)
HOLD_CLOSE_BASE = '    atexit.register(reader.close)\n'


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _restore_app(text: str) -> str:
    for old, new in (
        (APP_SIGNATURE, APP_SIGNATURE_BASE),
        (APP_PERMS, APP_PERMS_BASE),
        (APP_MOUNT, '    return app\n'),
        (APP_BIND, ''),
    ):
        if text.count(old) != 1:
            raise AssertionError('app.py insertion is not unique')
        text = text.replace(old, new, 1)
    return text


def _restore_index(text: str) -> str:
    for old, new in (
        (INDEX_SCRIPT, INDEX_SCRIPT_BASE),
        (INDEX_INCLUDE, INDEX_INCLUDE_BASE),
        (INDEX_DISPLAY, INDEX_DISPLAY_BASE),
    ):
        if text.count(old) != 1:
            raise AssertionError('index.html insertion is not unique')
        text = text.replace(old, new, 1)
    return text


def _restore_hold(text: str) -> str:
    for old, new in (
        (HOLD_INIT, HOLD_INIT_BASE),
        (HOLD_BIND, HOLD_BIND_BASE),
        (HOLD_CYCLE, HOLD_CYCLE_BASE),
        (HOLD_CLOSE, HOLD_CLOSE_BASE),
    ):
        if text.count(old) != 1:
            raise AssertionError('hold_runner.py insertion is not unique')
        text = text.replace(old, new, 1)
    return text


def _shims():
    if not hasattr(os_module(), 'geteuid'):
        os_module().geteuid = lambda: 1000
        os_module().getuid = lambda: 1000
    try:
        from zoneinfo import ZoneInfo
        ZoneInfo('Europe/Kyiv')
    except Exception:
        zoneinfo = types.ModuleType('zoneinfo')

        class ZoneInfo:  # noqa: N801
            def __init__(self, key):
                self.key = key

        zoneinfo.ZoneInfo = ZoneInfo
        sys.modules['zoneinfo'] = zoneinfo
    if 'fcntl' not in sys.modules:
        try:
            import fcntl  # noqa: F401
        except ModuleNotFoundError:
            module = types.ModuleType('fcntl')
            module.LOCK_EX = 2
            module.LOCK_NB = 4
            module.LOCK_UN = 8
            module.flock = lambda *_args, **_kwargs: None
            module.ioctl = lambda *_args, **_kwargs: None
            sys.modules['fcntl'] = module
    if 'termios' not in sys.modules:
        try:
            import termios  # noqa: F401
        except ModuleNotFoundError:
            sys.modules['termios'] = types.ModuleType('termios')
    package = types.ModuleType('disarm_control')
    ipc = types.ModuleType('disarm_control.ipc')

    class OwnerClient:
        def __init__(self, *_args, **_kwargs):
            return None

        def call(self, *_args, **_kwargs):
            raise OSError('isolated')

    class SocketPolicy:
        def __init__(self, *_args, **_kwargs):
            return None

    ipc.OwnerClient = OwnerClient
    ipc.SocketPolicy = SocketPolicy
    ipc.brake_reply_valid = lambda *_args, **_kwargs: False
    engine = types.ModuleType('disarm_control.engine')
    engine.UUID = re.compile(r'^[0-9a-fA-F-]{36}$')
    engine.finite = math.isfinite
    sys.modules['disarm_control'] = package
    sys.modules['disarm_control.ipc'] = ipc
    sys.modules['disarm_control.engine'] = engine


def os_module():
    import os
    return os


def _load_app():
    _shims()
    for path in (
        HMI_DIR,
        ROOT / 'DAY 36' / 'stage-d4',
        ROOT / 'DAY 36' / 'stage-d3',
        ROOT / 'DAY 36' / 'stage-c1',
        ROOT / 'DAY 36' / 'stage-d6',
        HERE,
    ):
        entry = str(path)
        if entry not in sys.path:
            sys.path.insert(0, entry)
    spec = importlib.util.spec_from_file_location('ugv_day37_candidate_app', APP_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.create_app


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class MemoryAuth:
    def __init__(self):
        self.db = sqlite3.connect(':memory:')
        self.db.row_factory = sqlite3.Row
        self.db.execute(
            'CREATE TABLE users(id INTEGER PRIMARY KEY, username TEXT NOT NULL, '
            'password_hash TEXT NOT NULL, role TEXT NOT NULL, active INTEGER NOT NULL, '
            'created REAL NOT NULL, deleted INTEGER NOT NULL DEFAULT 0)'
        )
        self.sessions = {}
        self.db_path = ':memory:'

    def clock(self):
        return 1000.0

    @contextmanager
    def transaction(self):
        yield self.db

    @contextmanager
    def access_lock(self):
        yield

    def session(self, token):
        row = self.sessions.get(token)
        return dict(row) if row else None

    def audit(self, *_args, **_kwargs):
        return 1

    def touch(self, _token):
        return None

    def add(self, token, **session):
        self.sessions[token] = session


class ExactBaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(HMI_DIR))
        sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-d3'))
        sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-c1'))
        sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-d6'))
        sys.path.insert(0, str(HERE))
        from access_control import PERMISSIONS
        from mission_backend import MissionState, MockBrakeSink, MockMotionSink
        from mission_owner_hook import attach_existing_owner_runtime
        from test_owner_mission import Diagnostics, Optical, Owner, Telemetry, frd

        cls.PERMISSIONS = PERMISSIONS
        cls.MissionState = MissionState
        cls.MockBrakeSink = MockBrakeSink
        cls.MockMotionSink = MockMotionSink
        cls.attach = staticmethod(attach_existing_owner_runtime)
        cls.Diagnostics = Diagnostics
        cls.Optical = Optical
        cls.Owner = Owner
        cls.Telemetry = Telemetry
        cls.frd = staticmethod(frd)
        cls.create_app = staticmethod(_load_app())

    def setUp(self):
        import mission_owner_hook
        mission_owner_hook.existing_runtime = None
        self.owner = self.Owner()
        self.telemetry = self.Telemetry()
        self.optical = self.Optical()
        self.clock = Clock()
        self.runtime = self.attach(
            self.owner, self.telemetry, self.optical, self.Diagnostics(), self.clock,
        )
        self.auth = MemoryAuth()
        self.auth.add(
            'operator-token', user_id=2, username='operator', role='operator', rank=200,
            permissions=list(OPERATOR), csrf='operator-csrf',
        )
        self.auth.add(
            'observer-token', user_id=3, username='observer', role='observer', rank=100,
            permissions=list(READ), csrf='observer-csrf',
        )
        self.runtime.desk = None
        from hmi_mission import MissionHmi
        desk = MissionHmi(self.runtime.mission, self.clock)
        desk.runtime = self.runtime
        self.runtime.attach(desk)
        self.app = self.create_app(
            simulator=None,
            telemetry=self.telemetry,
            config=CONFIG,
            auth_store=self.auth,
            disarm_client=object(),
            mission_desk=desk,
        )
        self.app.jinja_loader = ChoiceLoader([
            self.app.jinja_loader,
            FileSystemLoader(str(HMI_DIR / 'templates')),
        ])
        self.client = self.app.test_client()
        self.client.environ_base['HTTP_HOST'] = '127.0.0.1'
        self.client.environ_base['SERVER_NAME'] = '127.0.0.1'

    def test_stage_b_bytes_restore(self):
        app = APP_PATH.read_text(encoding='utf-8')
        index = INDEX_PATH.read_text(encoding='utf-8')
        hold = HOLD_PATH.read_text(encoding='utf-8')
        self.assertEqual(_sha(_restore_app(app)), APP_PIN)
        self.assertEqual(_sha(_restore_index(index)), INDEX_STAGED)
        self.assertEqual(_sha(_restore_hold(hold)), HOLD_STAGED)
        ast.parse(hold)
        tick = next(node for node in ast.walk(ast.parse(hold)) if isinstance(node, ast.FunctionDef) and node.name == 'owner_tick')
        calls = [
            node.func.attr for node in ast.walk(tick)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        ]
        self.assertIn('cycle', calls)
        self.assertNotIn('start', calls)
        self.assertNotIn('prepare', calls)

    def test_routes_csrf_and_existing_controls(self):
        permissions = self.app.extensions['route_permissions']
        self.assertEqual({key: permissions[key] for key in MISSION_PERMISSIONS}, MISSION_PERMISSIONS)
        self.assertEqual(permissions['pixhawk_brakes'], 'pixhawk.brakes')
        self.assertEqual(permissions['brake_status'], 'status.view')
        self.assertTrue(set(MISSION_PERMISSIONS.values()) <= set(self.PERMISSIONS))
        self.assertNotIn('*', permissions.values())
        rules = {rule.rule for rule in self.app.url_map.iter_rules()}
        for path in (
            '/api/mission/status', '/api/mission/prepare', '/api/mission/confirm',
            '/api/mission/start', '/api/mission/cancel', '/api/mission/stop',
            '/api/mission/observation', '/api/mission/scenario',
            '/api/pixhawk/brakes/status', '/api/pixhawk/brakes/<action>',
        ):
            self.assertIn(path, rules)
        names = [func.__name__ for func in self.app.before_request_funcs[None]]
        self.assertLess(names.index('authorize'), names.index('mission_guard'))
        self.assertIs(self.app.extensions['owner_runtime'], self.runtime)
        self.assertIs(self.owner.mission_backend, self.runtime.mission.backend)
        self.assertEqual(self.runtime.mission.backend.state, self.MissionState.INACTIVE)
        self.assertEqual(self.runtime.cycles, 0)

        self.assertEqual(self._open('/api/mission/status').status_code, 401)
        self._cookie('observer-token')
        self.assertEqual(self._get().status_code, 200)
        denied = self._post('/api/mission/prepare', csrf='observer-csrf')
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.get_json()['error'], 'Недостатньо прав.')
        self._cookie('operator-token')
        self.assertEqual(self._post('/api/mission/prepare', csrf='').status_code, 403)
        crossed = self._post('/api/mission/prepare', headers={'Sec-Fetch-Site': 'cross-site'})
        self.assertEqual(crossed.status_code, 403)
        foreign = self._post('/api/mission/prepare', headers={'Origin': 'https://192.168.110.59'})
        self.assertEqual(foreign.status_code, 403)
        self.assertEqual(self.runtime.mission.backend.state, self.MissionState.INACTIVE)

    def test_index_keeps_brakes_stop_and_hides_mission_pose(self):
        self._cookie('operator-token')
        page = self._open('/', headers={'Origin': ORIGIN, 'Sec-Fetch-Site': 'same-origin'})
        self.assertEqual(page.status_code, 200)
        html = page.get_data(as_text=True)
        self.assertIn('Автономне завдання', html)
        self.assertIn('/static/mission_hmi.js?v=day37-d63', html)
        self.assertIn('brakes.js?v=day31-454ce5964ebf', html)
        self.assertIn('id="brake-panel"', html)
        self.assertIn('id="brake-apply"', INDEX_PATH.read_text(encoding='utf-8'))
        self.assertIn('id="stop"', html)
        self.assertIn('id="connection"', html)
        self.assertIn('id="voltage"', html)
        self.assertIn('csrf-token', html)
        self.assertNotIn('id="yaw"', html)
        self.assertNotIn('Yaw:', html)
        self.assertNotIn('id="x"', html)
        self.assertNotIn('id="y"', html)
        section = SECTION_PATH.read_text(encoding='utf-8').lower()
        for word in ('yaw', 'duty', 'aruco', 'mavlink', 'ekf'):
            self.assertNotIn(word, section)
        script = self._open('/static/mission_hmi.js')
        self.assertEqual(script.status_code, 200)

    def test_prepare_stop_and_no_resume_after_reconnect(self):
        self._cookie('operator-token')
        prepared = self._post('/api/mission/prepare')
        self.assertEqual(prepared.status_code, 200)
        self.assertFalse(prepared.get_json()['real_launch'])
        self.assertIn('BLOCKED', prepared.get_json()['scenario_b'])
        self._post('/api/mission/cancel')
        self._post('/api/mission/prepare')
        token = self._post('/api/mission/confirm').get_json()['confirm_token']
        blocked = self._post('/api/mission/start', {'confirm_token': token, 'arm': True, 'yaw': 1})
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(self.runtime.mission.backend.state, self.MissionState.PREPARED)
        started = self._post('/api/mission/start', {'confirm_token': token})
        self.assertEqual(started.status_code, 200)
        stopped = self._post('/api/mission/stop')
        self.assertEqual(stopped.status_code, 200)
        self.assertTrue(self.owner.stop_latch)
        self.assertEqual(stopped.get_json()['brake_physical'], 'Фізичний стан гальм: UNKNOWN')
        self.assertEqual(self.runtime.mission.backend.arm_calls, 0)
        self.assertEqual(self.runtime.mission.backend.release_calls, 0)
        self.assertEqual(self.runtime.mission.backend.reset_calls, 0)
        self.owner.stop_latch = False
        self._post('/api/mission/prepare')
        token = self._post('/api/mission/confirm').get_json()['confirm_token']
        before = self.runtime.generation
        self.runtime.lose_ipc()
        self.assertGreater(self.runtime.generation, before)
        self.assertEqual(self.telemetry.state, 'LOST')
        self.runtime.reconnect()
        resumed = self._post('/api/mission/start', {'confirm_token': token})
        self.assertEqual(resumed.status_code, 409)
        self.assertFalse(self._get().get_json()['auto_resume'])
        self.assertNotEqual(self.runtime.mission.backend.state, self.MissionState.RUNNING)

    def test_one_owner_existing_pipeline_and_shutdown(self):
        self.assertIsNone(self.attach(None, self.telemetry, self.optical))
        self.assertIsNone(self.attach(self.Owner(), self.telemetry, None))
        with self.assertRaises(Exception):
            self.attach(self.owner, self.Telemetry(), self.Optical())
        self.assertIs(type(self.runtime.mission.backend.sink), self.MockMotionSink)
        self.assertIs(type(self.runtime.mission.backend.brakes), self.MockBrakeSink)
        self.assertFalse(self.runtime.mission.real_output_enabled)
        self.assertEqual(self.telemetry.started, 0)
        self.assertEqual(self.optical.calls, [])
        self.assertFalse(self.optical.tx)
        self.owner._inhibit = True
        blocked = self.runtime.cycle(self.clock())
        self.assertFalse(blocked['real_output_enabled'])
        self.assertEqual(blocked['production_velocity'], 'UNCONFIRMED')
        self.assertFalse(self.owner.movement_allowed)
        self.runtime.close()
        self.assertTrue(self.owner.stop_latch)
        with self.assertRaises(RuntimeError):
            self.runtime.cycle(90.0)
        self.assertFalse(self.runtime.mission.backend.admission_valid)
        for path in (HERE / 'mission_owner_hook.py', APP_PATH):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            imported = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.extend(alias.name.split('.')[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.append(node.module.split('.')[0])
            for banned in ('serial', 'pymavlink', 'mavutil', 'cv2', 'RPi', 'gpio'):
                self.assertNotIn(banned, imported)

    def _cookie(self, token):
        self.client.set_cookie('ugv_session', token, domain='127.0.0.1')

    def _open(self, path, **kwargs):
        kwargs.setdefault('base_url', ORIGIN)
        return self.client.get(path, **kwargs)

    def _post(self, path, body=None, csrf='operator-csrf', headers=None):
        sent = {'Origin': ORIGIN, 'Sec-Fetch-Site': 'same-origin', 'X-CSRF-Token': csrf}
        if headers:
            sent.update(headers)
        return self.client.post(path, json=body or {}, headers=sent, base_url=ORIGIN)

    def _get(self):
        return self._open('/api/mission/status', headers={'Origin': ORIGIN, 'Sec-Fetch-Site': 'same-origin'})


if __name__ == '__main__':
    unittest.main()
