# DAY44 — приймання одночасного C/D (hung)

Базовий коміт: `38b7322` (рішення FC у наступному коміті цього документа)

## 1. Чи підтримує штатний Motor Test одночасне керування?

### Owner API (раніше)

| Перевірка | Результат |
| --- | --- |
| TX C через `/api/bench/motor-test` | `ok: true` |
| TX D одразу після clear pending Owner | `ok: false`, reason **`MOTOR_TEST_ALREADY_ACTIVE`** |
| Спостереження | крутиться лише C (left); right RPM≈0 |

### Pixhawk Rover 4.7.2 (вихідний код)

**Ні.** Є один `motor_test_instance`; друга `DO_MOTOR_TEST` **замінює** першу.  
Деталі: `DAY44-FC-MOTOR-TEST-SIMULTANEOUS.md`.

### Рішення

| Дія | Статус |
| --- | --- |
| `patch_service_dual_mt.py` | **НЕ встановлювати** (скрипт відмовляється з exit 2) |
| Шлях одночасного обертання / прямолінійного руху | **UGVTRACTN1** → `set_steering_and_throttle(0, duty≤0.02)` |
| Автономний Lua `DUTY_LIMIT` | **0.02 без змін** |
| VESC | без змін |

## 2. Фізичне приймання dual MT (факти попереднього прогону)

| Крок | Статус |
| --- | --- |
| Одночасне обертання C+D через dual MT | **НЕ PASS** — і Owner gate, і FC replace |
| Захищений стан після | DISARMED · APPLY 999/999 · SERVICE off · STOP latch |

Докази: `evidence/dual-hung-acceptance.json`, `evidence/rover-472-motor-test-simultaneous.json`.

## 3. RPM mismatch (соло PASS, без «сліпої» компенсації)

| | C | D |
| --- | --- | --- |
| 5% RPM peak | ~86 | ~117 |
| ratio D/C | ≈ **1.36** | |

На skid hung / виїзді — лише вимірювати; trim не вводити навмання.

## 4. Наступний крок: skid simultaneous

Запит допуску на мінімальне встановлення first-motion traction (не dual MT):  
`DAY44-SKID-SIMULTANEOUS-ADMISSION.md`  
`evidence/day44-install-admission-request.json`

Підготовка без руху:

```bash
python3 evidence/run_skid_hung_acceptance.py --prepare-only
```

## 5. Допуск до першого короткого прямолінійного виїзду (без вантажу)

**Не відкривати виїзд**, доки не виконано:

1. Install admission + first-motion (без dual MT patch).  
2. Hung skid PASS: both RPM spin, same-sign forward, штатна зупинка.  
3. Окремий E-STOP PASS під час обертання.  
4. Оператор: напрямок = рух вперед.  
5. Новий live admission на виїзд: зона чиста, колеса на землі, STOP в руці, без вантажу, коротка дистанція.

```
OUTING_ADMISSION
base: <sha після skid hung PASS>
skid_hung: PASS
estop_during_skid: PASS
forward_dir: PASS
rpm_mismatch_noted: yes (no blind trim)
load: none
distance: short creep only
duty_limit: 0.02
operator: ________  date: ________
```
