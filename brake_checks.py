"""Offline brake matrix. Production classes, deterministic clock, no sockets."""
import json
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
SIM = ROOT / "BETA1-SIMULATOR"
sys.path[:0] = [str(SIM), str(ROOT / "deploy_snapshot_20261116/hmi/web_hmi")]
from beta1.controller import Controller, Rejected
from beta1_simulator.owner_client import OwnerClient
from beta1_simulator.plant import Plant

PROFILE = json.loads((SIM / "profile_corridor_25m.json").read_text())
A, R = "APPLY", "RELEASE"
rows = []


class Rig:
    def __init__(self):
        self.t = 100000
        self.backend()
        self.owner()
        self.step()

    def backend(self):
        self.c = Controller(PROFILE, lambda *args: None, lambda: self.t)

    def owner(self):
        self.p = Plant(PROFILE, lambda: self.t)
        self.o = OwnerClient(self.p, backend="offline", token="")
        self.o._get = lambda path: self.c.request()
        self.o._post = lambda path, frame: self.c.receive(frame)

    def step(self, count=1):
        for _ in range(count):
            self.t += 50
            self.c.guard()
            with patch("time.time", return_value=self.t/1000):
                self.o.step()

    def send(self, action):
        req = self.c.command(action, "operator")
        for _ in range(50):
            self.step()
            if self.c.pending is None:
                assert self.c.ack["id"] == req["id"] and self.c.ack["ok"], self.c.ack
                return
        raise AssertionError(action)

    def deny(self, action):
        try:
            self.c.command(action, "operator")
        except Rejected:
            return
        raise AssertionError(action)

    def drive(self, reverse=False):
        self.p.position_m = 5 if reverse else 0
        self.send("ARM")
        self.c.select(dict(type="GO_TO_DISTANCE", m=0 if reverse else 2.5,
                           name="test", map_id=PROFILE["map_id"]))
        self.send("START")

    def row(self, initial, event, expected=A, armed=False, traction=False, service=False):
        frame, req = self.p.frame_flags(), self.c.request()
        pwm = 999 if expected == A else 2000
        actual = (req["brake"], self.p.brake, frame["pwm_l_us"], frame["pwm_r_us"],
                  self.p.armed, req["traction_allowed"], not self.p._traction_blocked(),
                  self.p.service, self.c.service)
        assert actual == (expected, expected, pwm, pwm, armed, traction, traction,
                          service, service), (event, actual, self.c.ack)
        rows.append([initial, event, expected, req["brake"], self.p.brake,
                     f'{frame["pwm_l_us"]}/{frame["pwm_r_us"]}',
                     "ARMED" if self.p.armed else "DISARMED", int(req["traction_allowed"]), "PASS"])


def checks():
    x = Rig()
    x.row("OFF", "BOOT")
    x.send("ARM")
    x.row("IDLE", "ARM", A, True)
    x.send("DISARM")
    x.row("ARMED", "DISARM")
    x.drive()
    x.row("READY", "START", R, True, True)
    x.step(10)
    assert x.p.speed_mps > 0
    x.row("RUNNING", "Рух", R, True, True)
    x.send("PAUSE")
    x.row("RUNNING", "PAUSE", A, True)
    x.send("RESUME")
    x.row("PAUSED", "RESUME", R, True, True)
    x.step(4)
    x.send("CANCEL")
    x.row("RUNNING", "CANCEL", A, True)
    x = Rig()
    x.drive()
    x.step(400)
    assert x.c.phase == "COMPLETE" and x.p.stopped()
    x.row("RUNNING", "COMPLETE", A, True)
    for fault in ("STOP", "vesc_fault", "lost_position", "estop", "inhibit"):
        x = Rig()
        x.drive()
        x.step(8)
        if fault == "STOP":
            x.send("STOP")
        elif fault in x.p.faults:
            x.p.set_fault(fault, True)
        else:
            setattr(x.p, fault, True)
        x.step(15)
        assert x.c.stop and x.p.stopped()
        x.row("RUNNING", fault, A, True)
    for reverse in (False, True):
        x = Rig()
        x.drive(reverse)
        x.step(12)
        assert (x.p.speed_mps < 0) if reverse else (x.p.speed_mps > 0)
        direction = "Назад" if reverse else "Вперед"
        x.p.set_fault("link_loss", True)
        x.step()
        assert x.p.brake == A and x.p.stop_latched and x.c.fresh()
        x.step(20)
        x.row(direction, "Обрив", A, True)
        x.p.set_fault("link_loss", False)
        x.step(20)
        x.deny("RESUME")
        assert x.c.stop and x.p.stopped()
        x.row(direction + " / STOP", "Зв’язок відновлено", A, True)
    x = Rig()
    x.drive()
    x.step(5)
    x.t += 301
    x.p.tick()
    assert not x.p.watchdog_ok and x.p.brake == A and x.c.fresh()
    x.step(10)
    x.row("RUNNING", "Watchdog 301 мс, відновлення", A, True)
    for state in (R, A):
        x = Rig()
        x.send("SERVICE_ON")
        if state == A:
            x.send("APPLY")
        for action in ("ARM", "START", "RESUME"):
            x.deny(action)
        x.row("IDLE" if state == R else "SERVICE RELEASE",
              "SERVICE_ON" if state == R else "APPLY", state, service=True)
        x.p.set_fault("link_loss", True)
        x.step(60)
        assert x.c.state(True)["confirmed_brake"] is None and not x.c.stop
        x.row("SERVICE "+state, "Обрив 3 с", state, service=True)
        x.p.set_fault("link_loss", False)
        x.step(5)
        assert x.c.state(True)["confirmed_brake"] == state and not x.c.stop
        x.row("SERVICE "+state, "Зв’язок відновлено", state, service=True)
    x.send("RELEASE")
    x.row("SERVICE APPLY", "RELEASE", R, service=True)
    x.p.apply_request(dict(x.c.request(), traction_allowed=True, velocity_mps=1))
    x.p.tick(.05)
    assert x.p.stopped() and x.p._traction_blocked()
    x.row("SERVICE RELEASE", "Спроба подати тягу", R, service=True)
    x.send("SERVICE_OFF")
    x.row("SERVICE RELEASE", "SERVICE_OFF")
    for action in ("RELEASE", "APPLY", "SERVICE_OFF", "ARM", "START"):
        x = Rig()
        if action == "START":
            x.send("ARM")
            x.c.select(dict(name="test", type="RETURN_HOME", map_id=PROFILE["map_id"]))
        elif action != "ARM":
            x.send("SERVICE_ON")
            if action == "RELEASE":
                x.send("APPLY")
        x.c.command(action, "operator")
        x.send("STOP")
        x.deny("RELEASE")
        x.step(5)
        assert x.c.stop
        x.row(action+" pending", "STOP", armed=action == "START",
              service=action not in ("ARM", "START"))
    x = Rig()
    x.send("SERVICE_ON")
    x.p.speed_mps = .3
    x.send("STOP")
    assert x.p.stopped()
    x.row("SERVICE, штовхання", "STOP", service=True)
    x = Rig()
    x.send("SERVICE_ON")
    x.owner()
    x.step(5)
    assert x.c.stop
    x.row("SERVICE RELEASE", "Перезапуск Owner")
    x = Rig()
    x.send("SERVICE_ON")
    x.backend()
    x.c.halt("restart")
    x.step(4)
    x.row("SERVICE RELEASE", "Перезапуск Backend")
    x = Rig()
    x.send("SERVICE_ON")
    x.c.command("APPLY", "operator")
    x.deny("RELEASE")
    x.send("STOP")
    x.deny("RELEASE")
    x.row("SERVICE RELEASE", "APPLY + RELEASE + STOP", service=True)
    x = Rig()
    x.drive()
    x.t += 1
    x.c.receive(dict(x.c.frame, ts_ms=x.t, pwm_r_us=1500))
    assert x.c.stop and x.c.state(True)["pwm_us"] == "MISMATCH"
    x.step(5)
    x.row("RUNNING", "PWM MISMATCH → STOP", A, True)
    x = Rig()
    x.send("SERVICE_ON")
    x.send("APPLY")
    x.c.command("RELEASE", "operator")
    x.p.set_fault("link_loss", True)
    x.step(60)
    x.p.set_fault("link_loss", False)
    x.step(3)
    assert not x.c.pending and not x.c.ack["ok"]
    x.row("SERVICE APPLY", "Обрив до RELEASE, відновлення", service=True)
    x = Rig()
    x.send("SERVICE_ON")
    x.send("APPLY")
    x.c.command("RELEASE", "operator")
    post = x.o._post
    def fail(*args):
        raise TimeoutError
    x.o._post = fail
    x.step()
    assert x.p.brake == A
    x.o._post = post
    x.step(60)
    x.row("SERVICE APPLY", "Втрачено ACK RELEASE", service=True)
    x = Rig()
    x.send("SERVICE_ON")
    x.p.set_fault("link_loss", True)
    x.step(20)
    x.p.set_fault("stop", True)
    assert x.p.brake == A
    x.p.set_fault("link_loss", False)
    x.step(5)
    assert x.c.stop
    x.row("SERVICE RELEASE", "Локальний STOP без зв’язку", service=True)
    x = Rig()
    x.t += 1
    x.c.receive(dict(x.p.frame_flags(), ts_ms=x.t, data={}, pwm_r_us=1500))
    assert x.c.state(True)["pwm_us"] == "MISMATCH"
    x.row("IDLE", "Вхід 999/1500 → MISMATCH")
    x.t += 1
    x.c.receive(dict(x.p.frame_flags(), ts_ms=x.t, data={}, brake=None, pwm_r_us=None))
    assert x.c.state(True)["pwm_us"] is None
    x.deny("SERVICE_ON")
    x.row("IDLE", "Невідомі гальма")
    x.t += 501
    assert x.c.state(True)["armed"] is None and x.c.state(True)["confirmed_brake"] is None
    x.deny("ARM")
    x.row("IDLE", "Кадр 501 мс")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Use Python without -O")
    checks()
    table = ["# Офлайн-перевірка DEMO", "",
             "PWM і ARM у таблиці з моделі. Під час обриву HMI показує невідомий стан.",
             "Тяга — TRACTION_ALLOWED після реакції обох сторін. 1 означає дозвіл.",
             "При MISMATCH змінено лише вхідний кадр. Модель лишилася на 999/999.", "",
             "|Початок|Подія|Очікувано|Backend|Owner|PWM L/R, мкс|ARM|Тяга|Результат|",
             "|---|---|---|---|---|---|---|---|---|"]
    table.extend("|" + "|".join(map(str, row)) + "|" for row in rows)
    (ROOT / "BRAKE-RESULTS.md").write_text("\n".join(table)+"\n", encoding="utf8", newline="\n")
    print(len(rows), "PASS")
