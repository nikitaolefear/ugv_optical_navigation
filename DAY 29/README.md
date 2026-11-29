# DAY 29 — гальма CH8/Lua, ізольований цикл гальм, пакет FIRST-RUN

Стан: незавершена робота (WIP). Не встановлювати в production. Нічого з цього не змінює параметри Pixhawk.

## brake-interlock-wip/

- `b2-service-owner.patch` — опція `--isolated-brake-cycle`: один стаціонарний цикл APPLY→RELEASE через `BenchBrakeLink` лише в HOLD-only профілі під DISARM-inhibit; без навігації та місії; без повноважень traction interlock.
- `brake-command.patch` — діагностика командного стану гальм: SERVO5/6 999/999 = APPLY, 2000/2000 = RELEASE; механічний стан UNCONFIRMED.
- `production_stop/bench_brake_link.py`, `brake_link.py`, `hardwired_interlock.py` (контракт InterlockIO), `test_service_owner.py`.

## lua-ch8-brake-wip/

- `ugv_brake.lua` — арбітраж CH8 + MAVLink `UGVBRAKE03` (HOLD/KEEP/RESET_RELEASE), lease 350 мс, рампа; гілка APPLY-only.
- `test_ugv_brake.lua`, `run_lua_test.py`, `ch8-rearm.patch`.

## cursor-first-run/

Офлайн-пакет першого контрольованого запуску: `first-run.patch`, `test_first_run.py` (39 OK), `INTEGRATION.md`, шаблон `alignment-verified`, `results/`.

## Відкриті блокери

Розділ hold_only / traction_readiness; writer ExternalNav у AUTO; апаратний interlock і зворотний зв’язок гальм.

## Наступне

Гальма через CH8 і WEB; автоматичні гальма в місії; єдиний арбітр команд; InterlockIO під фактичне залізо; SERVO5/6 999/2000 мкс як командний стан; дистанція місії до 50 м; мінімальна складність і вартість.
