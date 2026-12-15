# DAY44 — підготовка до першого прямолінійного виїзду

Базовий коміт рішення FC: після `38b7322` (див. `DAY44-FC-MOTOR-TEST-SIMULTANEOUS.md`).

Індивідуальні Motor Test C/D **не повторюємо** (PASS уже є).

## 1. Штатний шлях одночасного керування обома приводами

**Не** overlapping `DO_MOTOR_TEST` C потім D — Rover 4.7.2 замінює перший тест другим.

```
MISSION / MANUAL (UGVB_SERVICE=0)
  → RELEASE (не APPLY)
  → ARMED
  → UGVTRACTN1 milliduty (|duty| ≤ 0.02)
  → vehicle:set_steering_and_throttle(0, duty)  # skid mixer → C+D
  → GPIO STOP / cutoff пріоритетні
  → DISARMED + APPLY
```

| Канал | SERVO | VESC ID | function |
| --- | --- | --- | --- |
| C (лівий) | 2 | 2 | ThrottleLeft |
| D (правий) | 3 | 1 | ThrottleRight |

`patch_service_dual_mt.py` — **не встановлювати**.

Автономний `DUTY_LIMIT=0.02` — **без змін**. VESC conf — без змін.

## 2. Різниця RPM при однаковій команді (з PASS 5% MT)

| | C | D |
| --- | --- | --- |
| throttle | 5% | 5% |
| RPM peak (signed) | **+85.8** | **+116.8** |
| duty peak | 0.062 | 0.072 |

- ratio D/C ≈ **1.36**
- На skid при duty≤0.02 очікувати менші RPM; mismatch лише фіксувати, trim не вводити навмання.

## 3. Наступні етапи (фізика — лише після допуску)

| # | Етап | Умова | PASS |
| --- | --- | --- | --- |
| 0 | Install first-motion traction | `DAY44-SKID-SIMULTANEOUS-ADMISSION.md` | unit flag + package |
| 1 | Hung skid simultaneous | wheels hung + STOP + admit | both spin, same-sign |
| 2 | Штатна зупинка + E-STOP | етап 1 | RPM→0; STOP пріоритет |
| 3 | Короткий виїзд | **окремий** допуск | поза hung |

Підготовка: `evidence/run_skid_hung_acceptance.py --prepare-only`

## 4. Обмеження

| Шар | Значення |
| --- | --- |
| Автономний / skid duty | **±0.02** |
| SERVICE MT (соло лише) | duty abort 0.08; не для dual |
| VESC conf | без змін |
| Індивідуальні MT C/D | не повторювати |

## 5. Стан зараз

- Соло C/D PASS
- Dual MT overlap — **відхилено** (FC + Owner)
- First-motion на live — **ще не увімкнено** (потрібен допуск на встановлення)
- Виїзд — **закритий**
