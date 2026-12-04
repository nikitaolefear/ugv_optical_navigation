# CURSOR | DAY 32

# INITIAL_MODE=4 (Hold) — аналіз для Rover 4.7.2

**Дата:** 2026-12-02  
**Параметр на живій машині не змінювався.**

## Семантика (ArduPilot Rover 4.7.x)

| Поле | Значення |
|---|---|
| Параметр | `INITIAL_MODE` |
| Допустимі (документація 4.7) | 0 Manual, 1 Acro, 3 Steering, **4 Hold**, 5 Loiter, … 10 Auto, … |
| Момент дії | **Лише на boot** (`set_mode(..., ModeReason::INITIALISED)` у `Rover/system.cpp`) |
| Після boot | Режим може змінити `MODE_CH` / MODE1–6, GCS, failsafe action, aux mode switches |

Джерела: [Rover parameters 4.7](https://ardupilot.org/rover/docs/parameters-Rover-stable-V4.7.0.html), Rover `system.cpp` / `Parameters.cpp`.

## Взаємодія з іншими шляхами

| Шлях | Вплив на INITIAL_MODE=4 |
|---|---|
| `MODE_CH` + MODE1–6 | Після boot **перевизначає** режим при валідному RC PWM |
| RC failsafe (`FS_ACTION`) | Може змінити режим за політикою FS (0=Nothing не ставить Hold сам) |
| GCS failsafe | Аналогічно через `FS_GCS_*` / `FS_ACTION` |
| WEB MANUAL | Не залежить від INITIAL_MODE для гальм; потребує flight HOLD для частини гейтів |
| Незалежний RC | Потрібен передбачуваний mode channel ≠ brake CH; Hold-on-boot допомагає лише до першого RC mode edge |
| AUTO | INITIAL_MODE=10 інший сценарій; Hold-on-boot **не** стартує місію і **не** замінює admission |

## Що INITIAL_MODE=4 **не** робить

- Не усуває USB over-current / reboot причину.  
- Не тримає HOLD проти активного RC mode map.  
- Не інвалідує Owner leases (це шар Pi).  
- Не є force-HOLD loop і не повинен ним ставати.

## Вердикт впровадження

# **BLOCKED** для негайного впровадження в цьому вікні

**READY лише як окремий майбутній кандидат**, якщо одночасно:

1. Апаратний USB/ЖК стабілізовано (інакше reboot лишається частим).  
2. Погоджено політику `MODE_CH` / MODE* (щоб RC не збивав Hold одразу).  
3. Окремий допуск на зміну FC params + backup/rollback.  
4. Приймання: cold boot → custom_mode=4 DISARMED; потім сценарії WEB/RC/AUTO без регресій.

Доти залишати `INITIAL_MODE` без змін (зараз live readback був 0).

КІНЕЦЬ ЗВІТУ CURSOR
