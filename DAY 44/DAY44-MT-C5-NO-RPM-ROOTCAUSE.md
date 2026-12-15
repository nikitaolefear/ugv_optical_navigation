# DAY44 — причина RPM=0 на MT C 5% (після першої тяги на VESC)

Базовий коміт: `48e844c`

Джерело: `evidence/physical-mt-duty-abort.json`, `evidence/run_physical_mt_visodom.py`, Owner `bench_motor_test.py`.

## 1. Причина відсутності обертання

**Висновок: механічний опір / stall приводу C, не відсутність команди.**

| Ознака | Значення |
| --- | --- |
| Канал | Motor **C** → left / SERVO2 / VESC ID=2 / instance 3 |
| Duty peak | **0.02698** (команда дійшла до VESC) |
| Струм peak | **9.84 A** |
| RPM peak | **0.0** |
| Fault | 0 |
| RELEASE PWM | 2000/2000 (`brake_command=RELEASE`) |
| Механіка гальм | `mechanical_brake_state=UNCONFIRMED` |

Картина «є duty + є motor current + немає RPM» на повному вікні ARM — типовий stall (колесо/редуктор/гальмівний диск не вільні), а не обрив ланцюга DO_MOTOR_TEST→VESC.

## 2. Тривалість тяги до DUTY_ABORT

| Шар | Тривалість |
| --- | --- |
| FC Motor Test (`Throttle armed`→`disarmed`) | **≈ 1.35 с** |
| Команда MT | 5% / **1.0 с** |
| Runner `sample_during` | період **0.2 с**; вихід на **першому** семплі з `\|duty\| > 0.02` |
| Оцінка latency runner abort | **≤ ~0.2 с** після появи duty понад поріг (часто перший poll) |

Важливо: DUTY_ABORT у runner **зупиняє спостереження/процедуру**, але **не** є доказом, що Pixhawk обрізав тягу раніше. STATUSTEXT показує, що Motor Test на FC відпрацював близько командної секунди. У `bench_motor_test.tick` константа `MAX_ABS_DUTY=0.02` **не** ріже тягу live — лише документує ліміт; live-abort зробив runner.

Посемплова серія цього прогону **не збережена** (`blocked()` вийшов до запису OUT).

## 3. RPM=0: abort чи механіка?

**Механіка / опір — так. Передчасне припинення ARM — ні.**

- Раніше Lua вбивав ARM за ~**60 ms**; тут ARM ≈ **1.35 с**.
- `premature_arm_end = false`.
- За ~1.35 с вільного колеса RPM встиг би з’явитись; при stall — ні.

## 4. Тип струму

Зафіксовано **`motor_current_a`** (фазний/моторний струм VESC у телеметрії Owner).

Поле **`battery_current_a` у peak не використовувалось** (`run_physical_mt_visodom.peak()` читає лише `motor_current_a`).

## 5. Наступний цільовий стендовий тест

**ID:** `DAY44-NEXT-C-FREE-THEN-5PCT`  
**Без** підвищення до 10–15%. **Без** змін VESC. **Без** обходу duty ±0.02.

1. Підтвердити **знеструмлену тягу**: DISARMED, APPLY 999/999, SERVICE inactive, MT inactive.
2. **Лише тоді** вручну перевірити свободу колеса **C** (за потреби D).
3. Якщо не вільне — спочатку механіка (гальмівний контур при PWM RELEASE тощо); MT не повторювати.
4. Якщо вільне — фізично підтвердити RELEASE після 2000/2000, один крок **C 5%/1 с**, журнал duty / `motor_current_a` / `battery_current_a` / RPM.
5. D і 10–15% — лише після підтвердженого оберту на C 5% без stall-картини.

Доказ аналізу: `evidence/mt-c5-no-rpm-analysis.json`.
