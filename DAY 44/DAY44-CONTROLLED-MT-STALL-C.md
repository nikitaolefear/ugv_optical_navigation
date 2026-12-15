# DAY44 — Контрольований Motor Test: STALL на C

Базовий коміт: `8656048`

## Параметри SERVICE (live)

| Параметр | Значення |
| --- | --- |
| duration_s_max | 5 |
| duty_abort | **0.08** |
| throttle_pct_max | 27 (стеля; команда тесту = **5%**) |
| Lua/автономний DUTY_LIMIT | **0.02** (без змін) |

## Порядок

1. Знеструмлена тяга → SERVICE → RELEASE **2000/2000**.
2. Free-spin вікно: ручного RPM не зафіксовано; продовжено за операторським `--free-spin-confirmed`.
3. Motor Test **C 5% / 5 с**.
4. **STALL_STOP** ≈ **0.49 с** після старту семплінгу → D **не** виконувався.
5. APPLY **999/999**, DISARMED, SERVICE inactive, STOP latch.

## Результат C 5%

| Поле | Значення |
| --- | --- |
| Duty peak | 0.0313 (< 0.08) |
| `motor_current_a` peak | **9.52 A** |
| `battery_current_a` peak | **0.23 A** |
| RPM peak | **2.03** (немає контрольованого оберту; поріг 30) |
| STATUSTEXT | `Throttle armed` (у зрізі до stall) |
| COMMAND_ACK | 0 у журналі кроку |
| duty abort | ні |
| stall abort | **так** (Im≥3 A і RPM<5 після ≥0.4 с) |

Семпли:

| t, с | RPM | duty | Im, A | Ib, A |
| --- | --- | --- | --- | --- |
| 0.00 | 0 | ~0 | 0 | 0 |
| 0.17 | −2.03 | 0.031 | 9.52 | 0.23 |
| 0.32 | −2.03 | 0.031 | 9.52 | 0.23 |
| 0.49 | −2.03 | 0.031 | 9.52 | 0.23 → stall |

## Висновок

- Команда знову дійшла до VESC C (duty + motor current).
- Контрольованого обертання **немає**; картина stall / механічний опір.
- Команду **не** підвищували; Motor D **не** запускали.
- Виїзд **заборонений** до усунення механіки та успішного стендового PASS (C і D з обертом і зупинкою).

## Захищений стан

DISARMED · APPLY 999/999 · SERVICE off · movement false · STOP latch true · VESC без змін.

Докази: `evidence/controlled-mt-cd.json`, `evidence/run_controlled_mt_cd.py`, `evidence/controlled-mt-cd-run.txt`.
