# DAY43 — ЕТАП B фізичне приймання SERVICE MODE (Motor Test C/D)

Гілка: `feature/ugv-day43-vesc-commissioning`  
Оператор: гальма фізично відпущені (обидва) — підтверджено перед MT.

## Precheck

| Поле | Значення |
| --- | --- |
| `service_mode` | true |
| PWM L/R | **2000 / 2000** RELEASE |
| `stop_latch` | true (WEB MANUAL) |
| Motor Test до старту | не активний |

## Motor Test C (LEFT, instance 3)

| Параметр | Значення |
| --- | --- |
| Команда | **5% / 1.0 s** (мінімум; без рампи до 15%) |
| `DO_MOTOR_TEST` TX | **ok=true** (`sent_at` зафіксовано), timed permit `UGVSRVMT01` відкрито |
| RPM peak | **0** |
| \|duty\| peak | **≈0.00067** (≪ abort 0.02) |
| Fault | **0** |
| Фізичне обертання | **НІ** (за телеметрією) |
| Напрямок | n/a |
| Зупинка обох | **так** (~0.22 s після вікна) |

Рампу на C **не** робили (немає контрольованого оберту на 5%).

## Motor Test D (RIGHT, instance 4)

| Параметр | Значення |
| --- | --- |
| Команда | **5% / 1.0 s** |
| `DO_MOTOR_TEST` TX | **ok=true**, permit відкрито |
| RPM peak | **0** |
| \|duty\| peak | **≈0.00047** |
| Fault | **0** |
| Фізичне обертання | **НІ** |
| Зупинка обох | **так** (~0.24 s) |

## Фінал

| Поле | Значення |
| --- | --- |
| APPLY | виконано |
| `service_mode` | **false** (exit) |
| PWM | **999 / 999** APPLY |
| Захищений стан | **так** |

Сирий лог: `DAY 43/drive_setup/candidate/day43-stage-b-motor-cd.json` (та `/tmp/day43-stage-b-motor-cd.json` на Pi).

## Висновок

Штатний SERVICE MODE шлях (enter → RELEASE → timed MT permit → `DO_MOTOR_TEST` → stop → APPLY/exit) відпрацював без аварій.  
**Фізичного обертання коліс на 5% не зафіксовано** (RPM=0, duty≈0) — до 15% не піднімали. Ймовірний наступний фокус (окремий допуск): чому FC/VESC не розвиває duty при успішному TX `DO_MOTOR_TEST` у DISARMED+HOLD (не змінюючи VESC config у цьому звіті).

## Заборони (дотримано)

- VESC config не змінювали  
- STOP cutoff не відключали  
- \|duty\| abort 0.02 не обходили  
- Другий serial не відкривали  
