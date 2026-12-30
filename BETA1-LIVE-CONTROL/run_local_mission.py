"""In-process 0 -> 2 -> 0 m exercise. No socket, serial, or Owner adapter."""
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] /
                       "DAY 34/patches/linear-motion"))
from linear_controller import LinearMotionController, PoseSample


def step(controller, coordinate, speed, *, fresh=True):
    if (not fresh or type(speed) not in (int, float) or not math.isfinite(speed)
            or type(coordinate) not in (int, float) or not math.isfinite(coordinate)):
        controller.stop()
        return None
    if controller.index < len(controller.waypoints):
        target = controller.waypoints[controller.index]
        if abs(target - coordinate) <= controller.arrival_tol_m and speed != 0:
            return None
    return controller.tick(PoseSample(s_m=coordinate, speed_m_s=speed, yaw_rad=0))


def run():
    ctl = LinearMotionController()
    ctl.set_waypoints([0, 2, 0])
    ctl.start()
    s = velocity = 0.0
    events = []
    for _ in range(5000):
        cmd = step(ctl, s, velocity)
        if cmd is None:
            velocity = 0.0  # Measured by the next step of this mock plant only.
            continue
        if not events or events[-1]["direction"] != cmd.direction.value:
            events.append(dict(direction=cmd.direction.value, at_m=round(s, 4),
                               measured_speed_mps=velocity, target_m=cmd.target_s_m))
        if cmd.goal_reached:
            return dict(simulation_only=True, physical_execution=None, route_m=[0, 2, 0],
                        completed=True, final_m=round(s, 4), events=events)
        target = cmd.target_s_m
        velocity = 20 * cmd.duty
        delta = velocity * .1
        if target is not None and abs(delta) >= abs(target - s):
            s = target
        else:
            s += delta
    raise RuntimeError("local mission did not complete")


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
