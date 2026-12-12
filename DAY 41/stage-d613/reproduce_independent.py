"""Replay the independent DAY39 sequences on one adapter file."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LINEAR = ROOT / 'DAY 39' / 'first-linear'
sys.path.insert(0, str(LINEAR))
sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-c1'))
sys.path.insert(0, str(ROOT / 'DAY 34' / 'patches' / 'linear-motion'))

from test_first_linear import owner, admitted_forward  # noqa: E402
from mission_backend import MissionBackend  # noqa: E402


def load_adapter(path: Path):
    spec = importlib.util.spec_from_file_location('production_motion_under_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.ProductionMotionAdapter


def replay(label, adapter_cls):
    print('ADAPTER', label)
    for event in [dict(direction='REVERSE', stop=True),
                  dict(requested_duty=-0.01, pose_fresh=False),
                  dict(movement_permission=False), dict(operator_admission=False)]:
        adapter = adapter_cls(owner())
        duties = [adapter.step(admitted_forward(**item))['sink_duty'] for item in [{}, event, {}]]
        print('SEQUENCE', event, duties)
    current = owner()
    backend = MissionBackend()
    backend.attach_owner(current)
    backend.controller.set_waypoints([4.0], cyclic=False)
    try:
        adapter = adapter_cls(current)
    except Exception as exc:
        print('WAYPOINT', type(exc).__name__, str(exc), backend.controller.waypoints, backend.sink.duty)
    else:
        view = adapter.step(admitted_forward())
        print('WAYPOINT', adapter.controller.waypoints, view['sink_duty'], view.get('reason'))
    unknown = adapter_cls(owner()).step(admitted_forward(brake_physical='UNKNOWN'))
    print('BRAKE_UNKNOWN', unknown['sink_duty'], unknown.get('reason'), unknown.get('brake_physical'))


def main():
    original = Path(sys.argv[1])
    fixed = Path(sys.argv[2])
    replay('original', load_adapter(original))
    replay('fixed', load_adapter(fixed))


if __name__ == '__main__':
    main()
