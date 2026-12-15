# DAY44 — шлях до оберту коліс і першого виїзду

Пріоритет: фізичний Motor Test → перший контрольований прямолінійний виїзд.  
ExternalNav/alignment — лише якщо блокує MT. **Для MT не блокує.**

База live: Owner PID 71044, HOLD-only, `hold_runner` `fd2a6215…`, SERVICE enter/exit уже PASS.  
Ліміти в API: throttle ≤ **15%**, duration ≤ **5 s**, duty abort **0.02**.

## Що вже є (не повторювати)

| Умова | Статус |
| --- | --- |
| SERVICE enter/exit | PASS |
| Ліміти 15% / 5 s / duty 0.02 | у `/api/service/status` |
| RELEASE/KEEP під SERVICE | штатний шлях існує |
| MT API (`DO_MOTOR_TEST` + `UGVSRVMT01`) | раніше TX ok на 5%/1s |
| Фізичний оберт | **НІ** — фази від’єднані, RPM≈0 |
| ExternalNav TX | **не потрібен** для MT |
| VESC config | не чіпати |

## Блокер зараз

Силові фази обох двигунів **фізично від’єднані**. Без підключення оберту не буде.

## Запит допуску №1 — підключення двигунів + стенд

Оператор підтверджує:

1. Знеструмлення силової частини.
2. Підключення всіх силових фаз C і D.
3. Платформа зафіксована / колеса в безпечному стенді, фізичний STOP у руці.
4. Після подачі живлення — лише стендовий Motor Test (без виїзду).

### Стендова послідовність (після допуску)

1. HOLD-only → тимчасовий WEB MANUAL  
   (`VESC_ISOLATED_WEB_MANUAL` + поточний boot; без `--externalnav-tx`).
2. `POST /api/service/enter`
3. `POST /api/bench/brakes/release` + KEEP (Owner auto-KEEP)
4. Підтвердити PWM 2000/2000 і фізичний RELEASE.
5. Motor Test **поступово** (C, потім D; між кроками стоп/перевірка):

| Крок | throttle | duration |
| --- | ---: | ---: |
| 1 | 5% | 1 s |
| 2 | 10% | 2 s |
| 3 | 15% | 5 s |

6. Очікувати RPM/duty > 0 і контрольовану зупинку після вікна.  
   Abort якщо \|duty\| > 0.02 поза командою / STOP / fault.
7. APPLY → `POST /api/service/exit` → повернути `current-hold-only`.

Скрипт під допуск: `DAY 44/run_graduated_motor_test.py`  
(без `--i-have-live-admission` і `--motors-reconnected` — відмова).

## Запит допуску №2 — після успішного стенду

Перший контрольований **прямолінійний** виїзд (окремий допуск):

- Фази підключені, стенд знято лише після MT PASS.
- HOLD/DISARMED, STOP, inhibit активні до явного старту.
- Лише вперед/назад, без поворотів, duty ≤ ±0.02 як у чинних тягових лімітах.
- Без зміни VESC config, без ослаблення ARMING_CHECK/failsafe.
- Детальний runbook виїзду — після MT PASS (не раніше).

## Не робити в цій гілці пріоритету

- Авто-alignment після reboot  
- Покращення VisOdom / карта / калібрування  
- Нові функції Owner  
- Повторні загальні аудити  

## GitHub SHA

784d83f90819618883c2473f0465327c23c1e406

