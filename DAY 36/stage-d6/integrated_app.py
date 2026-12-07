"""Mount the mission section on the existing HMI factory.

The candidate is the in-repo WEB HMI `create_app` plus the mission routes.
`authorize()` still owns the session, the role, CSRF, Origin, and
Sec-Fetch-Site. This module does not open a second server.
"""
from __future__ import annotations

import sys
import types
from pathlib import Path

from flask import Response
from jinja2 import ChoiceLoader, FileSystemLoader

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HMI_DIR = ROOT / 'deploy_snapshot_20261116' / 'hmi' / 'web_hmi'
HMI_APP = HMI_DIR / 'app.py'
CANDIDATE_TEMPLATES = ROOT / 'DAY 36' / 'stage-d4' / 'candidate' / 'templates'
CANDIDATE_STATIC = ROOT / 'DAY 36' / 'stage-d4' / 'candidate' / 'static'
PRODUCTION_APP_PATH = '/opt/ugv-disarm/package/auth/web_hmi/app.py'
PRODUCTION_APP_SHA256 = '7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b'

# Existing closed vocabulary. status.view is read-only. demo.control is the
# operator command permission and is not held by the observer role.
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


def _posix_import_shims():
    """Let the existing HMI modules import on Windows. Pi keeps real fcntl."""
    if sys.platform != 'win32':
        return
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


def install_mission_assets(app):
    """Serve the mission page from the candidate templates without a new app."""
    current = app.jinja_loader
    app.__dict__['jinja_loader'] = ChoiceLoader([
        FileSystemLoader(str(CANDIDATE_TEMPLATES)),
        current,
    ])
    original = app.view_functions.get('static')

    def static(filename):
        path = CANDIDATE_STATIC / filename
        if path.is_file() and path.resolve().parent == CANDIDATE_STATIC.resolve():
            return Response(path.read_bytes(), mimetype='text/javascript')
        return original(filename)

    if original is not None:
        app.view_functions['static'] = static


def _candidate_source():
    source = HMI_APP.read_text(encoding='utf-8')
    replacements = (
        (
            'def create_app(simulator=None, telemetry=None, *, config=None, auth_store=None):',
            'def create_app(simulator=None, telemetry=None, *, config=None, auth_store=None, mission_desk=None):',
        ),
        (
            '    if os.geteuid() == 0:',
            '    if getattr(os, "geteuid", lambda: 1)() == 0:',
        ),
        (
            '    app = Flask(__name__)',
            '    app = Flask(__name__, template_folder=PRODUCTION_TEMPLATES, static_folder=PRODUCTION_STATIC)',
        ),
        (
            "        'update_role': 'roles.manage',\n    }",
            "        'update_role': 'roles.manage',\n        **MISSION_PERMISSIONS,\n    }",
        ),
        (
            '    return app\n',
            '    app.extensions["route_permissions"] = route_permissions\n'
            '    if mission_desk is not None:\n'
            '        register_mission(app, mission_desk)\n'
            '        install_mission_assets(app)\n'
            '    return app\n',
        ),
    )
    for old, new in replacements:
        if old not in source:
            raise RuntimeError('HMI factory no longer matches the mission mount')
        source = source.replace(old, new, 1)
    return source


def load_factory():
    _posix_import_shims()
    if str(HMI_DIR) not in sys.path:
        sys.path.insert(0, str(HMI_DIR))
    if str(ROOT / 'DAY 36' / 'stage-d4') not in sys.path:
        sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-d4'))
    from hmi_mission import register as register_mission
    namespace = {
        '__name__': 'ugv_hmi_candidate',
        '__file__': str(HMI_APP),
        'MISSION_PERMISSIONS': MISSION_PERMISSIONS,
        'PRODUCTION_TEMPLATES': str(HMI_DIR / 'templates'),
        'PRODUCTION_STATIC': str(HMI_DIR / 'static'),
        'register_mission': register_mission,
        'install_mission_assets': install_mission_assets,
    }
    exec(compile(_candidate_source(), str(HMI_APP), 'exec'), namespace)
    return namespace['create_app']


def create_integrated_app(runtime, auth_store, config):
    """One factory, one runtime, one MissionBackend."""
    if str(ROOT / 'DAY 36' / 'stage-d4') not in sys.path:
        sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-d4'))
    from hmi_mission import MissionHmi

    if runtime.desk is not None:
        raise RuntimeError('Owner runtime already has an HMI desk')
    desk = MissionHmi(runtime.mission, runtime.clock)
    runtime.attach(desk)
    create_app = load_factory()
    app = create_app(
        simulator=None,
        telemetry=runtime.telemetry,
        config=config,
        auth_store=auth_store,
        mission_desk=desk,
    )
    app.extensions['owner_runtime'] = runtime
    return app
