# DAY44 — приймання одночасного C/D (hung)

Базовий коміт: `438e38f`

## 1. Чи підтримує штатний Motor Test одночасне керування?

**Висновок: на рівні Owner API — зараз ні.**

| Перевірка | Результат |
| --- | --- |
| TX C через `/api/bench/motor-test` | `ok: true` |
| TX D одразу після clear pending Owner | `ok: false`, reason **`MOTOR_TEST_ALREADY_ACTIVE`** |
| Спостереження | крутиться лише C (left); right RPM≈0 |
| FC «друга скасовує першу» | **не перевірено** — друга команда не доходить до FC через Owner gate |

Код: `service_mode.request_motor_test` блокує будь-який новий MT, поки `mt_until` активний.

Мінімальна необхідна правка (без послаблення duty/throttle/Lua 0.02): дозволити **інший** привід C↔D під час вікна, `mt_until = max(...)`.  
Файл: `evidence/patch_service_dual_mt.py`  
**Застосування на live потребує root/sudo** (файл `service_mode.py` належить root; `sudo -n` зараз недоступний).

## 2. Фізичне приймання dual (факти цього прогону)

| Крок | Статус |
| --- | --- |
| Операторський допуск / wheels hung / RELEASE | прапорці подані; RELEASE 2000 досягався |
| Одночасне обертання C+D | **НЕ PASS** — D відхилено Owner |
| RPM/duty/Im/Ib/fault обох | лише C активний у PHASE_A |
| Напрямок «вперед» | не підтверджено dual-телеметрією |
| Штатна зупинка обох | n/a (немає dual spin) |
| Аварійний STOP під час dual | не виконувався (немає dual spin) |
| Захищений стан після | DISARMED · APPLY 999/999 · SERVICE off · STOP latch |

Докази: `evidence/dual-hung-acceptance.json`, `evidence/dual-hung-acceptance-run.txt`, `evidence/run_dual_hung_acceptance.py`.

## 3. RPM mismatch (з соло PASS, без «сліпої» компенсації)

| | C | D |
| --- | --- | --- |
| 5% RPM peak | ~86 | ~117 |
| ratio D/C | ≈ **1.36** | |

На dual hung після патчу — лише вимірювати; trim не вводити навмання.

## 4. Конкретний допуск до першого короткого прямолінійного виїзду (без вантажу)

**Не відкривати виїзд**, доки не виконано:

1. Застосовано `patch_service_dual_mt.py` + restart Owner.  
2. Hung dual PASS: overlap samples ≥2, both RPM≥30, same-sign, штатна зупинка.  
3. Окремий E-STOP PASS під час dual обертання.  
4. Оператор: напрямок = рух вперед.  
5. Новий live admission на виїзд: зона чиста, колеса на землі, STOP в руці, без вантажу, коротка дистанція.

Форма допуску (заповнити після dual PASS):

```
OUTING_ADMISSION
base: <sha після dual PASS>
dual_hung: PASS
estop_during_dual: PASS
forward_dir: PASS
rpm_mismatch_noted: yes (no blind trim)
load: none
distance: short creep only
operator: ________  date: ________
```

Автономний Lua `DUTY_LIMIT=0.02` і VESC conf — без змін.
