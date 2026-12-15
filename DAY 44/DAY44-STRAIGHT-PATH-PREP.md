# DAY44 — підготовка до першого прямолінійного виїзду

Базовий коміт: `3057cc7`

Індивідуальні Motor Test C/D **не повторюємо** (PASS уже є).

## 1. Штатний шлях одночасного керування обома приводами

Без нових архітектурних функцій і без переносу SERVICE-лімітів в автономію:

```
SERVICE MODE
  → RELEASE 2000/2000
  → DO_MOTOR_TEST instance 3 (C / ThrottleLeft / SERVO2 / VESC2)
  → одразу після Owner TX-clear: DO_MOTOR_TEST instance 4 (D / ThrottleRight / SERVO3 / VESC1)
  → overlapping duration на FC (soft_armed → UAVCAN RawCommand → VESC)
  → STALL_STOP / DUTY_ABORT 0.08 / GPIO STOP
  → APPLY 999/999, DISARMED
```

| Канал | instance | SERVO | VESC ID | function |
| --- | --- | --- | --- | --- |
| C (лівий) | 3 | 2 | 2 | ThrottleLeft |
| D (правий) | 4 | 3 | 1 | ThrottleRight |

Owner `bench_motor_test` тримає **один** pending TX; після відправки кадру pending знімається → друге `DO_MOTOR_TEST` можна поставити внакладку по часу на автопілоті.

**Не** використовуємо для першого dual: Lua `UGVTRACTN1` milli-тягу (WEB MANUAL блокує traction; автономний `DUTY_LIMIT=0.02` лишається).

## 2. Різниця RPM при однаковій команді (з PASS 5%)

| | C | D |
| --- | --- | --- |
| throttle | 5% | 5% |
| RPM peak (signed) | **+85.8** | **+116.8** |
| duty peak | 0.062 | 0.072 |
| Im peak | 9.61 | 9.83 |

- ΔRPM (D−C) ≈ **+31**
- ratio D/C ≈ **1.36**
- Обидва піки **додатні** на соло-тестах → попередня ознака однакового знаку; **одночасний** напрямок треба підтвердити на hung dual.

Наслідок для прямолінійного виїзду: однакова % команда **не** дає симетрії швидкості → на землі очікувати увід убік, поки не виміряно dual і не вирішено trim/допуск короткого крейпу.

## 3. Наступні етапи (фізика — лише після окремого допуску)

| # | Етап | Умова допуску | Критерій PASS |
| --- | --- | --- | --- |
| 1 | Контрольоване **одночасне** обертання вивішених C+D | live admission + wheels hung + STOP in hand | both RPM≥30, duty≤0.08, fault=0 |
| 2 | Однаковий напрямок | етап 1 | signed RPM обох одного знаку під час overlap |
| 3 | Штатна зупинка після duration + готовність аварійного STOP | етап 2 | RPM→0, duty≈0; GPIO STOP залишається пріоритетом |
| 4 | Короткий прямолінійний виїзд | **окремий** допуск (колеса на землі, зона чиста) | поза цим документом |

Скрипт готовності (без руху за замовчуванням):  
`evidence/run_dual_hung_prep.py --prepare-only`  
Фізичний hung dual: ті самі прапорці admission + `--wheels-hung` (не запускати без допуску).

## 4. Обмеження

| Шар | Значення |
| --- | --- |
| SERVICE duty abort | 0.08 |
| SERVICE throttle ceiling | 27% (перший dual — лишатись біля **5%**) |
| SERVICE duration max | 5 с |
| Автономний Lua DUTY_LIMIT | **0.02 без змін** |
| VESC conf | без змін |
| Індивідуальні MT C/D | не повторювати |

## 5. Стан зараз

- Соло C/D PASS (`3057cc7`)
- Захищений режим очікується: DISARMED + APPLY (перевіряти перед dual)
- Dual hung / виїзд — **не виконані** в цьому коміті (немає окремого допуску)

Докази: `evidence/straight-prep-rpm-mismatch.json`, `evidence/run_dual_hung_prep.py`, `evidence/analyze_rpm_mismatch.py`.
